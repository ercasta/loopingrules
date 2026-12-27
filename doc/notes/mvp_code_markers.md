# The marker MVP — a coding probe

> **Design note / experiment spec** — draft, not a decision. Companion to
> [`policy_engine.md`](policy_engine.md) §1.10–1.11.

**The claim being tested** ([`policy_engine.md`](policy_engine.md) §1.11): for a large
operation-application space, *staging with entity- and relationship-bound markers* beats a flat scorer on
**tractability** *and* **calibration locality**; **learned** markers ≈ **authored** ones; and the scopes
**transfer**. Any link failing counts against the mechanism.

**Why coding.** It is the only candidate hitting the whole conjunction natively: a large **symbolic**
action space; a natural **multi-tick backbone** (a refactoring is a sequence); **scopes** that want
different preferences; an **unowned global invariant** (tests + layering); **dense, deterministic
judges**; **many entities** so the *binding* fan-out dominates (relational ops); and **half the
substrate exists** — `pyast`/`pyfacts`, `accrual-check` (D44), `arch-check`, the funnel
([`code_manipulation.md`](code_manipulation.md)).

---

## 1. The task (narrow but deep)

One goal family, on `accrual-check`'s substrate, e.g.: **"fix the 365→360 day-count bug and keep the
tests and the layering green"** (`code_manipulation.md` step 8 names this exact change as the natural
first one), or **"rename a symbol consistently across the module."**

- **Two scopes with *different* preferences.** Candidates: **file-role** (test-file vs src-file naming) or
  **symbol-kind** (public API vs local). Each wants a different preference; a flat scorer must trade them
  off — so scoping is *measurable*.
- **One unowned global invariant.** tests pass ∧ `arch-check` layering ∧ `sympy_eq` conformance — owned
  by no single operation (the interaction term; `expert_cooperation.md` §2).
- **Relational ops**, not just unary: *move A into module B*, *inline the call at site S*, *reorder
  params* — so the binding fan-out (`N²`) is real and SPO markers earn their place (§1.10).

## 2. Entities, referents, markers

- The **referent** is a node (unary) or a **pair** (SPO) — predicate = the *mode*, subject/object = the
  *operand(s)* (§1.10).
- Markers come from an **authored "short-term memory" pack** first (Open 12): `mark`/`unmark` operations
  with a **reserved marker vocabulary** (Open 15), a **toggle cost** (inertia — Open 11), and a lifecycle
  as **occasions** (D45).
- The marker's **operand-binding** is what cuts the per-tick space (mode-scoping cuts *operations*;
  operand-scoping cuts *bindings*).

## 3. Judges (dense, deterministic)

`pytest` · a linter · `arch-check` findings · `sympy_eq`. Intermediate/mid-trajectory reward needs
**potential-based** shaping (Ng–Harada–Russell, §1.10) or it silently changes the objective.

## 4. The ablation ladder (D51 discipline) — judged *jointly*

```
1  flat                 score all (operation × binding) with one scorer          (baseline)
2  authored-gate scoping  considerations gated by authored conditions            (scoping, no staging)
3  authored markers       multi-tick via hand-authored markers                    (staging, no learn)
4  learned markers        the mark/unmark policy is learned                       (the whole thing)
   controls: P_real (hand-authored refactor recipe) · P_random · P_hidden
```

Each rung isolates one link; the **bundle** is the verdict: rung 4 must beat rung 1 on **both**
tractability and calibration, and ≈ rung 3. If rung 2 already wins, staging is unneeded; if rung 4 ≪ rung
3, discovery failed.

## 5. Measurements

- **Tractability** — per-tick candidate count, tick time; does rung 1 even have a feasible argmax (§1.8,
  Open 10).
- **Calibration** — *interference*: retune scope A, does it shift decisions in scope B? plus the
  freeze-and-fit test; and **personalization**: two "team conventions," one overrides without disturbing
  the other (P10).
