"""Action proposers: a small, scored change that competes with the others (doc/notes/domino.md).

A **judge** is a judge (D38): it writes facts and keeps them current. An **action proposer**
reads the judges it listens to and proposes a *small* change, with a **utility** built from its
considerations. The engine takes the **highest bucket** that has an applicable action, the best
score within it, and — above that bucket's threshold — commits its change. **Operations** stay
separate: a coarse, opaque change, assembled and then executed like a tool call.

An action proposer is RDF the engine reads — no new language:

    effx:fixDayCount a lr:ActionProposer ;
      lr:listensTo effx:judgeBasis ;                # the judges it reads, by name
      lr:priority  lr:Normal ;                      # lr:Normal | lr:Override
      lr:consideration [ lr:pattern "?d effx:on effx:basis" ; lr:weight 0.6 ] ;
      lr:consideration [ lr:pattern "?d effx:target ?t ; effx:got ?g" ;
                         lr:value "?g - ?t" ; lr:weight 0.1 ] ;   # a *value*, not just a yes/no
      lr:combine   lr:Sum ;                         # sum | avg | product | min | max
      lr:params    "d" ;
      lr:insert    \"\"\" ?d effx:addressed true \"\"\" .

Each consideration is a small pattern; if it matches (under the action's bindings) it contributes,
else nothing — so a precondition is just a consideration that must fire. `lr:hard` folds a
consideration into the anchor (the change is proposed only where it holds). With no `lr:value` it
contributes its `weight` (a boolean); with an `lr:value` (a numeric expression over what the pattern
binds) it contributes `weight * value`, so a feature's *magnitude* reaches the score — the bridge to
the learner's numeric expressions (`learn_recovery.py`), whose score `sum(w_i * f_i)` is exactly
`lr:combine lr:Sum` over considerations `[ lr:value "f_i" ; lr:weight w_i ]`.

**The combine** gives the raw score; **the squeeze** (`s / (1 + |s|)`) makes it comparable across
proposers. The squeeze is monotone and 0 at rest, so a competition keeps the order of the raw scores
and a negative one never rises above a bucket's floor.

**The anchor** — the pattern that yields the action's candidates — is the explicit `lr:where`, plus
any `lr:hard` considerations, joined. With neither, it is the join of *all* the considerations; with
none of those, a single global candidate (a "situation action", scored from the state alone).
"""

from __future__ import annotations

from dataclasses import dataclass

from rdflib import BNode, Graph, RDF, RDFS, URIRef

from .operations import Application, Condition, Operation, _check_pattern, _params, _template, holds
from .security import check_query
from .store import prepared, prologue
from .vocab import LR, RL

from . import rules as rules_mod

COMBINE = ("sum", "avg", "product", "min", "max")
NORMAL, OVERRIDE = "normal", "override"
BUCKETS = (OVERRIDE, NORMAL)  # highest first


