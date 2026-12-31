"""Lint: warnings about how a model is written (D57, doc/notes/domino.md).

Warnings never refuse a model; `lr check`, `lr run` and `lr serve` print them.

- Action proposers (doc/notes/domino.md): one with no considerations never fires; one that names
  a judge no judge provides is woken by nobody; one whose consideration reads no variable in
  `lr:params` is scored from the state alone (its value may not be deterministic).
- Operations (D57): a variable predicate with no declared bound reads ALL, so the operation is
  re-matched every tick.
- Algorithm judges (D59): one whose code is not approved (or cannot be loaded) never runs.
"""

from __future__ import annotations

import re

from rdflib import RDF, URIRef

from .readsets import unbounded_names
from .store import prologue
from .vocab import LR

from . import fragments as fragments_mod


def lint_unbounded(operations, prefixes: str, knowledge) -> list[str]:
    """D57: a variable predicate not bounded by a declared class or an immutable binding reads
    `ALL`, so the operation is re-matched every tick. A *delete by name* (`?n ?p ?o`) is a
    legitimately open name -- a note, not an error; this only *names* the ALL."""
    out = []
    for op in operations:
        if op.layer is not None:
            continue  # a library pack is not the model author's to fix (and a generic
                      # interpreter has open names when a role is unbound) -- lint your own ops
        # a delete by name (`?n ?p ?o`) is a legitimately open name: a predicate variable that
        # appears in the operation's own delete template is not flagged.
        deleted = set(re.findall(r"\?[A-Za-z_]\w*", op.delete))
        names = unbounded_names(op.where, prefixes, knowledge)
        for name in sorted(names - deleted):
            out.append(f"operation {op.name!r} uses a dynamic name {name} with no declared bound "
                       "(D57), so it reads ALL and is re-matched every tick")
    return out


def lint_action_proposers(action_proposers, judge_iris) -> list[str]:
    """doc/notes/domino.md: an action proposer with no considerations can never score above
    the floor (it would never fire), and one that names a judge no judge provides is
    woken by nobody."""
    out = [f"action proposer {p.name!r} has no lr:consideration, so its score is 0 and it "
           "never fires (domino.md)" for p in action_proposers if not p.considerations]
    out += [f"action proposer {p.name!r} listens to {', '.join(sorted(str(j) for j in p.listens_to))}, "
            "which is not a lr:Judge (a judge): it is never woken"
            for p in action_proposers if p.listens_to - judge_iris]
    return out


_CONS_VAR = re.compile(r"\?([A-Za-z_]\w*)")


def lint_consideration_params(action_proposers) -> list[str]:
    """A consideration is scored with only `lr:params` bound (doc/notes/domino.md): a pattern that
    shares no variable with them is matched with nothing bound, so the value it reads comes from
    *whichever* row the store returns first — the score is not deterministic, and if a variable was
    meant to tie the consideration to the action it is missing from `lr:params`.

    The m,n,k example hit this: `block`'s `?p gm:caution ?c` had the mover as an anchor variable, not
    a param, so it read some player's caution (see doc/notes/mnk.md)."""
    out = []
    for p in action_proposers:
        params = p.operation.params
        if params is None:
            continue  # the default: every variable of the solution identifies the action
        bound = set(params)
        for c in p.considerations:
            if c.hard:
                continue  # a hard consideration is folded into the anchor; it is not the risk
            used = set(_CONS_VAR.findall(c.pattern)) | set(_CONS_VAR.findall(c.value or ""))
            if not (used & bound):
                label = f"the consideration {c.label!r}" if c.label else "a consideration"
                out.append(f"action proposer {p.name!r}: {label} reads no variable in lr:params, so "
                           "it is scored from the state alone and its value may not be deterministic "
                           "— if it should depend on the action, add its variable to lr:params "
                           "(doc/notes/domino.md)")
    return out


def lint_algorithms(judges, notes: dict) -> list[str]:
    """D59: an algorithm judge whose code is not approved (or cannot be loaded) never runs.
    The note is what `Engine._load_algorithms` recorded."""
    names = {d.iri: d.name for d in judges}
    return [f"algorithm judge {names.get(iri, iri.n3())!r}: {reason}"
            for iri, reason in sorted(notes.items(), key=lambda kv: str(kv[0]))]


def lint_fragments(engine) -> list[str]:
    """doc/notes/rule_ir.md: a **translation** is meant to *compose* (the compile, `translations.md`
    §9), so one written outside the composable tiers (F0--F2) can never be compiled -- it stays a
    runtime chain. Reported, not refused: the honest outcome is "this one does not compose"."""
    out = []
    for t in engine.translations:
        tier = fragments_mod.tier_of_query(prologue(engine.model, engine.sheet) + t.query)
        if tier in (fragments_mod.F3, fragments_mod.F4):
            out.append(f"translation {t.name!r} is tier {tier}, which cannot compose, so the compile "
                       "step cannot use it; it stays a runtime chain (doc/notes/rule_ir.md)")
    return out


