# Experts cooperating: what "scaling" means, and how to stress it

> **Design note** — discussion, not a decision.

*Design, not a decision (2026-12-10). Nothing here is built. Read it with [`agent_net.md`](agent_net.md)
(agents, and Phase 2 negotiation), [`patterns.md`](patterns.md) (§1 the M+N bet, §3.2 semantic
interaction, §6 the G×S frame), [`orchestration.md`](orchestration.md) (the request/answer protocol),
[`intent.md`](intent.md) (wants and slots) and [`grounding.md`](grounding.md) §5. The running examples
are [`examples/two-jobs`](../../examples/two-jobs) (two intentions, one resource) and
[`examples/arch-check`](../../examples/arch-check) (a global invariant as a hard filter).*

Every example in the repo is a **topologically simple** world: one or two experts, one vocabulary, one
artifact, and no constraint that nobody owns. At N = 1 the term that decides scaling — the
*interaction* between experts — is identically zero. The toys are not too small; they are the wrong
shape. This note says which axis to ratchet, how to measure it, and names the one question the
examples cannot answer: **does cooperation compose, or multiply?**

## 1. The toy ceiling

Size and topology are different things. `folder-scan` at 400 files stresses the engine's **cost**
(`patterns.md` §6, ceiling 4); it says nothing about cooperation. What the examples all lack:

- **one expert.** A single operation set, a single controller pack. With nothing to coordinate, there
  is no negotiation, no contention and no interaction.
- **one vocabulary.** Every term is the model's own; nothing has to be reconciled across sources.
- **one artifact, uncontended.** A folder, a trip, a purchase — one thing, one actor at a time. The
  two exceptions prove the rule: `two-jobs` (two intentions over one machine) is the *only* example
  with contention, and it already exposed the gap (below).
- **no unowned invariant.** Every example's correctness is local (SHACL on the result of one
  operation). No example has a property that *emerges* from several experts and belongs to none —
  the thing that makes real tasks hard.

At N = 1 every one of those terms vanishes. So the way to stress the system is **not a larger toy but
a differently-shaped one**: change the topology, then ratchet N.

## 2. The claim, corrected

The user's thesis — *a complex task is experts cooperating* — is the M+N bet (`patterns.md` §1). Two
corrections make it usable:

**Correction 1 — the backbone is serial, and it is authored.** A deck is not slides ‖ theme ‖ words;
an outline precedes a draft precedes a review. A refactor is not `rename` ‖ `extract` ‖ `test`; there
is a spine. So:

> **A complex task = a recipe backbone, experts at the joints, a net negotiating each joint.**

The **recipe** (`patterns.md` §4; the `core`/`program.ttl` interpreter) is the *what order*; the
**experts** are the *who*; the **net** is the *whether and which*. Without the backbone, experts
reproduce the *free-floating operation* antipattern at scale (`patterns.md` §2).

**Correction 2 — the residual is a global constraint no expert owns.** "Narrative coherence", "one
idea per slide", "the layering holds", "the build is green". That is exactly the **semantic
interaction** the M+N bet *purchases* (`patterns.md` §3.2 — "the load-bearing one"): the cross-product
saving is paid for by accepting that legal moves can compose into unintended states. The thesis is
right; its cost is the interaction, and the whole of scaling is one question:

> **Can the interaction be *named* (shapes, vetoes, slots — the selective axis) as cheaply as the
> experts add description?** If yes, M+N holds and many experts stay affordable. If not, N experts
> cost 2^N and cooperation has multiplied rather than composed.

**What an expert *is*.** Not a new engine concept: a **pack** (D28) — a vocabulary of want-kinds and
predicates, operations (the moves), a controller or proposer (its preference or capability), and
knowledge. Experts cooperating is stacked library packs (train-recipes' `layers/core`; purchase's
`layers/approver`), each steering by wrapping, never editing another (`patterns.md` §5).

## 3. What breaks as N grows

