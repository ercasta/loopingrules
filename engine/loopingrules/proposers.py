"""Proposers: a proposal phase between ticks (designs D35, D36).

A proposer is declared as data (definitions, so packs carry it):

    ex:solver a lr:Proposer ; rdfs:label "solver" ;
      lr:proposes ex:move, ex:done ;            # operations only proposers propose
      lr:trigger [ lr:predicate rdf:type ; lr:object ex:Solving ; lr:on lr:state ] ;
      lr:temperature 0 ; lr:weight 1 .

    ex:pace a lr:Proposer ; rdfs:label "pace" ;
      lr:input ex:solver ;                       # D36: it reads the solver's proposals
      lr:query \"\"\" CONSTRUCT { ... } WHERE { ... GRAPH lr:proposals { ... } } \"\"\" .

- A trigger is a triple pattern with constants (lr:subject, lr:predicate, lr:object;
  any may be left out). `lr:on lr:change` (the default) fires when the tick's change
  touched a matching triple; `lr:on lr:state` fires while a matching triple is in the sheet.
- The net (D36): a proposer names its inputs (other proposers, or lr:builtinProposer, the
  engine's matching). Only outputs that no proposer takes as input reach the selection.
- A proposer without inputs proposes only when its trigger fires. One with inputs is
  consulted when its trigger fires, or on every tick if it has none; otherwise it passes
  its inputs through.
- The engine applies the softmax to a proposer's raw scores, with its temperature (0:
  argmax). A proposer may instead return probabilities (e.g. passing its inputs
  through), which are only renormalized.

The code is not in the model (D9). A proposer is either a query (`lr:query`, a SPARQL
CONSTRUCT run by the engine, reading the current state and GRAPH lr:proposals), or code:
registered by whoever runs the engine for its IRI (`Engine(..., proposers={iri: impl})`),
or declared with `lr:implementation "file.py#Name"` and run once the user approves it (D37):
    impl(reads) -> [Proposal] | ([Proposal], pass score)             (no inputs)
    impl(reads, inputs: [Proposal]) -> the same                       (with inputs)
`reads` is a graph of only the triples the proposer's `lr:reads` patterns match (D37).
A pass score (abstain) takes part in the softmax, and so lowers the others' probability.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Callable

from rdflib import RDF, RDFS, XSD, Graph, Literal, URIRef
from rdflib.term import Node

from .security import check_query
from .store import prepared, prologue
from .vocab import LR

CHANGE = "change"
STATE = "state"

BUILTIN = LR.builtinProposer  # the engine's own matching (D34), as a node of the net


@dataclass(frozen=True)
class Proposal:
    operation: URIRef
    bindings: dict[str, Node]
    score: float = 0.0
    probability: float | None = None  # None: the engine computes it from the scores
    by: URIRef | None = None          # the proposer it comes from first
    rank: int = 0                     # the order its proposer gave it (the built-in: D34's)

    def key(self) -> tuple:
        return (str(self.operation), tuple(sorted((k, v.n3()) for k, v in self.bindings.items())))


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
    inputs: tuple[URIRef, ...] = ()
    query: str | None = None      # a CONSTRUCT: a proposer written as data (D36)
    impl: Callable | None = None  # registered by the host, or declared code once approved (D37)
    reads: tuple[Trigger, ...] = ()       # what its code is given (D37)
    implementation: str | None = None     # "file.py#Name", in `folder` (D37)
    folder: Path | None = None            # the folder of the .ttl that declares it
    status: str = ""                      # ready / needs approval / no implementation / ... (D37)

    @property
    def runnable(self) -> bool:
        return self.query is not None or self.impl is not None


IMPLEMENTATION = re.compile(r"^([A-Za-z0-9_][A-Za-z0-9_.-]*\.py)#([A-Za-z_][A-Za-z0-9_]*)$")


def _pattern(g: Graph, node, name: str, what: str) -> tuple:
    s, p, o = g.value(node, LR.subject), g.value(node, LR.predicate), g.value(node, LR.object)
    if s is p is o is None:
        raise ValueError(f"proposer {name}: {what} needs a subject, a predicate or an object")
    if p is not None and not isinstance(p, URIRef):
        raise ValueError(f"proposer {name}: {what}'s predicate must be an IRI")
    return s, p, o


def read_graph(view: Graph, reads) -> Graph:
    """The triples of `view` that the patterns match: all a code proposer is given (D37)."""
    g = Graph()
    for t in reads:
        for triple in view.triples((t.s, t.p, t.o)):
            g.add(triple)
    return g


def load_proposers(g: Graph, layer: str | None = None, folder: Path | None = None) -> list[Proposer]:
    out = []
    for iri in sorted(set(g.subjects(RDF.type, LR.Proposer)), key=str):
        label = g.value(iri, RDFS.label)
        name = str(label) if label else g.namespace_manager.normalizeUri(iri)
        if iri == BUILTIN:
            raise ValueError("lr:builtinProposer is the engine's own: it can't be declared")
        triggers = []
        for node in g.objects(iri, LR.trigger):
            on = g.value(node, LR.on)
            if on not in (None, LR.change, LR.state):
                raise ValueError(f"proposer {name}: lr:on must be lr:change or lr:state")
            triggers.append(Trigger(*_pattern(g, node, name, "a trigger"), STATE if on == LR.state else CHANGE))
        reads = tuple(sorted((Trigger(*_pattern(g, node, name, "lr:reads")) for node in g.objects(iri, LR.reads)),
                             key=repr))
        impl = g.value(iri, LR.implementation)
        if impl is not None and not IMPLEMENTATION.match(str(impl)):
            raise ValueError(f'proposer {name}: lr:implementation must be "file.py#Name", a file next to its .ttl')
        inputs = tuple(sorted(set(g.objects(iri, LR.input)), key=str))
        if not triggers and not inputs:
            raise ValueError(f"proposer {name} has no lr:trigger and no lr:input: it would never be consulted")
        if iri in inputs:
            raise ValueError(f"proposer {name} takes its own output as input")
        query = g.value(iri, LR.query)
        if query is not None:
            text = prologue(g) + str(query)
            check_query(text, f"proposer {name}")
            if prepared(text).algebra.name != "ConstructQuery":
                raise ValueError(f"proposer {name}: lr:query must be a CONSTRUCT of lr:Proposals")
            if impl is not None:
                raise ValueError(f"proposer {name} has both lr:query and lr:implementation")

        def number(prop, default):
            v = g.value(iri, prop)
            if v is None:
                return default
            if not isinstance(v, Literal) or not isinstance(v.toPython(), (int, float, Decimal)) \
                    or isinstance(v.toPython(), bool):
                raise ValueError(f"proposer {name}: {g.namespace_manager.normalizeUri(prop)} must be a number")
            return float(v.toPython())
        temperature, weight = number(LR.temperature, 0.0), number(LR.weight, 1.0)
        if temperature < 0 or weight < 0:
            raise ValueError(f"proposer {name}: temperature and weight can't be negative")
        out.append(Proposer(iri, name, frozenset(g.objects(iri, LR.proposes)), tuple(sorted(triggers, key=repr)),
                            temperature, weight, layer, inputs=inputs,
                            query=str(query) if query is not None else None, reads=reads,
                            implementation=str(impl) if impl is not None else None, folder=folder))
    return out


class Net:
    """The proposers' topology (D36): levels in topological order, who is consumed, and
    the sinks, whose outputs reach the selection. Inputs that aren't declared are empty."""

    def __init__(self, proposers: list[Proposer]):
        known = {pr.iri for pr in proposers} | {BUILTIN}
        self.missing = {pr.iri: [i for i in pr.inputs if i not in known] for pr in proposers}
        consumed = {i for pr in proposers for i in pr.inputs if i in known}
        self.builtin_consumed = BUILTIN in consumed
        self.sinks = [x for x in [BUILTIN] + [pr.iri for pr in proposers] if x not in consumed]
        by_iri = {pr.iri: pr for pr in proposers}
        done = {BUILTIN}
        self.levels: list[list[Proposer]] = []
        todo = sorted(by_iri)
        while todo:
            level = [by_iri[i] for i in todo if all(x in done or x not in known for x in by_iri[i].inputs)]
            if not level:
                raise ValueError("proposers take each other's output in a cycle: "
                                 + ", ".join(by_iri[i].name for i in todo))
            self.levels.append(level)
            done |= {pr.iri for pr in level}
            todo = [i for i in todo if i not in done]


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
        """The IRIs of the proposers whose trigger fires. `change` is None when unknown (the
        first tick): then every change trigger fires."""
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


