"""Operations (precondition -> delta) and their applications (designs D3, D21, D22).

An operation:
    lr:where     the pattern whose solutions are the candidate actions (D23 subset)
    lr:params    the variables that identify an action; default: every variable
    lr:requires  named guards (ASK patterns), checked per action with the parameters bound
    lr:delete / lr:insert
                 templates instantiated with every solution of the action, unioned
    lr:steps     further steps, in order, each [ lr:where ; lr:delete ; lr:insert ],
                 each seeing the state the previous ones left; only the parameters
                 carry over from one step to the next
    lr:ensures   named postconditions (ASK patterns) on the resulting state
An operation with no effects is a no-op: when it wins, autopilot stops (D21).
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from functools import lru_cache

from rdflib import RDF, RDFS, BNode, Graph, Literal, URIRef, Variable
from rdflib.collection import Collection
from rdflib.term import Node

from .patterns import check_pattern
from .project import mint
from .security import check_query
from .store import Overlay, Triple, prepared, prologue
from .vocab import LR


@dataclass(frozen=True)
class Condition:
    """A named ASK pattern: a guard (lr:requires) or a postcondition (lr:ensures)."""
    label: str
    ask: str


@dataclass(frozen=True)
class Step:
    where: str = ""  # empty: the step runs once, with the parameters only
    delete: str = ""
    insert: str = ""


@dataclass(frozen=True)
class Slot:
    """A declared input of an *assembled* operation: the variable `param`, the class it must be
    (its value is `a <cls>`), and the property `via` it rides on from the operation's subject.
    From these the engine compiles a judge writing `<subject> lr:openInput <via>` while the input
    is absent (doc/notes/domino.md: "compile the judges from the operation declaration")."""

    param: str
    cls: str
    via: str = ""


@dataclass(frozen=True)
class Operation:
    iri: URIRef
    name: str
    where: str
    delete: str = ""
    insert: str = ""
    params: tuple[str, ...] | None = None  # None: every variable of a solution is a parameter
    requires: tuple[Condition, ...] = ()
    ensures: tuple[Condition, ...] = ()
    steps: tuple[Step, ...] = ()
    layer: str | None = None  # the pack it comes from (D28), None for the project's own
    manual_only: bool = False  # never a candidate for an agent (D49); still offered in the UI
    subject: Slot | None = None   # the node an assembled operation builds (its inputs hang on it)
    inputs: tuple[Slot, ...] = ()  # the declared inputs, from which the engine compiles judges

    @property
    def noop(self) -> bool:
        """An operation with no effects (D21): when one of its applications wins, autopilot stops."""
        return not self.delete.strip() and not self.insert.strip() and not self.steps


@dataclass
class Application:
    id: str
    operation: Operation
    bindings: dict[str, Node]  # the parameters
    deletes: set[Triple]
    inserts: set[Triple]
    # Filled in by the engine (or here, for an application a guard blocks):
    valid: bool = True
    violations: list[dict] = field(default_factory=list)
    scores: dict[str, float] = field(default_factory=dict)  # controllers: rank within the operation
    op_scores: dict[str, float] = field(default_factory=dict)  # operation controllers (D34)
    # D36: matching gives the bindings and the solutions (`rows`); the guards and the
    # effects are computed only when the application is checked (`build`).
    rows: list = field(default_factory=list, repr=False)
    built: bool = True

    @property
    def total(self) -> float:
        """The score within its operation (D34): ranks the operation's candidates."""
        return sum(self.scores.values())

    @property
    def op_total(self) -> float:
        """Its operation's score (D34): ranks the operations."""
        return sum(self.op_scores.values())

    @property
    def noop(self) -> bool:
        return self.operation.noop


# --- loading ------------------------------------------------------------------

