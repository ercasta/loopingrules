"""Judges: triples derived from the state, kept up to date by the engine (design D38).

    ex:txtCount a lr:Judge ; rdfs:label "txt files per folder" ;
      lr:query \"\"\"CONSTRUCT { ?folder ex:txtCount ?n }
                  WHERE { SELECT ?folder (COUNT(?f) AS ?n)
                          WHERE { ?f ex:inFolder ?folder ; ex:extension "txt" } GROUP BY ?folder }\"\"\" .

An **algorithm judge** (design D59) is the same role with code instead of a query: it names a
function and the slice it may read, and returns a set of triples.

    ex:reach a lr:Judge ; rdfs:label "reachable" ;
      lr:algorithm "graph.py#reachable" ;
      lr:reads  [ lr:predicate ex:link ] ;
      lr:derives ex:reachable .

- A judge is a SPARQL CONSTRUCT over the current state (the sheet, the knowledge, and
  the other judges' triples), with full SPARQL: aggregates, subqueries, paths.
- Its triples live in their own graph, part of what everything reads (Engine.view). They're
  never journaled: they're recomputed on load, and when a change touches what they read
  (D33's read sets).
- A judge that reads another's predicates runs after it; a cycle is refused (no
  recursion, so no fixpoint). Template predicates must be constants (that's how the order
  and the derived predicates are known), and templates make no blank nodes.
- Operations may write any predicate: a triple can be both stated and derived. Deleting
  it removes only the sheet's copy.
- A derived triple that breaks a shape simply isn't derived: it's dropped, with the reason
  (`Derived.dropped`). Violations a derived triple causes never block an operation.
- **An algorithm judge is not shape-checked** (D59): what it derives is kept as it is. An
  algorithm may build through facts that no shape would accept -- the engine bounds its
  *effect* (facts go to the derived layer), not its *content*.
"""


from __future__ import annotations

from dataclasses import dataclass, field

from rdflib import RDF, RDFS, BNode, Graph, URIRef
from rdflib.term import Node, Variable

from .readsets import ALL, reads
from .security import check_query
from .store import prepared, prologue
from .vocab import LR, RL

from . import rules as rules_mod


@dataclass
class Judge:
    iri: URIRef
    name: str
    query: str
    layer: str | None = None
    reads: frozenset = frozenset()
    writes: frozenset = frozenset()  # read-set keys its triples touch: p, or (rdf:type, C)
    predicates: frozenset = frozenset()
    # Algorithm judges (D59): code instead of a query, and a declared read slice.
    algorithm: bool = False
    code: str = ""                     # "file.py#name"
    root: object = None                # the folder of the .ttl that declared it (Path | None)
    slice: tuple = ()                  # ((s, p, o), ...) the slice the function may see
    comment: str = ""                  # an authored gloss (rdfs:comment), for an explanation
    # A `when / then` judge (doc/notes/rule_triples.md): a Pattern matched directly, no query rendered.
    pattern: object = None             # a rules.Pattern
    rule: object = None                # the rules.Rule (its `then` edits are the derived facts)


def _read_slice(g: Graph, iri: URIRef) -> tuple:
    """An algorithm judge's declared reads: [ lr:subject ?s ; lr:predicate ?p ; lr:object ?o ],
    any part omitted or variable (a variable predicate then reads everything -- the declared-reads
    rule)."""
    def part(node, prop):
        value = g.value(node, prop)
        return None if value is None or isinstance(value, Variable) else value
    out = []
    for node in g.objects(iri, LR.reads):
        out.append((part(node, LR.subject), part(node, LR.predicate), part(node, LR.object)))
    return tuple(out)


def _slice_keys(slice_: tuple) -> frozenset:
    """The D33 read-set keys of a declared slice: a constant predicate reads its key, a variable
    predicate reads ALL."""
    keys: set = set()
    for _s, p, o in slice_:
        if not isinstance(p, URIRef):
            keys.add(ALL)
        elif p == RDF.type and isinstance(o, URIRef):
            keys.add((RDF.type, o))
        else:
            keys.add(p)
    return frozenset(keys)


