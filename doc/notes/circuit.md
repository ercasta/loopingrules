# Circuit: a clocked engine, and one driver per place

> **Design note** — the **rule**, the **detection**, the **clocked edge** (`Engine.clock`), and the
> two-machine **probe** are in (`bench_circuit.py --check`, `test_circuit.py`); the clock is not yet
> the engine's *default*. §7 (2027-01-01) records the **transition** — the spine, the migration —
> and the measurement that says the **parallel batch is not the lever** at a tick's grain
> (`bench_parallel.py --check`).

*Added 2026-12-31, out of the recipe / trigger / judge discussion. Read with [`waists.md`](waists.md) §4
(the algebra: idempotent + absorbing), [`assembly.md`](assembly.md) §5 (the Petri-net reading: places =
predicates, tokens = triples, transitions = rules) and [`orchestration.md`](orchestration.md) §6 (the
substrate *carries*; shapes *check*).*

## 1. The claim: shapes flow, on a clock

The engine's default today is **settle, then select one**: the derived layer reaches a fixpoint, **one**
competing action fires, the tick repeats. The **circuit** reading makes the clock the only control: on
each edge **every enabled component fires from the same snapshot**, tokens flow along wires, and the
machine settles. Then:

- a **rule is a shape transducer** — it reads a pattern and emits a pattern;
- a **machine is a clocked dataflow of shapes**;
- **composition is wiring** (place-sharing), and the **assembler places components and lays wire**;
- **selection and effects are *special* components**: a **pick** — the competition (buckets, thresholds,
  scores) now *opt-in*, keeping its **evidence** — and a **call** — a synchronization point: snapshot
  inputs, act outside (a tool), inject outputs. The `ask` waist is already this shape.

**Competition is not the default.** It is one component, placed where a decision is needed.

## 2. What must survive