| The ceiling | What it means at scale | Named in |
|---|---|---|
| **Semantic interaction** | N experts' legal moves give 2^N subsets; validity, vetoes and arbitration must grow with N, not with the task | `patterns` §3.2, §6 (ceiling 2) |
| **Negotiation (Phase 2)** | no per-agent weight, no cross-operation arbitration; `two-jobs`' naive driver serves frames in *name order* — arbitrary at N=2, fatal at N=10 | `agent_net` §11.3; `two-jobs` |
| **Cost** | matching ≈ O(\|R\|·\|S\|); experts add R, and the interaction adds S. This is where a toy "scales" and then does not | `patterns` §6 (ceiling 4) |
| **Vocabulary stabilization** | every expert brings terms; the MDL optimum and hard version-pinning; a redefined term silently invalidates every learned weight | `patterns` §3.3, §6; `grounding` §5; D49 |
| **Coverage** | every agent-eligible operation must be proposed, by the built-in or a registered proposer | `agent_net` §2 |
| **Trust composition** | composing third-party experts composes their code trust (D37) and their right to write wants | D37; `intent` §5 |
| **Liveness** | does the fair driver still terminate; does a stop win; does one veto deadlock | `orchestration` §5; D21 |

The first row is the one to watch. With the new *State the constraint, share the filter* pattern
(`patterns.md` §2) each expert can *bring its own* invariant as a slot, and the question becomes
whether N invariants **compose** (each drops only its own violations) or **multiply** (their
conjunction empties the support, or their ordering matters).

## 4. The stress ladder

The repo's method is to build the smallest probe that *forces the next mechanism*. Ratchet one axis at
a time:

| Rung | Ratchet | What it forces |
|---|---|---|
| 0 *(have)* | 2 intentions, 1 resource (`two-jobs`) | — |
| 1 | **N experts, one artifact, one global invariant nobody owns** | the interaction term becomes observable |
| 2 | **contention** — M consumers, fewer resources, competing wants | Phase 2 negotiation, for real |
| 3 | **composability** — experts as third-party packs added at runtime, none editing another | wrap-not-amend at scale; vocabulary stabilization |
| 4 | **heterogeneity** — an LLM expert (`slm.md`) beside deterministic ones; a code expert (D37) | the proposer/rescorer adapter |
| 5 | **a broken or adversarial expert** | veto totality; whether one bad expert breaks the assembly |

Rung 1 is the one that must come next: it is the cheapest way to make the interaction term non-zero,
and it needs no new engine mechanism — only a fixture with an unowned invariant.

## 5. Metrics — dual to the rungs

The frame is `patterns.md` §6: **E ≈ G × S**. Measure the *product*, not "did it finish".

- **G (generativity)** — `dream` (`agent_net` §8): distinct reachable/solvable trajectories per rule.
- **S (selectability)** — replay agreement (`learn_recovery.py`, D51): how cheaply the net steers to
  the desired subset. G×S across rungs *is* the scaling curve.
- **Interaction rate** — the number that should stay **flat** as N grows:
  - ticks where a veto fired;
  - ticks where two experts' operations were both applicable and the pick was *not* forced by the
    state (an unforced choice);
  - states no expert "intended" — a legal-but-unwanted result.
