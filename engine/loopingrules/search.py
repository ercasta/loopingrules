"""The search: explore readings (and moves) to reach a goal (doc/notes/interpretations.md).

The engine's tick competes **once** at a state; when nothing applies (a stall) it **searches** the
readings -- the same depth-first walk -- for a state where a proposer applies, then commits the one
winning action (doc/notes/interpretations.md §6). The search **forks** over the readings -- and,
optionally, the **moves** (applications) -- explores each as a delta on a `store.DeltaStack`, and
**backs out** of the ones that dead-end. (The single greedy pass, `Engine._translate`, is the
depth-1, recency-ordered special case of this walk.)

It is ordinary depth-first search with chronological backtracking:

    state      a stack of deltas over the sheet; the state at depth d is the sheet folded with
               the stack (an Overlay -- nothing is written to the sheet)
    step       a delta from a *reading* (a translation's CONSTRUCT) or a *move* (an application)
    cursor     the applicable choices, ordered (cost, kind, name); each is taken once, so a path
               is never re-chosen
    surrender  a dead end pops **exactly the latest delta** -- back to the immediate parent -- so
               the walk is a tree
    visited    a state seen anywhere is pruned (reconvergent and cyclic paths collapse)

A reading is not invented: it is an **authored** translation the search *attempts*. The winning
path is returned; the caller decides whether to apply it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from rdflib import Graph

from .store import DeltaStack, Union, prepared, prologue

from . import rules as rules_mod

PASS_COST = 1   # a reading or a move, unranked (a per-step cost is a later field, matching.md §5)


@dataclass
class Step:
    kind: str                    # "read" (a translation) or "move" (an action proposer)
    name: str
    deletes: set
    inserts: set
    cost: int = PASS_COST
    score: float = 0.0           # a move's proposer score: it *orders* the step, never prunes it

    def __str__(self) -> str:
        return f"{self.kind}:{self.name}"


@dataclass
class Found:
    """A winning path: the steps, the state at the goal (an overlay), and what the search measured."""

    steps: list
    state: Graph
    explored: int
    pruned: int
    trials: int

    @property
    def path(self) -> list:
        return [str(s) for s in self.steps]


def _graph(triples) -> Graph:
    g = Graph()
    for t in triples:
        g.add(t)
    return g


def derive(base: Graph, judges, prefixes: str, rounds: int = 8) -> tuple[set, set]:
    """The judges' derived facts over `base` -- the engine's derived layer, simply (no mirror, no
    incremental check: a reading is exploratory). Algorithm judges are skipped, so it covers CONSTRUCT
    judges (and the compiled assemblies / subsumption / refinement / boolean).

    The judges arrive **already ordered** (`Engine.judges` is `order(...)`, D38), so each runs after the
    ones it reads. Like the engine's load-time derive, this pass is **incremental**: a judge's output is
    added to the graph at once, so the *next* judge sees it -- one ordered pass therefore reaches a
    chain of **any** length, not one link per round. `rounds` is only a safety net (a pass that adds
    nothing ends it), never the reach.

    Returns (the derived triples, the IRIs of the judges that produced **output** in this state) --
    the second is what lets a reader tell *which* judges fired here, so a reading that wakes a judge
    wakes the proposer that listens to it (doc/notes/interpretations.md §3)."""
    known = set(base)
    fired: set = set()
    for _ in range(rounds):
        g = _graph(known)
        grew = False
        for d in judges:
            if getattr(d, "algorithm", False):
                continue
            if getattr(d, "rule", None) is not None:      # a `when / then` judge: matched directly
                out = rules_mod.derive(d.rule, g)
            else:
                out = set(g.query(prepared(prefixes + d.query)).graph)
            if out:
                fired.add(d.iri)
            new = out - known
            if new:
                for t in new:
                    g.add(t)     # visible to the judges after this one, in this same pass
                known |= new
                grew = True
        if not grew:
            break
    return known - set(base), fired


def readings(view: Graph, engine, prefixes: str) -> list[Step]:
    """Every enabled translation that fires on `view` and says something new, as a delta, in
    **recency** order (the newest change's vocabulary first -- the same policy as the single
    fallback, `translations.md` §3). Honours the session switch (`Engine.set_translations`): off,
    there are no readings."""
    if not getattr(engine, "translations_on", True):
        return []
    from .translations import rank
    enabled = [t for t in engine.translations if t.enabled]
    out = []
    known = set(view)
    journal = getattr(engine.project, "journal", [])
    for t in rank(enabled, journal):
        fresh = set(view.query(prepared(prefixes + t.query)).graph) - known
        if fresh:
            out.append(Step("read", t.name, set(), fresh))
    return out


def moves(view: Graph, engine, prefixes: str) -> list[Step]:
    """Every applicable **move**: an action proposer's `where` matched, built, and non-empty, as a
    delta. The proposer's own score *orders* them (best first) -- but the search explores them **all**,
    not only the winner the tick would pick."""
    from .mirror import RdflibMatcher
    from .operations import build, empty, match
    matcher = RdflibMatcher(view)
    out = []
    for p in engine.action_proposers:
        for app in match(view, p.operation, engine.model, matcher):
            build(app, view, engine.model, matcher)
            if empty(app):
                continue
            out.append(Step("move", p.name, app.deletes, app.inserts,
                            score=p.score(view, app.bindings, prefixes)))
    return out


def search(engine, goal, *, max_depth: int = 4, include_moves: bool = False) -> Found | None:
    """Depth-first search over the engine's readings (and, optionally, its moves) to a state where
    `goal(view)` holds. Returns the winning `Found` or None (the honest stall). Nothing is applied."""
    prefixes = prologue(engine.model, engine.sheet)
    judges = [d for d in engine.judges if not getattr(d, "algorithm", False)]
    seen: set = set()
    stats = {"explored": 0, "pruned": 0, "trials": 0}

    def node(stack: DeltaStack) -> Graph:
        graphs = [stack.graph()]
        if len(engine.knowledge):
            graphs.append(engine.knowledge)
        if len(engine.memory):
            graphs.append(engine.memory)
        base = graphs[0] if len(graphs) == 1 else Union(*graphs)
        derived, fired = derive(base, judges, prefixes)
        view = Union(base, _graph(derived)) if derived else base
        # the judges that fired in *this* state, carried on the view, so a reader that gates on judge
        # output (an action proposer's lr:listensTo) sees this state's truth, not the tick's
        # pre-search truth (doc/notes/interpretations.md §3). The engine's `_compete` reads it.
        view.fired_judges = fired
        return view

    def choices(view: Graph) -> list[Step]:
        cs = readings(view, engine, prefixes)
        if include_moves:
            cs += moves(view, engine, prefixes)
        # a *stable* order: readings first (recency, from `readings`), then moves (best score first).
        # Stability keeps the recency policy for reads while `-score` still ranks the moves.
        return sorted(cs, key=lambda s: (s.cost, 0 if s.kind == "read" else 1, -s.score))

    def dfs(stack: DeltaStack, steps: list, depth: int) -> Found | None:
        stats["explored"] += 1
        view = node(stack)
        key = frozenset(view)
        if key in seen:
            stats["pruned"] += 1
            return None
        seen.add(key)
        if goal(view):
            return Found(list(steps), view, stats["explored"], stats["pruned"], stats["trials"])
        if depth >= max_depth:
            return None
        for step in choices(view):
            stats["trials"] += 1
            stack.push(step.deletes, step.inserts)
            res = dfs(stack, steps + [step], depth + 1)
            if res is not None:
                return res
            stack.pop()   # surrender: drop the latest delta, take the next alternative
        return None

    return dfs(DeltaStack(engine.sheet), [], 0)