def load_operations(model: Graph, layer: str | None = None) -> list[Operation]:
    prefixes = prologue(model)
    ops = []
    for iri in model.subjects(RDF.type, LR.Operation):
        where = model.value(iri, LR.where)
        if where is None:
            raise ValueError(f"Operation {iri} has no lr:where")
        label = model.value(iri, RDFS.label)
        name = str(label) if label else model.namespace_manager.normalizeUri(iri)
        what = f"operation {name}"
        manual_only = model.value(iri, LR.manualOnly)
        if manual_only is not None and (not isinstance(manual_only, Literal)
                                        or not isinstance(manual_only.toPython(), bool)):
            raise ValueError(f"{what}: lr:manualOnly must be true or false")
        op = Operation(
            iri=iri,
            name=name,
            where=str(where),
            delete=str(model.value(iri, LR.delete) or ""),
            insert=str(model.value(iri, LR.insert) or ""),
            params=_params(model, iri),
            requires=_conditions(model, iri, LR.requires),
            ensures=_conditions(model, iri, LR.ensures),
            steps=_steps(model, iri, what),
            layer=layer,
            manual_only=bool(manual_only.toPython()) if manual_only is not None else False,
            subject=_subject(model, iri, what),
            inputs=_slots(model, iri, LR.input, what),
        )
        _check_pattern(op.where, prefixes, what)
        visible = {str(v) for v in prepared(f"{prefixes}SELECT * WHERE {{ {op.where} }}").algebra.PV}
        if op.params is not None:
            missing = [p for p in op.params if p not in visible]
            if missing:
                raise ValueError(f"{what}: lr:params {', '.join('?' + p for p in missing)} "
                                 "not bound by lr:where")
        if op.inputs:
            if op.subject is None:
                raise ValueError(f"{what}: it declares lr:input but no lr:subject")
            for slot in (op.subject,) + op.inputs:
                if slot.param not in visible:
                    raise ValueError(f"{what}: {'subject' if slot is op.subject else 'input'} "
                                     f"{slot.param} is not bound by lr:where")
                if not slot.cls:
                    raise ValueError(f"{what}: slot {slot.param} needs lr:class")
            for slot in op.inputs:
                if not slot.via:
                    raise ValueError(f"{what}: input {slot.param} needs lr:via")
        for c in op.requires + op.ensures:
            _check_pattern(c.ask, prefixes, f"{what}, condition {c.label!r}")
        for step in (Step("", op.delete, op.insert),) + op.steps:
            if step.where.strip():
                _check_pattern(step.where, prefixes, f"{what}, step")
            for part, is_delete in ((step.delete, True), (step.insert, False)):
                if part.strip():
                    check_query(f"{prefixes}CONSTRUCT {{ {part} }} WHERE {{}}", what)
                    if is_delete and any(isinstance(x, BNode) for t in _template(part, prefixes) for x in t):
                        raise ValueError(f"{what}: DELETE templates may not introduce blank nodes")
        ops.append(op)
    return sorted(ops, key=lambda o: str(o.iri))


def _check_pattern(pattern: str, prefixes: str, what: str) -> None:
    check_query(f"{prefixes}SELECT * WHERE {{ {pattern} }}", what)
    check_pattern(pattern, prefixes, what)


def _slots(model: Graph, iri: URIRef, prop: URIRef, what: str) -> tuple[Slot, ...]:
    """`lr:subject` / `lr:input` nodes: [ lr:param "p" ; lr:class <C> ; lr:via <P> ]."""
    out = []
    for node in model.objects(iri, prop):
        param = model.value(node, LR.param)
        cls = model.value(node, LR["class"])
        if param is None or cls is None:
            label = "lr:subject" if prop == LR.subject else "lr:input"
            raise ValueError(f"{what}: a {label} needs lr:param and lr:class")
        via = model.value(node, LR.via)
        out.append(Slot(str(param).lstrip("?"), str(cls), str(via) if via is not None else ""))
    return tuple(sorted(out, key=lambda s: s.param))


def _subject(model: Graph, iri: URIRef, what: str) -> Slot | None:
    slots = _slots(model, iri, LR.subject, what)
    if len(slots) > 1:
        raise ValueError(f"{what}: it declares more than one lr:subject")
    return slots[0] if slots else None


def _params(model: Graph, iri: URIRef) -> tuple[str, ...] | None:
    """lr:params "a b" or "?a, ?b", possibly repeated."""
    values = list(model.objects(iri, LR.params))
    if not values:
        return None
    names: list[str] = []
    for v in values:
        for n in re.split(r"[\s,]+", str(v).strip()):
            n = n.lstrip("?")
            if n and n not in names:
                names.append(n)
    return tuple(names)


def _conditions(model: Graph, iri: URIRef, prop: URIRef) -> tuple[Condition, ...]:
    """[ rdfs:label "…" ; lr:ask "…" ], or just the pattern as a string (labelled by itself)."""
    out = []
    for node in model.objects(iri, prop):
        if isinstance(node, Literal):
            out.append(Condition(" ".join(str(node).split()), str(node)))
            continue
        ask = model.value(node, LR.ask)
        if ask is None:
            raise ValueError(f"{model.namespace_manager.normalizeUri(iri)}: a condition has no lr:ask")
        label = model.value(node, RDFS.label)
        out.append(Condition(str(label) if label else " ".join(str(ask).split()), str(ask)))
    return tuple(sorted(out, key=lambda c: c.label))


