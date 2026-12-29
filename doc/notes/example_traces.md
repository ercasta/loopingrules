# The examples: a high-level trace

> **Design note / record.** On 2026-12-29 the **old selection path** was removed from the engine —
> `lr:Controller` / `lr:OperationController` (D34), `lr:steps`, `lr:requires`, the experts router
> (D41) and the D33 controller-reuse — replaced by **action proposers** (doc/notes/domino.md,
> order-of-work step 3). At that point every example still ran on the old path, and the **circles**
> and **waists** design ([`waists.md`](waists.md) §16, [`hubs.md`](hubs.md)) means they need a
> serious review anyway. So rather than port them blind, they were **retired**: the folders were
> deleted and this trace is kept, so each can be **recreated from scratch** on the new mechanism.
>
> Only [`call-protocol`](../../examples/call-protocol) still ships — the reference of the new form
> (each move is an `lr:ActionProposer`). The full text of every retired example is in git history
> (the commit that adds this file).

The trace is deliberately **high level**: what each example *was for*, the shape of its model, and
what it exercised. Enough to rebuild, not a copy.

## What each example showed

| example | one line |
|---|---|
| **folder-scan** | list a folder with `ls`, register and classify files, count `.txt` lines with `wc`; two counting strategies |
| **big-folders** | a pack that only *steers* folder-scan — switch to the batch count when a folder is big |
| **folder-scan-goal** | folder-scan, but gated by a stated goal; nothing runs until the goal is posted |
| **architect** | pick components from a catalog to satisfy a design; hard constraints are *dimensions*, drift is *reported* not silently repaired |
| **architect/layers/review** | architecture-review questions as data — a `rev:Lens` is the content of a question; a judge observes, an operation reacts |
| **architect/layers/hub** | bind the shared `hub` roles to architect's words, so the generic *over budget* rule runs unchanged |
| **architect/layers/experts** | wrap architect's operations in an experts pool (D41) — a router over operation owners |
| **purchase** | a second app over the copied `layers/core` — ask → quote lookup → choose (fastest/cheapest) → approve → order |
| **train-trip** | plan a train trip through the sheet: elicit from/to/date, then choose a train |
| **train-recipes** | train-trip rebuilt as *recipes* over the shared `layers/core` — only the train nouns and one lookup are local |
| **two-jobs** | a probe: two independent jobs competing for one machine (orchestration Phase 2) |
| **planning** | a library pack: follow a method — stages, cases, and a stack of procedures (D31) |
| **rubik** | a Rubik's cube as triples, solved by a hand-written beginner method |
| **rubik-viewer** | show a rubik cube in 3D; pack and app talk only through channels |
| **hello-channels** | the smallest message-driven model (D25): answer `lr:in`, count hellos |
| **tutorial** | learn LoopingRules by doing — lessons as data, operations present and check (D26) |
| **accrual-check** | check code against a business definition (ACT/360) that ordinary tools can't |
| **arch-check** | LoopingRules checking itself — layers may only import from below (D29) |
| **hub** | a shared vocabulary pack: domain-free *roles* a domain binds with one line |
| **travel-reasons** | a library pack: a small taxonomy of why a trip is taken |

## The shape of each (for rebuilding)

- **folder-scan.** Operations: `scanFolder` (a `ls` shell call), `registerFile`, `classifyFile`,
  `countLines` (a `wc` per file), `recordCount`, plus a batch variant `countLinesBatch` /
  `recordBatchCount`. The interesting part was the **two levels of choice**: which counting
  strategy, decided by a controller the `big-folders` pack could steer (`ex:batchThreshold`), and
  the aggregate "is this folder big" (a `COUNT`). Rebuild hint: the aggregate is a **judge**; the
  strategy choice is a **proposer** the pack steers by a judge it writes (domino.md).