@dataclass(frozen=True)
class Consideration:
    """A small match over the board that contributes to an action's score.

    With no `value` it contributes its `weight` when the pattern holds (a boolean condition). With a
    `value` -- a numeric expression over what the pattern binds (and the action's own bindings) -- it
    contributes `weight * value`, so a feature's *magnitude* reaches the score (doc/notes/domino.md:
    the gap to the learner's numeric expressions)."""

    pattern: str
    weight: float = 1.0
    hard: bool = False  # required: folded into the anchor (the action only applies where it holds)
    label: str = ""
    value: str | None = None  # a SPARQL numeric expression; None: a boolean (its weight, or 0)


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
    comment: str = ""  # an authored gloss (rdfs:comment): the why, shown in an explanation
    # The `when / then` form (doc/notes/rule_triples.md §6): a rules.Action, matched directly.
    rule: object = None
    # A **pick** (doc/notes/circuit.md): one winner among the applicable picks, on the clocked engine;
    # the **default is a flow** (every applicable one applies on one edge).
    pick: bool = False

    @property
    def is_rule(self) -> bool:
        return self.rule is not None

    def rule_candidates(self, view: Graph, mint) -> list[tuple]:
        """The rule form's candidates for one state: `(binding, params, inserts, deletes)` per match of
        the condition. The `rl:introduces` variables are **minted** afresh (D8) -- a move often creates
        a node (its move). A candidate that changes nothing is dropped."""
        out = []
        for binding in rules_mod.match(self.rule.when, view):
            fresh = {v: mint() for v in self.rule.introduces}
            inserts, deletes = rules_mod.delta(self.rule, binding, fresh)
            inserts = {t for t in inserts if t not in view}     # the *effective* change
            deletes = {t for t in deletes if t in view}
            if not inserts and not deletes:
                continue
            params = _ruled_params(self.rule, binding)
            out.append((binding, params, inserts, deletes))
        return out

    def rule_breakdown(self, view: Graph, binding: dict, model: Graph) -> list[tuple[str, float]]:
        """Each consideration's reason and contribution, over the action's bindings (a small pattern
        matched under them, and its `rl:value` evaluated by the small evaluator over the *model*, where
        the `math:` expression is declared)."""
        out = []
        for c in self.rule.considerations:
            rows = rules_mod.match(c.pattern, view, initial=binding)
            if not rows:
                out.append((c.label or f"{len(c.pattern.triples)}-triple pattern", 0.0))
                continue
            if c.expr is None:
                out.append((c.label or f"{len(c.pattern.triples)}-triple pattern", c.weight))
                continue
            value = max(rules_mod.evaluate(model, c.expr, {**binding, **row}) for row in rows)
            out.append((c.label or "a value", c.weight * value))
        return out

    def rule_score(self, view: Graph, binding: dict, model: Graph) -> float:
        return self.score_of(self.rule_breakdown(view, binding, model))

    def breakdown(self, view: Graph, bindings: dict, prefixes: str, matcher=None) -> list[tuple[str, float]]:
        """Each consideration's reason (its label) and contribution: the score, pointed at piece by
        piece (doc/notes/domino.md: 'you can point at each contribution and say what it added').

        `matcher`, when given, answers the consideration's little pattern (an ASK, and a value):
        the tick passes its synced mirror, so a score is not a fresh rdflib query per
        consideration. It is the *same* graph either way -- the mirror is the view."""
        out = []
        for c in self.considerations:
            if c.value is None:
                reason = c.label or c.pattern
                held = (matcher.holds(c.pattern, bindings, prefixes) if matcher is not None
                        else holds(view, Condition(reason, c.pattern), bindings, prefixes))
                contribution = c.weight if held else 0.0
            else:
                reason = c.label or f"{c.pattern} → {c.value}"
                value = (matcher.number(c.pattern, c.value, bindings, prefixes) if matcher is not None
                         else None)
                if value is None:  # the matcher can't answer: rdflib does (the same graph)
                    value = _number(view, c.pattern, c.value, bindings, prefixes)
                contribution = c.weight * value
            out.append((reason, contribution))
        return out

    def contributions(self, view: Graph, bindings: dict, prefixes: str, matcher=None) -> list[float]:
        """Each consideration's contribution: its weight where a boolean pattern matches, else 0;
        or `weight * value` where a valued pattern matches (0 where it does not)."""
        return [v for _reason, v in self.breakdown(view, bindings, prefixes, matcher)]

    def score(self, view: Graph, bindings: dict, prefixes: str, matcher=None) -> float:
        """The utility of this action: its considerations combined, then squeezed for comparison."""
        return self.score_of(self.breakdown(view, bindings, prefixes, matcher))

    def score_of(self, breakdown: list[tuple[str, float]]) -> float:
        """The utility, from an already-computed breakdown: the tick computes the contributions
        **once** and takes both the score and the reasons from it (they are the same numbers --
        computing them twice was the scoring hot spot)."""
        return _squeeze(_combine(self.combine, [v for _r, v in breakdown]))


def _combine(kind: str, values: list[float]) -> float:
    """The aggregation rule over the contributions (doc/notes/domino.md), before the squeeze."""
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
    return s


def _squeeze(s: float) -> float:
    """The squeeze to a comparable, bounded scale: monotone and 0 at rest, so a competition keeps
    the order of the combined scores and a negative one never rises above the floor. `s/(1+|s|)` is
    the choice: it is ~s for small s and saturates at +-1 (so it stays in 0..1 for a non-negative
    score, the common case)."""
    return s / (1.0 + abs(s))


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


def _ruled_params(rule, binding: dict) -> dict:
    """The identifying parameters of a rule-form candidate: `lr:params` (names) against the binding;
    with no `lr:params`, every variable the condition binds."""
    named = rules_mod.by_name(binding)
    if rule.params:
        return {k: named[k] for k in rule.params if k in named}
    return dict(named)


def _ratio(value, name: str) -> float:
    if value is None:
        return 0.0
    try:
        return float(value.toPython())
    except (TypeError, ValueError, AttributeError) as e:
        raise ValueError(f"{name}: lr:threshold must be a number, got {value!r}") from e


