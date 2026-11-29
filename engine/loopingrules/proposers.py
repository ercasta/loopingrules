"""Proposers: a proposal phase between ticks (design D35).

A proposer is declared as data (definitions, so packs carry it):

    ex:solver a lr:Proposer ; rdfs:label "solver" ;
      lr:proposes ex:move, ex:done ;            # operations only this proposer proposes
      lr:trigger [ lr:predicate rdf:type ; lr:object ex:Solving ; lr:on lr:state ] ;
      lr:temperature 0 ; lr:weight 1 .

- A trigger is a triple pattern with constants (lr:subject, lr:predicate, lr:object;
  any may be left out). `lr:on lr:change` (the default) fires when the tick's change
  touched a matching triple; `lr:on lr:state` fires while a matching triple is in the sheet.
- Only proposers whose trigger fires are consulted, and only consulted proposers compete.
- The engine applies the softmax to each proposer's raw scores, with its temperature
  (0: argmax), and mixes the distributions by weight.
- The operations a proposer lists are left out of the built-in proposer's matching.

The code is not in the model (D9): whoever runs the engine registers an implementation
for the proposer's IRI (`Engine(..., proposers={iri: impl})`). An implementation is
called with the view (sheet + knowledge, read only) and returns
    [Proposal(operation IRI, bindings, score)]  and optionally a PASS score
(abstain: it takes part in the softmax, and so lowers the others' probability).
"""

from __future__ import annotations

import math
from decimal import Decimal
from dataclasses import dataclass, field
from typing import Callable, Protocol

from rdflib import RDF, RDFS, Graph, Literal, URIRef
from rdflib.term import Node

from .vocab import LR

CHANGE = "change"
STATE = "state"

BUILTIN = URIRef("https://loopingrules.org/ns#builtinProposer")


@dataclass(frozen=True)
class Proposal:
    operation: URIRef
    bindings: dict[str, Node]
    score: float = 0.0

    def key(self) -> tuple:
        return (str(self.operation), tuple(sorted((k, v.n3()) for k, v in self.bindings.items())))


class Implementation(Protocol):
    def __call__(self, view: Graph) -> "list[Proposal] | tuple[list[Proposal], float]": ...


@dataclass(frozen=True)
class Trigger:
    s: Node | None
    p: Node | None
    o: Node | None
    on: str = CHANGE

    def matches(self, t) -> bool:
        return all(x is None or x == y for x, y in zip((self.s, self.p, self.o), t))


@dataclass
class Proposer:
    iri: URIRef
    name: str
    proposes: frozenset = frozenset()
    triggers: tuple[Trigger, ...] = ()
    temperature: float = 0.0
    weight: float = 1.0
    layer: str | None = None
    active: bool = True
    impl: Callable | None = None  # registered by the host, never loaded from the model


def load_proposers(g: Graph, layer: str | None = None) -> list[Proposer]:
    out = []
    for iri in sorted(set(g.subjects(RDF.type, LR.Proposer)), key=str):
        label = g.value(iri, RDFS.label)
        name = str(label) if label else g.namespace_manager.normalizeUri(iri)
        triggers = []
        for node in g.objects(iri, LR.trigger):
            on = g.value(node, LR.on)
            if on not in (None, LR.change, LR.state):
                raise ValueError(f"proposer {name}: lr:on must be lr:change or lr:state")
            t = Trigger(g.value(node, LR.subject), g.value(node, LR.predicate), g.value(node, LR.object),
                        STATE if on == LR.state else CHANGE)
            if t.s is t.p is t.o is None:
                raise ValueError(f"proposer {name}: a trigger needs a subject, a predicate or an object")
            if t.p is not None and not isinstance(t.p, URIRef):
                raise ValueError(f"proposer {name}: a trigger's predicate must be an IRI")
            triggers.append(t)
        if not triggers:
            raise ValueError(f"proposer {name} has no lr:trigger: it would never be consulted")

        def number(prop, default):
            v = g.value(iri, prop)
            if v is None:
                return default
            if not isinstance(v, Literal) or not isinstance(v.toPython(), (int, float, Decimal))                     or isinstance(v.toPython(), bool):
                raise ValueError(f"proposer {name}: {g.namespace_manager.normalizeUri(prop)} must be a number")
            return float(v.toPython())
        temperature, weight = number(LR.temperature, 0.0), number(LR.weight, 1.0)
        if temperature < 0 or weight < 0:
            raise ValueError(f"proposer {name}: temperature and weight can't be negative")
        out.append(Proposer(iri, name, frozenset(g.objects(iri, LR.proposes)),
                            tuple(sorted(triggers, key=repr)), temperature, weight, layer))
    return out


class Dispatch:
    """Triggers indexed by predicate (and a list for those without one), so deciding
    who to consult costs time proportional to the change, not to the proposers."""

    def __init__(self, proposers: list[Proposer]):
        self.by_p: dict = {}
        self.any: list = []
        self.state: list = []
        for pr in proposers:
            for t in pr.triggers:
                if t.on == STATE:
                    self.state.append((pr, t))
                elif t.p is None:
                    self.any.append((pr, t))
                else:
                    self.by_p.setdefault(t.p, []).append((pr, t))

    def fired(self, change, view: Graph) -> set[URIRef]:
        """The IRIs of the proposers to consult. `change` is None when unknown (the first
        tick): then every change trigger fires."""
        out = set()
        if change is None:
            out |= {pr.iri for lst in self.by_p.values() for pr, _ in lst}
            out |= {pr.iri for pr, _ in self.any}
        else:
            for t in change:
                for pr, trig in self.by_p.get(t[1], ()):
                    if pr.iri not in out and trig.matches(t):
                        out.add(pr.iri)
                for pr, trig in self.any:
                    if pr.iri not in out and trig.matches(t):
                        out.add(pr.iri)
        for pr, t in self.state:
            if pr.iri not in out and next(iter(view.triples((t.s, t.p, t.o))), None) is not None:
                out.add(pr.iri)
        return out


def softmax(scores: list[float], temperature: float) -> list[float]:
    """Temperature 0: all on the first best (argmax, D30's order among equals)."""
    if not scores:
        return []
    if temperature <= 0:
        best = max(range(len(scores)), key=lambda i: scores[i])  # max keeps the first of equals
        return [1.0 if i == best else 0.0 for i in range(len(scores))]
    top = max(scores)
    e = [math.exp((s - top) / temperature) for s in scores]
    z = sum(e)
    return [x / z for x in e]


@dataclass
class Record:
    """One proposal in one tick, for provenance (D35): who, what, how likely, what became of it."""
    proposer: str
    operation: str
    bindings: dict
    score: float
    probability: float = 0.0
    status: str = "not checked"  # chosen / valid / invalid: <why> / not checked


@dataclass
class TickReport:
    consulted: list[str] = field(default_factory=list)
    records: list[Record] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
