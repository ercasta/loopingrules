# The policy engine

> **Design note** — discussion, not a decision. A **living document**.

*Started 2026-12-26, working from [`recap_and_layers.md`](recap_and_layers.md). Read it with
[`agent_net.md`](agent_net.md) (proposers/rescorers, wants, the learning story),
[`experts.md`](experts.md) (the router), [`patterns.md`](patterns.md) (rescoring, the M+N bet, MDL,
*one slot two tiers*), [`intent.md`](intent.md), [`grounding.md`](grounding.md),
[`orchestration.md`](orchestration.md) and [`vocabulary_learning.md`](vocabulary_learning.md), and the
marker note [`multi_tick_utility_via_opaque_markers.md`](multi_tick_utility_via_opaque_markers.md).*

**How we use it.** We add to **Considerations** as we talk; whatever settles moves to **Decisions**
(kept provisional until ratified); whatever stays unresolved lives under **Open points**. Rationale
is recorded next to the decision it supports, so we can re-open a call by arguing with its reason,
not re-litigating it from scratch.

The engine executes one thing: a **scored decision** over (context, candidate). This note is about
the *representation* of that decision — how it is written, composed, grown, learned and explained —
not the runtime, which stays fixed (support → hard filters → score → commit).

---

## 1. Considerations

