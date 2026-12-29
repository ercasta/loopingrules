"""Judges: triples derived from the state, kept up to date by the engine (design D38).

    ex:txtCount a lr:Judge ; rdfs:label "txt files per folder" ;
      lr:query \"\"\"CONSTRUCT { ?folder ex:txtCount ?n }
                  WHERE { SELECT ?folder (COUNT(?f) AS ?n)
                          WHERE { ?f ex:inFolder ?folder ; ex:extension "txt" } GROUP BY ?folder }\"\"\" .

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
"""

from __future__ import annotations

from dataclasses import dataclass, field

from rdflib import RDF, RDFS, BNode, Graph, URIRef
from rdflib.term import Node, Variable

from .readsets import ALL, reads
from .security import check_query
from .store import prepared, prologue
from .vocab import LR


@dataclass
class Judge:
    iri: URIRef
    name: str
    query: str
    layer: str | None = None
    reads: frozenset = frozenset()
    writes: frozenset = frozenset()  # read-set keys its triples touch: p, or (rdf:type, C)
    predicates: frozenset = frozenset()


def load_judges(g: Graph, layer: str | None = None) -> list[Judge]:
    out = []
    for iri in sorted(set(g.subjects(RDF.type, LR.Judge)), key=str):
        label = g.value(iri, RDFS.label)
        name = str(label) if label else g.namespace_manager.normalizeUri(iri)
        query = g.value(iri, LR.query)
        if query is None:
            raise ValueError(f"judge {name} has no lr:query")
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
        out.append(Judge(iri, name, str(query), layer, reads(text), frozenset(writes), frozenset(preds)))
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
