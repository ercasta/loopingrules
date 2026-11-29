"""Lint: warnings about how a model is written, with a suggested rewrite (designs D34-D36).

Warnings never refuse a model; `lr check`, `lr run` and `lr serve` print them.

- Controllers (D34, D36): an lr:Controller whose score can't vary within an operation (it
  reads neither the bindings nor anything else that tells candidates apart) can't change
  which application wins: it was probably meant as an lr:OperationController.
- Proposers (D35, D36): a declared proposer with no implementation registered; an input
  that isn't declared.
"""

from __future__ import annotations

from .controllers import APPLICATION
from .readsets import GATED, OPERATION, controller_shape, level
from .store import prologue


def lint_controllers(controllers, operations, prefixes: str) -> list[str]:
    if not operations:
        return []
    out = []
    for c in controllers:
        if c.kind != APPLICATION:
            continue
        shape = controller_shape(prefixes + c.query)
        if all(level(shape, op) in (GATED, OPERATION) for op in operations):
            out.append(f"controller {c.name!r} gives every candidate of an operation the same score, "
                       "so it can't change which one wins (D34): did you mean a lr:OperationController?")
    return out


def lint_proposers(proposers, net) -> list[str]:
    """A declared proposer with neither code nor a query is never consulted (D35), and the
    operations only it proposes are proposed by no one. An input that isn't declared is
    empty (D36)."""
    out = [f"proposer {pr.name!r} has no implementation registered, so it's never consulted"
           + (f": nothing proposes {', '.join(sorted(str(o) for o in pr.proposes))}" if pr.proposes else "")
           for pr in proposers if not pr.runnable]
    out += [f"proposer {pr.name!r} takes input from {', '.join(str(i) for i in net.missing[pr.iri])}, "
            "which isn't declared: that input is empty"
            for pr in proposers if net.missing.get(pr.iri)]
    return out


def lint(engine) -> list[str]:
    return (lint_controllers(engine.controllers, engine.operations, prologue(engine.model, engine.sheet))
            + lint_proposers(engine.proposers, engine._net))