### 1.1 The frame
- **Policy is the decision layer.** Its rules are **always data**; *authored* (a recipe),
  *elicited* (an ask/want) and *learned* (a fit) are its three **sources**, composed by the ladder
  `specified → default → ask → stop`. (Refines the recap's "assumed to be learned": learning is one
  source, not the layer's nature.)
- **Rules as data ≠ rules as triples.** The load-bearing requirement is the *qualities*
  (explainable, learnable, composable, growable, Markov, total); an **RDF-triples encoding is a
  nice-to-have** — it buys homoiconicity (uniform treatment, sharing, packs) — adopted only where it
  does not compromise another quality. "Rules in the sheet" is a convenience, not a foundation.
- **Markov, no hidden state** (recap): anything a decision conditions on is a triple. The engine may
  *serve* deterministic read-only facts (tick, journal position, momentum) but the policy holds
  nothing.
- **No silver bullet.** The technique varies with the problem and the data; the **representation**
  does not. Every technique must compile to it, or run as an adapter (`agent_net.md` §1) *outside*
  the explainable core.

### 1.2 Leaves and combiners
- **Leaf-ness is a role, not a primitive.** A *leaf* is **a named pattern used as a feature**;
  nothing stops a leaf from being a composition of other leaves. Leaves therefore grow themselves.
- What is primitive is only the **bottom** (triples over the shared vocabulary) and the **top**
  (a fixed algebra). Everything between is composition.
- There are **two composition algebras**, and growth in each yields a different kind of object:
  - **Structural** — join, union, difference (`not exists`), projection (∃ / generalization),
    aggregation. *Grows a leaf.*
  - **Soft** — weight, sum, mix, gate, threshold. *Grows a combiner (a scorer)*.
- **Composition is relational, not boolean.** Two patterns compose by *sharing ports* (variables):
  "distance to the wall" ⋈ "greater than threshold" share the distance. A pattern therefore has a
  **signature** (its free variables and their declared types — `patterns.md` *name the interface*,
  D33/D57), and a mismatched join is a lint.
- **Relative relationships are a composition shape**, not a new mechanism:
  `join(A, B) ∧ compare(value(A), value(B))`. This is where the recap's "relative relationships"
  live.
- The **cross-constructors** join the two algebras; the load-bearing one is the **gate**,
  `gate(P, S)` — pattern `P` guards score `S`. Most real rules are conditional, so most growth is
  *add a conjunct to a gate's condition* (refine) or *add a disjunct* (broaden).

### 1.3 Growth
- **One uniform growth operation: lift a recurring sub-structure to a name** (DreamCoder's
  abstraction; `patterns.md` §6's *extract*). Applied at three levels:
  1. a recurring triple-group → a **named leaf**;
  2. a recurring leaf-composition → a **named leaf** (a bigger leaf);
  3. a recurring scorer-subtree → a **named scorer** (a macro over the fixed algebra).
- **Growth and explanation are the same tree.** A decision is explained by the derivation tree of
  fired leaves; a refactor is that tree with one node folded into a name (`grounding.md` §1: "a skip
  is a compiled macro").
- **"From scratch" = a composition of known atoms** — a conjunction nobody wrote before. It is the
  *same search* as growth-by-combination, at a different depth (a depth-1 composition *is* "from
  scratch" relative to the leaves you had). It is **in scope**.
- **A genuinely new atom** (a predicate/dimension nobody declared) is a *different* problem — the
  vocabulary bias floor (`patterns.md` §6; Fodor) — and is **out of scope** here
  (→ [`vocabulary_learning.md`](vocabulary_learning.md)).

### 1.4 Time and order
- **Time and order are a pack.** They have their own **vocabulary** and are expressed as **RDF
  triples** — **no engine magic**. Reifying order (what happened before what) is data the pack
  writes, read like any other term.
- Consequence: **sequential / temporal compositions become expressible** as ordinary structural
  patterns over that vocabulary. The pattern algebra needs no time operator of its own.

### 1.5 Learning and cost
- **Two searches, one objective.** *Structure* discovery (ILP, anti-unification, DreamCoder
  abstraction) and *weight* fitting (LTR, bandits, Bradley-Terry / RankNet, D51's conditional logit)
  co-optimize the same tree against `fit(traces) + λ·|tree|`. Without the complexity term the
  structure search overfits.
- **The search is bounded by MDL + recurrence, not by a type system.** Admit a composite only when
  it recurs and pays rent (two-domain rule, projectible atom). Growth is *evidence-driven*.
- **A leaf declares its cost** (D33 read sets), so the engine orders cheap-first and evaluates
  lazily (`agent_net.md` §4) with the router pruning. Cost here is **computational** (§1.8) — not the
  domain's money/time (which, confusingly, also appears in §1.7's train example).

### 1.6 Prior art — policy engines we could borrow from
Several mature families are genuine starting points; none is a drop-in, and the gap is common: they
are **permission** engines (may/may-not) where we need a **preference** engine (which, and how
much); they are **stateless functions** where we need a **Markov loop**; their rules are **code**
where ours are **declared, shareable rules**; and the ones that *learn* do not share a runtime with
the ones that *execute*.

- **Authorization engines** (OPA/Rego, XACML, Cedar, Casbin). Borrow: the **decision/enforcement
  split** (PDP/PEP ≈ our *engine-is-sole-writer / policy-only-scores*); **combining algorithms**
  (XACML deny-overrides, first-applicable, only-one-applicable ≈ veto / prune-by-ordering);
  **explanation traces** (Cedar's "why each decision came out as it did", OPA decision logs and
  `explain`); and **analyzability *by restriction*** — Cedar deliberately limits its language to be
  verifiable, precedent for our fixed algebra. Lack: binary decisions, not scores; no learning; not a
  state loop; rules are opaque code, not declared packs; no shared vocabulary.
- **Production rule systems** (CLIPS/Jess/Drools, RETE; DMN). Borrow: RETE / incremental matching;
  the **conflict-resolution strategy** taxonomy (salience, LEX/MEA) and **DMN hit policies**
  (first/priority/collect/…) ≈ a fixed *agenda algebra* over rules. Lack: an opaque agenda; no
  learning; no Markov state; code rules.
- **Logic programming, ASP, and defeasible/preference** (clingo, LPODs, asprin, defeasible logic).
  Borrow: rules as declarative **data**; **preference over rules** (ordered disjunction, asprin);
  **defeasible superiority** ("A beats B") — an elegant **total, non-deadlocking** arbitration and a
  natural home for *relative relationships*. Lack: ordinal, not graded; no runtime scoring loop;
  usually not incremental; no packs.
- **Learned rules and weighted logic** (ILASP, Aleph/Progol/RIPPER/FOIL; Markov Logic Networks,
  ProbLog). Borrow: the **structure search** itself — ILASP learns answer-set programs including
  *weak constraints* (= preferences), and "transparent alignment" ILP learns **policy rules a human
  can read and verify**; MLNs are **learned weights over logical formulas** = our scored patterns.
  Lack: learns a *program*, not a scored circuit; no runtime/tick; no packs; output must *compile
  into* our language.
- **Game AI** (Utility AI; Behavior Trees; HTN/GOAP). Borrow: **Utility AI is the closest runtime
  analogue** — score each candidate action in the current context, over named reusable
  **considerations** (each a scorer, with a curve), combined by a fixed algebra (product / weighted
  sum) plus weights; **Behavior Trees** give the fixed combinator algebra (selector ≈ prune,
  decorator ≈ gate). Lack: the context is a bag of numbers, not a KG; authored, not learned; no
  packs, no engine-as-only-writer. *(Utility AI is a technique, not a product: the literature is free,
  only a specific implementation carries a license, and we borrow the shape.)*
- **Cognitive architectures and BDI agents** (SOAR, ACT-R; AgentSpeak/Jason). Borrow: **SOAR's
  chunking** = our uniform growth move (lift a recurring sub-structure into a new rule); **ACT-R's
  utility learning** = our weight fitting — the two halves, from cogsci, matching the recap's
  local-learning analogy; **BDI's plans-as-data with a context condition and an intention stack** =
  recipes + patterns + options, with a long tradition of explainable agent behaviour. Lack:
  monolithic and not triple-based; no shared vocabulary; no scorer algebra.

The synthesis — permission→preference, stateless→Markov, code→**declared, shareable packs**,
authored→**learned**, analyzable-**by-restriction** — is what none of them has together. (Note: 2026
industry "policy engines for agents", e.g. Cedar in agent runtimes, are **authorization** — what an
agent *may* do — not **decision** — how it *decides*. That is the space this note occupies.)

### 1.7 A candidate foundation: Utility AI (reading companion)
*Draft — a reading guide for studying Utility AI; prune or promote after.*

Reduced to essentials: each tick, score **every candidate action** by a **combination** (product /
weighted sum / geometric mean / min / max) of its **considerations** — each a context **input** passed
through a **response curve** (a unary map to 0..1) — times an action **weight**; pick the max. Four
parts, and nothing else: **action**, **consideration** (input + curve), **combination**, **weight**.

| Utility AI | here |
|---|---|
| action | candidate (operation + bindings) |
| consideration | leaf: a derived feature + a response curve |
| response curve | a unary map `value → [0,1]`, readable / plottable |
| precondition consideration (step curve, multiplied) | `gate(P, S)` |
| combination | the **soft algebra** (a candidate answer to Open point 4) |
| action weight | a weight combiner |
| argmax (+ noise) | engine selection + our exploration floor |

So Utility AI **is** our leaf/combiner split, opinionated: it fixes the soft algebra and adds a
**curve** to every leaf. Its **inputs** — features derived from the sheet — are the one thing it
assumes and we must supply.

**Learnability.** The power is that this is a *low-dimensional, structured* class, hence
sample-efficient and explainable:
1. **weights** — fit from `(context → choice)` traces (conditional logit / Bradley-Terry / LTR; D51);
2. **curves** — a few control points each; fit them; stays readable; non-monotone "just-right" allowed;
3. **combination operator** — chosen per action from the fixed set (a tiny search);
4. **considerations + input features** — the structural search (ILP / DreamCoder; Open points 1–2),
   *smaller* than a general circuit because leaf shape and operator set are fixed.

Signal: **traces** (ranking labels), **judges** (dense reward — "too high / too low" *is* a curve's
local gradient), **dream** (cheap trajectories + controls). Loop: wake → sleep (fit) → dream.

**Not provided (our additions).** Inputs derived from the KG; multi-tick **options** → markers;
multi-expert composition → router + per-agent weight + vetoes; global **totality** (a veto is a
*filter*, not one more consideration); and **cost** — it scores *all* candidates fully, so it runs
*inside* our ordering / lazy selection: it is the **scoring**, not the **selection control** (cf. P1).

### 1.8 Computational cost — complete support, lazy scoring
*"Cost" here is **computational**, not the domain's money/time (§1.7's train example has both).*

Scoring *all* candidates is the naive reading, and it is **not** the design. What the engine needs is
the **argmax**, not the full score vector — and the argmax can be found without materialising or
scoring the whole support, provided two things hold:
- **Support completeness** (`agent_net.md` §2) — the winner *is* in the support (an authorial duty, a
  lint);
- **a sound order** over it.

The levers, roughly strongest first:

- **Two-level factorization (D34).** Score *operations* cheaply by the context and order them; score
  *candidates* only within the leading operation. Cost drops from O(all candidates) to
  O(operations) + O(the winner's candidates).
- **Prune by ordering + lazy expansion + early stop** (`agent_net.md` §4). Walk the order and
  **generate/validate candidates lazily**, per operation, stopping at the first valid winner — *not
  spawning all applications*. The **support** is complete; the **expansion** is lazy.
- **The bound requirement (load-bearing).** Early stop is *exact* when the policy is **two-level by
  design**; for a **flat, candidate-level** score it is sound only if the order is an **admissible
  upper bound** on the score (branch-and-bound). **Soft truncation is unsound** — the winner may be
  below the cut (`agent_net.md` §4) — so "aggressive pruning" *must be a bound*, never top-k by a
  proxy.
- **Incremental matching (RETE / DBSP).** A tick changes the state by a *delta*; recompute only the
  affected matches and scores — the across-tick attack on O(|R|·|S|) (`patterns.md` §6, ceiling 4).
- **Filters early, rank late** (`agent_net.md` §4; D34). SHACL, guards and vetoes drop candidates
  before any scoring.
- **Declared cost orders the work (D33).** Cheap gates expand/score first; a false cheap gate prunes
  the rest.
- **Leaf sharing and batching.** A *named* leaf (§1.7) is evaluated once and reused across every
  candidate that needs it (compute `price(T)` once for all candidates over `T`), and can be evaluated
  as one batch query returning all values. Per-action considerations give this up; shared leaves keep
  it.
- **The hand-raise router** (`experts.md`) prunes whole subtrees by a cheap trigger that
  *over-approximates* the operations' preconditions.
- **Author in bounds.** Preconditions are baked into `lr:where` (recap), and a name ranges over a
  **declared finite set** (D33/D57) — an operation that matches everything is the *free-floating
  operation* antipattern, and the real source of the explosion.

**Utility AI's flat model is O(all candidates)** — which is precisely why it is the *scoring*, not the
*selection control*: on a large graph it must run *inside* our order / lazy / bound machinery to be
affordable.

**Measure before optimising.** Support size and tick time as N grows are the metrics
(`expert_cooperation.md` §5; the stress ladder and the paired twin) — decide whether two-level + lazy
+ bound suffices, or RETE/DBSP is needed from the start, from a measurement rather than a guess.

### 1.9 Multi-tick reasoning via markers
*From [`multi_tick_utility_via_opaque_markers.md`](multi_tick_utility_via_opaque_markers.md): instead
of choosing among all applications each tick, the policy may walk a **marker** — a learned, opaque
triple deposited/retracted on entities — so the decision **unfolds over ticks**.*

- **It answers the recap's own question** — "how can the policy deposit markers to drive multi-tick
  behaviour while staying Markov?" A marker is a triple, so the state stays the whole context; there
  is no hidden state (P7, no engine magic — cf. *time as a pack*).
- **Markers are options / temporal abstraction.** Trading per-tick *breadth* for multi-tick *depth* is
  hierarchical RL's options; one hard flat choice becomes a hierarchy of simpler ones.
- **They prune by activation.** A consideration/operation that reads marker M is eligible only while M
  is present → cheap activation gates (the hand-raise idea, `experts.md`); mark/unmark is a *delta*
  RETE can exploit (§1.8).
- **They factor the decision (M+N).** A shared marker is the *learned* analogue of `agent_net.md` §6's
  shared intermediate (the reason/preference): `context → choice` splits into `context → marker` plus
  `marker + candidates → choice`.
- **Opaque is a stage, not a nature.** A marker is born opaque and should **graduate to a named,
  defined leaf** when it recurs (lift-to-name, §1.3). Test: a marker is trustworthy iff an authored
  pattern can *re-derive* it; if nothing predicts it, it is memorisation, not abstraction.
- **Grow for calibration locality — not for cost, not for reuse.** The driver for a new marker is to
  carve a **nameable region of the trajectory whose considerations can be calibrated (and personalised)
  in isolation**. A flat scorer makes every consideration compete with every other — the pairwise
  cross-product, `experts.md` §3's *why tuning shrinks*; a marker **bounds the co-calibrated set**, so
  tuning under one marker cannot perturb another, and a shared pack's *values* can be overridden per
  scope (*share the language, not the values*, `patterns.md` §2). Cost/pruning and temporal staging
  (§1.8, options) are **byproducts**, not the driver.
- **The guardrail is recurrence, not compression.** Because the driver is locality, a marker may *add*
  description length to *buy* conditioning — so the objective is `fit + λ·|tree| + μ·interference`, and
  the anti-overfit rule is recurrence: delete markers that don't recur or don't predict (a "unique"
  marker is rote memorisation).
- **The trade, named.** The flat decision is *relocated, not removed* (mark ops are themselves an
  action space, bounded by few markers and declared classes, D33/D57); and because a mark's value is
  realised *later*, learning becomes **temporal** (delayed credit) — which is why **judges** and the
  **dream** (§1.7) stop being optional.
- **Open:** marker **lifecycle** (marks as occasions, D45; the loop-breaker, `orchestration.md` §5; a
  short-term-memory decay); and, when markers sit on *shared* entities, they also become multi-agent
  **coordination** (stigmergy) — good, but reopens negotiation/trust (`expert_cooperation.md`).

---

## 2. Rationales

- **Fixed algebra, learned program.** Keeping the combiner set fixed (sum/weight/gate/mix/threshold)
  keeps scores explainable and the search tractable; the *repertoire* of named combiners still grows
  as macros over that fixed base. Growing the algebra itself would reintroduce opacity and the bias
  floor, and would stop the tree from being the search target. (`patterns.md` *bias is data,
  capability is code*.)
- **Relational composition.** Joining on declared ports is what makes *relative relationships*
  expressible and explainable, and what prevents the *loose signature* antipattern. Boolean-only
  composition would reduce "combining patterns" to string splicing — nothing to learn or explain.
- **MDL, not types, as the bound.** ILP's central disease is an unbounded composition space; the
  only bound we trust is compression (recurrence + description-length saving), which is also what
  justifies an abstraction (DreamCoder's reuse). This keeps *no silver bullet* honest: the signal
  varies, the target does not. (This bounds the *structure* search; **calibration locality** is a
  separate, sometimes-competing axis for **markers** — §1.9, Open point 13.)
- **Growth = explanation.** Making lift-to-name the single growth move means the refactor and the
  trace are the same object — a derivation tree — so explainability is not a separate feature we
  bolt on.
- **Markers are calibration scopes.** The point of a marker is to make a region of the trajectory
  *separately calibratable and separately personalisable*: it bounds the considerations that must be
  co-tuned (killing the pairwise cross-product) and gives a pack's user a place to override *values*
  without retuning the whole net. This is `experts.md` §3's *why tuning shrinks* applied at the
  **consideration** level, and *learned* rather than authored. The discipline it implies: **scope the
  considerations you want to calibrate independently; share only those that are genuinely
  context-free** — a shared, scope-coupled consideration re-couples the scopes.
- **Time as a pack.** Keeping time/order out of the engine keeps the engine thin and the semantics
  uniform: a temporal pattern is just a pattern over vocabulary someone authored and packs can
  share (like a hub, D56). "No engine magic" is the same rule as *conditions are operations* — we
  don't invent a language when a pack will do.
- **Policy rules are always *declared artifacts*.** This is what lets authored, elicited and learned
  rules compose, be pinned (D49), wrapped-not-amended (`patterns.md` §5) and replayed (D52) — and
  what makes the three *sources* interchangeable. **RDF triples are one convenient encoding, not the
  requirement**; homoiconicity is a bonus to spend, not a foundation to defend.
- **Engineering lineage, academic analysis.** The architecture is taken from the tradition that
  actually runs — the update loop, ECS, the blackboard — because it *evolves* (local, additive
  change) and is *observable*; the academy is used for **analysis, not as the runtime**: it names the
  ceilings (Fodor's bias floor, semantic interaction, undecidability, MDL — `patterns.md` §6,
  `expert_cooperation.md` §8) and supplies soundness where it pays (SHACL validity, lints). What
  failed was the *formalist* branch (closed ontologies; a system that must stay globally consistent
  to stay proven), not the *architectural* one — the blackboard itself is academic (Hearsay-II).
  **Rigidity, not formality, is the antipattern.**

---

## 3. Decisions (provisional — not yet ratified)

- **P1.** A policy is a **scored circuit over named patterns**. The engine owns *support*, *hard
  filters* and *commit*; policy **only scores** (D49's *rescore-only*, stated positively).
- **P2.** **Two composition algebras** — structural (leaf) and soft (combiner) — with a small set of
  **cross-constructors**, the primary one being the **gate**.
- **P3.** **Leaves are composite; leaf-ness is a role.** A leaf is a named pattern used as a feature,
  and may itself be a composition.
- **P4.** **Growth is one operation** — lift a recurring sub-structure to a name — applied at the
  leaf, composite-leaf and scorer levels.
- **P5.** **The algebra is fixed; the repertoire of named combiners grows** as macros over it.
- **P6.** **Composition is a join on declared ports** (patterns carry signatures).
- **P7.** **Time and order are a pack** — vocabulary + RDF triples, no engine feature.
- **P8.** **"From scratch" means a composition of known atoms** (in scope); a **new atom** is
  vocabulary learning (out of scope).
- **P9.** **Rules-as-triples is a nice-to-have, not load-bearing.** The requirement is *declared,
  shareable, pinnable, replayable* rules (the qualities of §1.1/P1); an RDF encoding is a convenience
  kept only where it doesn't compromise another quality.
- **P10.** **A marker's purpose is calibration locality.** Grow one to carve a region of the trajectory
  that is separately *calibratable* and *personalisable* — not to save compute and not for reuse. Cost,
  pruning and temporal staging are **byproducts**; recurrence is only the anti-overfit guardrail.

---

## 4. Open points

1. **Canonical form for pattern equivalence.** Two logically-equal compositions (join is
   associative; variable renaming) must be recognised as one, or MDL reuse never fires. Query
   containment is undecidable in general, so a canonical form is needed — the **same foundation the
   marker / state-equality problem needs**. Build once? Where?
2. **The v1 structural operator set.** Which of join / union / difference / projection / aggregation
   ship first, and what is the minimal closed set?
3. **The signature and typing system.** How ports are declared and typed (declared classes, D33/D57),
   and how a type-mismatched join is linted.
4. **The soft algebra's exact operator set.** Is `gate` the *only* cross-constructor, or do we need
   `feature(P) → value` too? What is closed and what is macro? (§1.7's Utility AI suggests
   {product, weighted-sum/mean, geometric-mean, min, max}, with the gate as a step-curve
   consideration.)
5. **The search, concretely.** The interface between structure search and weight fitting; how the two
   co-optimize; how λ is set; how reproducibility (D52) is kept across a learned structure.
6. **Mapping to today's mechanisms.** How this reframes / subsumes *wants* ([`intent.md`](intent.md)),
   controllers (D34), proposers/rescorers (`agent_net.md`) and the pool router (`experts.md` §3's
   *authored vs derived* partition).
7. **Judges and the dream loop.** The local-reward idea from the recap and dream-generated
   trajectories — a separate thread, pending.
8. **Runtime ordering.** How cost is attached to a leaf and how the engine orders/lazily evaluates
   with the router pruning.
9. **A starting point, if any.** Is the honest position "borrow shapes, build our own", or is one
   family worth adopting as a *seam* — Utility AI for the runtime, ILASP/MLN for the learner, Cedar
   for the analyzability? If adopted, it is an *adapter* (`agent_net.md` §1), never the core.
10. **Where the computational cost actually lands (§1.8).** Enumeration, scoring, or validation — which
    dominates in a real model? Does two-level + lazy + bound suffice, or is RETE/DBSP required from the
    start? Settle it by measuring support size and tick time as N grows, not by argument.
11. **The marker lifecycle and termination (§1.9).** When is a marker retracted — the recap's
    *what-to-forget*? Do mark/unmark become occasions (D45) and does the loop-breaker
    (`orchestration.md` §5) hold? Is there a short-term-memory decay, and who owns it?
12. **Learning the marker policy (§1.9).** It is temporal (delayed credit), so a one-step fit won't do.
    Stage it: **author markers first** (a "short-term memory" pack), validate multi-tick + pruning +
    trace, *then* learn mark/unmark with **judges + dream**. And when markers sit on *shared* entities,
    they become multi-agent coordination — what does that reopen (`expert_cooperation.md`)?
13. **The objective with calibration (§1.9).** Grow-for-locality means a marker may *increase*
    description length to *decrease* interference — so the learner's objective is more than MDL:
    `fit + λ·|tree| + μ·interference`. How is *interference* measured (parameter covariance? how often
    a change under one marker shifts a decision under another)? And when a consideration is genuinely
    global, does scoping still beat sharing it?