def _steps(model: Graph, iri: URIRef, what: str) -> tuple[Step, ...]:
    head = model.value(iri, LR.steps)
    if head is None:
        return ()
    steps = []
    for node in Collection(model, head):
        step = Step(str(model.value(node, LR.where) or ""), str(model.value(node, LR.delete) or ""),
                    str(model.value(node, LR.insert) or ""))
        if not step.delete.strip() and not step.insert.strip():
            raise ValueError(f"{what}: every step needs an lr:delete or an lr:insert")
        steps.append(step)
    return tuple(steps)


# --- templates --------------------------------------------------------------

@lru_cache(maxsize=1024)
def _template(text: str, prefixes: str) -> tuple:
    """The triple patterns of a DELETE/INSERT template, parsed once."""
    if not text.strip():
        return ()
    return tuple(prepared(f"{prefixes}CONSTRUCT {{ {text} }} WHERE {{}}").algebra.template)


def _instantiate(template: str, bindings: dict[str, Node], prefixes: str) -> set[Triple]:
    """Fill a template with one solution, with CONSTRUCT semantics, without running a query.

    A triple with an unbound variable, or that would not be valid RDF (literal
    subject, non-IRI predicate), is skipped.
    """
    out: set[Triple] = set()
    for pattern in _template(template, prefixes):
        terms = []
        for x in pattern:
            if isinstance(x, Variable):
                x = bindings.get(str(x))
                if x is None:
                    break
            terms.append(x)
        else:
            s, p, o = terms
            if isinstance(s, Literal) or not isinstance(p, URIRef):
                continue
            out.add((s, p, o))
    return out


def _mint_fresh(triples: set[Triple], bindings: dict) -> set[Triple]:
    """Fresh blank nodes from INSERT templates become minted IRIs (stable across reloads)."""
    bound = set(bindings.values())
    names: dict[BNode, object] = {}
    sub = lambda x: names.setdefault(x, mint()) if isinstance(x, BNode) and x not in bound else x  # noqa: E731
    return {tuple(sub(x) for x in t) for t in triples}


# --- matching ---------------------------------------------------------------

_MARKER = "lr__row"


def _solutions(graph: Graph, where: str, prefixes: str, bound: dict | None = None) -> list[dict[str, Node]]:
    """The solutions of a WHERE pattern, as {variable name: value}.

    rdflib drops solutions that bind nothing, so a pattern without (bound)
    variables would never apply, although SPARQL gives it one empty solution
    when it matches. A marker BIND makes every solution non-empty.
    """
    query = prepared(f"{prefixes}SELECT * WHERE {{ {where}\n BIND(true AS ?{_MARKER}) }}")
    rows = graph.query(query, initBindings=bound) if bound else graph.query(query)
    return [{str(k): v for k, v in row.asdict().items() if v is not None and str(k) != _MARKER}
            for row in rows]


def _holds(graph: Graph, ask: str, bindings: dict[str, Node], prefixes: str) -> bool:
    query = prepared(f"{prefixes}ASK {{ {ask} }}")
    return bool(graph.query(query, initBindings=bindings).askAnswer)


def holds(graph: Graph, condition: Condition, bindings: dict[str, Node], prefixes: str) -> bool:
    return _holds(graph, condition.ask, bindings, prefixes)


def condition_violation(kind: str, condition: Condition) -> dict:
    """A failed guard or postcondition, shaped like a SHACL violation."""
    return {"focus": None, "path": None, "value": None, "component": kind, "severity": None,
            "message": condition.label}


def _app_id(op: Operation, bindings: dict) -> str:
    key = str(op.iri) + "|" + "|".join(f"{k}={v.n3()}" for k, v in sorted(bindings.items()))
    return hashlib.sha1(key.encode()).hexdigest()[:12]


def _step_delta(delete: str, insert: str, rows: list[dict], prefixes: str) -> tuple[set, set]:
    """One step's templates instantiated with every row, unioned."""
    deletes: set[Triple] = set()
    inserts: set[Triple] = set()
    for row in rows:
        deletes |= _instantiate(delete, row, prefixes)
        inserts |= _mint_fresh(_instantiate(insert, row, prefixes), row)
    return deletes, inserts