def lint_signature(model) -> list[str]:
    """The pack **signature** (doc/notes/assemble.md §9, waists.md §14): what each `lr:Package`
    *provides* and what it *requires*. Two warnings, never a refusal (D16 -- the signature is a
    convention the assembler's inventory reads): a **requires** nobody provides (an unanswerable
    request), and a **provides** nobody requires (no rent)."""
    provides: dict = {}
    requires: dict = {}
    for pkg in sorted(set(model.subjects(RDF.type, LR.Package)), key=str):
        for name in model.objects(pkg, LR.provides):
            provides.setdefault(name, pkg)
        for name in model.objects(pkg, LR.requires):
            requires.setdefault(name, pkg)
    short = lambda term: model.namespace_manager.normalizeUri(term)  # noqa: E731
    out = []
    for name, pkg in sorted(requires.items(), key=lambda kv: str(kv[0])):
        if name not in provides:
            out.append(f"signature: {short(pkg)} requires {short(name)}, which no pack provides "
                       "(an unanswerable request)")
    for name, pkg in sorted(provides.items(), key=lambda kv: str(kv[0])):
        if name not in requires:
            out.append(f"signature: {short(pkg)} provides {short(name)}, which nobody requires "
                       "(no rent)")
    return out


def lint_write_conflicts(engine) -> list[str]:
    """The **merge rule** (doc/notes/circuit.md §3): under parallel firing, a place (a predicate)
    written by more than one component needs a determinate merge -- a lattice (idempotent union, with an
    absorbing rule) -- or one driver. That discipline is the **author's**; the engine **detects** only
    what is statically visible, and **never resolves** a merge:

    - a **polarity clash** -- a place one component *adds* and another *removes*;
    - a **mixed-kind place** -- written as *derived* (a judge) and as *stated* (an action / operation),
      where no single declared merge applies.

    A place whose writers are all the *same* kind is left alone, because its merge is declared: judges
    merge by **union** (the engine tolerates a triple owned by two judges -- D38's `owned_elsewhere`),
    and competing proposers merge by the **competition** (one fires). `rdf:type` is not a place here:
    types are *checked* by shapes, not merged. The engine's fallback is plain set semantics
    (`state' = (state ∪ adds) \\ deletes`)."""
    prefixes = prologue(engine.model, engine.sheet)
    writes: dict = {}

    def note(place, polarity: str, kind: str, name: str) -> None:
        writes.setdefault(place, {"add": {}, "remove": {}})[polarity].setdefault(kind, set()).add(name)

    for d in engine.judges:                                       # derived (a judge; add-only, D38)
        for p in d.predicates:
            if p != RDF.type:
                note(p, "add", "derived", d.name)
    for op in engine.operations:                                  # stated (an operation's templates)
        for p, polarity in _op_writes(op, prefixes):
            note(p, polarity, "stated", op.name)
    for pr in engine.action_proposers:                            # stated (a proposer's change)
        for p, polarity in _op_writes(pr.operation, prefixes, rule=pr.rule):
            note(p, polarity, "stated", pr.name)

    out = []
    for place, by in sorted(writes.items(), key=lambda kv: str(kv[0])):
        short = engine.model.namespace_manager.normalizeUri(place)
        adders, removers = by["add"], by["remove"]
        added = {n for names in adders.values() for n in names}
        removed = {n for names in removers.values() for n in names}
        if added and removed and not (added & removed):           # different components, opposite polarity
            out.append(f"write conflict: {short} is added by {sorted(added)[0]} and removed by "
                       f"{sorted(removed)[0]} -- a polarity clash; declare the merge, or keep one driver "
                       "(doc/notes/circuit.md)")
        if len(adders) > 1:                                       # derived and stated: no single merge
            names = ", ".join(sorted(n for kind in adders for n in adders[kind]))
            out.append(f"write conflict: {short} is written as {', '.join(sorted(adders))} ({names}) "
                       "-- no declared merge covers both; declare the merge, or keep one driver "
                       "(doc/notes/circuit.md)")
    return out


def _op_writes(op, prefixes: str, rule=None) -> list[tuple]:
    """The `(place, "add" | "remove")` a component writes -- a `when / then` rule's `then` edits, or an
    operation's insert / delete templates. A variable predicate is skipped (it is `ALL`, D57, linted
    elsewhere)."""
    if rule is not None:
        edits = [(e.op, e.triple[1]) for e in rule.then if e.triple is not None]
    else:
        from .operations import _template
        edits = ([("add", p) for _s, p, _o in _template(op.insert, prefixes)]
                 + [("remove", p) for _s, p, _o in _template(op.delete, prefixes)])
    return [(p, "add" if k == "add" else "remove") for k, p in edits
            if isinstance(p, URIRef) and p != RDF.type]


def lint(engine) -> list[str]:
    prefixes = prologue(engine.model, engine.sheet)
    return (lint_action_proposers(engine.action_proposers, {d.iri for d in engine.judges})
            + lint_consideration_params(engine.action_proposers)
            + lint_unbounded(engine.operations, prefixes, engine.knowledge)
            + lint_algorithms(engine.judges, engine._algorithm_errors)
            + lint_fragments(engine)
            + lint_signature(engine.model)
            + lint_write_conflicts(engine))
