# Experts: a hierarchical router over the owners of operations

> **Design note** — partly implemented (the router ships in the engine).

*Design, not a decision (2026-12-12). Built as an experiment: the engine support
(`experts.py`, the router in `engine.py`), a demonstration layer
([`examples/architect/layers/experts`](../../examples/architect/layers/experts)) and
`engine/tests/test_experts.py`. Read it with D34 (two-step scoring), D35–D36 (proposers,
triggers, the net), [`agent_net.md`](agent_net.md), [`patterns.md`](patterns.md) §5–6 and
[`expert_cooperation.md`](expert_cooperation.md). The names are descriptive, not a
committed vocabulary.*

Today the engine ranks **operations** (D34: operation controllers, then only the winner is
matched) and **candidates**. This note adds one level above them: rank the **owners** of
the operations — the *experts* — hierarchically, and only the winning expert's operations
are candidates. It is D34's "decide *what to do*, then *which one*" generalized from
operations to their bundles, and nested.

## 1. The shape

An **expert** is a redistributable bundle that *owns* a set of operations and *raises a
hand* — by a cheap rule — when it might want to intervene. A **pool** has members (experts
or other pools) and **pool controllers** that rank the members that raised a hand: each
decides *who to trust* in this situation, **not which candidate**, and the pool sums their
weighted scores. The tick walks the tree top-down, in the controllers' order; the winning
leaf's operations are the candidates, and each is then checked, vetoed and applied exactly
as before.

```turtle
ar:provideExpert a lr:Expert ; rdfs:label "provide" ;
  lr:owns ar:select ;
  lr:handRaise [ lr:predicate rdf:type ; lr:object ar:Design ; lr:on lr:state ] ;
  lr:weight 3 .                                     # a term a controller may read

ar:designPool a lr:Pool ; lr:member ar:provideExpert , ar:repairExpert , ar:tidyExpert .

# controllers name the pool they score, so a pack adds one without editing the pool
ar:trustByWeight a lr:PoolController ; lr:pool ar:designPool ; lr:weight 1 ;
  lr:query """SELECT ?expert ?score WHERE {
    GRAPH lr:hands { lr:this lr:expert ?expert . ?expert lr:weight ?score } }""" .
ar:preferOnPrem a lr:PoolController ; lr:pool ar:designPool ; lr:weight 2 ;
  lr:query """…""" .
```

- **An expert owns operations** (`lr:owns`); an operation has at most one owner (refused).
  An operation **no expert owns** is never pruned: it is appended after the experts' groups,
  so a layer can add experts over a base without touching the operations nobody wrapped —
  and unwrapped work still happens.
