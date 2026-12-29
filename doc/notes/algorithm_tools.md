# Algorithm tools: capability behind a boundary

> **Design note** — discussion, not a decision.

*Started 2026-12-27, out of the effects-map discussion (`policy_engine.md` §1.13,
[`effects_scaling.md`](effects_scaling.md)). Read it with [`patterns.md`](patterns.md) (bias is data,
capability is code), [`judges.md`](judges.md), [`code_manipulation.md`](code_manipulation.md),
and D7/D9/D10/D37/D42/D52. Names are descriptive, not a committed vocabulary.*

## 1. The gap

The engine already has three ways to add capability, and one is missing.

| role | what it is | code? | touches the world? |
|---|---|---|---|
| **operations / controllers** | declared *data* (SPARQL, weights) — the core (D9) | no — data | no |
| **proposers** | arbitrary *code* in the decision loop, declared reads, approved per project (D37) | yes | no (pure over the view) |
| **tools** | external *processes* (shell, D7); output as triples (D14/D42) | yes | **yes** → approval (D10) |

What is missing is **regular algorithms on the graph** — a traversal, a fixpoint, a matching, a
betweenness. This is *capability as code* (`patterns.md`: *bias is data, capability is code*), but it
is **not a proposer** (it does not *choose* — it *computes a projection*) and it does **not** need a
subprocess. Today it is written as a flurry of operations (the effects flow in
[`bench_effects_accrual.py`](../../engine/benchmarks/bench_effects_accrual.py) is a tick-per-step
fixpoint over SPARQL) — correct, legible, and *slow*. A single traversal is the natural form.

## 2. The contract

An **algorithm tool** is a **pure function over a declared slice of the graph**:

> `(a scoped view, a declared pack) → a set of triples`

The load-bearing part is not the language it is written in — it is the boundary:

1. **Declared reads (D33/D57).** It may touch only the predicates/classes it declares; it reads a
   *scoped slice* of the view, nothing else. (The `ALL` antipattern, again — a tool that reads
   everything is an open name.)
