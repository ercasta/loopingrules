"""Action proposers: a small, scored change that competes with the others (doc/notes/domino.md).

A **judge** is a derivation (D38): it writes facts and keeps them current. An **action proposer**
reads the judges it listens to and proposes a *small* change, with a **utility** built from its
considerations. The engine takes the **highest bucket** that has an applicable action, the best
score within it, and — above that bucket's threshold — commits its change. **Operations** stay
separate: a coarse, opaque change, assembled and then executed like a tool call.

An action proposer is RDF the engine reads — no new language:

    effx:fixDayCount a lr:ActionProposer ;
      lr:listensTo effx:judgeBasis ;                # the judges it reads, by name
      lr:priority  lr:Normal ;                      # lr:Normal | lr:Override
      lr:consideration [ lr:pattern "?d effx:on effx:basis" ; lr:weight 0.6 ] ;
      lr:consideration [ lr:pattern "?d effx:target ?t ; effx:got ?g" ; lr:hard true ] ;
      lr:combine   lr:Sum ;                         # sum | avg | product | min | max
      lr:params    "d" ;
      lr:insert    \"\"\" ?d effx:addressed true \"\"\" .

Each consideration is a small pattern; if it matches (under the action's bindings) it contributes
its weight, else nothing — so a precondition is just a consideration that must fire. `lr:hard` folds
a consideration into the anchor (the change is proposed only where it holds).

**The anchor** — the pattern that yields the action's candidates — is the explicit `lr:where`, plus
any `lr:hard` considerations, joined. With neither, it is the join of *all* the considerations; with
none of those, a single global candidate (a "situation action", scored from the state alone).

This module is the first slice: loading and scoring, alongside the current engine. Wiring it into
the tick loop is the next slice.
"""

from __future__ import annotations

from dataclasses import dataclass

from rdflib import RDF, RDFS, Graph, URIRef

from .operations import Application, Condition, Operation, _check_pattern, _params, holds
from .store import prologue
from .vocab import LR

COMBINE = ("sum", "avg", "product", "min", "max")
NORMAL, OVERRIDE = "normal", "override"
BUCKETS = (OVERRIDE, NORMAL)  # highest first


@dataclass(frozen=True)
class Consideration:
    """A small match over the board that contributes to an action's score."""

    pattern: str
    weight: float = 1.0
    hard: bool = False  # required: folded into the anchor (the action only applies where it holds)
    label: str = ""


@dataclass
class ActionProposer:
    """A rule that proposes one small scored change; several compete each tick."""

    iri: URIRef
    name: str
    operation: Operation  # the anchor (where/params/insert/delete), reused for match/build/apply
    considerations: tuple[Consideration, ...] = ()
    listens_to: frozenset = frozenset()  # the judge IRIs whose firing wakes this proposer
    combine: str = "sum"
    priority: str = NORMAL
    threshold: float | None = None  # overrides the bucket's threshold
    layer: str | None = None

    def contributions(self, view: Graph, bindings: dict, prefixes: str) -> list[float]:
        """Each consideration's weight where it matches, else 0."""
        out = []
        for c in self.considerations:
            cond = Condition(c.label or c.pattern, c.pattern)
            out.append(c.weight if holds(view, cond, bindings, prefixes) else 0.0)
        return out

    def score(self, view: Graph, bindings: dict, prefixes: str) -> float:
        """The utility of this action: its considerations, combined and squeezed to 0..1."""
        return _combine(self.combine, self.contributions(view, bindings, prefixes))


def _combine(kind: str, values: list[float]) -> float:
    if not values:
        return 0.0
    if kind == "sum":
        s = sum(values)
    elif kind == "avg":
        s = sum(values) / len(values)
    elif kind == "product":
        s = 1.0
        for v in values:
            s *= v
    elif kind == "min":
        s = min(values)
    elif kind == "max":
        s = max(values)
    else:  # unreachable: load refuses an unknown lr:combine
        raise ValueError(f"unknown lr:combine: {kind}")
    return min(1.0, max(0.0, s))


def _weight(value, name: str) -> float:
    if value is None:
        return 1.0
    try:
        w = float(value.toPython())
    except (TypeError, ValueError, AttributeError):
        w = float("nan")
    if w != w or w in (float("inf"), float("-inf")):
        raise ValueError(f"action proposer {name}: lr:weight must be a finite number, got {value!r}")
    return w


