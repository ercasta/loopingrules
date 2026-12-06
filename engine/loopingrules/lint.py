"""Lint: warnings about how a model is written, with a suggested rewrite (designs D34-D36).

Warnings never refuse a model; `lr check`, `lr run` and `lr serve` print them.

- Controllers (D34, D36): an lr:Controller whose score can't vary within an operation (it
  reads neither the bindings nor anything else that tells candidates apart) can't change
  which application wins: it was probably meant as an lr:OperationController.
- Proposers (D35-D37): a declared proposer that can't run (no implementation, code not
  approved, a missing file); an input that isn't declared; code that declares no lr:reads.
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
    why = {"no implementation": "has no implementation registered",
           "needs approval": "has code that isn't approved for this project"}
    out = [f"proposer {pr.name!r} {why.get(pr.status, pr.status or 'has no implementation registered')}"
           + (f" ({pr.implementation})" if pr.implementation and pr.status != "no implementation" else "")
           + ", so it's never consulted"
           + (f": nothing proposes {', '.join(sorted(str(o) for o in pr.proposes))}" if pr.proposes else "")
           for pr in proposers if not pr.runnable]
    out += [f"proposer {pr.name!r} declares no lr:reads, so its code is given an empty sheet (D37)"
            for pr in proposers if pr.query is None and pr.runnable and not pr.reads]
    out += [f"proposer {pr.name!r} takes input from {', '.join(str(i) for i in net.missing[pr.iri])}, "
            "which isn't declared: that input is empty"
            for pr in proposers if net.missing.get(pr.iri)]
    return out


def lint_operations(operations, proposers) -> list[str]:
    """D49: a manual-only operation is never a candidate for an agent, so a proposer that
    lists it in lr:proposes contradicts the declaration."""
    manual = {op.iri: op for op in operations if op.manual_only}
    return [f"operation {manual[o].name!r} is manual-only (D49), so {pr.name!r} can't propose it"
            for pr in proposers for o in pr.proposes if o in manual]


def lint(engine) -> list[str]:
    return (lint_controllers(engine.controllers, engine.operations, prologue(engine.model, engine.sheet))
            + lint_proposers(engine.proposers, engine._net)
            + lint_operations(engine.operations, engine.proposers))