def normalize(pr: Proposer, props: list[Proposal], pass_score: float | None) -> list[Proposal]:
    """A proposer's output as a distribution: its probabilities renormalized, or the
    softmax of its scores (with the pass score, if any, taking part)."""
    from dataclasses import replace
    if props and all(p.probability is not None for p in props):
        z = sum(p.probability for p in props) + 0.0
        if z <= 0:
            return []
        probs = [p.probability / z for p in props]
    else:
        probs = softmax([p.score for p in props] + ([pass_score] if pass_score is not None else []),
                        pr.temperature)[:len(props)]
    return [replace(p, probability=q, by=p.by or pr.iri) for p, q in zip(props, probs) if q > 0]


def mix(parts: list[tuple[list[Proposal], float]]) -> list[Proposal]:
    """Distributions mixed by weight: P(a) = sum w_i P_i(a) / sum w_i, over the parts that
    proposed something. The same application
    from two parts adds up; it keeps the first part's `by` and the lowest rank."""
    from dataclasses import replace
    total = sum(w for props, w in parts if props and w > 0)  # a part that proposed nothing doesn't dilute
    if total <= 0:
        return []
    out: dict = {}
    for props, w in parts:
        if w <= 0:
            continue
        for p in props:
            k = p.key()
            q = w * (p.probability or 0.0) / total
            if k in out:
                old = out[k]
                out[k] = replace(old, probability=old.probability + q, rank=min(old.rank, p.rank))
            else:
                out[k] = replace(p, probability=q)
    return [p for p in out.values() if p.probability > 0]


