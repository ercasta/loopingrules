"""Boolean algebra: `and` / `or` / `not` over boolean predicates (doc/notes/boolean.md).

A domain declares an expression as **data** -- one node typed `bool:And` / `bool:Or` / `bool:Not`, its
`bool:operand` predicates, and optionally the `bool:subject` class it ranges over:

```turtle
ttt:live a bool:Not ; bool:subject gm:Game ; bool:operand gm:over .
ttt:open a bool:And ; bool:operand ttt:live , gm:playable .
```

An **operand** is a predicate; it is *true of* a subject when `?s <p> ?v` holds (a unary predicate's
presence is its truth). The expression node **is the derived predicate**: this module compiles one
ordinary `lr:Judge` per expression, writing `?s <expr> true` when the expression holds, so the result
joins the derived layer everything reads. Constant predicates keep every read set **bounded**. A model
with no expression compiles nothing, so it is unchanged.

Absence is false: only `true` is materialized (the engine's convention -- a fact's presence). This is
the *lossless* operator layer of the pack ladder (doc/notes/subsumption.md section 6): roles and
property subsumption supply the operands, and a reified proposition is an operand supplier added later.
"""

from __future__ import annotations

from rdflib import Graph, Literal, Namespace, RDF, RDFS, URIRef
from rdflib.namespace import XSD

from .vocab import LR

BOOL = Namespace("https://loopingrules.org/bool#")


def _body(kind, ops: list, subject) -> str:
    """The WHERE body of an expression's judge: the operands, plus the subject class when declared."""
    scope = f"?s a <{subject}> . " if subject is not None else ""
    if kind == BOOL.And:
        return scope + " . ".join(f"?s <{p}> ?v{i}" for i, p in enumerate(ops)) + " ."
    if kind == BOOL.Or:
        return scope + " UNION ".join(f"{{ ?s <{p}> ?v{i} }}" for i, p in enumerate(ops))
    return scope + f"FILTER NOT EXISTS {{ ?s <{ops[0]}> ?v }}"  # Not: absent, bounded by the class


def judges(graph) -> Graph:
    """One `lr:Judge` per boolean expression, writing `?s <expr> true` when it holds."""
    g = Graph()
    g.bind("lr", LR)
    g.bind("bool", BOOL)
    n = 0
    for kind in (BOOL.And, BOOL.Or, BOOL.Not):
        for expr in sorted(set(graph.subjects(RDF.type, kind)), key=str):
            ops = sorted({o for o in graph.objects(expr, BOOL.operand) if isinstance(o, URIRef)},
                         key=str)
            if not ops:
                continue
            subject = graph.value(expr, BOOL.subject)
            subject = subject if isinstance(subject, URIRef) else None
            if kind == BOOL.Not and subject is None:
                continue  # a Not over every subject is unbounded; the class is required
            n += 1
            iri = URIRef(f"urn:lr:boolean:{n}")
            query = f"CONSTRUCT {{ ?s <{expr}> true }} WHERE {{ {_body(kind, ops, subject)} }}"
            g.add((iri, RDF.type, LR.Judge))
            g.add((iri, RDFS.label, Literal(f"boolean: {expr}")))
            g.add((iri, LR.query, Literal(query, datatype=XSD.string)))
    return g