def _local(iri) -> str:
    return str(iri).rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def _ratio(value, name: str) -> float:
    if value is None:
        return 0.0
    try:
        return float(value.toPython())
    except (TypeError, ValueError, AttributeError) as e:
        raise ValueError(f"{name}: lr:threshold must be a number, got {value!r}") from e


def load_action_proposers(g: Graph, layer: str | None = None) -> list[ActionProposer]:
    """The lr:ActionProposers of a graph. Refuses one that is malformed, like an operation."""
    out = []
    prefixes = prologue(g)
    for iri in sorted(set(g.subjects(RDF.type, LR.ActionProposer)), key=str):
        label = g.value(iri, RDFS.label)
        name = str(label) if label else g.namespace_manager.normalizeUri(iri)
        cons = []
        for node in sorted(set(g.objects(iri, LR.consideration)), key=str):
            pat = g.value(node, LR.pattern)
            if pat is None:
                raise ValueError(f"action proposer {name}: a consideration has no lr:pattern")
            hard = g.value(node, LR.hard)
            cons.append(Consideration(
                pattern=str(pat),
                weight=_weight(g.value(node, LR.weight), name),
                hard=bool(hard.toPython()) if hard is not None else False,
                label=str(g.value(node, RDFS.label) or ""),
            ))
        where = g.value(iri, LR.where)
        parts = ([str(where)] if where is not None else []) + [c.pattern for c in cons if c.hard]
        if not parts:
            parts = [c.pattern for c in cons]  # no explicit anchor: every consideration joins
        anchor = "\n".join(parts)
        if anchor.strip():
            _check_pattern(anchor, prefixes, f"action proposer {name}")
        priority = _local(g.value(iri, LR.priority) or LR.Normal).lower()
        if priority not in (NORMAL, OVERRIDE):
            raise ValueError(f"action proposer {name}: lr:priority must be lr:Normal or lr:Override")
        combine = _local(g.value(iri, LR.combine) or LR.Sum).lower()
        if combine not in COMBINE:
            raise ValueError(f"action proposer {name}: lr:combine must be one of {COMBINE}")
        op = Operation(
            iri=iri, name=name, where=anchor,
            delete=str(g.value(iri, LR.delete) or ""),
            insert=str(g.value(iri, LR.insert) or ""),
            params=_params(g, iri),
        )
        if not op.delete.strip() and not op.insert.strip():
            raise ValueError(f"action proposer {name}: it proposes no change (needs lr:insert or lr:delete)")
        out.append(ActionProposer(
            iri=iri, name=name, operation=op, considerations=tuple(cons),
            listens_to=frozenset(g.objects(iri, LR.listensTo)),
            combine=combine, priority=priority,
            threshold=None if g.value(iri, LR.threshold) is None
            else _ratio(g.value(iri, LR.threshold), f"action proposer {name}"),
            layer=layer,
        ))
    return out


def bucket_thresholds(g: Graph) -> dict[str, float]:
    """Each bucket's threshold (lr:Normal / lr:Override lr:threshold), default 0."""
    out: dict[str, float] = {}
    for bucket, node in ((NORMAL, LR.Normal), (OVERRIDE, LR.Override)):
        out[bucket] = _ratio(g.value(node, LR.threshold), f"bucket {bucket}")
    return out


@dataclass
class Candidate:
    """One applicable action: the proposer, its concrete application, and its score."""

    proposer: ActionProposer
    application: Application
    score: float


def select(candidates: list[Candidate], thresholds: dict[str, float] | None = None) -> Candidate | None:
    """The winner: the highest bucket with an action above its threshold; the best score within.

    A proposer's own `lr:threshold`, when set, overrides its bucket's.
    """
    thresholds = thresholds or {}
    for bucket in BUCKETS:
        above = [c for c in candidates
                 if c.proposer.priority == bucket
                 and c.score > (c.proposer.threshold if c.proposer.threshold is not None
                                else thresholds.get(bucket, 0.0))]
        if above:
            return max(above, key=lambda c: c.score)
    return None
