# Circuit: a clocked engine, and one driver per place

> **Design note** — the **rule** and the **detection** are in (`lint.lint_write_conflicts`); the clocked
> engine itself is not built (2026-12-31).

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
detects the visible cases. *(The dynamic half — an actual clash while firing — comes with the clocked
engine.)*

## 5. Falsifiers

- **The clock is not the control.** A model needs a schedule the engine must know — then it is code.
- **The signals are committed.** Derived facts are journalled, or must be withdrawn by hand.
- **A merge is invented.** The engine picks a winner — then the rule is a lie.
- **The rule becomes a gate.** A model is *refused* for a multi-writer, instead of being **reported**.

## 6. Next

The **two-machine probe**: `stock-flow` (parallel is natural — every open flow applies on one clock) and
`four-in-a-row` (a **pick** is required). One clocked engine, the same rules: assert the level settles to
the same number, and the game plays **identically** (same move, same turn, with the pick's evidence).
Only then the clocked engine, and the `pick` / `call` components.