- **Discovery / transfer** — learned-marker agreement with authored markers; transfer to a **second**
  module or goal (HRL's accept criterion, §1.10).
- **Explainability** — render the marker trace (the "attended to X, then Y…" thread, §1.10).

## 6. What would falsify it

- rung 2 already wins → staging unneeded;
- rung 4 ≪ rung 3 → markers can't be discovered;
- retuning scope A moves scope B → calibration is not local;
- markers don't transfer → memorization, not abstraction.

## 7. Coding-specific constraints (design around, don't fight)

- **Effect boundary** (D10): an *action* is a proposal; a tool effects it behind approval — treat the
  proposal as the candidate, the effect as the commit.
- **Tool cost & determinism**: ~0.9 s per `pyast` run (persistent tool / language server later,
  `code_manipulation.md` step 9); edits must have a **canonical form** to replay (D52; open point 1).
- **`pyast`'s subset**: no `if`/loops/comprehensions yet (`py:Unsupported`) — keep the code in the
  supported subset, or extend the tool *first*, deliberately.
- **The silent invalidation**: if both scopes are *hand-obvious*, rung 4 tests nothing — include one scope
  that is not obvious by hand.
- **External edits (freshness)**: optimistic — an apply-time **precondition** + refuse + re-sense; *never*
  try to prevent. A stale edit must yield a **refused step**, never a wrong write
  ([`policy_engine.md`](policy_engine.md) §1.12).

## 8. On-ramp

Start from `accrual-check`'s 365-bug; build rungs **1–3** before touching learning (Open 12). If rung 3
does not beat rung 1 on tractability *and* calibration, rung 4 is moot.

## 9. Tooling: a session, not a round-trip

*Load once, edit in memory, commit once — the direction `code_manipulation.md` step 9 anticipates
(language server / async tool, D7). The MVP needs it because ticks must be cheap.*

- **The authoritative state is `(source + the change-request log)`; the in-memory AST is a *rebuildable
  cache* of it.** Keep that framing and Markov / replay (D52) / explainability survive — it is the same
  *state = seed + journal* pattern the engine already uses.
- **Discipline 1 — journal every in-memory edit** as a **change-request triple**. An unlogged mutation is
  hidden state (`agent_net.md` §6) and breaks the trace.
- **Discipline 2 — project, don't mirror.** Only the facts the *engine* must reason about go to the sheet
  per tick (the hourglass waist); the AST stays in the tool. `code_manipulation.md`'s "too heavy" was a
  *sheet* concern — a live code model in *triples* is heavy, an AST in a *tool* is not.
- **New wrinkle — invalidation.** Interleaving edit and analyse over a live session needs a **version /
  epoch**: projected facts carry the version they came from, an edit bumps it, stale facts go `lr:Stale`
  — reuse `orchestration.md` §3's invalidation verbatim.
- **Payoff:** cheap ticks (no spawn, no re-parse); **one approval at commit** (do the multi-step refactor
  in memory, review the diff, approve once — a better D10 story than per-edit approval); no sheet bloat.
- **Trade:** state moves from the sheet (heavy triples) to the tool (native AST) — cheaper, but *hidden
  unless journaled*, and it buys a cache-invalidation obligation.
## 10. The change-log: SPOs, not engine state

*Decided (2026-12-26). The change-log (the record of edits that, with the source, is the state behind
§9's cache) is **data in the sheet**, not a private engine structure. **Order in the data** (an
`lr:seq`/`lr:after` chain); **version derived from the sheet**.*

- **Why it must be SPOs.** Markov: a marker-based policy conditions on "what edits am I mid-way
  through," so edit history must be a triple or it is hidden state. It is also the existing plan —
  `code_manipulation.md` step 8: change requests as triples (`py:Rename`, `py:ReplaceConstant`).
- **Three logs, three roles.** *Sheet* = model data (the change-requests; durable). *Journal* (D17/D52) =
  runtime replay record (reset by `.lr/`). *Activity log* (D49) = training records (JSONL). The
  **change-log is model data** — `delete .lr/` must not erase it.
- **Split of responsibilities.** Content + status → SPOs (`<cr> a py:Rename ; py:target … ; lr:status
  lr:Applied`). Order/replay → the journal, *or* an `lr:seq`/`lr:after` chain on the SPOs (lean: data, so
  the sheet is self-contained). The engine manages only *writing* (sole writer, D9) and the *journal*.
- **Version** = derived from the sheet (count of `lr:Applied` change-requests, or the chain's tail) — pure
  data, no new primitive (cf. §9). An engine-served `sourceVersion` is also acceptable, because engine
  facts are *served* (`journal_tx`), and *served ≠ hidden*.
- **Unification:** a **change-request is a frame** (`orchestration.md` §2) — durable, a `lr:status`
  (Proposed → Applied / Rejected / **Stale**), never deleted; D10's approval *is* the frame's approval.
  The change-log is "frames of kind *edit*", and `Stale` comes for free.
- **Consequence ([`policy_engine.md`](policy_engine.md) §1.12):** because the *source* is not mirrored in
  the sheet, the action space also comprises **sensing** the environment — so the change-log is only one
  of several fact sources (our edits *and* the world's observations), and `Stale` must cover both.

## 11. Rung 1 — measured (built)

*`engine/benchmarks/bench_flat_coding.py` (`--check` is a regression target). A synthetic
`pyast`-shaped code graph — modules (two roles, `src`/`test`), functions, params, constants, names,
call sites — with four editing operations that propose `edit:ChangeRequest`s, matched by the real
engine. No tools, no learning: the count is the point.*

**The result.** The support is exactly the `(operation x binding)` product, and two of the four
operations are **relational** (a decision *between* entities), so they are **quadratic**:

- scaling functions (M=1): `relinkCall` ≈ calls x functions → **slope 2.00**;
- scaling modules (F=4): `moveSymbol` ≈ symbols x modules → **slope 2.00**.

Flat enumerate-and-score is **O(support)** and costs ~**10³–10⁴×** the lazy pick (which is
O(operations + the winner's candidates)):

| functions | support | flat ms | pick ms | ratio |
|---|---|---|---|---|
| 4 | 252 | 617 | 1.7 | 370× |
| 16 | 1 392 | 3 122 | 2.4 | 1 321× |
| 32 | 3 808 | 8 793 | 2.3 | 3 827× |
| 64 (16 modules) | 6 912 | 21 039 | 31.6 | 666× |

**Verdict: the premise holds.** The flat action space is real and combinatorial, and scoring all of
it is ruinous relative to the lazy path — rungs 2–4 are motivated. The `src`/`test` roles are the
**scopes**: a single flat scorer cannot hold different preferences per role without interference
(the calibration half, P10 — rungs 2–4).

**What rung 1 does *not* show:** decision *quality* or *calibration* — only size and cost. The
absolute milliseconds are the synthetic per-candidate SPARQL cost; the **ratio** is the number that
matters. It is a scaling probe, not a semantic test (the real substrate, `accrual-check`, is the
semantic test).

**Next:** rung 2 — authored-gate scoping (no staging): do hand-authored gates recover the cost
*without* the markers? If rung 2 already wins, staging is unneeded ([`policy_engine.md`](policy_engine.md)
§1.11).

## 12. Rung 2 — measured (built)

*`engine/benchmarks/bench_scoped_coding.py` (`--check` is a regression target). Same rung-1
candidates; the scope key is the module's **effect** (`effx:purpose`: `Verifies` / `Provides`, from the
effects map, §1.13) — **authored**. Stand-in preference: **`Verifies` code uses short names,
`Provides` code uses descriptive names**, so the *direction* of the `name length`
consideration flips by scope.*

| policy | agreement |
|---|---|
| flat (one weight on length) | **0.50** |
| scoped (weight by the effect) | **1.00** |
| *(chance)* | 0.17 |

**Verdict: scoping recovers *calibration* — and only calibration.**

- **Calibration: yes.** A flat scorer cannot prefer short names in `test` and long names in `src`; a
  scoped one can. (This is the interference P10 is about: a feature whose desirable direction depends on
  the scope.)
- **Tractability: no.** The support is **unchanged** (2 688) — scoping gates the *scorer*
  (`policy_engine.md` §1.9–1.10: a scope activates a set of considerations), it does **not** remove
  candidates. So authored scoping cannot recover the rung-1 cost; something must **prune**, and that is
  what staging does (an operand-bound marker cuts the binding fan-out — §1.10).

So authored scoping wins on **one axis only**, and only when the scope key can be **written by hand**.
Both of its shortfalls are what the remaining rungs must supply: *tractability* (rung 3, staging) and
*the scope key when it must be discovered rather than authored* (rung 4, learning).

**Caveat:** the stand-in is a *designed* full interference — every decision flips by scope — so flat is
exactly 0.50. A real corpus has partial interference, and flat lands between chance and 0.50..1.0; the
*direction* is the point, not the magnitude.

**Next:** rung 3 — authored markers (staging, no learning): do operand-bound marks recover
**tractability** (prune the binding fan-out) while keeping calibration?

## 13. Rung 3 — measured (built)

*`engine/benchmarks/bench_staged_coding.py` (`--check` is a regression target). Same rung-1 code;
adds an **effect-marker** on a module — `edit:focus` deposits `?m effx:forEffect ?e`, whose object is
the module's *effect* (§1.13) — and gates every editing operation on it (`?m effx:forEffect ?e`). The
goal names one module, so the focus tick is a single decision.*

| | candidates |
|---|---|
| flat (rung 1, one tick over everything) | 2 688 |
| staged tick 1 — mark a module's effect | 8 (one per module) |
| staged tick 2 — edit inside the marked module | 336 |
| **per-tick staged** | **343** (7.8× smaller) |

**Verdict: the marker recovers *tractability* — and keeps rung 2's calibration.** The marker **binds
an operand**, so each tick sees only that operand's candidates, not the whole space. The flat space is
exactly **#scopes × the per-tick space** (2 688 = 8 × 336): staging **divides by the number of scopes**.
And because the marker's *object* is the module's effect (`effx:forEffect`), the score keys on it, so
the calibration rung 2 achieved is *kept* — the marker vocabulary is the effects vocabulary.

**Caveat (the honest one):** the pruning here is by *construction* — the gate restricts to the marked
module, and the *goal* names it, so the focus decision is O(1). If the operand had to be *searched*,
the focus tick is O(#entities) — still far below the flat space, but not free. And the marker itself is
**authored**: rung 3 does not discover *which* operand to focus, nor invent the marker.

**The ladder so far.**

| rung | calibration | tractability | |
|---|---|---|---|
| 1 flat | **no** — a flat scorer can't hold a scope-dependent preference | **no** — O(support) | ✓ built |
| 2 authored scoping | **yes** — 0.50 → 1.00 | **no** — support unchanged | ✓ built |
| 3 authored markers | **yes** — kept (the marker carries the scope) | **yes** — 2 688 → 343 (÷ #scopes) | ✓ built |
| 4 learned markers | ? | ? | next |

So the two axes are **separate and each has a home**: *scoping* buys calibration (rung 2); *staging*
buys tractability (rung 3); a marker is the one object that does **both** (it scopes the score *and*
binds the operand). That is the mechanism earning its place — kept honest by the fact that rung 3's
marker is still **authored**.

**Next:** rung 4 — learned markers: can the *choice* of operand (which module/symbol to focus) be
learned from traces, reaching rung 3's numbers without authoring the focus?

## 14. Rung 4 — measured (built)

*`engine/benchmarks/bench_learned_markers.py` (`--check` is a regression target). The marker's operand
is **mined** from a log of recorded decisions `(support, choice)`, then fit; scored by the
**sample-efficiency curve**. The counterfactual is **not** required — the weak observational signal is
enough. Stand-in task: focus the `src` module that holds the suspect constant (an AND of two features).*

**The miner ranks the right features by contrast (chosen vs the alternatives):**

```
has_suspect  +1.000      (the relevant two)
is_src       +0.583
n_calls      +0.043      (distractors, ~0)
n_consts     -0.018
```

**The sample-efficiency curve (held-out agreement vs #training decisions):**

| decisions | P_real | P_random | P_hidden |
|---|---|---|---|
| 2 | **1.00** | 0.15 | 0.18 |
| 8 | 1.00 | 0.12 | 0.23 |
| 64 | 1.00 | 0.12 | 0.23 |

**Verdict: the marker's operand is recovered — from *two* decisions — and the controls are not.** The
marker is thus **re-derivable from the state** (a sufficient statistic), not arbitrary; the hidden
control (a choice *not* a function of the features) stays at chance, so it isn't a tautology. And the
fit needs *very few* decisions because the scope is **local** and its candidate set is tiny — **the
locality claim, made a number.** No counterfactual was needed: the *not-chosen* side came straight from
the recorded support (D50). The strong verifier — replay-branch, a counterfactual *derived from the
deterministic journal* (D52) — is named but unused.

**Caveat:** rung 4's episodes are synthetic candidates (shaped like the engine's), where rungs 1–3 drove
the real engine. And the **growth of a *new* marker** (inventing the focus, not choosing among a fixed
set) is named, not built — that is the HRL "discovery is the unsolved core" (`policy_engine.md` §1.10).

**The ladder, complete.**

| rung | calibration | tractability | discovery | |
|---|---|---|---|---|
| 1 flat | **no** | **no** | — | ✓ built |
| 2 authored scoping | **yes** | no | — | ✓ built |
| 3 authored markers | **yes** | **yes** | authored | ✓ built |
| 4 learned markers | **yes** | **yes** | **recovered (few decisions)** | ✓ built |

**The MVP's conclusion.** Each axis has a home — *scoping* buys calibration (r2), *staging* buys
tractability (r3), and *mining contrasts* learns the marker (r4) — and a marker is the one object that
carries all three, **provided its operand is re-derivable from the state** (r4's result, and its failure
mode: the hidden control). What remains open is the honest hard part: **outcome-driven discovery**
(learning markers from reward, no teacher) and **inventing new markers** (growth), both of which
`policy_engine.md` §1.10 flags as HRL's unsolved core.