def _effects(sheet: Graph, op: Operation, rows: list[dict], params: dict, prefixes: str,
             matcher) -> Overlay:
    """The state after the operation, as an overlay on the sheet: its `deleted` and
    `added` are the net delta. Each step applies every delete, then every insert
    (SPARQL Update order), and later steps query the state earlier ones left."""
    state = Overlay(sheet, *_step_delta(op.delete, op.insert, rows, prefixes))
    for step in op.steps:
        # The parameters carry over even when the step's pattern doesn't mention them
        # (SELECT * only returns the pattern's own variables).
        step_rows = ([{**params, **row} for row in matcher.step_solutions(state, step.where, prefixes, params)]
                     if step.where.strip() else [dict(params)])
        deletes, inserts = _step_delta(step.delete, step.insert, step_rows, prefixes)
        for t in deletes:
            state.remove(t)
        for t in inserts:
            state.add(t)
    return state


def application_for(sheet: Graph, op: Operation, params: dict[str, Node], model: Graph,
                    matcher=None) -> "Application | str":
    """The application of `op` with these parameters, without enumerating the others (a
    proposal, D35): `lr:where` with the parameters bound, the guards, the effects. Returns
    the reason as a string if there is none."""
    from .mirror import Mirror
    if op.params is not None and set(params) != set(op.params):
        return f"its bindings ({', '.join(sorted(params))}) aren't the operation's parameters"
    prefixes = prologue(model, sheet)
    rows = matcher.solutions(op.where, prefixes, params) if isinstance(matcher, Mirror) else None
    if rows is None:
        rows = _solutions(sheet, op.where, prefixes, params)
    if not rows:
        return "lr:where doesn't hold with these bindings"
    rows = [{**row, **params} for row in rows]
    from .mirror import RdflibMatcher
    app = build(Application(_app_id(op, params), op, params, set(), set(), rows=rows, built=False),
                sheet, model, matcher or RdflibMatcher(sheet))
    if not app.valid:
        return "lr:requires: " + "; ".join(v["message"] for v in app.violations)
    if empty(app):
        return "it changes nothing"
    return app


def match(sheet: Graph, op: Operation, model: Graph, matcher) -> list[Application]:
    """One operation's candidates, not built (D36): an application per parameter tuple,
    with its solutions, in parameter order. Guards and effects come with `build`."""
    prefixes = prologue(model, sheet)
    groups: dict[tuple, tuple[dict, list[dict]]] = {}
    for row in matcher.solutions(op.where, prefixes):
        params = row if op.params is None else {p: row[p] for p in op.params if p in row}
        groups.setdefault(tuple(sorted(params.items())), (params, []))[1].append(row)
    # Applications come in parameter order, not in the store's row order (which follows
    # set order in rdflib, and differs in oxigraph), so that ties go to the same
    # application on every run and with either matcher.
    return [Application(_app_id(op, params), op, params, set(), set(), rows=rows, built=False)
            for _, (params, rows) in sorted(groups.items(), key=lambda kv: [(k, v.n3()) for k, v in kv[0]])]


def build(app: Application, sheet: Graph, model: Graph, matcher) -> Application:
    """Check the guards and compute the effects of a matched application, in place. A
    guard that fails makes it invalid, without a delta. Returns it."""
    if app.built:
        return app
    prefixes = prologue(model, sheet)
    op, params = app.operation, app.bindings
    failed = [c for c in op.requires if not matcher.holds(c.ask, params, prefixes)]
    if failed:
        app.valid, app.violations = False, [condition_violation("lr:requires", c) for c in failed]
    else:
        delta = _effects(sheet, op, app.rows, params, prefixes, matcher)
        app.deletes, app.inserts = delta.deleted, delta.added
    app.built = True
    return app


def empty(app: Application) -> bool:
    """A built application that changes nothing (only a no-op operation's may, D21)."""
    return app.valid and not app.deletes and not app.inserts and not app.noop


def enumerate_applications(sheet: Graph, ops: list[Operation], model: Graph,
                           matcher=None) -> list[Application]:
    """One application per parameter tuple of every operation, with its effective delta.

    - Solutions that share a parameter tuple are merged, and their instantiated
      effects are unioned (SPARQL Update semantics with the parameters bound).
    - An application whose guard (lr:requires) fails is returned invalid, without a delta.
    - Applications whose effective delta is empty are dropped, except those of
      no-op operations, which are empty by design (D21).

    `matcher` evaluates the WHEREs and guards (see mirror.py); by default rdflib
    on `sheet`. Steps always run on rdflib, on overlays of `sheet`.
    """
    from .mirror import RdflibMatcher
    matcher = matcher or RdflibMatcher(sheet)
    apps = [build(a, sheet, model, matcher) for op in ops for a in match(sheet, op, model, matcher)]
    return [a for a in apps if not empty(a)]