def load_judges(g: Graph, layer: str | None = None, root=None) -> list[Judge]:
    out = []
    for iri in sorted(set(g.subjects(RDF.type, LR.Judge)), key=str):
        label = g.value(iri, RDFS.label)
        name = str(label) if label else g.namespace_manager.normalizeUri(iri)
        query = g.value(iri, LR.query)
        algorithm = g.value(iri, LR.algorithm)
        pattern = g.value(iri, RL.when)
        given = [k for k, v in (("lr:query", query), ("lr:algorithm", algorithm),
                                ("rl:when", pattern)) if v is not None]
        if len(given) > 1:
            raise ValueError(f"judge {name}: it has more than one of {', '.join(given)}; keep one")
        if query is not None:
            text = prologue(g) + str(query)
            check_query(text, f"judge {name}")
            q = prepared(text)
            if q.algebra.name != "ConstructQuery":
                raise ValueError(f"judge {name}: lr:query must be a CONSTRUCT")
            writes, preds = set(), set()
            for s, p, o in q.algebra.template or ():  # an empty CONSTRUCT { } has none
                if not isinstance(p, URIRef):
                    raise ValueError(f"judge {name}: the template's predicates must be constants")
                if isinstance(s, BNode) or isinstance(o, BNode):
                    raise ValueError(f"judge {name}: the template can't make blank nodes "
                                     "(derived values must stay the same nodes when recomputed)")
                preds.add(p)
                writes.add(p)
                if p == RDF.type:
                    writes.add((RDF.type, o) if not isinstance(o, Variable) else ALL)
            out.append(Judge(iri, name, str(query), layer, reads(text), frozenset(writes),
                             frozenset(preds), comment=str(g.value(iri, RDFS.comment) or "")))
            continue
        if pattern is not None:
            # a judge written as `when / then` triples, matched directly (doc/notes/rule_triples.md).
            # A judge is **add-only**: its `then` must be `add` edits, and its facts must be stable
            # (no blank nodes) and reach the shape check like any other judge's.
            rule = rules_mod.read_rule(g, iri)
            writes, preds = set(), set()
            for e in rule.then:
                if e.op != "add":
                    raise ValueError(f"judge {name}: a judge is add-only; `{e.op}` is an action's edit "
                                     "(doc/notes/rule_triples.md section 6)")
                s, p, o = e.triple
                if not isinstance(p, URIRef):
                    raise ValueError(f"judge {name}: the predicate must be a constant")
                if isinstance(s, BNode) or isinstance(o, BNode):
                    raise ValueError(f"judge {name}: a rule can't make blank nodes "
                                     "(derived values must stay the same nodes when recomputed)")
                preds.add(p)
                writes.add(p)
                if p == RDF.type:
                    writes.add((RDF.type, o) if not rules_mod.is_var(o) else ALL)
            out.append(Judge(iri, name, "", layer, rule.when.reads, frozenset(writes),
                             frozenset(preds), pattern=rule.when, rule=rule,
                             comment=str(g.value(iri, RDFS.comment) or "")))
            continue
        if algorithm is None:
            raise ValueError(f"judge {name} has no lr:query, lr:algorithm, or rl:when")
        slice_ = _read_slice(g, iri)
        derives = frozenset(g.objects(iri, LR.derives))
        if not derives:
            raise ValueError(f"judge {name}: an algorithm judge must declare lr:derives (the "
                             "predicates it writes: the order and the staleness need them)")
        if not all(isinstance(d, URIRef) for d in derives):
            raise ValueError(f"judge {name}: lr:derives must be predicates")
        writes = frozenset(ALL if d == RDF.type else d for d in derives)
        out.append(Judge(iri, name, "", layer, _slice_keys(slice_), writes, derives,
                         algorithm=True, code=str(algorithm), root=root, slice=slice_,
                         comment=str(g.value(iri, RDFS.comment) or "")))
    return out


def _depends(a: Judge, b: Judge) -> bool:
    """Does `a` read what `b` writes?"""
    if ALL in a.reads:
        return True
    if ALL in b.writes:  # rdf:type with a variable class: any class
        return RDF.type in a.reads or any(isinstance(k, tuple) and k[0] == RDF.type for k in a.reads)
    return not a.reads.isdisjoint(b.writes)


def order(judges: list[Judge]) -> list[Judge]:
    """Judges in the order they run: each after those it reads. A cycle is refused."""
    todo = sorted(judges, key=lambda d: str(d.iri))
    done: list[Judge] = []
    while todo:
        own = next((d for d in todo if _depends(d, d)), None)
        if own is not None:
            raise ValueError(f"judge {own.name} reads the triples it makes (no recursion, D38)")
        ready = [d for d in todo if not any(_depends(d, e) for e in todo if e is not d)]
        if not ready:
            names = ", ".join(d.name for d in todo)
            raise ValueError(f"judges read each other's triples in a cycle: {names} "
                             "(a judge can't depend on itself, even through others)")
        done += ready
        todo = [d for d in todo if d not in ready]
    return done


@dataclass
class Dropped:
    triple: tuple
    judge: str
    message: str


@dataclass
class Derived:
    """The derived triples (the graph the view reads), and where each comes from."""
    graph: Graph = field(default_factory=Graph)
    outputs: dict = field(default_factory=dict)   # judge IRI -> its valid triples
    source: dict = field(default_factory=dict)    # triple -> judge name
    dropped: dict = field(default_factory=dict)   # judge IRI -> [Dropped]


def faults(violations: list[dict], derived: set, asserted) -> list[tuple[tuple, dict]]:
    """The derived triples a violation is due to: (focus, path, value) when the value is
    known, else every derived (focus, path, *). A triple also stated in the sheet or the
    knowledge (`asserted`) is never a derived fault."""
    out = []
    for v in violations:
        t = v.get("terms")
        if not t:
            continue
        focus, path, value = t
        if focus is None or not isinstance(path, URIRef):
            continue
        if value is not None:
            hits = [(focus, path, value)]
        else:
            hits = [x for x in derived if x[0] == focus and x[1] == path]
        out += [(x, v) for x in hits if x in derived and x not in asserted]
    return out


def is_derived_fault(v: dict, derived_graph: Graph, asserted) -> bool:
    """Is this violation due to a derived triple? Then it never blocks an operation (D38)."""
    t = v.get("terms")
    if not t or t[0] is None or not isinstance(t[1], URIRef):
        return False
    return bool(faults([v], set(derived_graph.triples((t[0], t[1], None))), asserted))