- **big-folders.** A pack with only a controller (no operations): raises the batch count when
  `COUNT(files) > ex:batchThreshold`. Now: a **judge** writing `ex:isBig`, read by the batch
  proposer — the pack *signals*, it does not score (domino.md, [waists.md](waists.md) §14).
- **folder-scan-goal.** Same pipeline, gated: `ex:g1 a ex:CountLinesGoal` wakes it and it stops
  when the goal is `lr:reached`. Now: the goal is a **judge** the proposers listen to.
- **architect.** Shapes (`Design`, `Component`, `Waiver`), and operations `select`, `waive`,
  `defaultDimension`, `check` (a `lr:Finding`), `resolve`, `clearResolved`. The point: a **hard
  constraint is a dimension** — `select` joins over `?dim a ar:Dimension` and names no dimension, so
  a new constraint is a line of knowledge, not a code change. **Drift is reported, not repaired**:
  the check writes a finding on the sheet and a repair operation consumes it. Controllers ranked
  operations (serve/review/repair/tidy) and candidates (`cheap` by `-licenseCost`, `preferMature`,
  `preferOpen`). Rebuild hint: each operation → a proposer; the candidate rank → a valued
  consideration (`-?cost`); the operation order → the hard consideration weight (see
  [`bench_migrate_rank.py`](../../engine/benchmarks/bench_migrate_rank.py)).
- **architect/layers/review.** A `rev:Review` names a `rev:Lens` (what it requires, the risk kinds
  it cares about, what it would drop). A judge emits a `rev:Premise`; one operation per *reaction*
  consumes it. The sample grew from 5 to 12 questions to price each new question: reuse a form
  (one line), a new risk kind (knowledge), a new shape (one judge), a new form (a judge + a line).
  Rebuild hint: this is the **shape surface** territory ([shape_surface.md](shape_surface.md)).
- **architect/layers/hub.** One line per role: `ar:Design hub:budget ar:budget ; hub:cost
  ar:totalCost`. The hub rule (*a thing whose measured cost exceeds its budget*) then runs over
  architect with no change. Rebuild hint: [`hubs.md`](hubs.md).