- **World vs signal.** Asserted, durable, journalled tokens (the sheet, the seeds) vs recomputed,
  transient **signals** (the circuit's settled state). Redstone has exactly this — *blocks* vs *powered*.
  Collapse them and every consequence is committed, journalled, and must be **withdrawn by hand** — the
  non-monotone work the transient settle avoids. *Keep the signals transient; they are recomputed, never
  journalled.*
- **Quiescence is rest; cycles are damped.** Rest = no signal changed this edge (a fixed point); a
  feedback loop oscillates (a redstone clock), so it is refused (D38) or damped (the loop-breaker).
  `rules.run` is already a clocked settle-to-fixpoint; [`assembly.md`](assembly.md) calls one pass *the
  hour* of a run.
- **The seeds.** Propagation with no input does nothing: a machine needs asserted tokens at its boundary
  — the prompt, a tool, a feed, the **input channel** (`lr:in`).

## 3. The rule: one driver per place

**The design rule — a convention, never a gate (D16):**

> **A place (a predicate) is written by *one* component per clock, or the components that write it agree
> on a determinate merge — a lattice (idempotent union, with an absorbing rule for values).**

This is [`waists.md`](waists.md) §4 made operational: composition is determinate iff the algebra is
**idempotent + absorbing**. `scale = multiply` is a group, not a lattice, and is the note's own
counterexample. In circuit terms: **a wire wants one driver, or a defined bus rule.**

The engine **never resolves** a merge: it does not invent "last wins" or "delete wins". Its fallback is
plain **set semantics** — `state' = (state ∪ adds) \ deletes`, order-independent because tokens are a
set.

## 4. The engine detects, it never decides

Determinism cannot be guaranteed (undecidable in general), so the engine must not pretend to. It
**reports** what is statically visible (`lint.lint_write_conflicts`):

- a **polarity clash** — a place one component **adds** and another **removes**;
- a **mixed-kind place** — written as *derived* (a judge) **and** as *stated* (an action / operation),
  where no single declared merge applies.

A place whose writers are **all the same kind** is left alone, because the merge *is* declared: judges
merge by **union** (the engine tolerates a triple owned by two judges — D38's `owned_elsewhere`), and
competing proposers merge by the **competition** (one fires). `rdf:type` is not a place here: types are
*checked* by shapes, not merged. The **general** parallel merge stays the rule; the engine at most
detects the visible cases. **At run time** the clocked edge reports the places a merge actually happened
on — `ClockEdge.merged` names every predicate written by more than one fired component on that edge
(`Engine.clock`); it reports, it never resolves.

## 5. Falsifiers

- **The clock is not the control.** A model needs a schedule the engine must know — then it is code.
- **The signals are committed.** Derived facts are journalled, or must be withdrawn by hand.
- **A merge is invented.** The engine picks a winner — then the rule is a lie.
- **The rule becomes a gate.** A model is *refused* for a multi-writer, instead of being **reported**.

## 6. Built: the clocked edge, and the probe

`Engine.clock` is the **clocked edge**: settle, then fire **every enabled component at once** — a
**flow** (the default) all apply; a **pick** (`lr:pick true`) competes, one wins — and **report** the
places a merge happened on (`ClockEdge.merged`), never resolving one. `bench_circuit.py --check` runs two
machines on it:

- **the flows** — a small stock: three flows and a judge that sums their rates. One edge sets the level
  to the same number the sequential engine reaches over three steps (`3 + 5 − 2 = 6`), and the merged
  place (`ex:rate`) is reported.
- **four-in-a-row** — the moves **are picks**: the game plays **identically** to the sequential engine
  (45 moves, the same sequence); **without** the pick the moves all fire at once and the game breaks (21
  moves).

`test_circuit.py` (8).

## 7. The transition: the clock as the tick — and the parallel batch, measured

*Added 2027-01-01, resuming the clocked edge. Read with [`handoff.md`](../handoff.md) (the
tick-based task) and `bench_parallel.py --check`.*

**The spine — what the tick-based engine must not lose:**

- **No goals in the engine.** A goal is *lowered* to judges, and those judges must be **in the
  assembled machine** — so they ship in a pack or compile from declared data (a landing writes
  **data**, never a judge).
- **A rule is a shape transducer; a machine is a dataflow of shapes.** A place has one driver per
  clock, or its writers agree on a declared lattice merge — **the author's rule**; the engine only
  **detects** the visible cases (§3, §4).
- **Competition is not the default.** The clock fires every enabled component; a **pick** is the
  special case that holds a decision; a **call** (a tool) is a synchronization point.

**What the transition costs — a migration, not an addition.** `Engine.clock()` is the edge (§6); to
make it the *tick*: (1) the **call** component (a tool as a synchronization point — the `ask` waist
already has that shape); (2) the **loop-breaker** for a cyclic circuit (a damped feedback loop,
§2); (3) declaring the shipping games' proposers as **picks** (`lr:pick true`), so the clocked mode
can become the default — today the marker is **inert** and the sequential engine competes anyway.
Step (3) is the one that touches the shipping models, and it is verifiable the way the tower's
swaps were: the games must play **identically**, tick for tick.

**The parallel batch — measured, and it is *not* the lever (`bench_parallel.py --check`).** The
premise was strong: a judge's CONSTRUCT is **native** (pyoxigraph), and pyoxigraph **releases the
GIL** while it queries (`bench_gil.py`: **x3.5** with 4 threads on a 200 000-triple store, where
rdflib is x0.8). One edge fires every enabled component, so an edge is a batch of *independent*
native queries. Measured on the real thing — the judge queries of one tick of `four-in-a-row` —
the premise does not hold **at this grain**:

- a tick is **8 queries, very unevenly sized**: four that cost 4–12 ms and four that cost a tenth
  of one; so the batch's floor is the **longest query** (≈12 ms), not the sum divided by the
  threads;
- the pool wins **1.38x** on the whole tick — real (the GIL is released) but small — and it
  **loses** on one dependency level (the widest level is four cheap judges: 3.55 ms sequential,
  4.84 ms pooled, **0.73x**), because the pool's own cost is larger than what it parallelizes;
- `bench_gil.py`'s x3.5 does not transfer: it measures *seconds-a-query*, where the Rust work
  dominates; a tick's queries are *milliseconds*, where the Python around them (the pool, the
  conversion of the results into rdflib terms) does.

So the tick-based transition is a **semantic** move — one edge, every enabled component, a pick, a
call — **not** a throughput one. The throughput lever stays what the performance pass found
([`handoff.md`](../handoff.md), PERF FIRST): **fewer / cheaper native judge queries per tick** (an
incremental match over the derived layer, or a model whose negation operand stays small). The probe
is the record, and its falsifiers are the ways it would be overturned: a pool that wins >= 2x on a
tick, or a level a pool beats by >= 1.5x (a faster machine, a bigger board or bigger queries would
do it).

