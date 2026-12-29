"""Fragments: which tier of SPARQL a rule is written in (doc/notes/rule_ir.md).

SPARQL is the engine's **notation for a rule**, not its semantics. A rule's *tier* says how far it
strays from a plain **conjunctive** rule -- the fragment that composes -- so that anything which needs
a composition (the translation compile, `translations.md` §9) can **require** a tier and refuse the
rest with a precise report, instead of guessing.

    F0  conjunctive: joins + filters + BIND                        composes (unification + join)
    F1  + UNION, + a finite path, + a positive EXISTS              composes (a disjunction / semi-join)
    F2  + stratified NOT EXISTS / MINUS                           composes *within a stratum*
    F3  aggregates (COUNT, GROUP BY): a leaf, it does not factor   does not compose
    F4  OPTIONAL, subquery, SERVICE, LIMIT, an open path           does not compose

The classification is a static walk over the query algebra -- the sibling of `readsets.py`, which walks
the same tree to compute read sets. It changes no semantics; it **measures** the subset instead of
banning the rest.
"""

from __future__ import annotations

from rdflib import Graph, RDF, RDFS, URIRef
from rdflib.paths import Path
from rdflib.plugins.sparql.parserutils import CompValue

from .readsets import _finite_path
from .store import prepared, prologue
from .vocab import LR

F0, F1, F2, F3, F4 = "F0", "F1", "F2", "F3", "F4"
ORDER = {F0: 0, F1: 1, F2: 2, F3: 3, F4: 4}
# The tiers a rule must stay in to **compose** (doc/notes/rule_ir.md §3--§4).
COMPOSABLE = (F0, F1, F2)

# An algebra node name -> the tier it costs. Names not listed are F0 (BGP, Join, Filter, Extend,
# Project, Distinct, ...). A *positive* EXISTS is a semi-join (monotone): F1. A *negated* one is
# a stratum: F2. An aggregate does not factor: F3. The rest do not compose: F4.
_NODE_TIER = {
    "Union": F1, "Builtin_EXISTS": F1,
    "Minus": F2, "Builtin_NOTEXISTS": F2,
    "AggregateJoin": F3, "Group": F3,
    "LeftJoin": F4,     # OPTIONAL: a left-outer join, not in this fragment
    "ToMultiSet": F4,   # a subquery
    "Service": F4,
    "Slice": F4,        # LIMIT / OFFSET: a cut
}

# An aggregate anywhere makes the rule a **leaf** (F3): a `SELECT (COUNT(...)) ` is a subquery that
# wraps the aggregate, so the wrapper must not be read as an arbitrary nested query (F4).
_AGGREGATE = {"AggregateJoin", "Group", "Aggregate_Count", "Aggregate_Sum", "Aggregate_Avg",
              "Aggregate_Min", "Aggregate_Max", "Aggregate_Sample", "Aggregate_GroupConcat"}


def _walk(node, names: set, paths: set, seen: set) -> None:
    """Every algebra node name, every filter expression's node name, and whether a BGP carries a
    property path (and whether it is open)."""
    if isinstance(node, CompValue):
        if id(node) in seen:
            return
        seen.add(id(node))
        names.add(node.name)
        if node.name in ("Filter", "TrueFilter"):
            _walk(node.get("expr"), names, paths, seen)
        triples = node.get("triples")
        if isinstance(triples, list):
            for t in triples:
                if isinstance(t, (list, tuple)) and len(t) == 3 and isinstance(t[1], Path):
                    paths.add("open" if not _finite_path(t[1], set()) else "finite")
        for v in list(node.values()) + [v for k, v in vars(node).items() if k != "name"]:
            _walk(v, names, paths, seen)
    elif isinstance(node, dict):
        for v in node.values():
            _walk(v, names, paths, seen)
    elif isinstance(node, (list, tuple, set, frozenset)):
        for v in node:
            _walk(v, names, paths, seen)


def _tier(names: set, paths: set) -> str:
    if names & _AGGREGATE:  # an aggregate leaf: it does not factor, whatever wraps it
        return F3
    best = F0
    for name in names:
        tier = _NODE_TIER.get(name)
        if tier is not None and ORDER[tier] > ORDER[best]:
            best = tier
    if "open" in paths:
        best = F4
    elif "finite" in paths and ORDER[F1] > ORDER[best]:
        best = F1
    return best


def tier_of_query(text: str, prefixes: str = "") -> str:
    """The tier of a full query (a CONSTRUCT, SELECT or ASK). ``"?"`` when it will not parse."""
    try:
        algebra = prepared(prefixes + text).algebra
    except Exception:
        return "?"
    names: set = set()
    paths: set = set()
    _walk(algebra, names, paths, set())
    return _tier(names, paths)


def tier_of_patterns(parts, prefixes: str = "") -> str:
    """The highest tier of a set of patterns (a `lr:where` and its considerations, joined)."""
    best = F0
    for part in parts:
        if not part or not part.strip():
            continue
        tier = tier_of_query(f"SELECT * WHERE {{ {part} }}", prefixes)
        if tier == "?":
            return "?"
        if ORDER[tier] > ORDER[best]:
            best = tier
    return best


def composes(tier: str) -> bool:
    """Can a rule of this tier take part in a composition? (doc/notes/rule_ir.md §3--§4)"""
    return tier in COMPOSABLE


def _label(g: Graph, iri: URIRef) -> str:
    label = g.value(iri, RDFS.label)
    return str(label) if label else g.namespace_manager.normalizeUri(iri)


def classify(g: Graph) -> list[dict]:
    """Every rule in a definitions graph, with its tier: judges, translations, action proposers."""
    prefixes = prologue(g)
    out: list[dict] = []
    for kind, typ in (("judge", LR.Judge), ("translation", LR.Translation)):
        for iri in sorted(set(g.subjects(RDF.type, typ)), key=str):
            query = g.value(iri, LR.query)
            if query is not None:
                out.append({"kind": kind, "name": _label(g, iri),
                            "tier": tier_of_query(prefixes + str(query))})
    for iri in sorted(set(g.subjects(RDF.type, LR.ActionProposer)), key=str):
        parts = []
        where = g.value(iri, LR.where)
        if where is not None:
            parts.append(str(where))
        for node in g.objects(iri, LR.consideration):
            pattern = g.value(node, LR.pattern)
            if pattern is not None:
                parts.append(str(pattern))
        out.append({"kind": "action proposer", "name": _label(g, iri),
                    "tier": tier_of_patterns(parts, prefixes)})
    return sorted(out, key=lambda d: (d["kind"], d["name"]))
