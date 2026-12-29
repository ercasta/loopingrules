# The policy engine

> **Design note** — discussion, not a decision. A **living document**.

*Started 2026-12-26, working from [`recap_and_layers.md`](recap_and_layers.md). Read it with
[`agent_net.md`](agent_net.md) (proposers/rescorers, wants, the learning story),
[`experts.md`](experts.md) (the router), [`patterns.md`](patterns.md) (rescoring, the M+N bet, MDL,
*one slot two tiers*), [`intent.md`](intent.md), [`grounding.md`](grounding.md),
[`orchestration.md`](orchestration.md) and [`vocabulary_learning.md`](vocabulary_learning.md), and the
marker notes [`multi_tick_utility_via_opaque_markers.md`](multi_tick_utility_via_opaque_markers.md) and
[`markers_operations_cause_effect_maps.md`](markers_operations_cause_effect_maps.md).*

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
- **Growth and explanation are the same tree.** A decision is explained by the judge tree of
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

- **Judges can be per-feature.** A judge need not score a whole *trajectory*: it can judge an
  **individual feature** — is this leaf well-defined, is this dimension's value right — which
  *attributes* credit and **factorizes** the structure/weight search (§1.5). One end-to-end signal
  couples every leaf; per-feature judges decouple them, which is *why* dense judges are load-bearing
  (Open 7).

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

### 1.10 What hierarchical RL teaches (a marker is an option)
*A marker is the **soft, state-explicit** form of an **option** (Sutton–Precup–Singh). The field's
failure modes transfer almost directly; they are the valuable part.*

| Option (HRL) | Marker (here) |
|---|---|
| initiation set **I** | the marker's presence / its readers' gates |
| sub-policy **π** | the considerations **scoped** under the marker |
| termination **β** | the **unmark** op — the marker's lifetime (Open 11) |
| switching / deliberation cost | **inertia** (already: `experts.md` momentum) |
| option library / composition | markers as a **pack**; composition = grow |
| reward **features φ** vs **weights w** | **share the language (φ), not the values (w)** |

- **Discovery is the unsolved core** — HRL's defining struggle. Markers will **not** discover
  themselves → author-first (Open 12). Heuristic to borrow: **bottleneck / betweenness** subgoal
  discovery (Şimşek–Barto) — grow where good paths *pass through*, not where a count is high (Open 13).
- **Termination collapses or degenerates** — free, options either never end or end instantly; the
  **option-critic** fixes it with a **deliberation cost** on each termination. → mark/unmark needs a
  **toggle cost** (reuse inertia), or markers thrash (Open 11).
- **Two learned levels are non-stationary** → **two-timescale / alternating** updates, or freeze one
  level while fitting the other (Open 12).
- **Abstraction can be myopic** → a marker must be a **sufficient statistic** for its sub-decision —
  exactly the *re-derivability* test (§1.9).
- **Hierarchies are brittle / don't transfer** → this *is* the two-domain / MDL test; **transfer is the
  accept criterion**.
- **Hard commitment loses optimality** (HRL often hurts asymptotically) → our markers are **soft**
  (scorable), so the flat policy is the fallback — an advantage over canonical HRL.
- **Latent subgoals drift and are opaque** (FeUdal Networks) → the explainability risk of "opaque"
  markers, and the reason for the opaque → named graduation.
- **Shaping must be potential-based** (Ng–Harada–Russell) → **judges** should be potential-based
  (§1.7), or they silently change the objective.
- **Distribution mismatch** → train scoped rules on the states *under their marker* (cf. D50).

Two **positive** borrows: **hindsight relabelling (HER)** — relabel the marker actually reached as the
subgoal, for cheap data (Open 12); and **successor features / the option keyboard** —
`value = φ(s)·w`, **features transfer, weights personalize**, policies compose without retraining — the
formalization of *share the language, not the values* (P10) and of growth-by-composition (Open 13).

**Sober take:** hierarchy buys **exploration, transfer, sample efficiency**, can **cost asymptotic
optimality**, and its **discovery is unsolved** — our exact bet and our exact risk. Markers buy
**calibration locality + sample efficiency**, may cost optimality (**keep them soft**), and **will not
discover themselves** (**author-first**).

**Where a marker is *not* an option: the entity binding.** A marker is deposited *on a node*, so it
binds **(mode, operand)** — not just a mode. This is more than an option: an **option** is a
temporally-extended **action** (a sub-policy π_o + termination), while a **marker** is
temporally-extended **context** — state that *induces* a sub-policy via its scoped rules and **carries an
operand forward**. The operand makes it **(a)** an explicit, *symbolic* subgoal — goal-conditioned HRL
with a symbolic goal, not FuN's drifting latent (so it keeps the explainability FuN loses) — and **(b)**
a **committed partial decision**, i.e. the recap's *short-term memory*; its nearest kin are a
logic-programming **binding**, a **deictic focus**, or a degenerate `orchestration.md` **frame**.

**Why the binding is load-bearing (§1.11).** The per-tick space is ≈ `operations × bindings`, and the
combinatorics live in the *bindings* (an op over two entities has N² applications). *Mode*-scoping cuts
the **operation fan-out**; *operand*-scoping cuts the **binding fan-out** (N² → N). So **staging reduces
the per-tick space only because the interim state carries the operand** — a mode-only marker adds ticks
without cutting breadth, and the idea collapses. The entity binding is therefore **essential to the
joint claim**, not a nicety: it is *why* markers live on the blackboard rather than being a global
"phase" flag.

Consequences: a **cheap operand gate** (§1.8); a **thread** — readable "attended to X, then Y…", so an
*opaque mode* is still *partially* explainable, which shrinks §1.9's opacity risk; a richer **calibration
scope** (by entity *type*, personalisable per operand-type); the **coordination** substrate on *shared*
entities (stigmergy, §1.9); and it **pre-commits D34's second level** ("which operation on the marked
operand").

Refinements / risk: "entity" generalises to **referent** — a relation, pair or set (decisions are often
*between* entities: ordering, matching) — so a marker must attach to any node, reified relations
included; **marker identity now includes the operand** (Open 1 — same mode, different entity is a
different state); and the operand must be **releasable** or focus is over-committed (Open 11).

**Markers may be full SPOs — marking a *relationship*.** A unary mark (`entity, mode, payload`) binds one
operand; but decisions *between* entities (order A before B, match A to B, move A into B) need a
**pairwise referent**, which a unary mark cannot carry. So a marker may be a full **SPO** — the triple
*is* the marking relationship. The clean reading: **the marker's *predicate* names the mode; its
*subject* and *object* name the operand(s)** — a unary mark is the special case where the object is a
payload, a binary mark where the object is a second operand.

