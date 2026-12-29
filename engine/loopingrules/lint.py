"""Lint: warnings about how a model is written (D57, doc/notes/domino.md).

Warnings never refuse a model; `lr check`, `lr run` and `lr serve` print them.

- Action proposers (doc/notes/domino.md): one with no considerations never fires; one that names
  a judge no judge provides is woken by nobody.
- Operations (D57): a variable predicate with no declared bound reads ALL, so the operation is
  re-matched every tick.
- Algorithm judges (D59): one whose code is not approved (or cannot be loaded) never runs.
"""

from __future__ import annotations

import re

from .readsets import unbounded_names
from .store import prologue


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


def lint_algorithms(judges, notes: dict) -> list[str]:
    """D59: an algorithm judge whose code is not approved (or cannot be loaded) never runs.
    The note is what `Engine._load_algorithms` recorded."""
    names = {d.iri: d.name for d in judges}
    return [f"algorithm judge {names.get(iri, iri.n3())!r}: {reason}"
            for iri, reason in sorted(notes.items(), key=lambda kv: str(kv[0]))]


def lint(engine) -> list[str]:
    prefixes = prologue(engine.model, engine.sheet)
    return (lint_action_proposers(engine.action_proposers, {d.iri for d in engine.judges})
            + lint_unbounded(engine.operations, prefixes, engine.knowledge)
            + lint_algorithms(engine.judges, engine._algorithm_errors))
