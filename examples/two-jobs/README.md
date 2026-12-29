# two-jobs

A **probe** — an experiment, not a solution — for the open question in
[`orchestration.md`](../../doc/notes/orchestration.md) §9 (Phase 2): given several pending frames and
*independent intentions*, **which is served**, and is the arbitration sane?

Two independent jobs (`job:A`, `job:B`) on one sheet, both wanting **one machine**
([`layers/machine`](layers/machine)). Each job asks to hold it (a `req:Request`), computes its
result while holding it, then releases it. The machine answers only while it is free, so the
jobs compete for the tick.

```bash
lr run examples/two-jobs
```

What it probes, with the current machinery (frames + the naive driver `req:pendingFirst` +
controllers — no negotiation mechanism yet):

1. **Fairness.** Do *both* jobs finish, and how are they interleaved? `req:pendingFirst` scores
   every operation that serves *any* pending frame the same (+5); it does not distinguish frames,
   so the engine's own order decides. Watch for starvation.
2. **Steering.** Switch on `job:serveAFirst` ([`controllers.ttl`](controllers.ttl)) — a
   within-operation controller (D34) that ranks `job:grant`'s frames — and see whether a priority
   reorders the competition. That is Phase 2's "weighing independent intentions".
3. **Competition / one slot.** The machine is a single slot: at most one job holds it at a time.
   No deadlock, and the served order is explainable.

## Findings

Recorded in [`doc/handoff.md`](../../doc/handoff.md). The honest read:

- The naive driver does **not** weigh intentions — it only knows "something is pending", so which
  of two pending frames is served is the engine's tie-break, not a decision.
- A priority is expressible today, but only as a **within-operation** controller on the scarce
  answerer (rank the frames) — i.e. the priority lives on the *served* operation, not on the
  *requester*. There is no per-requester or per-agent weight, and no cross-operation arbitration
  beyond summed operation scores. That is exactly the gap Phase 2 names.
- Frame sharing (§9 Q3) is "one frame per job" here; two jobs wanting the *same* interface over
  the *same* subject would be a different (unprobed) case.

## Migrated (the successor machinery)

> **2026-12-29 — the migration bench.** [`bench_migrate_two_jobs.py`](../../engine/benchmarks/bench_migrate_two_jobs.py)
> expresses the same competition with **action proposers** ([`domino.md`](../../doc/notes/domino.md)),
> and the moves and finish order are unchanged (naive A→B; steered B→A). It shows the Phase 2 answer:
> the per-requester priority is now a **sheet fact** the answerer reads (`job:B job:servePriority 2`),
> not a hand-written controller; and the explicit stop op (`job:wait`) is gone — the action model stops
> by itself. This example is not migrated in place; the bench is the gate.