- **It strengthens the binding argument:** a unary marker cuts the fan-out `N² → N`; a **pairwise**
  marker fixes *both* operands → **`N² → O(1)`** — and it is what makes the **contention** cases
  expressible at all (`two-jobs`: two intentions over one resource is a relational decision).
- **Recognition lives in the predicate, not the arity.** What makes a triple a marker is that its
  **predicate is a marker-kind** — a reserved **marker vocabulary** (a pack, cf. P7) — kept distinct from
  domain facts and from shape violations (open-world, D4).
- **Beyond a pair: reify or repeat.** A *set* / *n-ary* referent is not a triple → **reify** a node for
  the relation (binary trees over lists, `code_manipulation.md`) or use several marks. The top of the
  ladder is a marker whose referent is a **matched binding set** — a pattern's bindings — carrying a whole
  matched context forward: **node → edge → binding-set**.
- **Identity is now (S, P, O)** (sharpens Open 1), and a pair-marker's lifetime ends when the pair's
  decision is made (Open 11).

### 1.11 Why markers earn their place — a joint claim
*Staging and calibration are the same mechanism seen from two sides; the marker's links are causal.*

**The chain.** A large operation-application space makes a *flat* scorer both **intractable** and
**hard to calibrate** → **staging** decomposes the choice over ticks → the **intermediate states of the
staged trajectory *are* the calibration scopes** (and, binding an operand, they cut the *binding*
fan-out — §1.10) → because a space that big can't be scoped by hand,
those scopes must be **discovered** → discovered scopes are **learned markers** (= option / subgoal
discovery).

- **Staging manufactures the scopes.** The mark's interim state *is* the partitioning key, so you do
  not stage for tractability *and separately* scope for calibration. One line: **a marker = scope
  discovery, motivated by calibration, implemented as staged state.**
- **Learning markers is the price of scale.** If the space were small you would scope it by hand (an
  authored gate, or the pool tree — `experts.md` §3); learning is the only way to scope when the
  scopes can't be enumerated up front.
- **The aspects it must *jointly* satisfy** (any single axis is under-powered): **(1)** tractability
  (§1.8, Open 10); **(2)** calibration locality (P10, Open 13); **(3)** learnability / discovery
  (Open 12); **(4)** transfer — the scopes recur across tasks/domains, else memorisation (§1.10);
  **(5)** explainability — opaque → named (§1.9); **(6)** personalization — scopes are the units of
  value-override (P10).
- **The condition:** the space must have **discoverable scope structure**. A genuinely flat space
  yields no recurring marker — the same two-domain wall. This *is* the domain-selection criterion.
- **Evaluation = an ablation ladder (D51 discipline), judged jointly:**
  `flat → authored-gate scoping → authored markers → learned markers`, with `P_random` / `P_hidden`
  controls. Each rung isolates one link (if authored-gate scoping already wins, staging is unneeded; if
  learned ≪ authored markers, discovery failed), but the **bundle** is what earns its place: the top
  rung must beat flat on **tractability *and* calibration**, and learned ≈ authored markers.
  *(Why the *imitation* rung is so cheap — the amortization argument — is in
  [`imitation_sample_efficiency.md`](imitation_sample_efficiency.md).)*

### 1.12 The action space includes *sensing* (don't mirror)
*Keeping the heavy materialization — the source, the world — **outside** the sheet is not only a
performance choice. It is what makes **sensing** a first-class move.*

- **Why.** If the sheet mirrored the source, the action space would be *manipulation only* and the agent
  would be **closed-world**. Keeping the world outside makes the agent **go look**, so the action space is
  four kinds of move: **sense** (a tool / FS / language server / test run → projects facts, a request →
  answer, *pull then push*); **reason** (mark/unmark); **mutate** (propose a change-request over the
  projection, applied in the tool — §1.8/mvp §9); **commit** (write out — the effectful boundary, D10).
- **It *tames* the tool/sensing boundary** — the coupling `patterns.md` §3.1 says "does not factor away".
  You do not factor it; you **schedule** it: sense on demand (pull), never eager mirror (push). The M×N
  sensing cost becomes an on-demand, policy-governed decision instead of a structural tax.
- **Consequences.** **Cost is first-class** (D33) — *whether it is worth looking* is scorable, which is
  `agent_net.md` §6's *active feature acquisition* pointed at tools. **A judge is a sensing action** —
  "run the tests" observes the world and projects a verdict — so *when to check* is a policy decision.
  **Provenance / replay / trust** are already there: a sensed fact is an *observation* (recorded inputs,
  D42), **recorded for replay** (D52, deterministic mode), and untrusted until approved (D37).
