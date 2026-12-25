# Derivations are a policy, not a default

> **Design note** — decided in D54.

*Design note, 2026-12-12. Not built. Extends D38; decides the direction. Where it lands:
`engine/loopingrules/derivations.py`, `engine.py` (like D33 did).*

The question that started this: **if every derivation could be a pull, why keep them?** A
pull is not the opposite of a derivation. A pull is a derivation with the maintenance done
by hand — a trigger you write and a retraction you write. So the real choice is not
*derive vs materialize*; it is **automatic vs manual maintenance**, and this note draws the
line and fixes the maintenance policy so that a derived layer can never silently compound.

## 1. What a derivation actually buys

D38 keeps a `CONSTRUCT`'s triples current: recomputed when a change touches their read set
(D33), never journaled, part of the view. Strip that away and each of these is gone:

- **Currency without truth maintenance.** A derived triple is *correct by recomputation*: it
  disappears when it stops holding. Assert it instead and you must *retract* it — a rule per
  fact, per way it can go stale. That is truth maintenance, which this design deliberately
  refuses for design state. Derivations are how "no truth maintenance" is kept *true* for
  everything that is a function of the state: you do not store consequences, you state them.
- **Acyclic by construction.** A cycle is refused at load, so a derived layer is a stratified
  DAG, evaluated in one ordered pass. A tower of pulls is a workflow, and needs the
  loop-breaker ([`orchestration.md`](orchestration.md) §5).
- **No journal noise.** A consequence is not a decision. The journal and the activity log
  (D49/D52) record what was *chosen*, not what was *recomputable*.
- **Implicit availability.** Any reader — an operation's `WHERE`, a controller, a proposer's
  trigger, a shape, the UI — just sees the triple. A pulled fact must be *scheduled* (an
  occasion per fact) and every reader must tolerate its absence.
- **Idempotence.** You declare the function, not the trigger; recomputation can't double-write.

**The transformation is mechanical, and it shows why derivations exist.** A pull needs (a) a
trigger and (b) a retraction. (a) is *already known* — it is the read set. (b) is the whole
cost. A derivation is therefore "a pull whose trigger is the read set and whose retraction is
implicit." Deleting derivations does not delete the work; it moves (a) and (b) into every
rule, plus a scheduler and a loop-breaker.

## 2. What it costs — the compounding that must be bounded

The worry is right, and it is not about correctness:

- **The view grows.** Derived triples are part of `engine.view`, so they cost matching, SHACL
  and mirror sync, every tick.
- **Recompute on touch.** A derivation runs whenever its read set changes, whether or not
  anyone is looking. A broad read set (or, worse, `ALL`) recomputes every tick.
- **Towers multiply passes.** A chain of `k` derivations is `k` evaluations of the state per
  change, in order.
- **Silent disappearance.** "An invalid derived triple disappears" is a state change nobody
  authored — observability has to be earned back.
- Net: an unbounded derived layer is **an implicit query engine growing inside the system**,
  in tension with the explicit-facts, occasions-and-retraction philosophy.

So the answer is not to ban derivations. It is to **bound them and stop computing them
eagerly.** Two disciplines follow.

## 3. Two axes, not one

| | **source: derived** | **source: asserted** |
|---|---|---|
| **who maintains** | the engine, automatically | an operation (or a human/tool) |
| **on what** | a read-set change | an **occasion** |
| **life** | ephemeral; invalidates itself | persists; retracted explicitly |
| **journal** | never | yes (a decision) |
| **use for** | cheap, pure **consequences** | **acquisitions** and decisions |

Orthogonally, *when* a derived fact is computed:

| policy | trigger | cost when unused |
|---|---|---|
| **eager** (today, D38) | any read-set change | paid anyway |
| **demand-driven** (this note) | first read by a live consumer | **zero** |
| **manual pull** | you write the occasion | zero |

The decision here: **source by the view-vs-acquisition test; maintenance of the derived
source demand-driven.**

## 4. The test: a view or an acquisition

A derivation is the right home **only if all** hold:

1. the answer is a **pure function** of the current sheet + knowledge (no tool, no person, no
   nondeterminism);
2. it is **cheap** (a few joins; no I/O, no search, no solver);
3. its read set is **narrow** (no `?p ?o`, no property path, no variable class — else `ALL`);
4. it is **shallow** (few levels of derivation-on-derivation);
5. it should be **current** — you want it always true, not "true as of last decision".

Any failure ⇒ it is an **acquisition**: pull it (an operation driven by an occasion),
materialize it, retract it explicitly. The one-line form: **a view answers from what you
already have; an acquisition obtains what is not there.** `totalCost`, `settled`, `unmet`,
`missing`, `excess` are views. A bench result, a search, a person's judgement, anything with
a *timestamp* you care about, are acquisitions.

## 5. Demand-driven derivations (the mechanism)

Keep the **declaration** (a pure `CONSTRUCT`); change **when** it runs. A derivation is a
cached, automatically-invalidated value computed **on first demand**:

