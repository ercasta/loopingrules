"""Lint: warnings about how a model is written, with a suggested rewrite (designs D34-D36).

Warnings never refuse a model; `lr check`, `lr run` and `lr serve` print them.

- Controllers (D34, D36): an lr:Controller whose score can't vary within an operation (it
  reads neither the bindings nor anything else that tells candidates apart) can't change
  which application wins: it was probably meant as an lr:OperationController.
- Proposers (D35-D37): a declared proposer that can't run (no implementation, code not
  approved, a missing file); an input that isn't declared; code that declares no lr:reads.
- Pools (doc/notes/experts.md): a pool controller that names no pool (it scores nobody), or one
  whose score can't vary across members (it doesn't read the expert it scores).
- Action proposers (doc/notes/domino.md): one with no considerations never fires; one that names
  a judge no derivation provides is woken by nobody.
"""

from __future__ import annotations

import re

from rdflib import Variable

from .controllers import APPLICATION
from .readsets import GATED, OPERATION, _nodes, controller_shape, level, unbounded_names
from .store import prepared, prologue
from .vocab import LR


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


def _pool_controller_varies(prefixes: str, query: str) -> bool:
    """Whether a pool controller's ?score can differ across members: it must read the expert
    it scores — the `lr:this lr:expert ?expert` identity alone gives everyone one score."""
    patterns: list = []
    values: set = set()
    for node in _nodes(prepared(prefixes + query).algebra):
        triples = node.get("triples")
        if isinstance(triples, list):
            patterns += [t for t in triples if isinstance(t, (list, tuple)) and len(t) == 3]
        if node.name in ("values", "ToMultiSet"):
            for row in node.get("res") or []:
                if isinstance(row, dict):
                    values |= set(row)
    expert = next((o for s, p, o in patterns
                   if s == LR.this and p == LR.expert and isinstance(o, Variable)), None)
    if expert is None:
        return False
    return expert in values or any(expert in (s, p, o) and (s, p, o) != (LR.this, LR.expert, expert)
                                   for s, p, o in patterns)


def lint_pools(pools, controllers, prefixes: str) -> list[str]:
    """doc/notes/experts.md: a controller names the pool it scores (lr:pool), and must be able to
    tell its members apart (D34, one level up)."""
    out = [f"{c.name} names no pool (lr:pool), so it scores nobody"
           for c in controllers.values() if not c.pools]
    out += [f"{c.name} can't tell its members apart (it doesn't read the expert it scores), "
            "so it can't change who wins (D34)"
            for c in controllers.values() if c.pools and not _pool_controller_varies(prefixes, c.query)]
    return out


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
        deleted = set(re.findall(r"\?[A-Za-z_]\w*",
                                 op.delete + " " + " ".join(st.delete for st in op.steps)))
        names: set = set()
        for pattern in (op.where, *(c.ask for c in op.requires), *(st.where for st in op.steps)):
            names |= unbounded_names(pattern, prefixes, knowledge)
        for name in sorted(names - deleted):
            out.append(f"operation {op.name!r} uses a dynamic name {name} with no declared bound "
                       "(D57), so it reads ALL and is re-matched every tick")
    return out


def lint_action_proposers(action_proposers, derivation_iris) -> list[str]:
    """doc/notes/domino.md: an action proposer with no considerations can never score above
    the floor (it would never fire), and one that names a judge no derivation provides is
    woken by nobody."""
    out = [f"action proposer {p.name!r} has no lr:consideration, so its score is 0 and it "
           "never fires (domino.md)" for p in action_proposers if not p.considerations]
    out += [f"action proposer {p.name!r} listens to {', '.join(sorted(str(j) for j in p.listens_to))}, "
            "which is not a lr:Derivation (a judge): it is never woken"
            for p in action_proposers if p.listens_to - derivation_iris]
    return out


def lint(engine) -> list[str]:
    prefixes = prologue(engine.model, engine.sheet)
    return (lint_controllers(engine.controllers, engine.operations, prefixes)
            + lint_proposers(engine.proposers, engine._net)
            + lint_operations(engine.operations, engine.proposers)
            + lint_action_proposers(engine.action_proposers, {d.iri for d in engine.derivations})
            + lint_pools(engine.pools, engine.pool_controllers, prefixes)
            + lint_unbounded(engine.operations, prefixes, engine.knowledge))