2. **Triples out.** Output is a set of triples (or a patch), scoped and provenance-tagged; it **may
   not forge `lr:` terms** (a tool can't mint calls, statuses or messages — D25/D42), and it is
   refused if it would *add* shape violations (D42's rule for tool output).
3. **Deterministic.** Same in → same out (replay, D52). No wall clock, no un-journaled randomness.
4. **Provenance.** A result records the inputs it came from (the *results-record-their-inputs* idiom,
   D52) so a stale one is detectable (`lr:Stale`, `policy_engine.md` §1.12).
5. **Declared cost (D33).** So the engine can order and lazily evaluate (`policy_engine.md` §1.8).
6. **A purity class.** *pure* (reads only the view → runs anywhere, no approval) vs *capability*
   (needs the world → the effectful boundary, approval). An algorithm tool is **pure**.

That is the whole contract — and it is satisfiable by any substrate.

## 3. What it is *not*

- **Not a proposer (D37).** A proposer is *in the decision loop*: it proposes candidates, may be
  non-deterministic, and is approved per project. An algorithm tool **projects facts** it does not
  choose among. (`derive mechanical, elicit judgement` — `patterns.md`.)
- **Not a shell tool (D7).** A shell tool touches the world → approval (D10), the effectful boundary.
  An algorithm tool is **pure over the view**; purity is its gate, not approval.
- **Not an engine feature (D16).** It adds no engine magic; it is a declared, shareable capability.

## 4. Substrate is deferred — and that is the point

The same contract is satisfied by, in increasing isolation:

- a **Python leaf** in-process — the **reference**; no build surface, debuggable;
- a **WASM module** — sandboxed (untrusted *shared* code, D37's approval problem), portable (the same
  module in the browser — the UI, the book's playground), **no `~0.9 s` spawn** (D44);
- a **shell/process tool** — only when it genuinely must.

**WASM is a *substrate* for the existing "tool" role, not a new architecture.** So the timing question
is narrow: *when is the substrate the binding constraint?* The triggers that would justify it:

1. the **`~0.9 s`/spawn** cost dominating ticks;
2. needing to run **untrusted / shared** algorithm code (sandboxing);
3. wanting a tool in the **browser**;
4. a tight **graph loop** where the GIL is the wall.

Until one bites, choose the Python reference — and pick the substrate **after** the contract and a
measurement. (This is the *measure before optimizing* discipline, `policy_engine.md` §1.8.)

## 5. The interface, concretely (descriptive)

```turtle
algo:flow a lr:AlgorithmTool ; rdfs:label "the effect of a span" ;
  lr:reads    code:Const, code:inFunction, math:op ;   # declared reads (D33/D57)
  lr:produces lr:Turtle ;                              # output shape (D42)
  lr:pure     true ;                                   # pure over the view -> no approval
  lr:cost     2 .                                      # ordering (D33)
```

The engine's side is small: place the tool's output where the reads said, tag provenance, go stale on
mismatch. Nothing else.

## 6. The algorithms that recur (the candidates)

- **Fixpoint / flow** — the effect of a sequence (`policy_engine.md` §1.13).
- **Matching & reachability** — read sets (D57), guarded Petri-net control flow
  ([`vocabulary.md`](vocabulary.md) §6).
- **Betweenness / bottleneck** — subgoal/option discovery (`policy_engine.md` §1.10, Şimşek–Barto).
- **Canonicalization** — the undecidable one (Open 1); the tool *brackets* it, it doesn't solve it.

Several of these have **no engine magic** — they are graph algorithms, and *this* is the boundary they
share.

## 7. Antipatterns (each a lint)

- **An impure "pure" tool** — a hidden world read; breaks replay. (Fails 3.)
- **Forged `lr:` terms** — a tool minting calls/statuses. (Fails 2; D25.)
- **Undeclared reads** — the `ALL` again. (Fails 1.)
- **A tool that chooses** — that is a proposer; move it. (Fails 3.)
- **A substrate chosen before the contract** — premature WASM. (Fails 4's spirit.)
- **No cost declared** — the engine can't order it. (Fails 5.)

## 8. Open questions

1. **The trust model for shared tools** — hash pinning, versioning, pinning to the model version
   (D37's gaps; D49's weight pinning).
2. **The cost model** — what a tool *declares* and how the engine prices a pure in-process call.
3. **Does a pure tool need any gate at all?** Purity is a strong guarantee; approval may be
   unnecessary for the pure class — confirm.
4. **The substrate seam** — if WASM, is it one loader ABI for all tools, or per-language?
5. **When a tool's output must be *incremental*** — a flow that only changes a little per tick wants
   delta, not recompute (the RETE/DBSP question, `patterns.md` §6) — is that the tool's job or the
   engine's?

## 9. Decisions taken (2026-12-29)

Agreed with the user, after the memory piece (D58) was built first:

- **The contract, before the substrate.** The load-bearing part is the boundary of §2 (declared
  reads; triples or a score out, under D42's rules; deterministic; provenance; a purity class), and
  it is the same for every substrate. Build it once.
- **A controller writes facts; a score is read.** The first form is an **algorithm judge**: a judge
  whose "query" is code, whose output joins the **derived** layer and is maintained by read-set
  staleness exactly like a `CONSTRUCT` (D38). A traversal / fixpoint / matching / betweenness is a
  *fact about the graph*, and an existing consideration reads it, so the action-proposer model
  ([`domino.md`](domino.md)) is untouched. A code-computed **score** on a proposer is a later,
  optional extension; do not start there.
- **Python in-process now, behind per-project trust.** The reference is a Python function in the
  `.ttl`'s own folder (the D37 shape: `lr:algorithm "file.py#name"`, `lr:reads`, approved per
  project, hash-pinned; exports carry no `.py`, so code arrives only by a copy or a clone). This is
  **not a sandbox**, and does not pretend to be: it isolates the *effect* (the engine parses and
  checks the output, §2), not the *compute*.
- **The dreamed substrate is a safe DSL, not WASM.** The user's direction: **our own declarative
  language** that is pure data, so it can travel in packs and be checked at load (exactly D23's
  posture), and fast — it compiles to the mirror rather than spawning a guest. This is *more*
  aligned with D9 than WASM is: a model stays pure data, and sharing stays safe. WASM remains the
  option for general *imperative* code, and the loader seam keeps it a drop-in. Pick a substrate
  only when a trigger of §4 bites — and the first trigger, for a declarative graph algorithm, is
  served by the DSL, not by WASM.
- **The first algorithm is the loop-breaker.** The state-recurrence detector of
  [`orchestration.md`](orchestration.md) §5 (canonicalize minted names; "this operation leads back
  to a seen state"; damp the closing edge, never a hard stop) reads the **memory** of D58 and is
  awkward in SPARQL — the honest first case for an algorithm judge.