- **Negotiation quality** — the allocation against a known-good policy (`learn_recovery`'s `P_real`),
  with a `P_random` control (D51's negative-control discipline).
- **Cost** — tick time and support size as N grows.
- **Liveness** — termination by empty support or a winning stop.

**The negative control that falsifies the thesis:** N experts versus **one monolith** doing the same
task. If N experts does not win on *authoring cost* (the M+N saving) without collapsing S, then
"experts cooperating" was decentralization, not composition. This is `grounding.md` §5's two-app rule,
sharpened into a comparison.

## 6. Two fixtures, and they stress different halves

Complexity comes in two kinds, and they load opposite ends of the control layer. Build both.

**`deck` — artifact judgement (the thin/ask half).** Experts: `narrative` (outline), `layout`
(template, placement), `charts` (data → a chart), `words` (fit a length budget), and an **`editor`**
whose vetoes *are* the global constraints (slide count ≤ budget, one idea per slide, text fits the
box, theme consistent). Contention: one slide, edited by several experts. Coupling: a `words` edit
overflows the layout → the editor's veto. Coherence is a *judgement*, so this half is mostly
**elicitation** (`intent.md` §9's *soft* tier). It is also the genuinely differently-shaped app the
handoff keeps asking for: a non-ordinal choice, an iteration, a message deliverable.

**`refactor` — artifact invariants (the fat/veto half).** Experts: `rename`, `extract`, `layering`,
`tests`, `docs`. The global invariant is **`arch-check`'s layering plus the test suite as hard
filters** — which already exist as operations and findings. Caveat (`code_manipulation.md`):
operations *reason about* code and *propose*; the effect is the tool boundary (D10). So the shared
artifact is a projected view plus a proposed diff, and "the build is green" is a **derived** fact
(D38) that the veto reads.

Coding hands you hard checks; a deck hands you judgements. Together they exercise *both* slot tiers
(`patterns.md` §2, *One slot, two tiers*).

## 7. The decision it forces

Rungs 1–2 make **Phase 2 negotiation** necessary — the orphaned item (`agent_net` §11.3; handoff:
"probed, not solved"). Concretely:

- **A per-agent weight** — naturally a want kind (`intent.md`): a source's wants mix by a weight, so
  an expert's urgency is *data*, not a tie-break.
- **Cross-operation arbitration** — beyond summed scores, since `two-jobs` showed a summed score
  cannot express "serve A's frame before B's" when both are the same operation.
- **The interaction audit** — the interaction-rate metric (§5) is what tells an author *when* to add
  a veto, so the selective axis grows deliberately rather than reactively.

That is the point of the stress test: not to admire the system, but to make the next mechanism
required.

## 8. Can this be proven?

The claim worth testing is not *"blackboards are always simpler"* — that is false — but a
**separation in a defined measure, over a defined family, under a named precondition.** Fix all three
or the proof is rhetoric.

- **The measure.** Not correctness, not speed. **Description length** (what must be written) and
  **change amplification** (how many places one new requirement touches) — Ousterhout's complexity,
  and the currency of [`patterns.md`](patterns.md) §1/§6.
- **The family.** Situations *M*, actions *N*, coupling density *ρ*. Every claim is per family;
  "regular software" is too broad to compare against.
- **The precondition.** The interaction term must be **nameable** ([`patterns.md`](patterns.md) §3.2,
  §6 ceiling 2). Without it there is no separation — complexity moves, it does not shrink.

What **cannot** be proven, and should be said first: that it is *faster* (it is slower — authoring
bought with compute, [`patterns.md`](patterns.md) §6 ceiling 4); that it helps a one-off serial script
(it does not); that it **abolishes** complexity (it **relocates** it, from control flow to
interaction). The proven claim is narrower and stronger: *under the regime, the description is
exponentially more generative per bit, and the change cost per feature is additive where a workflow's
is multiplicative.*

### The call-graph lemma

The difference is not branches-versus-declarations; it is the **call graph**.

- A **workflow** composes by **explicit invocation**. Its unit is the function, and reuse means
  *naming the call site* everywhere the behaviour composes. The couplings the author hand-wires are
  edges — call graph or control flow — and for a dense composition of *M* situations and *N* actions
  that is **Θ(ρ·M·N)** edges written down (D34's "don't compute cross products", as an identity).
- A **blackboard** has **no call graph**. Operations cannot call operations; the engine is the only
  caller (README). The only edge is **data flow through the sheet**, and the couplings are *matched*
  at run time from the shared vocabulary. The description is **Θ(M + N)** plus a fixed engine.

This is what makes it *structural*, rather than "good programmers factor too". A good programmer can
factor — and does, by writing a table plus a dispatcher — but then they have **hand-rolled a
blackboard**, and nothing *enforces* it: a helper bypasses the table, a global couples, a call site
sneaks the product back in. Here the factorization is **in the grammar** (a rule is local, precondition
+ delta) and **in the data** (a situation is a triple, so a new case is a state edit, not a
control-flow edit).

Per feature, the arithmetic a twin can measure:

| Add … | A workflow touches | A blackboard touches |
|---|---|---|
| a **situation** *f* | every behaviour that differs under *f*: ρ·N sites | one predicate + the rules that read *f* |
| an **action** *a* | every situation where *a* matters: M sites | one operation (precondition + delta) |
| an **expert** | the base's call sites | a new pack; nothing amended ([`patterns.md`](patterns.md) §5) |

And generativity is the same identity inverted: **G ≈ L·log₂b / D** ([`patterns.md`](patterns.md) §6)
— rules are linear in *D*, behaviour is exponential in time, so per bit the blackboard generates
exponentially more trajectories. *That* is the theorem, in the repo's own currency.

### The update loop is the same theorem

The game analogy is exact:

| Game | LoopingRules |
|---|---|
| the update loop — `for entity: for system: system.update(entity)` | the tick — propose → select → apply |
| entities / components (data) | the sheet (triples) |
| systems (local, uniform) | operations |
| collision, resolution order, physics | the net + vetoes + liveness |

A game written as a state machine enumerates (state × event) = M·N; the update loop is M+N. An entire
industry computes this way for its hardest real-time coordination problems — existence proof at scale,
not a toy. But the analogy also predicts the **cost**: games are forced to build dedicated machinery
for *emergent interaction* (collision, resolution order, physics) — the same wall the expert-system era
hit (production systems: fine for *spec*, and the complexity reappeared as conflict resolution). So the
analogy is evidence for the win *and* for its terms.

### Conservation of complexity

The M+N bet does not delete the cross-product; it **relocates** it from the call graph to the
interaction layer, where it is (i) *sparse* if couplings are sparse, (ii) *nameable* by shapes, vetoes
and slots, and (iii) *shared* across cases. The proof obligation is therefore not "is it smaller" but
**"is the relocation strict in a regime"** — not merely a move. That is the falsifiable form.

### The experiment: a paired twin

The analytic separation is an existence result. To make it empirical:

1. **Two implementations** of one task family: T1 in LoopingRules, T2 in plain Python — with **one
   oracle** for equivalence (T1: `lr check` findings; T2: the matching unit tests).
2. **A scripted sequence of K feature requests** — add a situation, a constraint, a case, an expert —
   applied to *both* twins.
3. **Measure change amplification** per request: files/lines touched, definitions edited, existing
   behaviour shifted, coupling count. Plot cumulative cost against feature count.
4. **The claim, as a slope:** T1's per-feature cost stays ≈ flat; T2's grows with the *existing*
   feature count. Flat versus rising is the result.
5. **Controls that make it non-vacuous** (D51's discipline): a **serial twin** (slopes comparable —
   the boundary), a **dense-coupling twin** (T1's advantage collapses toward the interaction term),
   the **monolith** (the M+N saving must survive N experts), and **transfer** (a request on a new
   domain — T1 reused unchanged, T2 rewritten).

Buildable as `engine/benchmarks/paired_twin.py`; it instruments the very numbers §5 names (G, S) plus
amplification, and it is the empirical companion to the stress ladder (§4).

### Result (2026-12-27) — the twin at scale (a first slice)

`bench_paired_twin.py` runs over any tree of `.py`; run here on the venv's `site-packages` —
**3979 real modules, 64 packages** (the "large set of Python repositories"):

- **the funnel's coverage is a closed, dense set.** 101 distinct AST kinds cover **100%** of the
  modules (66 / 82 / 91 kinds clear 50% / 90% / 99%), and only **2 kinds** appear in ≤2 modules — the
  long tail is negligible. So *"cover more, with an ever-shrinking residual"* **converges**: the
  code-side vocabulary is enumerable and small ([`vocabulary_delta.md`](vocabulary_delta.md) §2,
  now measured on 3979 modules).
- **the twin is fair** — T1 (declarative SPARQL) and T2 (Python) find the **same** modules on every
  check (the oracle holds).
- **checks transfer** — a generic check fires in **~24 of 64 packages**; written once, not bespoke.
- **the unparseable residual is 0** — every module parsed; "doesn't fit" is rare in modern Python.

What it does *not* yet show (the next slice): a **goal** (architecture / layering) needs **per-repo
knowledge** — *which* module is the repository layer — so *its* residual is expected to be **bespoke**
unless the *shape* is shared. That is exactly the question
[`shape_surface.md`](shape_surface.md) asks: **generic checks are `k + m`; a goal's knowledge is the
rent** (the adapter/hub of §2).

### What would kill the thesis

- the twin's slopes are **parallel** — no separation;
- T1's advantage **vanishes** as couplings densify while the interaction term stays nameable — the
  relocation was a move, not a win;
- the **monolith** matches N experts — cooperation was decentralization;
- a **serial twin** where T1 is *worse* — there is no regime.

## 9. Why this beats a language model at context

A language model's context is a **finite window**, and attention dilutes as it fills: the same
computation on every token, with a hard cut. This engine treats the **state as the context**, and the
state is **external, durable and unbounded** — the sheet and its knowledge are triples, persisted and
queryable, and a tick reads only the **slice it needs**: an operation sees the bindings its `lr:where`
matches, a controller the state it names, a proposer only its declared `lr:reads` (D37). Nothing has
to be *held*; it only has to be *found* (D33's read sets).

Stated fairly:

- **"Infinite" context.** The working set grows with the domain without a window to overflow — a
  million triples is a bigger store, not a longer prompt. What a decision reads stays small because it
  is **selected by the query**, not stuffed in.
- **The memory is the artifact.** The context is not reconstructed (or hallucinated) each step: it is
  the same triples every reader agrees on, so a decision is reproducible and reviewable (D52).
- **But it is not the same ability, and not free.** The engine is superior at *(1) holding and
  selecting a large, exact context* and *(2) composing local, checkable decisions over it*. It does
  not *understand* prose, generalize from few examples, or fill a gap by judgement — which is exactly
  what [`slm.md`](slm.md) fits a language model to do: **English → SPO**, and **knowledge
  acquisition**. The picture is not "instead of" but **a model that writes into a substrate that does
  not forget**.

> **The engine's context is unbounded but exact; a model's context is bounded but flexible.** Put the
> model at the boundary (NL → triples, [`slm.md`](slm.md) §2) and let the substrate hold the
> unbounded, exact state the model cannot.

## 10. Open questions

1. **Does the interaction compose or multiply?** The load-bearing one. Can N experts' invariants be
   authored so their conjunction stays sound and total (`patterns.md` §2), or does each new expert
   shrink the support until nothing is applicable?
2. **Which rung-1 fixture?** `deck` (asks, judgement) or `refactor` (vetoes, invariants) — or a
   deliberately thin hybrid that has one of each.
3. **Expert = pack, proposer, or both?** A pack can carry a proposer and a controller; is an "expert"
   a unit of *authorship* (a pack) or of *decision* (a node in the net)? The two need not coincide.
4. **Negotiation's representation.** Per-agent weight as a want (`intent.md`) — or a separate
   mechanism? This decides whether Phase 2 is *inside* the intent-as-data frame or beside it.
5. **The monolith control, made fair.** What is the matched monolith — one operation set, or one
   controller? Without a fair control, "N experts wins" is unfalsifiable.
6. **The interaction audit's definition.** Which of the three signals (veto, unforced pick,
   unintended state) is the leading indicator, and what must the engine record to see it
   (`agent_net` §7's attention capture is the same problem).
7. **Trust composition.** When third-party experts stack, what does the user approve — each expert's
   code (D37) and its want-writing rights (`intent` §5) — and how are conflicts surfaced?
8. **The regime's boundary.** At what coupling density *ρ* does the interaction term overtake the M+N
   saving — the point where the paired twin's two slopes (§8) cross?
9. **A fair twin.** Who authors the Python twin without bias toward the blackboard, and what counts as
   "the same task family" for the comparison — one operation set, or one controller?
