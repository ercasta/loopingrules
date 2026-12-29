"""Subsumption: the safe translation (doc/notes/subsumption.md).

`rdfs:subClassOf` / `rdfs:subPropertyOf` are **always on**: an instance of `Sub` *is* a `Super`, the
way an object system treats a subclass. This module materializes the entailment as **derived triples**:
it computes the transitive closure of the two relations and emits one ordinary `lr:Judge` per
`(sub, super)` pair, so everything that reads the view -- operations, action proposers, the mirror,
read sets -- subsumes with no change to matching. A model with no hierarchy emits nothing, so every
existing model is **unchanged**.

The lossy counterpart is `lr:Translation` (a lens, run only when the tick would stall); subsumption
adds no fact, so it wants none of that machinery (`translations.md`, `matching.md` section 4).
"""

from __future__ import annotations

from rdflib import Graph, Literal, RDF, RDFS, URIRef
from rdflib.namespace import XSD

from .vocab import LR


def _ancestors(direct: dict) -> dict:
    """The transitive closure of a relation given as `{term: its direct relatives}`: each term mapped
    to all of its ancestors. A term is not its own ancestor; a cycle still terminates."""
    out = {k: set(v) for k, v in direct.items()}
    changed = True
    while changed:
        changed = False
        for k in out:
            new = set(out[k])
            for v in out[k]:
                new |= out.get(v, set())
            if new != out[k]:
                out[k] = new
                changed = True
    return {k: v - {k} for k, v in out.items()}


def subsumption(graph) -> tuple[dict, dict]:
    """The closure of `rdfs:subClassOf` and `rdfs:subPropertyOf`: `(classes, properties)`, each mapping
    a term to its ancestors. Only IRIs are followed -- a blank-node class is not something a rule names."""
    subs: dict = {}
    props: dict = {}
    for s, o in graph.subject_objects(RDFS.subClassOf):
        if isinstance(s, URIRef) and isinstance(o, URIRef):
            subs.setdefault(s, set()).add(o)
    for s, o in graph.subject_objects(RDFS.subPropertyOf):
        if isinstance(s, URIRef) and isinstance(o, URIRef):
            props.setdefault(s, set()).add(o)
    return _ancestors(subs), _ancestors(props)


def judges(graph) -> Graph:
    """The subsumption **judges**: one `lr:Judge` per `(sub, super)` pair, so `?x a Super` follows from
    `?x a Sub`, and `?s SuperP ?o` from `?s SubP ?o`. They run in the normal judge phase; their triples
    join the derived layer everything reads. Empty when the model declares no hierarchy."""
    classes, properties = subsumption(graph)
    g = Graph()
    g.bind("lr", LR)
    counter = [0]

    def judge(label: str, query: str) -> None:
        counter[0] += 1
        iri = URIRef(f"urn:lr:subsumption:{counter[0]}")
        g.add((iri, RDF.type, LR.Judge))
        g.add((iri, RDFS.label, Literal(label)))
        g.add((iri, LR.query, Literal(query, datatype=XSD.string)))

    for sub, supers in sorted(classes.items(), key=lambda kv: str(kv[0])):
        for sup in sorted(supers, key=str):
            judge(f"subsumption: {sub} is a {sup}",
                  f"CONSTRUCT {{ ?x a <{sup}> }} WHERE {{ ?x a <{sub}> }}")
    for sub, supers in sorted(properties.items(), key=lambda kv: str(kv[0])):
        for sup in sorted(supers, key=str):
            judge(f"subsumption: {sub} as {sup}",
                  f"CONSTRUCT {{ ?s <{sup}> ?o }} WHERE {{ ?s <{sub}> ?o }}")
    return g
