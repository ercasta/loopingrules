"""Lint: warnings about how a model is written, with a suggested rewrite (design D34).

Warnings never refuse a model; `lr check`, `lr run` and `lr serve` print them.

Proposers (D35): a declared proposer with no implementation registered.

Controllers (D34):
- an lr:Controller that scores every candidate of each operation the same can't change
  which application wins: it was probably meant as an lr:OperationController;
- an lr:Controller that reads the resulting state for what an operation writes builds
  and queries a state per candidate; one that counts what the application adds or
  removes can read GRAPH lr:inserted / lr:deleted instead.
"""

from __future__ import annotations

from .controllers import APPLICATION
from .readsets import GATED, OPERATION, STATE, controller_shape, level, op_writes
from .store import prologue


def lint_controllers(controllers, operations, prefixes: str) -> list[str]:
    if not operations:
        return []
    writes = {op.iri: op_writes(op, prefixes) for op in operations}
    out = []
    for c in controllers:
        if c.kind != APPLICATION:
            continue
        shape = controller_shape(prefixes + c.query)
        levels = {op: level(shape, op, writes[op.iri]) for op in operations}
        if all(lv in (GATED, OPERATION) for lv in levels.values()):
            out.append(f"controller {c.name!r} gives every candidate of an operation the same score, "
                       "so it can't change which one wins (D34): did you mean a lr:OperationController?")
            continue
        state = sorted(op.name for op, lv in levels.items() if lv == STATE)
        if state:
            out.append(f"controller {c.name!r} reads the resulting state of {', '.join(state)}: every "
                       "candidate gets a state of its own to query. If it counts what the application "
                       "adds or removes, read GRAPH lr:inserted / lr:deleted instead.")
    return out


def lint_proposers(proposers) -> list[str]:
    """A declared proposer without code is never consulted (D35), and the operations only
    it proposes are proposed by no one."""
    return [f"proposer {pr.name!r} has no implementation registered, so it's never consulted"
            + (f": nothing proposes {', '.join(sorted(str(o) for o in pr.proposes))}" if pr.proposes else "")
            for pr in proposers if pr.impl is None]


def lint(engine) -> list[str]:
    return (lint_controllers(engine.controllers, engine.operations, prologue(engine.model, engine.sheet))
            + lint_proposers(engine.proposers))
