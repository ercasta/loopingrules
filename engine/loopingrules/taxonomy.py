"""Subsumption: the safe translation (doc/notes/subsumption.md), and the one-vocabulary relation
(doc/notes/shape_surface.md, D61).

`rdfs:subClassOf` / `rdfs:subPropertyOf` are **always on**: an instance of `Sub` *is* a `Super`, the
way an object system treats a subclass. This module materializes the entailment as **derived triples**:
it computes the transitive closure of the two relations and emits one ordinary `lr:Judge` per
`(sub, super)` pair, so everything that reads the view -- operations, action proposers, the mirror,
read sets -- subsumes with no change to matching. A model with no hierarchy emits nothing, so every
existing model is **unchanged**.

**One vocabulary** (D61) is the same move with one node kind and one relation: a single `vocab:refines`
edge means both `?x a Sub -> ?x a Super` and `?s Sub ?o -> ?s Super ?o`, so *usage is position*, not
kind. Each edge emits **two** constant-predicate judges (one per side); a model uses whichever position
it actually puts the node in and the other stays inert. No closure is computed here: the ordered
derive (D38) chains the edges, so a long refinement chain costs one judge per edge (2N for N edges),
not one per pair. A model with no `vocab:refines` emits none, so it is unchanged too.

The lossy counterpart is `lr:Translation` (a lens, run only when the tick would stall); subsumption
and refinement add no fact, so they want none of that machinery (`translations.md`, `matching.md`
section 4).
"""

from __future__ import annotations

from rdflib import Graph, Literal, Namespace, RDF, RDFS, URIRef
from rdflib.namespace import XSD

from .vocab import LR

# the one-vocabulary namespace (D61): a single node kind, one relation, position-determined entailment.
# Kept as its own namespace rather than `lr:`: it is data a model declares, not engine vocabulary.
VOCAB = Namespace("urn:vocab:")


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


def refinements(graph) -> dict:
    """The **one-vocabulary** relation (D61): `vocab:refines` edges, kept as their direct form
    (no closure -- the ordered derive chains them). Only IRIs are followed, and a self-loop is left
    to the judge order to refuse (it would read the triples it makes)."""
    out: dict = {}
    for s, o in graph.subject_objects(VOCAB.refines):
        if isinstance(s, URIRef) and isinstance(o, URIRef):
            out.setdefault(s, set()).add(o)
    return out


def judges(graph) -> Graph:
    """The subsumption **judges**: one `lr:Judge` per `(sub, super)` pair, so `?x a Super` follows from
    `?x a Sub`, and `?s SuperP ?o` from `?s SubP ?o`; and one per **side** of each `vocab:refines`
    edge (D61). They run in the normal judge phase; their triples join the derived layer everything
    reads. Empty when the model declares no hierarchy."""
    classes, properties = subsumption(graph)
    g = Graph()
    g.bind("lr", LR)
    g.bind("vocab", VOCAB)
    counter = [0]

    def judge(label: str, query: str) -> None:
        counter[0] += 1
        iri = URIRef(f"urn:lr:subsumption:{counter[0]}")
        g.add((iri, RDF.type, LR.Judge))
        g.add((iri, RDFS.label, Literal(label)))
        g.add((iri, LR.query, Literal(query, datatype=XSD.string)))

    def refinement(label: str, query: str) -> None:
        counter[0] += 1
        iri = URIRef(f"urn:lr:refines:{counter[0]}")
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
    for sub, supers in sorted(refinements(graph).items(), key=lambda kv: str(kv[0])):
        for sup in sorted(supers, key=str):
            # both sides: the type side fires where the node is used as a type, the property side
            # where it is used as a predicate. Whichever position the node is not in stays inert.
            refinement(f"refines: {sub} is a {sup}",
                       f"CONSTRUCT {{ ?x a <{sup}> }} WHERE {{ ?x a <{sub}> }}")
            refinement(f"refines: {sub} as {sup}",
                       f"CONSTRUCT {{ ?s <{sup}> ?o }} WHERE {{ ?s <{sub}> ?o }}")
    return g