- **Freshness is a *failure mode*, not an invariant** (optimistic concurrency). Our change-log versions
  **our** edits; the **world** changes independently and **cannot be watched** — nobody, frontier agents
  included, knows a file moved until they touch it and it doesn't match. So *do not try to prevent it.*
  Every effectful step carries a **precondition** — the pre-image / recorded inputs its decision depended
  on (`orchestration.md` §3's idiom) — checked at **apply** (CAS). On mismatch the step is **refused**, the
  fact goes `lr:Stale`, and the recovery ladder (`specified → default → ask → stop`, D21) runs: the agent
  **re-senses and re-plans** (recovery is a move, §1.12). Because effects are gated, a stale belief yields
  a **refused step** (recoverable, a wasted tick), never a **wrong write** — which is why it is *not*
  load-bearing. Proactive re-sensing is a **policy option** (a sensing move), taken when the cost of being
  wrong is high — not an obligation. **Listed limitation, not an open problem** (cf. `experts.md`'s
  session-only router memory).
- **The rule:** **don't mirror; make the agent look.** The opposite of a context-window design — and what
  keeps the action space an *agent's*, not a function's.

### 1.13 Effects, dimensions and interference — the authored semantics
*From [`markers_operations_cause_effect_maps.md`](markers_operations_cause_effect_maps.md): markers need
not be arbitrary. An **effect** is an authored term; composing effects is how a span gets a high-level
name ("this computes the accrual"), and effects that share a **dimension** interact — the telecom
**feature-interaction problem** (Zave–Jackson's *Distributed Feature Composition*: independent features,
composed; a feature absorbs a signal or passes it on).*

- **The vocabulary is one authored family.** Effects are tied to the **operations** vocabulary (an
  operation declares the effects it causes), plus **composite** terms that bundle several dimensions —
  `dwarf = man ∧ short`, where making a "man" "short" yields a "short man" that **may** be named a
  "dwarf". That is P3/P4 (a named composite leaf), authored, not searched. Terms are authored (P8); how a
  *surface form* maps to a term is the lexicon, a separate concern
  ([`vocabulary_learning.md`](vocabulary_learning.md)).
- **Composition joins on dimensions; interference is dominance.** The **dimension** *is* the port (P6):
  an effect is a feature — a value/distribution on a dimension — and two effects on one dimension
  **interfere**. Constructive → they compose (`sort ∘ reverse = "reverse sort"`); destructive → one
  **absorbs** the other (`∘ randomize = "randomized"`, all three acting on *ordering*). So composition is
  the existing structural join and interference is a **declared dominance order** (a small lattice meet)
  — data over the fixed algebra, no new law (P5). The word is the same as §1.9's **calibration**
  interference (Open 13); whether they are the *same quantity* is a live question (Open 13).
- **The map is a pack, and the general form of the waist.** Effects ↔ their causing statements/patterns,
  computed by **flow analysis** (the effect of a sequence), authored — **"effects as a pack"** (P7), the
  same move as *time as a pack* (§1.4) and hubs (D56); and the **general hourglass waist**
  ([`code_manipulation.md`](code_manipulation.md)) — `accrual-check` is one effect ("computes the accrual
  definition"); the map is a *library* of them. Effects are therefore also **semantic scopes** (authored,
  rungs 2/3 of §1.11), and a marker over an effect is a *named* scope.
- **Markers name effects (Open 15).** Because the marker's **predicate** is what makes a triple a marker
  (§1.10), the effects vocabulary *is* the marker vocabulary: a marker's predicate is an **effect-kind**,
  an "opaque" marker is an **effect not yet named**, and opaque→named graduation (§1.9) is an effect that
  **pays rent** (`patterns.md` §2) entering the pack.
- **An effect is not a marker.** An **effect** is a declared term (a value on a dimension); a **marker**
  is *an effect reified as state* on a referent — with an **operand** (the binding that cuts the fan-out,
  §1.10) and a **lifetime** (§1.9, Open 11). Effects exist *without* markers (derived by flow —
  `bench_effects_accrual.py` derives them with none deposited); markers *add* the operand and the
  termination. So "effects" is the **vocabulary**, "markers" the **state** that uses it: do not collapse
  them ("the scope is an effect" is true of the *key*; the *pruning* came from the gate/binding).
- **Program = plan.** A program is a plan with contingencies: sequence is the **frame chain**
  (`orchestration.md` §2) and `if`/`else` is `gate(P,S)` / `cr:Branch` (P2) — the *same* composition. The
  honest difference is **effect semantics**: a program's effects are *total* on a machine, a plan's are
  *partial* on a world, so a plan also needs sensing, the refused step and the recovery ladder (§1.12).
- **"No intelligence" — bounded, not retired.** Given the authored effect vocabulary **and** the wanted
  effect, analysis (code → effect) is a **forward, mechanical** map and synthesis is **the inverse plus a
  choice**: `effect → causing statements` is a *set*, and *which* effect is wanted is a goal/elicitation
  decision. The residual — **preference** and a **genuinely new dimension** — is exactly P8 and the bias
  floor (§1.3). So this *localizes* the engine (its scoring is for the residual); it does not replace it.
  No lowering to data manipulation is needed because the waist **is** the semantics
  ([`code_manipulation.md`](code_manipulation.md), the hourglass).

### 1.14 A marker as a partially-built *decision* (the frame)
*A reading of the same marker: not a token but a **committed partial decision**, built over several
ticks. It comes in two **species** that share one invariant — **the operand carried forward**. Only the
operand's *source* differs, and that difference is exactly the support/projection split (§1.15).*

- **Species 1 — a partial application.** The operand is an operation's **declared slot**: build the
  operation slot by slot, then apply it. *(This was the earlier reading, stated as if it were the whole
  of the mechanism; it is the special case where the carried operand is a support-slot.)*
- **The stack is the frame chain.** Instead of one flat `(operation × bindings)` choice, a tick may
  resolve one thing — the operation, then a **param** — and resolving a param may itself need
  sub-operations, giving a **stack of unbuilt operations**. That stack is `orchestration.md` §2/§4's
  **frame chain**, made reentrant there by `cr:Call` (§8): the caller is now a *partially-applied
  operation*, and `lr:wants` is a **slot's declared type** (P6, D33/D57).
- **The engine applies it like a tool call.** When the last slot lands, the operation's ordinary
  `lr:where` fires and the completed application is applied behind approval (D10) — the "reified in the
  sheet, then applied" shape, and the same *plan in the sheet, execution follows* as D31.
- **Species 2 — a focus (the operand is a carried *belief*).** The operand does **not** come from an
  operation's signature; it comes from **sensing / projection** — a fact derived about the world. The
  archetype is **bug localisation**: you cannot fill `fixBug`'s slot `target = ?` until you know *where*
  the bug is, and finding it is a projection ("the suspect is here"), not the construction of the fix.
  So a tick moves a **deictic focus** (§1.10) file → symbol → line — a mark whose operand is a sensed
  belief — and the edit operation's slot *reads* it when the operation finally fires. Diagnosis and
  mutation are thus the **same mechanism with different operand sources**: focus (projection in),
  application (support in), the operand carried either way. This is `code_manipulation.md`'s
  **pull-then-push** (the goal raises a request, sub-requests descend to a tool), and it is why
  *keeping the world outside the sheet* (§1.12) makes diagnosis an *agent's* move, not a function's.
- **A marker is not a euphemism for an operation.** Because species 2 stages a *projection*, "the
  authors gave only editing operations" is **not** a marker shortfall — it is an empty **projection /
  sensing** layer (§1.15–1.16), and the fix is an authored tool or judge
  ([`algorithm_tools.md`](algorithm_tools.md)), *not* more operations. "Where is the bug" is a **new
  atom** — vocabulary, P8 — that the engine will not invent; it supplies only the move (sense) and the
  state (the focus). Open 19 names the lint that turns "we are out of luck" into a warning.
- **A marker is the degenerate frame.** §1.10 already calls a marker "a degenerate frame"; the note
  makes the **frame** general and the marker its **durable state** on a referent. This generalises the
  (mode, operand) binding: the operand is one slot — whether that slot belongs to an operation
  (species 1) or to an open *question* (species 2) — and resolving it one step per tick cuts the
  **per-tick** space further (N² → N → the winner's slots).
- **The tractability is per-tick, not total.** Peak breadth drops, but tick count rises and the total
  work may not shrink (§1.10's warning); the win is **peak + locality**, and it wants the **toggle/step
  cost** (Open 11) and a **depth bound** (the request budget / loop-breaker, `orchestration.md` §5) so a
  one-slot-per-tick build is not pathological.

### 1.15 The roles of a decision — support, staging, selection, scoring, projection
*A decision is not one mechanism. Five things are in play in each tick, and the proposer/scorer split
(D35/D49) named only two of them. Naming all five is what the markers / Utility-AI / effects work
forced; it also draws the language boundary (§1.16).*

- **Support — *what is possible*.** The well-formed candidate applications `(operation × binding)`.
  Owner: **proposers / operations**. Must hold: **completeness** — the winner is *in* it (a lint). The
  antipattern is *a proposer that encodes preference* (silent truncation). Where: every `lr:where`;
  `applications()`.
- **Staging — *what region we are in*.** State that **conditions** the other roles: a **marker** (its
  archetype), a scope, a phase, the goal-in-the-context. Set by a *decision*, it *binds an operand*, and
  it **gates** support *and* **scopes** scoring. Owner: the **policy** (as state). Must hold: a gate is
  a **named marker**, never a silent filter. Where: rung 3's `effx:forEffect`; `lr:Focus` (D47).
- **Selection — *how to find the argmax cheaply*.** Order, lazy expansion, early stop, the bound. Owner:
  the **engine**. Must hold: **soundness** (two-level ⇒ exact stop; else an admissible upper bound,
  §1.8). Where: `pick` / `_pick`, `_ranked_operations`, `choose`.
- **Scoring — *how good*.** The *preference*: named considerations combined by the fixed **soft
  algebra**, two-level. Owner: the **policy** (Utility AI is its shape). Must hold: **rescore-only** —
  never add or drop a candidate by identity. Where: controllers; `_Tick.score`.
- **Projection — *facts derived from the state*.** *Facts* — not candidates, not preferences: the effect
  of a span, a reachability, a lint finding, a read set. Owner: a **judge** (simple) or an
  **algorithm tool** (algorithmic). Must hold: **pure, deterministic, declared reads**
  ([`algorithm_tools.md`](algorithm_tools.md)). Where: judges (D38), `pyast`, lints.

**The pipeline** — `state → projection → staging → support → selection → scoring → commit` — and
**staging loops**: depositing a marker is a *commit* that reshapes the next tick.

**Do not confuse them.** Projection *describes* (true/false, a value); scoring *prefers* (an order).
Staging *shapes* which candidates and which preferences; support is the resulting set. Selection
*finds* the best; scoring *says* what best is.

**Two consequences.** (1) **Staging is the missing home** — a marker must appear in *both* layers (its
gate in support, its scope in scoring), so today it is threaded into every operation's precondition
(rung 3 gates all four editing ops) — real, but a duplicated *loose signature*; a **scope** primitive
(declare once, reference twice) is the fix (Open 17). (2) **Projection is the missing role** — an
algorithm written as operations (the effects flow as a tick-per-step SPARQL fixpoint) is *slow* and
hides its reads; it wants the tool boundary (§1.16).

### 1.16 The language boundary — what each role is written in
*SPARQL is not impeding us; using it for the roles it is bad at is. The map says where each belongs.*

| role | substrate | why |
|---|---|---|
| support | **SPARQL** (a safe subset, D23) | declarative matching — in a **bounded universe** (D33/D57) |
| staging | conditions (**SPARQL**) + a **scope convention** | a marker is a join today; a *scope* primitive is missing |
| selection | the **engine** (control *around* the queries) | queries are *inside* selection, not it |
| scoring | the **soft algebra** over **named features** | SPARQL supplies the *features*; composition is not SPARQL |
| projection (simple) | judges (**SPARQL**) | declarative facts |
| projection (algorithmic) | an **algorithm tool** (code over a slice) | SPARQL is not a traversal/iteration language |

- **The smell.** A score written *as a query*, or an algorithm written *as operations*, is the
  role-separation smell — the sign the roles were unnamed. Keep SPARQL to **matching** and **feature
  extraction**.
- **The `ALL` is SPARQL's generality biting** — a variable predicate is an open name (D33/D55/D57).
  **Bound the universe; do not replace the language.** Where recursion / read sets genuinely strain,
  **Datalog** is the natural alternative (`readsets.md`) — but the improvement axis is *analysis and
  sugar*, not the language.

### 1.17 The knowledge-cost objective — volume, difficulty, and the waist graph
*The historical bottleneck is knowledge **acquisition**, not engine construction (the CYC lesson).
Everything else in this note is in service of one claim: the engine and its patterns lower the cost of
feeding knowledge. That claim has **two axes and a graph shape**, and it must be stated in a form that
can die.*

- **The challenge, stated honestly.** "Less knowledge than CYC" is the wrong form — a *domain* mismatch
  (open-domain commonsense vs narrow, tool-checkable domains) and a *size* where the bottleneck is a
  *rate*. The defensible pair: **(a) volume** — marginal **authored** knowledge per capability is small
  and reuses; **(b) difficulty** — adding knowledge is cheap for a **domain author** (local, low-tier,
  fast feedback). The project's target is customizability by domain authors, so (b) is the load-bearing
  one; (a) supports it.
- **Volume — two curves, one slogan each.**
  - **Curve A (new goal *types*).** `K_total(N) = K_engine + K_waists(W) + Σ k(goal_i)`, where
    `k(goal_i) ≈ ε` **iff the goal's waist already exists** — the mapping is a *proposer* and the judge
    is *shared sensing* (§1.12). The curve is a **staircase**: cheap steps within a waist, a jump per
    new waist. A **plateau** is a *shape* — decided by *few* points (~3 goals/waist × 3–4 waists).
    10,000 types is neither needed nor believable.
  - **Curve B (fixed knowledge, scaled *instances*).** One waist over 10,000 functions: knowledge added
    **= 0 by construction**; you scale *difficulty*, not count (the Rubik / `big-folders` argument).
  - **The rescue of the slogan:** "10,000 goals" is Curve B if they share a type, Curve A if not — and
    Curve A is answered at ~a dozen. Do not pad the count; select for **diversity** (and the hard cases),
    because the bet is cheap to **falsify**.
- **Difficulty — the axis that answers the target.** Three pre-registered sub-metrics:
  1. **Tier** — *what* must be authored: a **value** (override a weight in a shared pack — end user) →
     a **goal/judge** on an existing waist (domain expert) → a **waist/stage** (engine expert). This is
     the ladder `specified → default → ask → stop`, and *share the language, not the values* (§1.9/P10).
  2. **Feedback latency & iterations** — how fast the author learns the addition is wrong. The engine's
     deliberate strength: **shapes are autocomplete *and* checker** (D15), the `lr:where` editor
     **previews applications live** (D39), and `lr check` runs the model to rest and reports (D29).
  3. **Blast radius** — does adding X perturb Y? This is `experts.md` §3's *why tuning shrinks*, and it
     links the whole marker line to the target: **a scope is a customizability feature** — locality is
     what lets a **non-expert** author safely (§1.9, P10, Open 17).
  - **The headline number: the tier distribution of capability additions** — the fraction that stay at
    **goal/value** level (a domain author can do it) vs require a **new waist** (expert knowledge
    engineering ≈ CYC). That ratio *is* the customizability claim.
  - **Objective proxy — what the author had to touch:** only a `.ttl` goal (easy) vs a stage/tool/engine
    change (hard). Loggable, and unfakeable.
- **The accounting boundary (credibility).** The claim is only as credible as the line between
  **knowledge we fed** and **engine**, fixed **in advance** and held **fixed across baselines**. If
  waists, tools and effect packs are not counted, "low knowledge" is knowledge *smuggled into the
  engine* — the first thing a knowledge-engineering veteran checks. Count authored triples **and**
  authored code, with the engine core shared by every baseline, or "less" is trivial.
- **The waist graph — nodes vs edges.** Adding *waists* is **not** the blocker: a waist is a
  **composition of shared stages**, and waists are *found, not designed* (`code_manipulation.md`). The
  cost is the **edges** — the **projection into** a waist and the **judge on** it — and its *shape*
  decides everything:
  - **M×N (the CYC failure):** a new waist needs projections from **every context**, so the (W+1)-th
    waist costs O(#contexts); knowledge grows **pairwise** and does not compose (the microtheory-bridge
    problem).
  - **M+N (the design's claim):** the hourglass **recurs**, so a waist is entered through the **shared
    funnel prefix** — the **low waists** (load → parse → resolve) — and diverges only **high**, at the
    mapping. The marginal edges of a new waist = (its divergence from a shared low waist) + (a judge) —
    **O(depth)**.
  - **Two valves keep it M+N:** the **mapping is a proposer** — the brittle code-name ↔ business-term
    step is *elicited/learned* (`code_manipulation.md`), out of the authored budget; and **judges are
    shared sensing per waist** (§1.12), reused across goals, the per-goal residual being a cheap
    *instantiation*.
  - **The honest caveat:** the coupling "does not factor away — you do not factor it; you **schedule**
    it" (§1.12). The claim is "**shared and confined**", never "free".
  - **The real metric: fork height / fork rate.** A new waist that reuses the low waists **unchanged** is
    M+N (cheap); one that **forks low** (its own parser/resolver) is M×N (CYC). This *is*
    `code_manipulation.md`'s "reuse unchanged ⇒ the decomposition is right; fork ⇒ learn the boundary".

### 1.18 Lowering and expansion back — the policy lives where a step is *lossy*
*Preference can only live where there is a **choice**, and a choice appears wherever a step is
**underdetermined** — in **either** direction. The forward's *exact* part (a normal form) has none; its
**coarse** part — an abstraction that must **classify** ("high / medium / low") — does, just as the
backward's realization does. So agency is **not backward-only**: it is on the **lossy steps, either
way** — the **abstraction** (forward) and the **realization** (backward).*

- **Lowering is choice-free only where it is *exact*.** A **normalizer** (many spellings → one meaning)
  is deterministic: it may be *many-valued* (a `git commit` is both a "checkpoint" and a "publish") but
  it does not **choose**. A **coarse** abstraction is different: mapping code to a **risk level**
  `{high, medium, low}` admits *several* levels for the same code, so it must **choose one** — a
  **forward** choice, where the abstraction's *judgement* ("how risky?") lives. So the forward is
  choice-free iff it is exact. **Expansion** (abstract → concrete) is one-to-many for the same reason —
  "checkpoint the state" does not determine a command, so it **chooses a representative**. Both are
  choices, and a choice is what a preference ranks. (§1.13 said the synthesis half — *"the inverse plus
  a choice"*; the abstraction half is its mirror.)
- **Refined: two choice *sites*, not one direction.** The lossy steps come in two kinds. **Fact
  abstraction/expansion** (a *description*: which coarse value describes this / which concrete does this
  value name) is *exact* when the quotient is determined — deterministic, provenance-linked, **no
  agency** — and *judgemental* when it is coarse (a classification). **Action expansion** (abstract
  *intent* → concrete *action to commit*) is always a choice. So **agency = the choice on the *lossy*
  steps — the coarse abstraction (forward) and the realization (backward)** — which is *literally* the
  engine's "scored decision over candidates": a candidate **is** a choice, whether reached by
  classifying or by realizing.
- **Where learning belongs, and where it must not.** A learned/elicited weight belongs wherever a step
  is **lossy** — on the **candidate** (the realization, §1.7) *and* on the **coarse abstraction** (the
  mapping that classifies: code names ↔ business terms, a risk level, a hub role — *"the brittle step"*
  of `code_manipulation.md`, where "authored knowledge, and later learned or LLM proposals, belong").
  What must stay **unlearned** is the **exact** part: a normalizer or a judge is deterministic — a
  *learned* one would be unsound. So the division is **exact steps are authored and sound; lossy steps
  are scored (elicited/learned preference)** — in either direction.
- **It sharpens §1.13's "no intelligence".** The forward's *exact* part (parsing, normalizing,
  deriving) is **mechanical** — that is why code analysis needs no intelligence. Intelligence is needed
  where a step is **lossy**: the **classification** (forward) *and* the **realization** (backward). The
  engine's scoring is exactly that residual — on both sides.
- **It unifies with markers / options (§1.9–1.10).** Choosing an *abstract* representative — a coarse
  classification or a realization — **is** choosing an option. A **marker** — which scopes the choice —
  is therefore *by construction* a device for **calibrating agency** (P10's "locality"). The **tower**
  of levels (§1.17) is then a **hierarchical policy**: each lossy step is a choice, and the choices
  compose.
- **A waist is a quotient lens that refuses.** The *representable* part is a **lens** (`get` down,
  `put` back, `put` needing a **least-change** policy because the inverse is non-unique — hence
  **provenance**); the **unrepresentable** part **refuses** (`chk:Unchecked`), the soundness discipline
  that is *why* this beats a one-way lowering-to-opcodes. The way back is **provenance (facts)** or a
  **search (actions)**, and the levels are a **tower of lenses**.
- **The cautions.** (1) **Many-valued ≠ a choice** — an *exact* forward may produce several abstractions
  (a commit is a checkpoint *and* a publish); that is not a choice and must not be learned. A *coarse*
  forward **is** a choice and may. (2) **A choice must stay soft and refusal-guarded** — a wrong
  abstraction or realization is refused at apply (§1.12's precondition / `lr:Stale`), or the agent
  asserts a classification the domain rejects / commits an action the world rejects: agency without the
  refusal is the confident-wrong answer.
- **A lens is authored, and the tool consequence.** A general, well-behaved bidirectional transform
  **cannot be inferred** (undecidable — the wall of Open 1), so a lens is **authored per pack**
  (P8/P9). A pack's signature (§1.17) therefore has **two sides**: the coordinate it **provides** (the
  lowering) *and* the **representatives it expands to** (the way back) — which makes *"can this pack
  round-trip?"* a lint (Open 21).

### 1.19 A judge's second role: truth and *presence* (attention)
*A judge is fused here into two roles. Its **first** is **truth**: it is a *view* — a projection that,
wherever its rule holds, **holds**. Its **second** is **presence**: whether that view is, *right now*,
computed. The first never competes; the second **is** attention, and attention is a **budget**, not a
fact.*

- **Two competitions, and the bug they hide.** There is a **semantic** competition — *which measurement
  is true* — and it must **not** exist: judges only add, they never rank, so **all** the dimensions hold
  at once (`domino.md`: a lowering is a projection, not a move). There is a **scheduling** competition —
  *which projection to compute now* — and it is **legitimate**: that is attention. The error is letting
  the second decide the first: *"we updated y, so x is stale"* is wrong; *"x is true, and I will finish
  computing it when I look"* is the real situation. This is why a **tournament** works: a player
  "beating" the other is a **view** (a fold over the game results), never a step someone chose to take,
  and it never competes with the moves.
- **Truth is a definition; keeping it computed is a budget.** The engine already owns the **exact, free**
  half — a **read set** (D33): if a judge's inputs did not move, it is still **fresh**, and that is not a
  choice, it is a fact. The new half is **inexact**: the inputs moved and the recompute is dear, so the
  view is **deferred**, its presence marked `lr:Stale` (§1.12's word, there about the *world*; here about
  *us*), and it is brought current only when something **needs** it. So a projection is **never wrong,
  only uncomputed**, and the one invariant is: **never present a stale view as fresh.**
- **Demand is *declared*, not observed — and the engine must not know a UI exists.** A **listener**
  makes a view **demand-fresh**: a consumer that depends on it forces the recompute, at whatever cost.
  But the set of listeners that can force a recompute is fixed by the **model** — the proposers that name
  the judge (`lr:listensTo`) and the run's declared mode — never by which panes happen to be open. So a
  hard rule, in the spirit of pure data (D9/D16): **a run with a UI observing is byte-identical to the
  same run without one.** The UI **reads; it must not cause.** (The one exception is *input* — a message
  or an edit a person makes — which is already a declared, recorded event, not a side effect of being
  watched.)
- **Which views stay hot is a learned *policy*, like every other preference here.** A person does not
  keep every belief current; she **focuses and analyzes** the ones that matter, and her attention
  improves with experience. So the refresh priority is a **schedule** fitted from the journal (§1.5,
  `agent_net.md`): *where attention went*, and *where a stale value actually cost a bad move*. It is
  **trained offline and pinned per run**, exactly as a fitted weight is (D49/D51) — so the run stays
  deterministic and replayable **without** recording every materialization (§1.12's `lr:Stale` is the
  optimistic-concurrency safety net; this is the *proactive* twin). **Not even a person has perfect
  truth maintenance** — the practical system is bounded-rational, and its schedule is learned.
- **The second role, in both directions.** Presence is a dimension **orthogonal** to §1.18's *choice*
  dimension: a **lowering** (domain → coordinate) and a **highering** (coordinate → action) can each be
  eager or deferred, exact or costly. So a judge projects in **both** roles at once — it *is* the
  coordinate (truth) and it *is*, or is not yet, computed (presence) — and a consumer reads it without
  ever mistaking "not computed" for "not so".
- **The rule.** **Truth is data and never competes; presence is a policy and always may.** Keep the two
  layers apart: a view's *meaning* lives in the model; its *freshness* is engine/learner territory, per
  run, never in a shared pack (D16) — and never a function of who is watching. Two checks follow: a
  run with and without a UI is byte-identical; and a view a decision *depends* on is demand-fresh,
  declared by the model.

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
  trace are the same object — a judge tree — so explainability is not a separate feature we
  bolt on.
- **Markers are calibration scopes.** The point of a marker is to make a region of the trajectory
  *separately calibratable and separately personalisable*: it bounds the considerations that must be
  co-tuned (killing the pairwise cross-product) and gives a pack's user a place to override *values*
  without retuning the whole net. This is `experts.md` §3's *why tuning shrinks* applied at the
  **consideration** level, and *learned* rather than authored. The discipline it implies: **scope the
  considerations you want to calibrate independently; share only those that are genuinely
  context-free** — a shared, scope-coupled consideration re-couples the scopes.
- **Effects are declared; interference is dominance.** The high-level semantics of a span ("computes the
  accrual") are authored data, recovered by *keeping a semantic waist*, not by lowering to data
  manipulation. Making the **dimension** the join port (P6) and interference a declared dominance keeps
  composition in the fixed algebra (P5) while letting an effect **bundle** several dimensions under one
  name (§1.13). The telecom feature-interaction problem (Zave–Jackson's *DFC*) is the cautionary case:
  features that override the same service interact, reconciled by a precedence order — here, a dominance
  order on the shared dimension. Testable hypothesis: effect-interference and the **calibration**
  interference of §1.9 (Open 13) are the same shape — a dimension is the coupling channel, and it is
  *why* scopes exist.
- **The frame is general; a marker is its state.** Writing the partial decision as the frame chain
  (§1.14) makes "gradually building an operation" and "a marker carrying an operand" one mechanism —
  whether that operand is a support-slot or a sensed belief (§1.14's two species) — and the engine
  already applies a completed application like a tool call, so the marker is the *degenerate* frame,
  not a separate primitive (§1.10). Keeping the two species named also stops "marker" from silently
  meaning "operation" (the projection role would go missing).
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
- **The roles of a decision.** Splitting a decision into **support / staging / selection / scoring /
  projection** (§1.15) is D49's split, made complete: it gives **staging** (markers) the home it lacked
  — state that conditions *both* support and scoring — and names **projection** so an algorithm stops
  masquerading as a pile of operations. The **language boundary falls out of the roles** (§1.16):
  SPARQL matches and extracts features; the algebra prefers; the engine selects; a tool computes.
- **The knowledge-cost objective is two axes and a graph.** "Less knowledge" is a *size* claim against a
  *different* domain (CYC) and loses on contact; the honest claim is a **rate** (marginal authored
  knowledge per capability) plus the **tier** at which an author can add one — and what decides both is
  the **shape of the waist graph**, not the count of waists (§1.17). This is why the markers/scopes line
  (§1.9, Open 17) is not a research bet but the engine feature the target depends on: **locality is what
  makes a domain author's change safe.**
- **Choice lives in the *lossy* steps.** Splitting a computation into *exact* (deterministic) and
  *lossy* (a choice) steps is what tells us **where the policy belongs** — and it is not a coincidence
  that the engine already scores *candidates* and leaves *judges* alone: a candidate is a choice, a
  judge is not. The *exact* steps (normalizers, judges) must stay **unlearned** (a learned
  judge is unsound); the *lossy* steps carry preference, **in either direction** — the **coarse
  mapping** (forward) and the **realization** (backward). It also names what a **marker** is *for*: a
  marker scopes a choice, so it is a calibration device for exactly where preference lives (§1.18).

---

## 3. Decisions (provisional — not yet ratified)

- **P1.** A policy is a **scored circuit over named patterns**. The engine owns *support*, *hard
  filters* and *commit*; the policy **scores and stages** — it reweights or gates candidates, never
  adds or drops one **by identity**, and every gate it sets is a **named marker** (D49; §1.15).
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
- **P11.** **Effects are declared terms.** Every operation declares the effects it causes; the vocabulary
  ties effects to operations, plus **composite** terms that bundle several dimensions (a "short man" may
  be named a "dwarf") — a recurring composite gets its authored canonical name. Composition joins on
  **dimensions**; two effects on one dimension **interfere** — constructive (compose) or destructive (a
  declared **dominance**), data over the fixed algebra (P5). Terms are authored (P8); the effects map is
  a **pack** (P7).
- **P12.** **A marker is a partially-built decision.** A tick may resolve one thing at a time — the
  operation, then a **param** (the slots are its declared signature), giving a **reentrant frame
  chain** (`orchestration.md`) whose completed application is applied like a tool call (D10); *or* it
  may resolve a **focus** — a carried operand that came from **sensing/projection**, not from a slot
  (bug localisation is the archetype). Both species share the invariant (an operand carried forward)
  and differ only in the operand's source (support vs projection, §1.15). The **frame** is the general
  case and a marker is its durable state (refines §1.9–1.10; §1.14).
- **P13.** **The objective is knowledge cost — volume *and* customizability — under a fixed accounting
  boundary.** Rules are data (§1.1/P9) authored by **domain authors**, not knowledge engineers; so the
  system is judged on **(a)** marginal *authored* knowledge per capability (a **staircase**: `≈ε` within
  a waist, a jump per new waist) and **(b)** the **tier** at which a capability can be added (value →
  goal → waist), with **blast radius** bounded by scopes (§1.9, Open 17). The engine/knowledge boundary
  is fixed in advance and shared across baselines (§1.17). The **tier distribution** of capability
  additions is the headline number; a waist's **fork height** is the graph's health.
- **P14.** **The policy lives where a step is *lossy* — in either direction.** Preference needs a
  **choice**, and a choice appears wherever a step is **underdetermined**: the **coarse abstraction**
  (forward — a classification: "high/medium/low", a name ↔ term mapping) *and* the **realization**
  (backward — which concrete to commit). The **exact** steps (normalizers, judges, provenance
  expansion) are deterministic and stay **unlearned**. So authored/elicited/learned policy attaches to
  *both* the coarse mapping and the candidate; a waist is a **quotient lens** (`get`/`put`,
  least-change) that **refuses** the unrepresentable (`chk:Unchecked`); the levels are a **tower of
  lenses**, hence a **hierarchical policy** (§1.18).

---

## 4. Open points

1. **Canonical form for pattern equivalence.** Two logically-equal compositions (join is
   associative; variable renaming) must be recognised as one, or MDL reuse never fires. Query
   containment is undecidable in general, so a canonical form is needed — the **same foundation the
   marker / state-equality problem needs**. Build once? Where? *(When the equivalence is *authored* — the
   same composite named "dwarf", §1.13 — P11's canonical lexicalization sidesteps the undecidable case
   for recurring composites; the general canonical form is still open.)*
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
   trajectories — a separate thread, pending. *(A judge may judge a *feature*, not a trajectory —
   local credit that factorizes the search; §1.7.)*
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
    global, does scoping still beat sharing it? *(Is this the *same* interference as the effect
    interference of §1.13 — one quantity — or two? If a dimension is the coupling channel, they are the
    same shape.)*
14. **The marker MVP — domain and shape (§1.9).** The MVP must falsify *calibration locality*, so it
    needs: **(1)** a large symbolic action space, **(2)** a natural multi-tick backbone, **(3)** ≥2
    scopes needing *different* preferences, **(4)** one *unowned global invariant* (so scoping can't
    over-claim), **(5)** dense *deterministic* judges (learning + replay), and **(6)** a known-good
    policy as a control (D51). Candidates — **Python/AST editing** (recommended first: half the
    substrate exists — `pyast`, `accrual-check`, `arch-check`, the funnel; judges = tests / lints /
    `sympy_eq`; scopes = file-role / symbol-kind / module; on-ramp = `accrual-check`'s 365→360 change,
    `code_manipulation.md` step 8); **slides/deck** (`expert_cooperation.md` §6 — the *judgement/ask*
    half; no infra, non-deterministic signals); **data cleaning** (sharpest scopes — per column-type —
    and a free control, but less multi-tick); **TDD bug-fix** (tests as judge, no new substrate);
    **ops/incident** (SLO judges; hard sandbox). Build **one narrow but deep** — two scopes, one global
    invariant, a control — *not* a product. **Success criteria: §1.11's ablation ladder, judged on the
    bundle (tractability *and* calibration *and* transfer), not on one axis.** *(Coding chosen; the probe
    is specced in [`mvp_code_markers.md`](mvp_code_markers.md).)*
15. **The marker vocabulary — arity and recognition (§1.10).** With SPO markers, define the reserved
    *marker vocabulary* (a pack): which predicates are markers, unary vs pairwise, how *n-ary* / set
    referents are reified, how a marker stays distinct from a domain fact and from shape violations, and
    how the marker-kind is versioned/pinned like any vocabulary (D49). *(§1.13 answers the content: the
    marker vocabulary is the **effects** vocabulary, tied to operations, plus composites.)*
16. **The effects pack — shape and first slice (§1.13).** The effects vocabulary tied to operations, the
    dimension set, the flow analysis ("the effect of a span") as a leaf, and the dominance rules. First
    slice, authored, no learning: the `accrual-check` substrate, one dimension and one interference pair
    (e.g. scale ∘ round, or a day-count change that *absorbs*), reusing the rungs 2/3 ladder with
    **effect-scopes** in place of the file-role stand-in. Rent (recurrence, `patterns.md` §2) gates every
    effect term. *(Built: `bench_effects_coding.py` — the synthetic algebra + flow; rung 2
    (`bench_scoped_coding.py`) is now scoped by a module's **effect** (`effx:purpose`); and
    `bench_effects_accrual.py` — the **basis** and **rounding** dimensions on the real `loans.py` via
    `pyast`, derived by the **real engine**, the target read from the definition and a real edit
    *priced* by its effect (§1.7); with `bench_effects_scope.py` doing the scope on the real substrate
    (calibration 0.50 → 1.00; an effect-gate prunes 12 → 2); and rung 3 (`bench_staged_coding.py`)
    now carries an **effect-marker** (`?m effx:forEffect ?e`), so the marker vocabulary is the effects
    vocabulary end to end. Next: grow the vocabulary (`scale`).)*
17. **The staging scope convention (§1.15).** A marker's gate is repeated in every operation it
    activates (rung 3 gates all four editing ops). Declare a **scope** once — the marker, its operand
    class, and the operations it activates — and let both the support gate and the scorer **reference**
    it, so the gate is written once. A lint: *the same gate repeated in N operations ⇒ declare a scope*.
18. **The role → substrate boundary (§1.16).** Where each role is written — SPARQL for matching and
    features, the algebra for preference, the engine for selection, a tool for algorithms — and when an
    algorithm tool earns a **WASM** substrate ([`algorithm_tools.md`](algorithm_tools.md)). The seam is
    the algorithm-tool contract; the trigger is measured (spawn cost, sandboxing, the browser).
19. **Diagnostic completeness — the goal → facts lint (§1.14, species 2).** "The authors gave only
    editing operations" must **not** mean "out of luck". §1.8 already treats *"the winner is in the
    support"* as an authorial duty **and a lint**; the dual is: *is there any declared **sensing /
    projection** that can answer the goal's request?* If a goal can only be reached through facts no
    tool or judge ever produces — or a marker's operand can only be a slot when the goal needs a
    *belief* — that is a **model defect the engine can detect statically** (a `lr check`-shaped
    finding), not a silent dead end where a projection-blind model is proposed edits forever. This is
    the concrete form of the §1.14 proviso: the engine owes a **warning**, not a new mechanism (sensing
    is already a move, §1.12; projection already has a home, §1.16). Related: Open 17 (a focus is a
    *scope* too — declare the carried operand once, not in every operation). *(Should this live in
    `lr check`, or as a model-authoring lint alongside the free-floating-operation one?)*
20. **The knowledge-cost experiment (§1.17).** Measure the objective cheaply and falsifiably, on the
    Python substrate (`code_manipulation.md`'s goal ladder):
    - **Matrix, not a list:** waists (conformance — built; call-level architecture; data-flow/type
      rules; a fourth) × 3–4 goals each ≈ **12–20 goal *types***. Select for diversity and the hard
      cases, not count.
    - **Curve A** = authored-K per type (objective units: triples + Turtle/code lines + predicates +
      tools), plus the **leave-one-out reuse** fraction. **Curve B** = one waist, fixed knowledge, a
      corpus of 10 → 10,000 **instances**, knowledge-added **= 0**.
    - **Difficulty** = a small **cold authoring study**: 2–3 authors, a dozen tasks spanning the presumed
      tiers, logged for time-to-first-valid, iterations, regressions, and *what they touched*; report
      the **tier distribution**.
    - **Waist graph:** edge-growth rate and **fork rate** as waists 1 → 4 (does the 2nd waist reuse the
      1st's low waists **unchanged**?).
    - **Controls:** per-task script; per-task hand-ontology ("CYC in miniature") — same engine core,
      same accounting boundary.
    - **Pre-registered falsifiers:** `k` does not fall within a waist; `W ≈ #types` (each type spawns a
      waist); a new waist **forks low**; most additions need the **waist** tier; adding X regresses Y.
    - **Sizing:** Curve A and the tier distribution are decided at ~a dozen types; only Curve B scales
      to thousands.
    - **Per level, not only in total:** count coordinates **per waist** (§1.18's tower) — an aggregate
      staircase can hide one level growing linearly. And mark each coordinate **unary vs relational**
      (the first pass, `bench_frame_growth.py`, found the vocabulary all-unary and the corpus reusing
      it or refusing).
    - **First pass, run — the goal matrix (`bench_knowledge_cost.py`).** A goal type *is* a model, so
      the cost is read off the real files. Today's set: 5 goals in 2 families. An extending goal
      reuses its base **unchanged** and adds **+1** op (M+N); a new base costs **+8 / +27**; the two
      bases share **0** operations (**M×N at the base boundary** — the shared input is the one `pyast`
      parse, not the funnel). So the fork to fix is the *front*, and the meter names the next
      experiment: **share the funnel across bases** (the lens/waist step) and re-measure.
      (`waists.md` §15.)
21. **The round-trip lint (§1.18).** A pack's signature has two sides — the coordinate it **provides**
    (the lowering) and the **representatives it expands to** (the way back). Lint: a provided
    coordinate no lens expands from (a value with no way back), or an expansion naming a representative
    no lens produces. Related: Open 17 (the scope), Open 20 (the meter). *(Does a lens get its own
    definition kind, or is it just a judge one way and an operation the other? **Measured on the
    meter's act-back** — `waists.md` §14, `bench_frame_growth.py` part 7: the way back is **one op per
    coordinate**, keyed on the *coordinate* (a `basis` fix swaps a constant; a `rounding` fix unwraps a
    call) and reused across *shapes*. So the operation side of a lens is real and coordinate-specific;
    the open question is only whether one *name* lets both directions — judge and way back —
    reference it once, instead of writing the coordinate into each.)*
22. **The subshape-fit feature (graded matching) — for future steps (§1.15, §1.18).** An operation as
    *a bag of subpatterns* that "applies if its `where` matches *more* than others": read it as
    **scoring, not gating**. Keep **support boolean** — a partial match must **not** *fire* a transform
    (that is the confident-wrong answer) — and let a **controller score *fit*** (how many declared
    subpatterns matched). That is the **graded / judgment** mechanism for the *lossy* steps (§1.18's
    forward-agency: a coarse classification *is* a choice), made sound. Open: does an operation
    *declare* its subpatterns, and is "fit" a **named leaf** (§1.7)? *(Do **not** make `where` partial;
    the exact steps stay boolean - `pyast`'s fold, once emitted, composes by structure, not by score.)*
23. **The attention schedule (§1.19).** A judge's **second** role: the **view** is always true, its
    **presence** (fresh / stale / deferred) is a **budget**, and only the second competes — that is
    attention. Split the layers: a **read set** (D33) owns the **exact** half (inputs unchanged ⇒ still
    fresh — not a choice, a fact); the **inexact** half defers a dear recompute, marks it `lr:Stale`,
    and forces it only when a **listener** needs it. Two rules fall out: the set of forcing listeners is
    **declared by the model** (`lr:listensTo`, the run's mode), **never by a UI**, so a run with and
    without one is **byte-identical**; and which views stay hot is a **schedule learned offline and
    pinned per run** (from the journal — where attention went, where a stale value cost a bad move,
    §1.5), so the run stays deterministic with **no** per-materialization recording. First slice: mark a
    judge deferred, force it on a listener, and check the run is byte-identical with and without an
    observer; then learn the priority. (Sensing §1.12 is its costly move; §1.17 its objective; §1.18
    its two directions.)
