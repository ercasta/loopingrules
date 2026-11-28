"""Read sets: what a pattern or a controller can read in the sheet (design D33).

A read set is a set of keys:
- a constant predicate `p` reads key `p`;
- `?x a C`, with a constant class, reads `(rdf:type, C)`; `?x a ?c` reads key rdf:type;
- a variable predicate, or a property path, reads everything (ALL).
Every triple pattern counts, wherever it is: in FILTER (NOT) EXISTS, OPTIONAL, UNION,
subqueries. For controllers, patterns inside GRAPH lr:inserted / lr:deleted / lr:action
read the application, not the sheet, and don't count (GRAPH lr:before, or a variable
graph, reads the sheet).

A changed triple `(s, p, o)` touches key `p`, and `(rdf:type, o)` when `p` is rdf:type.
If a change touches nothing in a read set, whatever was computed from that read set
before the change still holds.
"""

from __future__ import annotations

from rdflib import RDF, URIRef
from rdflib.paths import Path
from rdflib.plugins.sparql.parserutils import CompValue

from .store import prepared
from .vocab import LR

ALL = "*"  # reads everything
_APPLICATION_GRAPHS = {LR.inserted, LR.deleted, LR.action}


def _add_triple(out: set, s, p, o) -> None:
    if isinstance(p, Path) or not isinstance(p, URIRef):
        out.add(ALL)
    elif p == RDF.type and isinstance(o, URIRef):
        out.add((RDF.type, o))
    else:
        out.add(p)


def _walk(node, out: set) -> None:
    if isinstance(node, CompValue):
        if node.name == "Graph" and node.get("term") in _APPLICATION_GRAPHS:
            return  # a controller reading the application, not the sheet
        triples = node.get("triples")
        if isinstance(triples, list):
            for t in triples:
                if isinstance(t, (list, tuple)) and len(t) == 3:
                    _add_triple(out, *t)
        for v in node.values():
            _walk(v, out)
        # rdflib translates a FILTER (NOT) EXISTS by setting the attribute `graph`, and
        # leaves the dict key `graph` holding the parse tree, which lacks nested filters:
        # evaluation reads the attribute, so the walk must too.
        for k, v in vars(node).items():
            if k != "name":
                _walk(v, out)
    elif isinstance(node, dict):
        for v in node.values():
            _walk(v, out)
    elif isinstance(node, (list, tuple, set, frozenset)):
        for v in node:
            _walk(v, out)


def reads(query: str) -> frozenset:
    """The read set of a SPARQL query (the full text, prefixes included)."""
    out: set = set()
    _walk(prepared(query).algebra, out)
    return frozenset(out)


def pattern_reads(pattern: str, prefixes: str) -> frozenset:
    if not pattern.strip():
        return frozenset()
    return reads(f"{prefixes}SELECT * WHERE {{ {pattern} }}")


def touched(changed) -> set:
    """The keys a set of changed triples touches."""
    out: set = set()
    for _, p, o in changed:
        out.add(p)
        if p == RDF.type:
            out.add((RDF.type, o))
    return out


def affected(read_set: frozenset, keys: set) -> bool:
    """Could a change that touches `keys` alter what was read through `read_set`?"""
    if not keys:
        return False
    if ALL in read_set:
        return True
    return not read_set.isdisjoint(keys)

