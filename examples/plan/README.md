# plan — a dependency DAG, and the longest path it needs

A core **library pack**: the vocabulary of a **plan** — a dependency graph of tasks — plus the two halves
the machine needs. It is the fourth core machine of the tower ([`waists.md`](../../doc/notes/waists.md)),
and where [`state`](../state)'s aggregate was a `COUNT`, [`stock-flow`](../stock-flow)'s a `SUM` and
[`list`](../list) reused the count, a plan's aggregate is a **longest path** — a **new kind**, so a
genuine **tool** of its own.

## What it provides

- the words of a plan — **`pl:Plan`**, **`pl:Task`**, **`pl:task`** (a plan's task), **`pl:needs`** (a
  dependency: `?t pl:needs ?d`, `?t` waits for `?d`), **`pl:duration`**, **`pl:status`** (`pl:open` /
  `pl:done`);
- the **rule** **`pl:blocks`** (`when / then`) — a task, itself not done, whose dependency is not done yet
  is **`pl:blocked`**;
- the **tool** **`pl:schedule`** — `plan_schedule.py` declared as a `lr:Tool` (`lr:pure true`): the tasks,
  durations and dependencies in; each task's **`pl:start`** / **`pl:finish`** and the plan's
  **`pl:makespan`** (the critical path) out.

## A plan, as data

```turtle
ex:p a pl:Plan ; pl:task ex:a , ex:b , ex:c , ex:d .
ex:a pl:duration 3 ; pl:status pl:open .
ex:b pl:duration 2 ; pl:needs ex:a ; pl:status pl:open .
ex:c pl:duration 4 ; pl:needs ex:a ; pl:status pl:done .
ex:d pl:duration 5 ; pl:needs ex:b , ex:c ; pl:status pl:open .
```

The rule blocks `ex:b` and `ex:d` (they wait on open tasks); the tool schedules the plan:

```turtle
ex:a pl:start 0 ; pl:finish 3 .
ex:b pl:start 3 ; pl:finish 5 .
ex:c pl:start 3 ; pl:finish 7 .
ex:d pl:start 7 ; pl:finish 12 .
ex:p pl:makespan 12 .        # a(3) + c(4) + d(5) -- the critical path
```

## The boundary: a tool for the longest path, a rule for what waits

A longest path over a DAG is **arithmetic and order** — exactly what a composable rule cannot express
([`rule_triples.md`](../../doc/notes/rule_triples.md) §5) — so it is a **tool**, and a **pure** one
(`lr:pure`), so a search may run it and roll it back ([`algorithm_tools.md`](../../doc/notes/algorithm_tools.md)
§10). *Which* tasks are waiting is the **rule's** — and here the reasoning is **positive** (no absence to
express: a task that *needs* an *open* task), so it stays a plain `when / then`. A **cycle** among the
dependencies has no schedule: the tool leaves those tasks unscheduled — the honest "no schedule", never a
made-up number.

## Why the places, not the mechanism

The pack **provides the places** — the plan's words and the schedule (`pl:blocked`, `pl:start`,
`pl:finish`, `pl:makespan`) — and requires nothing; a domain supplies its tasks, durations and
dependencies as data. It declares its command (`lr:mayRun`), so a composite may run the tool. So it
composes by **place-sharing**, and the implementation is a thing behind the declaration, swappable — as
with every core machine.