# --- proposals as data (GRAPH lr:proposals) ------------------------------------------

_P = "urn:lr:proposal:"


def proposals_graph(props: list[Proposal]) -> Graph:
    """The input proposals as triples, with IRIs (`urn:lr:proposal:N`, its bindings
    `urn:lr:proposal:N/var`), so a CONSTRUCT can pass them through unchanged."""
    g = Graph(identifier=LR.proposals)
    for i, p in enumerate(props):
        node = URIRef(f"{_P}{i}")
        g.add((node, RDF.type, LR.Proposal))
        g.add((node, LR.operation, p.operation))
        g.add((node, LR.probability, Literal(p.probability or 0.0, datatype=XSD.double)))
        g.add((node, LR.score, Literal(p.score, datatype=XSD.double)))
        g.add((node, LR.rank, Literal(p.rank)))
        if p.by is not None:
            g.add((node, LR.by, p.by))
        for var, value in sorted(p.bindings.items()):
            b = URIRef(f"{_P}{i}/{var}")
            g.add((node, LR.binds, b))
            g.add((b, LR.var, Literal(var)))
            g.add((b, LR.value, value))
    return g


def read_proposals(g: Graph) -> list[Proposal]:
    """The lr:Proposals of a CONSTRUCT's result, in rank order, then IRI order."""
    def num(node, prop, cast):
        v = g.value(node, prop)
        return cast(v.toPython()) if isinstance(v, Literal) else None
    out = []
    for node in sorted(set(g.subjects(RDF.type, LR.Proposal)), key=str):
        op = g.value(node, LR.operation)
        if not isinstance(op, URIRef):
            raise ValueError(f"a proposal without an operation: {node.n3()}")
        bindings = {}
        for b in g.objects(node, LR.binds):
            var, value = g.value(b, LR.var), g.value(b, LR.value)
            if var is None or value is None:
                raise ValueError(f"a proposal's lr:binds needs lr:var and lr:value: {node.n3()}")
            bindings[str(var)] = value
        by = g.value(node, LR.by)
        out.append(Proposal(op, bindings, num(node, LR.score, float) or 0.0, num(node, LR.probability, float),
                            by if isinstance(by, URIRef) else None, num(node, LR.rank, int) or 0))
    return sorted(out, key=lambda p: p.rank)


@dataclass
class Record:
    """One proposal reaching the selection, for provenance (D35): who, what, how likely,
    and what became of it."""
    proposer: str
    operation: str
    bindings: dict
    score: float
    probability: float = 0.0
    status: str = "not checked"  # chosen / invalid: <why> / not checked


@dataclass
class TickReport:
    consulted: list[str] = field(default_factory=list)
    records: list[Record] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