- **Demand is known, not declared.** A tick's demand is the union of the read sets of the
  consumers in play: the candidate operations' `WHERE`/guards/steps, the controllers, the
  active proposers' triggers and `lr:reads`, and the shapes being validated. It is D33's
  `reads`, used one way up: instead of "what to recompute when X changes", it is "what to
  compute because X is read". No new authoring — you never write "I need this"; the read is
  the request.
- **Compute on demand, in order, once.** Before matching, the engine evaluates, in D38's
  topological order, exactly the stale derivations whose predicates are demanded. Their delta
  **joins the tick's change**, so triggers, staleness and the mirror still see a derived value
  change like any other (D38's contract, preserved).
- **Invalidate on read-set change, don't recompute.** A change touching a derivation's read
  set only marks it stale. The next demand recomputes it. An unread derivation is never run —
  so compounding stops costing.
- **Results are identical to eager**, tick for tick (the test that justifies the change, the
  way `test_mirror.py`/D34's migrations were verified).

**The wrinkles, honestly.**

- *A consumer that reads everything* (today's UI sheet view; any pattern with a variable
  predicate) demands everything, i.e. reverts to eager. Two answers: scope a viewer's demand
  (the predicates it displays / the shapes it draws from), and treat "reads `ALL`" as the
  anti-pattern it is (§4.3) — a lint, not a supported shape.
- *A derived predicate a shape validates* must be computed before validation; a shape is a
  consumer, so it is demanded. Fine — but "validate on request" (D41) still needs the
  predicates its shapes touch.
- *The mirror* holds derived triples (`sync_derived`); a demanded derivation computes on the
  mirror when it is in sync, as today.
- *Cross-tick caching* (D33 keeps candidates across ticks) must see demand recomputed before
  reuse; the read sets already make this safe.

## 6. Enforcement: a budget on the derived layer

Convert the policy into mechanisms so it cannot drift:

- **A lint** for a derivation whose read set is `ALL` (a variable predicate, a path, a
  variable class) or whose chain is too deep; `lr check` already inspects read sets.
- **A demand report** (`who reads what`): every derived predicate, its consumers, and whether
  any tick demands it. A derived predicate no one demands is dead weight — a signal to delete
  it or pull it.
- **A cost note** in the derivation's definition (optional), the way controllers carry levels.

## 7. Where this lands in the code, and in the packs

Engine (a D-number change, like D33):

- `derivations.py`: keep loading, order, `faults`; add staleness marking and a
  `demand(predicates)` evaluation path; keep the eager path as the fallback (and for a
  `--no-lazy-derivations` run, to compare).
- `engine.py`: compute demand inside `_begin`, before matching, so the delta joins the change.

Packs: the split is **observe / react**, and the interface is a *materialized observation*
(§ the review pack's `rev:Premise`):

```
observe   a derivation (a view)        ─┐
          an operation on an occasion ──┼→  the observation shape  →  react: report / judge / act
          a human or a tool states it ──┘
```

Because the reader sees only the shape, a premise can move **derived ↔ pulled** as a *source
swap* with no reader change — "declared → sensed" ([`review`](../../examples/architect/layers/review/README.md),
`slm.md` §2), a tool later (D42) writing what a derivation does today.

## 8. Worked boundary (the review pack)

- **Views (stay derived, now demand-driven):** `rev:missing`, `rev:excess`, `rev:overBudget`,
  `rev:noRedundancy`, `rev:highFanOut`. Cheap, pure, narrow, shallow.
- **Acquisition (pull):** "what fails under load", where the load is *measured* — a request
  (`req:Request`, [`orchestration.md`](orchestration.md), D31/D53) answered by an operation
  that runs a tool (D42) and writes the observation; retracted/staled explicitly (D53
  `cr:stale`). It needs an occasion and should be journaled; it is not a view.

## 9. Relation

- **D33** (read sets) is the hinge: it already computes both what to recompute and what to
  demand.
- **D35/D36** (proposers, triggers) and **D37** (`lr:reads`) are consumers; their reads add to
  a tick's demand.
- **D38** is kept for the *declaration*; this note changes its *maintenance*.
- **`patterns.md` §3.1** ("a tool senses, operations judge") is the observe/react split;
  **`code_manipulation.md`** already said "facts materialized on demand, not derivations, too
  heavy" — this note makes that the general rule.

## 10. Open questions

1. **Precise demand detection** at tick start — especially a consumer that reads broadly, and
   the UI's sheet view (scope it, or accept eager when it is open?).
2. **Eager as the default for tiny sheets**, or always lazy (simpler; measure the crossover).
3. **Whether a view should be convertible to a pull by one declaration** (a `lr:acquire true`
   flag on a derivation, so the shape and the reaction are unchanged and only the source
   moves) — attractive, but it re-introduces a scheduler; decide against data.
4. **Measuring the win**: `survey_controllers.py` with a derived layer, demand on vs off.