def _check_expression(expr: str, prefixes: str, name: str) -> None:
    """A consideration's lr:value must parse as a numeric expression (it is evaluated per match)."""
    try:
        prepared(f"{prefixes}SELECT (({expr}) AS ?lr_value) WHERE {{ }}")
    except Exception as e:
        raise ValueError(f"action proposer {name}: lr:value is not an expression: {e!r}") from e


def _number(graph: Graph, pattern: str, expression: str, bindings: dict, prefixes: str) -> float:
    """The value of a consideration's expression where its pattern matches (0 where it does not)."""
    query = prepared(f"{prefixes}SELECT (({expression}) AS ?lr_value) WHERE {{ {pattern} }}")
    for row in graph.query(query, initBindings=bindings):
        v = row.lr_value
        if v is None:
            return 0.0
        try:
            return float(v.toPython())
        except (TypeError, ValueError, AttributeError):
            return 0.0
    return 0.0


def load_action_proposers(g: Graph, layer: str | None = None) -> list[ActionProposer]:
    """The lr:ActionProposers of a graph. Refuses one that is malformed, like an operation."""
    out = []
    prefixes = prologue(g)
    for iri in sorted(set(g.subjects(RDF.type, LR.ActionProposer)), key=str):
        label = g.value(iri, RDFS.label)
        name = str(label) if label else g.namespace_manager.normalizeUri(iri)
        if g.value(iri, RL.when) is not None:      # the `when / then` form (rule_triples.md §6)
            rule = rules_mod.read_action(g, iri)
            if rule.priority not in (NORMAL, OVERRIDE):
                raise ValueError(f"action proposer {name}: lr:priority must be lr:Normal or lr:Override")
            if rule.combine not in COMBINE:
                raise ValueError(f"action proposer {name}: lr:combine must be one of {COMBINE}")
            out.append(ActionProposer(
                iri=iri, name=name, operation=Operation(iri=iri, name=name, where="", rule=True),
                rule=rule, combine=rule.combine, priority=rule.priority, threshold=rule.threshold,
                listens_to=rule.listens_to, layer=layer, pick=_pick(g, iri),
                comment=str(g.value(iri, RDFS.comment) or "")))
            continue
        cons = []
        for node in sorted(set(g.objects(iri, LR.consideration)), key=str):
            pat = g.value(node, LR.pattern)
            if pat is None:
                raise ValueError(f"action proposer {name}: a consideration has no lr:pattern")
            hard = g.value(node, LR.hard)
            expr = g.value(node, LR.value)
            if expr is not None:
                _check_expression(str(expr), prefixes, name)
            cons.append(Consideration(
                pattern=str(pat),
                weight=_weight(g.value(node, LR.weight), name),
                hard=bool(hard.toPython()) if hard is not None else False,
                label=str(g.value(node, RDFS.label) or ""),
                value=str(expr) if expr is not None else None,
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
        for part, is_delete in ((op.delete, True), (op.insert, False)):
            if part.strip():  # like an operation: the templates are checked at load (D9, D23)
                check_query(f"{prefixes}CONSTRUCT {{ {part} }} WHERE {{}}", f"action proposer {name}")
                if is_delete and any(isinstance(x, BNode) for t in _template(part, prefixes) for x in t):
                    raise ValueError(f"action proposer {name}: DELETE templates may not introduce blank nodes")
        out.append(ActionProposer(
            iri=iri, name=name, operation=op, considerations=tuple(cons),
            listens_to=frozenset(g.objects(iri, LR.listensTo)),
            combine=combine, priority=priority,
            threshold=None if g.value(iri, LR.threshold) is None
            else _ratio(g.value(iri, LR.threshold), f"action proposer {name}"),
            layer=layer, comment=str(g.value(iri, RDFS.comment) or ""), pick=_pick(g, iri),
        ))
    return out


def _pick(g: Graph, iri) -> bool:
    """Whether a proposer is a **pick** (`lr:pick true`, doc/notes/circuit.md): on the clocked engine it
    competes -- one wins; the **default is a flow** (every applicable one applies on one edge)."""
    value = g.value(iri, LR.pick)
    return bool(value.toPython()) if value is not None else False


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
    reasons: tuple = ()    # ((reason label, contribution), ...): the score, pointed at
    woken_by: tuple = ()   # ((judge name, judge comment), ...): why the proposer was awake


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