- **A hand is a trigger** (D35): a constant triple pattern, `lr:on lr:state` (a triple is
  in the view) or `lr:on lr:change` (the tick's change touched one). It must be *much
  cheaper than computing the proposal* — that is the whole contract. Several hands are an
  OR. No hand means "always willing".
- **Pool controllers are SPARQL `SELECT ?expert ?score`**, scored from the current state
  and `GRAPH lr:hands`: `lr:this lr:pool <pool>`; one `lr:this lr:expert <member>` per
  raised member, *plus the member's own triples* (its **manifest**: `lr:weight`, capability,
  cost, risk, ...). This is the one place definitions are readable by a controller, scoped
  to the experts being ranked — the D36 gap ("a controller cannot read an operation's own
  triples") opened deliberately, for the one thing that needs it. A controller **names the
  pool it scores** (`lr:pool`), so the pool does not list its controllers and a pack adds a
  term by shipping one definition (*wrap, don't amend*). The pool **sums** its controllers'
  weighted scores, ties by IRI — D34/D23, one level up. Each pool's controllers are its
  own: a sibling pool's never apply, which is what keeps the tuning local.
- **`lr:Pool` is an expert**: a pool is a member like any other, so pools nest without a
  new concept (a tree; a cycle is refused). A pool's hand is the OR of its members'.

The routing generalizes D34 exactly: **between owners by the state and the manifest, within
an owner by the operations' own controllers, within an operation by its candidates.**

### Intensity: trust vs demand

A hand has two aspects, and they answer different questions:

- **candidacy** — *am I in?* — the trigger (cheap, boolean);
- **intensity** — *how much?* — a magnitude that **propagates up** the tree.

**Trust** is the pool's opinion of a member (horizontal, judged at that pool). **Intensity**
is the member's own *demand* (vertical, from below). They stay two channels: the pool orders
by the summed **trust** (unchanged), and intensity is exposed to the parent's controllers as
`?expert lr:intensity` in `GRAPH lr:hands`, so a controller can read how strongly a member's
hand rises and fold it into its score (a controller wanting `trust × intensity` reads both).
Nothing combines them automatically — one fixed rule, per `patterns.md`.

- An **expert's** intensity is declared: `lr:intensity` (default 1).
- A **pool's** intensity is computed: its controllers may return a per-member `?intensity`
  (the intensity that member contributes), and the pool's is the **loudest raised member**
  (a fixed rule), else each member's own intensity. So a pool's controllers *compute the
  hand it passes up*, and a parent reads a sub-pool's intensity like any manifest field.
- The resolved intensity is injected into `GRAPH lr:hands` uniformly (a leaf defaults to 1,
  so a model that says nothing about intensity runs exactly as before).

### Inertia: damping the swap

Two experts that are both applicable each tick, with a trust that flips, will **swap** every
tick. Inertia damps that, exactly as the loop-breaker damps a state recurrence
([`orchestration.md`](orchestration.md) §5): the engine keeps a **decaying momentum** per
node — on an applied tick every node on the winning path (the winning expert, its pool, up)
gains 1, and every node decays by `Engine.momentum_decay` (γ) — and a pool controller reads
`?expert lr:momentum` and scores it. The engine provides the memory (a fact); the *policy*
(the weight, the toggle) stays data, like every other bias.

γ is the whole tuning: `γ = 0` is no memory, `γ → 1` is very sticky. It is **self-limiting** —
the incumbent's edge fades, so a *persistently* better challenger eventually takes over —
which is why it never deadlocks. It is soft (a score, outvotable), never a veto; it is scoped
per pool; and it is deterministic (the journal records every applied operation, so it
replays).

### Steerability: the slot

A pool controller reads the **current state** (its default graph), so a triple the sheet
holds steers it — no model edit, no engine change. The idiomatic form is a **slot**: a
predicate a controller reads, filled by the three writers of `patterns.md` (*one slot, two
tiers*) — a **default** (the declared manifest), a **situation rule** (an operation or
derivation that writes it), and the **user** (an edit). The architect layer's `ar:steered`
reads a sheet `lr:trust` on top of the declared `lr:weight`:

```turtle
ar:steered a lr:PoolController ; lr:pool ar:designPool ;
  lr:query """SELECT ?expert ?score WHERE {
     GRAPH lr:hands { lr:this lr:expert ?expert }
     ?expert lr:trust ?score }""" .       # the state's trust, if any

# the user (an edit), an operation, or a derivation:
ar:repairExpert lr:trust 5 .              # in the sheet: trust repair now
```

Inert until the slot is written, so it costs nothing and changes no run by itself. The same
shape steers **intensity** and **inertia** (any predicate a controller reads), and a slot can
be a *soft* want (orders) or, through a hard-filter controller, a *constraint* (drops). The
engine needs no new concept — a slot is just a triple a controller reads.

## 2. Why truncation here is not a loss

The router *does* truncate: a member that didn't raise a hand is skipped, and its branch is
not walked. `patterns.md` warns *prune by ordering, not truncation* — the winner could be
below the cut. The resolution is the same one D34 already uses, one level up:

- **The hand must over-approximate.** A hand fires whenever the expert *could* have a
  winning candidate — the union of its owned operations' preconditions (for the floor of a
  cheap trigger: their read sets, D33). With that, skipping a silent expert skips only
  branches with nothing to offer, and the run is identical to the flat one. The architect
  layer is a worked example: its hands are the union of its operations' gates, and the
  route reproduces the flat run **tick for tick** (`test_experts.py`).
- **The completeness obligation factors.** The flat mechanism's "support completeness"
  (D49/`agent_net` §2: every agent-eligible operation must be proposed) is one global
  authorial duty. Here it becomes **one duty per expert** — *does this hand cover my own
  operations?* — checkable locally, and composable: a new expert carries its own proof, it
  does not re-open the global one. That is the M+N structure again (`patterns.md` §1): a
  global obligation (M×N) becomes per-expert obligations (M+N).
- **A silent node is loud.** "No hand at this pool" is a *local* fact you can report, unlike
  the flat mechanism's single global "nothing applies". The failure is attributable to a
  node of the tree, which is the diagnosability a blackboard wants.

So the honest comparison is not "complete vs incomplete". Both mechanisms require the
author to get coverage right; the tree makes that requirement **local, nameable and
composable**, and it buys the pruning and the tuning below with it.

## 3. Why tuning shrinks

In a flattened pool every expert's trust competes with every other's, so scoring one well
means accounting for all of them — the pairwise cross-product. A tree bounds the competition
at each decision: an expert competes only with its pool-mates, and the pool (with its
controllers) competes as **one** member at the level above. Two experts that never share a
pool never need to be compared, and that is a *stated* property of the topology, not an
emergent one. The tuning cost becomes proportional to the **edges of the tree**, and the
edges are visible: each pool's controllers are its own, so a term added to one pool cannot
perturb its siblings.

The cost is honest: **the partition must be stable under the real couplings.** If two
experts in different pools interact, no pool controller can express it — the coupling has
to be lifted into a common ancestor, so the tree must be a *may-interact* clustering. Build
a single root with all experts as children and you have rebuilt the flat pool; the win is
*narrow branching × depth*, not a wide shallow tree. This is the same question
[`expert_cooperation.md`](expert_cooperation.md) §10.1 asks: the tree is the mechanism that
decides whether cooperation **composes** (each level drops only its own violation, weights
stay additive) or **multiplies**.

## 4. Packing and distribution

An **expert is a pack**, and so is a **pool**:

- The new types (`lr:Expert`, `lr:Pool`, `lr:PoolController`) are recognized by
  `definitions.py`, so a pack carries experts exactly like operations and controllers: a
  `.lr.zip` ships them, `lr:extends` layers them, and the usual "definitions vs knowledge"
  split applies (the hand's blank nodes travel with the expert).
- **Adding an expert is a line.** It declares `lr:owns`, a hand, and a manifest; the pool it
  joins adds one `lr:member`. **Adding a preference is a line too:** a controller names the
  pool it scores (`lr:pool`) and the pool sums it — so a pack steers a borrowable pool
  without editing the pool or the other controllers (*wrap, don't amend*). Nothing global
  is recalibrated — contrast a neural router, where a new expert is a new column and the
  gate must be retrained (see §6).
- **The manifest is the trust surface.** The fields a pool controller reads — `lr:weight`,
  and any `ar:`/shared terms for capability, cost, risk, scope — are the expert's interface
  to its parent, the same way `lr:where` is its interface to the engine. A pack ships the
  fields; the pool ships the reading; the *values* stay the project's ("share the language,
  not the values", `patterns.md` §2).
- **Trust composes, and must be auditable.** A composite expert is trusted for its members,
  so a parent that ranks a sub-pool is trusting the sub-pool's controllers. The manifest of
  a pool is its members' aggregate; the "show the drop" rule (`patterns.md` §2) applies — a
  parent must be able to see which member a sub-pool chose, or trust launders.

## 5. What is built

- Engine (`experts.py` + `engine.py`): load experts/pools/pool controllers; the router
  (`_route`, `_pool_order`, `_pool_run`, `_pool_rank`, `_intensity`, `_raises`); `_pick` and
  the built-in proposer's `_builtin_all` walk the routed order instead of the flat one. A
  pool sums the weighted scores of the controllers that name it (`lr:pool`); ties by IRI.
  A controller may also return a per-member `?intensity`, and a node's hand intensity
  (`lr:intensity`) is injected into `GRAPH lr:hands` for its parent. The engine also keeps a
  **decaying momentum** per node (the winning path gains 1 each applied tick, all decay by
  `momentum_decay`) and injects it as `lr:momentum`. **With no `lr:Pool` the tick is
  byte-identical to D34/D36.**
- Lints (`lint_pools`): a controller that names no pool (it scores nobody), and one that
  can't tell its members apart (the D34 lint, one level up).
- `examples/architect/layers/experts`: the three base tiers (`provide` score 3, `repair`
  score 2, `tidy` score 1) re-expressed as experts in one pool, wrapped — the base model is
  not edited. Four summed controllers name the pool: `tierTrust` (reads `lr:weight`), the
  active-but-inert `steered` (reads the `lr:trust` slot from the sheet), and two off by
  default, `repairOnDrift` and `inertia`. The run is unchanged, tick for tick.
- `engine/tests/test_experts.py`: the architect identity, the routed pick agreeing with the
  unrouted `choose(applications())`, a synthetic two-level tree, hand-raise pruning, a trust
  flip, **two summed controllers** on one pool and a toggle, **intensity** (declared, a
  controller computing it, and a parent reading a sub-pool's), **inertia** (the momentum
  decays and awards the path; a flipper swaps experts every tick, momentum holds the
  incumbent), **steering** (a sheet `lr:trust` moves the winner live), the lints, and the load
  checks (double ownership, unknown member, cycle).

## 6. MoE, for grounding

This is the classical **Hierarchical Mixtures of Experts** (Jordan & Jacobs, 1994): gate
networks over a tree of experts. Modern sparse MoE adds the engineering: a cheap learned
gate, top-k, a capacity bound, and **load balancing** against expert collapse.

What to steal: *(a)* route cheaply before computing; *(b)* against collapse, an explicit
**floor/quota** so a never-trusted expert can still earn evidence — the analogue of
`agent_net` §9's random floor; *(c)* never drop silently: MoE catches an overflow token on a
residual path, so a skipped branch should fall through to a floor expert or the stop.

Where this differs from MoE: the router here is **authored and readable** (SPARQL over the
manifest), not learned-and-opaque, and it is **local**, so experts compose without router
surgery. The price is the price of interpretability: **no gradient repairs a bad pool
assignment** — the partition has to be right by design (§3).

## 7. Open questions

0. **The router memory is session-only (a listed limitation).** Momentum lives in the engine
   and resets when the model reloads. It is *reconstructable* — the journal records the
   applied operation every tick — so to survive a restart and to replay under D52 it should be
   rebuilt from the journal; the journal stores the operation **name**, so that is a small
   follow-up (store the IRI, or match by name). Not built.
1. **The coverage lint.** Make "this hand over-approximates my operations' preconditions"
   checkable (reuse `readsets.py`), so the truncation guarantee is enforced, not just
   argued. Deferred.
2. **The manifest vocabulary.** What a pool controller may read ("capability", "cost",
   "risk", "scope"), as shared terms — the interface of an expert.
3. **The floor.** A reflex member per pool (always raises), so an empty node degrades to an
   explicit stop, never silence — D21's principle at the router.
4. **Learning the trust.** `(context, raised hands, chosen expert)` is a routing label; the
   activity log already records choices. Fit the pool controllers (small, per-pool) from it.
5. **Cross-pool coupling.** When two experts in different pools interact, where is the
   common ancestor? This is §3's boundary and `expert_cooperation.md`'s load-bearing one.
6. **The UI.** Show the route: who raised a hand, who won each pool, what was pruned.