- **architect/layers/experts.** Three experts (the base's tiers) own the operations; pool
  controllers rank who raised a hand. This is **D41** — retired with the old path; domino.md says
  the hand-raise router is "fold or throw" (its successor is read-set activation + a judge).
- **purchase.** Operations: ask (item/quantity/needed-by) → a `suppliers.py` quote lookup → choose
  (fastest by lead time, or cheapest by total when a budget is set — the same `cr:pickBest` recipe,
  branched by roles) → ask for approval → order. The point was the **second-app rule**: `core` is
  copied here **unchanged** from `train-recipes`, so it tested whether the vocabulary is genuinely
  shared. Rebuild hint: [`patterns.md`](patterns.md) §4 (recipes over roles).
- **train-trip.** A trip (with from/to/date and three questions) is planned; trains come from a
  made-up timetable (`trains.py`). The learner's favourite substrate (D51 `learn_recovery`). Rebuild
  hint: a question is a `req:Request` frame; the candidate rank is a valued consideration
  ([`bench_fit.py`](../../engine/benchmarks/bench_fit.py)).
- **train-recipes.** train-trip as recipes over [`layers/core`](../../examples/train-recipes/layers/core)
  (ask, close a question, pick the best — the domain-independent moves), plus the train nouns and
  one lookup. Rebuild hint: the same as purchase; the two shared `core`.
- **two-jobs.** Two jobs want one machine; each grabs it, computes, releases. Probed "which
  requester is served" (Phase 2 negotiation). Rebuild hint: a per-requester priority as a sheet
  fact read by a consideration ([`bench_migrate_two_jobs.py`](../../engine/benchmarks/bench_migrate_two_jobs.py)).
- **planning.** A method is a chain of stages; each stage's goal is asked, a case is recognised by
  its conditions in a view, and a procedure (a stack of steps, with `Repeat`/`Until`) is followed.
  No search: the procedures are written by people. Rebuild hint: [`patterns.md`](patterns.md),
  [orchestration.md](orchestration.md).
- **rubik.** 54 facelet positions and 20 slots generated by `gen_geometry.py`; the 6 quarter turns
  as 20 mappings; moves `U`, `Ui`, `U2`, …; `turn`, `scramble`, `reset`; `method.py` is the beginner
  method as data (7 stages, 70 cases). Rebuild hint: remap onto a **3d-geometry waist** (a geometric
  coordinate), not the facelet encoding ([guide/rubik.md](../guide/rubik.md)). The planning pack was
  its engine.
- **rubik-viewer.** A pack plus an external app; they talk only through channels (D25). Operations:
  `announce turn` (an executed turn → an `lr:out` message), `send the cube's state` (answers a
  `viz:Sync` with the 54 colours). Rebuild hint: the channels + tool story (D25).
- **hello-channels.** The smallest message-driven model: `greetNew` / `greetAgain` (count hellos)
  and `notUnderstood`, each answering `lr:in` on `lr:out`. Rebuild hint: the answer leaves
  `lr:replyTo`; a shared `collect` consumes the answered message
  ([`bench_migrate_steps.py`](../../engine/benchmarks/bench_migrate_steps.py)).
- **tutorial.** Lessons are data; operations `present` / `checkL1..L7` / `next` / `hint` / `skip`,
  plus world operations (`introduce`, `greetFormally`, `greetCasually`, `fulfilIntroduce`) each
  **unlocked by a lesson** (`lr:requires`). Controllers ordered the operations. Rebuild hint: the
  unlock is a **hard consideration** / a judge
  ([`bench_migrate_guard.py`](../../engine/benchmarks/bench_migrate_guard.py)); the check is a judge.
- **accrual-check.** The definition is knowledge (`math:formula "principal * rate * days / 360"`,
  its variables, and `chk:codeName` for renames); `pyast` (D43) prints the code as triples; the
  model checks conformance and reports a finding. The bug is `_daily_rate` dividing by 365. Rebuild
  hint: [code_manipulation.md](code_manipulation.md) step 3; [`bench_effects_accrual.py`].
- **arch-check.** Layers with ranks as knowledge; `ls` + `grep` collect each module's relative
  imports; operations report a violation as a finding (D29). Rebuild hint: a goal at scale
  ([expert_cooperation.md](expert_cooperation.md) §8).
- **hub.** A library pack of **roles** (`hub:budget a hub:Role`) and one rule that names only roles;
  a domain binds the roles to its predicates with one line. Rebuild hint: [`hubs.md`](hubs.md),
  [waists.md](waists.md) §14.
- **travel-reasons.** A small taxonomy (why a trip is taken) as knowledge; a model points a trip at
  one (`train:reason pur:Appointment`) to elicit a preference. Rebuild hint: [slm.md](slm.md).

## What the removal took with it (so it can be restored deliberately)

- The **examples** above (except `call-protocol`) and their `README`s.
- The **tests** that asserted their trajectories: `test_architect`, `test_arch_review`,
  `test_folder_scan`, `test_goals`, `test_purchase`, `test_train_trip`, `test_train_recipes`,
  `test_tutorial`, `test_two_jobs`, `test_rubik`, `test_call_protocol` (kept), `test_hub`,
  `test_lazy_pick`, `test_experts`, and the mechanism tests `test_d20`–`test_d23`, `test_d28`,
  `test_d34`, `test_d40`, `test_reuse`.
- The **benches** that froze or surveyed the old form: `bench_migrate*`, `bench_folder_scan`,
  `survey_controllers`, `bench_flat_coding`, `bench_staged_coding`, `learn_recovery`, and the ones
  that read a retired example (`bench_judge`/`bench_effects_accrual` on `accrual-check`).

Recreate on the new mechanism ([`domino.md`](domino.md)), reviewed against the circles and waists.
