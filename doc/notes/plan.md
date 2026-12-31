# plan — the longest-path machine, and where the family's aggregate changes kind

> **Design note** — **built (2026-12-31).** The `plan` pack: `examples/plan` (vocabulary, signature, the
> rule `pl:blocks` and the tool `pl:schedule`), the bundled tool
> `engine/loopingrules/tools/plan_schedule.py`, `engine/benchmarks/bench_plan.py --check`, and
> `engine/tests/test_plan.py` (11).

*The fourth of the tower's **core machines** ([`waists.md`](waists.md)), after [`state.md`](state.md),
[`stock_flow.md`](stock_flow.md) and [`list.md`](list.md). Read it with [`state.md`](state.md) (the same
shape) and [`rule_triples.md`](rule_triples.md) §5 (a computation is a tool, the reasoning a rule).*

## 1. The claim: a new kind of aggregate

A **plan** is a dependency DAG of tasks. Its aggregate is the **critical path** — a **longest path**, the
arithmetic and order over a graph. This is a **new kind**: `state`'s aggregate was a **`COUNT`**,
`stock-flow`'s a **`SUM`**, `list` **reused** the count — but a longest path is neither, and no place
already declares it. So `plan` **ships its own tool** (`pl:schedule`), the first core machine since
`stock-flow` to do so, and it does not reduce to one of the earlier machines.

That is the test `list` set up: *is the aggregate a place already here, or a new computation?* `list`'s
was already here (**compose**); `plan`'s is new (**ship a tool**). The family is a lattice, not a
hierarchy — some core machines compose, some ship a new machine.

## 2. The machine

A plan declares its tasks (`pl:task`), their `pl:duration` and their `pl:needs` edges, and a task's
`pl:status`. Two halves:

- **the tool `pl:schedule`** (`lr:Tool ; lr:pure true`) — the tasks, durations and dependencies in; each
  task's earliest **`pl:start`** / **`pl:finish`** and the plan's **`pl:makespan`** out. A longest path
  is arithmetic and order ([`rule_triples.md`](rule_triples.md) §5), so it is a tool; it is **pure**, so
  a search may run it and roll it back.
- **the rule `pl:blocks`** (`when / then`) — a task, **itself not done**, whose dependency is **open**, is
  blocked. The reasoning is **positive** (no absence to express), so it is a plain `when / then` rule —
  the answer to `list`'s open question ("next" needs negation) for the *blocking* half: blocking is
  stated positively, and readiness is the reader's.

The same **rule/tool boundary** and the same **places, not mechanism** decision as every core machine: the
pack provides the places (and declares its command, `lr:mayRun`).

## 3. The bar: the schedule is right

The bench checks the makespan against an **independent longest path** over the same DAG (a memoized walk,
`bench_plan.py` Part 4) — the tool could be wrong, so the bar is *the number*, not "it ran". And a
**cycle** is left unscheduled (the honest partial answer), so a plan that cannot be scheduled says so
rather than inventing a number.

## 4. Falsifiers

- **The boundary breaks.** The tool decides what is blocked (hiding the reasoning), instead of scheduling
  the DAG the rule marked.
- **The schedule is wrong.** A task starts before its latest dependency (using the earliest), or the
  makespan is not the longest path.
- **A cycle is scheduled.** A made-up number instead of the honest "no schedule".

## 5. Next

The last core machine in the handoff's order: **`time`** — the facet [`waists.md`](waists.md) §13 refused
(a *period*, as against a duration), now as a machine. And the `list` note's `next` (an item is next when
its prerequisites are done) still wants **negation** — the `boolean` pack, or a SPARQL judge — which is a
domain's business, not the count's.
