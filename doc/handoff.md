# Handoff for development

*Current tasks and open points only. The system as built is in [`guide/system.md`](guide/system.md);
settled decisions in [`adr/`](adr/README.md); ideas still in discussion in [`notes/`](notes/);
the docs map in [`README.md`](README.md).*

## Current tasks (pick one)

- **action proposers & the miner — the [`domino.md`](notes/domino.md) direction; first slices built,
  green.** The settled model: **operations** are coarse **waypoints** (authored; assembled, then
  executed like a tool call); **judges** are the always-on facts (the rename of the old "derivation");
  **action proposers** are small, self-scored moves that *compete* — highest **bucket** above its own
  **threshold**, best score within, `lr:Normal` / `lr:Override`. They are **not all hand-written**:
  the system **mines** them, an author **approves**, then the weights **tune**. The ground is the
  **vocabulary** alone; the **transformations** are discovered. **No LLM** — the system composes a
  **template library** (condition fragments + change fragments), never free SPARQL. Learning is
  **hop-by-hop**: the episode is *state at a waypoint → the operation taken* (a direct edit is a
  modelling signal, not a label).
  **Built:** `engine/loopingrules/actions.py` (load + score an `lr:ActionProposer`); action proposers
  are first-class definitions the engine loads (`definitions.py` `DEFINITION_TYPES`,
  `Engine.reload_model` → `engine.action_proposers`); `bench_actions.py --check` (load, score by
  considerations, activation by judge, buckets/preemption); `bench_miner.py --check` (mine a waypoint
  rule per operation from real `train-trip` episodes — contrast +1.00 — emits a draft the engine
  loads, shuffled control not recovered); `bench_changes.py --check` (anti-unify observed diffs into a
  change template — shared predicate, typed variables, the recovered join — emits a draft, refuses
  shapeless diffs). **The tick drives action proposers now** (`Engine.step` → `decide_actions`):
  a judge's report wakes the proposers that name it, the highest bucket above its threshold wins,
  the best score within; **the SHACL shapes do not gate an action** (reaching a valid state may mean
  passing through an invalid one; the change is journalled `validated false`); a model with no action
  proposer is byte-for-byte unchanged, and when both exist the ordinary operations still run while no
  action is awake (the "alongside" slice). Suite green (`pytest engine/tests`: 500 passed, 21
  skipped); `bench_actions` prepares the board with the operations, then reads the proposers.
  **The miner's held-out number is an engine-replay check now** (`bench_miner.py --check`, Part 6):
  the mined `lr:ActionProposer`s — with the contrast carried as the `lr:weight` — are loaded and run
  through `Engine.decide_actions` on the held-out waypoints; the engine's own pick reproduces the
  standalone number (1.00; the shuffled control 0.25 through the engine too).
  **The change library runs on real edit traces** (`bench_changes.py --check`): it reads a real
  journal (`examples/architect/.lr`), groups each `edit` transaction by the shape of its change, and
  anti-unifies the recurring one — *creating a review* — into a template (`?sub a rev:Review ;
  rev:about ar:proj ; rev:lens ?lens`, with `?lens` typed `rev:Lens` by the before state, layers
  included). The mixed shapes of the session, a single observation, and train-trip's non-recurring
  edits are all refused. (Caveat: `ar:proj` stays constant because every observed review was about
  it — a template is only as general as its observations.)
  **A consideration carries a value now** (the representational gap, closed): `lr:value` is a numeric
  expression over what the consideration's pattern binds, so it contributes `weight * value`, and the
  final squeeze is order-preserving (`s / (1 + |s|)`) instead of a clamp. The learner's score
  `Σ wᵢ·fᵢ` is then exactly `lr:combine lr:Sum` over considerations `[ lr:value "fᵢ" ; lr:weight wᵢ ]`.
  Suite green (`pytest engine/tests`: 503 passed, 21 skipped); `bench_actions` Part 6 shows the gap
  flowing into the score.
  **The weight fit lands on considerations** (`bench_fit.py --check`): `learn_recovery`'s learner fits
  the candidate weights (price, changes, late) on the real `train-trip` decisions, and they are
  emitted as an `lr:ActionProposer` whose considerations carry each feature as an `lr:value` and the
  fitted weight as `lr:weight`. The engine's own tick reproduces the operator's train **0.95**
  (always-cheapest 0.68, chance 0.11); a shuffled-choice fit recovers 0.32.
  **The acquisition record closes the loop** (`bench_record.py --check`): the tick writes each
  autopilot action decision (choice + full support) to the activity log; the miner rebuilds every
  context from the record and fits; the replay re-runs the *recorded* contexts and reproduces the
  choice (0.95, shuffled 0.32). So one captured decision feeds the miner and the replay.
  **The assembly is built** (`bench_assembly.py --check`): an operation declares the node it
  assembles (`lr:subject`) and the inputs it needs (`lr:input [ lr:param ; lr:class ; lr:via ]`); the
  engine **compiles a judge** per input (`<subject> lr:openInput <via>` while it is absent); fine
  action proposers fill one per tick; the operation then **runs in the tool phase** — the same place and
  timing as a tool call (a call is a call), and it is *not* a D34 candidate (`pick` never selects it).
  With no fillers it never runs. **No operation-level fit** — an operation is built and run, not ranked.
  **The migration gate is passed** (`bench_migrate.py --check`): `examples/call-protocol` (three
  operations + a driver controller, D34) is expressed with action proposers and the run is unchanged
  (the existing test untouched). The finding: the driver's soft score was **redundant** there
  (applicability decides), so the migration drops it — a cleanup may remove only what a migration
  *proves* redundant, example by example (**not** wholesale: 41 controller uses, 25 `lr:steps`, 15
  experts, and the tools still run the old path).
  **Move (1) is done — the redundant deletion, shipped.** `examples/call-protocol` now *is* the
  migrated form: `cli:ask`, `cli:adopt` and `adder:sum` are `lr:ActionProposer`s and `req:pendingFirst`
  (the driver controller) is gone from its `layers/requests` copy. The run is unchanged
  (`test_call_protocol.py` untouched, green); `bench_migrate` now freezes the old form (`ORIGINAL_*`)
  so the gate still compares old against new. `cli:Sum req:servedBy adder:sum` stays — it is the
  protocol's *capability declaration* (orchestration.md §5), not the driver's data, so the gate does
  not license deleting it. The corpus moved with it (`bench_knowledge_cost`: 174 op instances / 152
  distinct; the driver's copy group shrank to 3, `dup_ops` and references unchanged).
  **Move (2) is done — the case where the controller is load-bearing.** `bench_migrate_folders.py
  --check` migrates `folder-scan` + `big-folders` to action proposers with the run unchanged, and
  nothing is deleted: it names what the old mechanism provided — **a judge** (a consideration can't
  `COUNT`, so the pack's "big folder" test became the `ex:isBig` judge, and the *pack's successor
  is that judge*: it signals, it does not score), **a floor below zero** (`D34` is a pure ranking, so
  `lr:Normal lr:threshold -1`; a floor at 0 stalls the run), and **one sum** (the two-level score
  collapses). So the "delete what a migration proves redundant" rule cuts both ways — a migration can
  also prove something is *load-bearing*.
  **Move (3), part 1 — the rename is done.** The role word is now **judge** everywhere: the term
  `lr:Derivation` → `lr:Judge`; `derivations.py` → `judges.py` (`Derivation` → `Judge`,
  `load_derivations` → `load_judges`, `engine.derivations` → `engine.judges`, `dropped_derivations` →
  `dropped_judges`); the `derivations.ttl` files → `judges.ttl`; the authoring preview kind
  `derivation` → `judge`; and the UI / API too — code, models, tests, benches and docs. The *output*
  word stays: the triples are still **derived** (`Derived`, `engine.derived`, the API `derived`
  field) — that names the result, not the role. Suite green (509 passed), benches green.
  **Move (3), part 2 — the bridges are settled.** The coexistence fallback is now one named place —
  `Engine._ordinary_tick`, with the honest comment (the original D34 path, until every move is an
  action proposer) — so it reads as deliberate, not accidental. And the new mechanism is wired into
  the authoring surface: an **`lr:ActionProposerVocab`** (the model view now autocompletes
  `lr:consideration` / `lr:combine` / `lr:listensTo` / `lr:priority` / `lr:threshold`), an authoring
  **preview** (kind `action`: its candidates and each one's utility, like the controller preview), a
  UI starter **template** for a new action proposer, and the **template check** at load — the parity
  with `load_operations` (`lr:insert`/`lr:delete` must parse; a DELETE may not make blank nodes).
  Suite green (**512 passed**); the action benches green; the UI typechecks.
  **The two-jobs migration is done — Phase 2's negotiation, for real.** `bench_migrate_two_jobs.py
  --check`: unlike `call-protocol`, the soft score *returns* — two actions apply each competition
  (grant A's frame, grant B's), so the score decides; and the migration makes it **data**: the
  per-requester priority is a fact (`job:B job:servePriority 2`) a consideration reads, replacing the
  hand-written controller (`job:serveBFirst`), and the explicit stop op (`job:wait`, D21) is redundant
  (the model stops on its own). Nothing in `examples/` changed — the bench is the gate. So all three
  migrations are done; the engine still carries the old path for the rest.
  **Move (3), part 3 — the proposer net is retired (D35–D37).** Its only users were the `rubik-show`/
  `rubik-solver` packs (the solver was the engine's one in-process code proposer), so those examples
  are gone and the net is deleted: `proposers.py`, `proposer_code.py`, `Engine.decide` and the D35/D36
  wiring, `lr:Proposer`/`lr:ProposerVocab`, `lint_proposers`, the authoring preview, the API/CLI
  code-trust (`--trust-code`, proposer-code approvals in `trust.py`), and `test_d35/36/37`.
  `Record`/`TickReport` moved to `reports.py` (the action tick uses them); the shared `Trigger` moved
  into `experts.py`. The engine's only tool is a `lr:ShellCall` — external code no longer has an
  in-process role. Suite green (**458 passed**); the UI typechecks. (D35–D37 retired; `adr/README.md`.)
  **Next moves (pick one):** (1) the **ask** — elicit the atom the machine must not invent
  (`grounding.md` §2); (2) **marker invention** (mine the residual, classify its shape, emit a bundle);
  (3) fold the rest of the old path (controllers, `lr:steps`, guards), example by example. Falsifiers
  live in the benches and in `domino.md`.
- **the map, the judges, and the reuse ledger — steps 1–3 built, green** ([`reuse.md`](notes/reuse.md)).
  The design that maximizes reuse: the sheet's state space is a **map** (states + rules); a request is a
  **goal-condition**; the system **navigates** by **judges** (structured deltas on waists) and
  **controllers** (policies over deltas — *separate*: `m + n`, not `m × n`); the **closure rule** keeps
  it additive (a recurring cross-waist interaction becomes a **coordinate**); **patterns are macros**
  (cached paths). Contrast: **support, not bridges** — CYC imported microtheories (pairwise); we match
  rules against the sheet (local, bounded by read sets). **To measure:** the **reuse ledger** (the six
  joints) and **fork height** on the corpus — and whether today's controllers **embed** their judges
  (they do: the scoring reads operations, not deltas). **Built, in order:** (1) a **judge** as a
  *separate* judge — a structured **delta** on a waist; (2) a **controller over deltas** — score
  operation applications by the delta frames; (3) a **goal as a bundle of judges** — all three, green
  (see the result below); (4) the **closure rule** as a lint (a recurring cross-waist dependency ⇒ a new
  coordinate) — **next**. Falsifier: a definition that depends on the *context*, not the waist, or the
  closure rule not firing — the bet decays to `m × n`.

  **Result (2026-12-28) — steps 1–3, green.** `engine/benchmarks/bench_judge.py --check`, on the **real**
  substrate (`bench_effects_accrual`: real `loans.py` via `pyast`, the real definition). Reading:
  - **a judge is a `lr:Judge`** (not an operation — a controller can't confuse a judgement with a
    move), writing a **structured delta**: `?f effx:delta ?d . ?d effx:on effx:basis ; effx:target 360 ;
    effx:got 365`;
  - **a reader reads the delta with no comparison in it** — today's fix (`bench_frame_growth`'s ACTBACK)
    still carries `FILTER(?e != ?e2)`; the delta reader does not;
  - **the delta *is* the action's parameters** (365 → 360; the rounding delta → an unwrap);
  - **the ledger, on the reader:** grow the judge set (a 3rd coordinate) — a **bundle** reader
    (`?d effx:on ?coord`) is **byte-identical**; an **enumerating** reader is **+1 per coordinate** — the
    `m+n` vs `m×n` mechanism, measured;
  - **a goal is a bundle of judges**: conforms iff the delta bundle is empty;
  - **a controller over the deltas** (`effx:preferAddressingTheDelta`, an `lr:OperationController`) reads
    the bundle and scores a fix that *addresses* an open delta 1, a report 0 — and **composes with a new
    judge untouched** (+1 judge + a join; the enumerating controller is edited);
  - **judges over judges are already the DAG case of D38** (a *stack*, or "hidden layers"): a
    summary over the delta layer runs in order; a *cycle* is refused (no fixpoint). The *projection* could
    be a judge too — then the stack is facts → coordinate → delta.

  **Open (out of this slice):** a controller — and a judge — **cannot read the model's own triples
  about an operation**: a fact whose subject is `a lr:Operation` is folded into the *model*, not the view.
  So the pack's **thin join** (`waists.md` §14: the operation↔coordinate mapping) has no home a controller
  can read, unless it is keyed on the *coordinate* (`effx:basis effx:addressedBy effx:fixBasis`, which
  stays knowledge) or the engine exposes the model to controllers. Also: the **meter** (the six joints on
  the corpus); the real `accrual-check` split (make `chk:compare` a judge/delta, its reporter a controller).
- **purchase's bridge** — a judge placing the chosen quote's `buy:total` on the request, so
  `hub:budget` gets a second real binder and the hub pays rent (the "road must have the same shape"
  wall).
- **D57 — done.** `readsets.py` resolves the **bounded universe** at load (`reads(query, universe)`,
  knowledge as the universe): bounds by class membership, binding, **chaining** (a role through a
  use) and **finite paths**; `ar:select`/`hub:overBudget` and the recipe interpreter read their small
  sets, the lint names an unbounded dynamic name, `test_reuse` and the suite are green.
  ([`readsets.md`](notes/readsets.md) §10, D57 **implemented**). Residual: a judge-written
  binding is out of scope (the universe is knowledge). Next: the **shape surface** (below) is now
  unblocked — but keep scaling it in **shape** terms first
  ([`shape_surface.md`](notes/shape_surface.md)): **the shape-transfer probe** (done) showed the
  shape is the unit; the library bundle is the next thing to price.
- **patterns as bundles** — a few architecture patterns (event-driven, hexagonal, …) as a
  `rev:Lens` + a `cr:RecipeUse`-like role binding, so a review both *reports* and can *apply* one.
- **the rule-aware lexicon** — `nl.py` follows the hub binding, so a hub word surfaces a slot in
  every domain; plus a double-binding lint.
- **the marker MVP, next step** — the ladder is **built and green**
  (`bench_flat_coding.py` → `bench_scoped_coding.py` → `bench_staged_coding.py` →
  `bench_learned_markers.py`, each with `--check`). Next: run **rung 4 against the real engine's
  candidates** (rungs 1–3 drive the engine; rung 4's episodes are synthetic), then build the
  **inventing-new-markers** experiment. ([`mvp_code_markers.md`](notes/mvp_code_markers.md) §11–14)
- **the effects map, after the probe** — the wide-deep probe is **built and green**
  (`bench_effects_wide.py --check`, six axes). Result: composition is linear (A); the state space
  closes under interference but not under free composition (B/E); the flow's read set is bounded —
  *but a role-binding rule reads `ALL`* (C → the **engine** track, D57/RETE); and axis D (the
  preliminary vocabulary delta) came back **k·m** — the hub's *rule* does not cross shapes. The
  probe picked the track: **the vocabulary delta** (below), then the engine.
  ([`effects_scaling.md`](notes/effects_scaling.md) §7, [`algorithm_tools.md`](notes/algorithm_tools.md))
- **the roles → a scope primitive (§1.15, Open 17)** — a marker's gate is duplicated into every
  operation it activates (rung 3 gates all four). Declare a **scope** once (the marker, its operand
  class, the operations it activates) and let the support gate *and* the scorer **reference** it. The
  lint: *the same gate repeated in N operations ⇒ declare a scope*.
- **the vocabulary delta** — the instrument is **built and green**
  (`bench_vocabulary_delta.py --check`). Reading: a **second goal** over the same code is **k+m** (the
  `py:`/`math:` vocabulary is reused); a **second domain** is its own vocabulary (the delta). Combined
  with the effect probe's axis D (the *rule* does not cross shapes), the next questions are the
  **shape** as the shared unit
  (a hub role *and* its join shape, [`hubs.md`](notes/hubs.md) §7) and the **engine** (C's `ALL`).
  ([`vocabulary_delta.md`](notes/vocabulary_delta.md) §10)
- **the shape-transfer probe — done, and it holds.** `bench_effects_wide.py` axis **D2** (green):
  a **shape-bound** rule (a `link` role) is **`k + m`** — it fires in domains of *differing topology*
  with a binding alone, and needs an **adapter** only where the graph's shape differs; the *word-bound*
  hub is `k · m`. So the **shape surface's** hypothesis holds
  ([`shape_surface.md`](notes/shape_surface.md) §7) — but it stays **deferred** until **D57 in the
  loop** (the shape-bound rule reads `ALL` today) and the library scaling confirm. Next: **D57's
  slice** (below).
- **a goal at scale (the paired-twin next slice)** — the funnel's AST-kind coverage is **closed**
  and generic checks **transfer** (`bench_paired_twin.py`); the open question is a **goal**
  (architecture / layering) over a real repository set, whose residual needs **per-repo knowledge**.
  Build it on a `pyfacts` tool (not yet written, [`code_manipulation.md`](notes/code_manipulation.md)
  step 1) and see whether the **shape** — how a repo names its layers — is shareable: the `k+m` vs
  `k·m` wall, on real repos. ([`expert_cooperation.md`](notes/expert_cooperation.md) §8)
- **define/discover the waists — done.** `bench_waists.py --check` (green) runs §8's two steps: the
  **inventory** (the `math:` ops, the `effx:` dimensions, the hub/recipe roles — each with
  *denotation / universe (D57) / algebra* and the goal that selects it) and the **business-shape
  corpus** (accrual / bracket / tiered / pro-rata / table) over the same two funnels (conformance +
  effects). Reading: the **scalar facets are additive**; the corpus's two **forks** — the **fold**
  (`math:sum`) and the **piecewise** (`math:Cond`) — were **funnel** extensions, not facet families,
  and both are **built** (`pyast` → model → `sympy_eq`, with tests); and **time** is **refused**
  (`chk:refuseInterval`: a definition reading a *period* gets `chk:Unchecked`) — the honest read, one
  consumer. So the corpus is additive over every shape; **table** (a lookup leaf) awaits a second
  consumer. ([`waists.md`](notes/waists.md) §10–13)
- **the knowledge-cost / frame-growth experiment — steps 1–3 built, green.** `engine/benchmarks/bench_frame_growth.py
  --check` measures the objective of [`policy_engine.md`](notes/policy_engine.md) §1.17. Findings: the
  **fixed ledger** (coordinates *and* the value-language writers + funnel stages + act-back ops) shows
  the corpus grew the **funnel / value-language**, not the coordinates; the **growth curve** is
  **steep over the base *kinds*, then flat** — every *composition* reuses, *including* a **nested
  fold** once `pyast` emits a fold as a **statement** (`total = Σ term`, so the model's name-resolution
  composes it; a tool fix, no new kind); and a **semantic contrast** (two frames disagreeing) forces a
  *relational* coordinate (`effx:differs`), *derived* — chosen for the backward direction. The
  **act-back (highering)** is measured: an op turns a finding into a change-request (node + line), and
  applying it closes the loop. **Step 2** (a second, structurally different finding — a stray `round`):
  the basis op does **not** carry the rounding finding, so the act-back is **one op per *coordinate***
  (the lens's way back), but keyed on the *coordinate*, not the shape — the one rounding op covers
  plain / nested / scaled shapes, so the highering grows with the coordinates (`k`), not the shapes
  (`k·m`). **Step 3** — the **goal matrix + the corpus** (`engine/benchmarks/bench_knowledge_cost.py
  --check`): a goal *is* a model, so the cost is read off the real files. 6 goals in 3 families;
  extending a base reuses its operations **unchanged** and adds **+1** op (M+N); a new base costs
  **+8 / +6 / +27**; the three bases share **0** operations. The **whole corpus** (`examples/`): 177 op
  instances, 155 distinct — **18 duplicated** across 11 byte-identical copy groups (the shared layers),
  with only **5** `lr:extends` — so cross-app reuse is **copy-paste, M×N**. **And it is *contingent*:**
  a linked layer loads identically, so the copy comes from `add_layer` (install writes bytes) and
  authoring, not the core. The move is to **reference/pin the shared pack** (with the front-sharing
  lens step) and re-measure. ([`waists.md`](notes/waists.md) §14–15)
- **the circles, the bootstrap, and the shortcuts** — design discussion recorded, first probes green
  ([`waists.md`](notes/waists.md) §16). `bench_bootstrap.py --check` (needs `nltk` + WordNet data, the
  new `bootstrap` extra): an existing library bootstraps the **circles** (the is-a hierarchy — 82 115
  nouns; **categories peak at depth 7** = the *basic level*, sweet band 6–9) and the **axes** (1 834
  antonym pairs) — but **not placements** (`truck`→`big` needs embeddings/ConceptNet). Correction the
  probe makes: the **sweet spot is where *categories* proliferate, not where reach is highest** (reach is
  monotone — the root reaches everything). `bench_rule_shapes.py --check`: the real rules form a **chain
  with a populated middle** (paths, not shortcuts; conformance depth 9). Next: the **placement** half
  (embeddings/ConceptNet), the **structure** of a bootstrapped waist (values + merge law), and the
  **expandable ratio** (which shortcuts expand into paths).
- **the bootstrap seed + the first domain pack** — `bootstrap/circles.ttl` is the base (`make.py` is a
  one-time bridge from the UK national curriculum, OGL; `--keep` picks the seed): **29 nodes** —
  Computing, Mathematics, and the two Design and technology *doing* strands (problem framing;
  evaluative and critiquing). The **first domain pack is bugfixing** (`bench_bugfix.py --check`, green),
  not code smells (which linters already do): the pack **localizes against a specification, decides a
  fix by *meaning*, applies it, and verifies** — **+2 ops** on the shared base, hung on the circles
  ([`waists.md`](notes/waists.md) §16). Next: make it a real **layer** (`examples/…/layers/bugfix/`,
  the packaging step), and author the next domain pack.

## Open points

**Policy engine / markers ([`policy_engine.md`](notes/policy_engine.md), [`mvp_code_markers.md`](notes/mvp_code_markers.md))**
- **The design hub is [`policy_engine.md`](notes/policy_engine.md)** (§1.1–1.18, P1–P14, Open 1–22):
  leaves & combiners, growth by lift-to-name, *time as a pack*, the Utility AI companion (§1.7), the
  marker sections (§1.9–1.11), HRL lesson (§1.10), sensing (§1.12), the **effects** layer (§1.13), a
  marker as a partial *decision* (§1.14), the **roles of a decision** (§1.15), the **language
  boundary** (§1.16), the **knowledge-cost objective** (§1.17: volume vs difficulty, the waist graph,
  fork height) and **where the policy lives** (§1.18: on the *lossy* steps, either direction — agency
  is *not* backward-only; a forward classification is a choice too). Open 19–22: the
  diagnostic-completeness lint, the knowledge-cost experiment, the round-trip lint and the
  **subshape-fit** feature (graded matching = *scoring, not gating*). The **marker MVP**
  ([`mvp_code_markers.md`](notes/mvp_code_markers.md)) is **built through all four rungs** (§11–14):
  *scoping* buys **calibration**, *staging* buys **tractability**, *mining contrasts* learns the operand
  from ~2 decisions; conclusion + caveats in §14. `P1`–`P14` are still *provisional*.
- **the marker MVP, next:** rung 4 against the **real** candidates; then **marker invention**.
- **inventing new markers** (growth, `policy_engine.md` §1.3) — designed, not built: **mine the
  residual** (the contrasts the current scopes can't explain), **classify its shape** (a *step* ⇒ a
  marker/gate; a *smooth* ⇒ a consideration/curve), emit the **bundle** (predicate + readers +
  termination), price the **rent**, grow or retire. Heuristics: residual-compression (MDL),
  bottleneck/betweenness (subgoals). Keep the falsifier: no spurious invention.
- **outcome-driven discovery** — deferred: the HRL "unsolved core" (`policy_engine.md` §1.10).
- **the engine's open points:** soft-algebra operators (Open 4), canonical form (Open 1), the marker
  vocabulary/arity (Open 15), the objective with calibration (Open 13), the search (Open 5), mapping to
  today's mechanisms (Open 6).
- **why imitation is cheap** — the amortization argument, [`imitation_sample_efficiency.md`](notes/imitation_sample_efficiency.md).

**Language / orchestration**
- **repeat/until + the loop-breaker** (a state recurrence, not op-repeat;
  [`orchestration.md`](notes/orchestration.md) §5) — the last piece of the recipe program.
- **vocabulary review, still open:** item 1 — a `cr:Occasion` kind and the lint for an operation
  with **no prerequisite**; item 3 — re-search invalidation, generalized out of the project; plus
  the smaller **rest**/**withdraw** generalization.
- **negotiation (Phase 2)** — probed once (`examples/two-jobs`), not solved: a per-requester/per-agent
  weight and cross-operation arbitration. `intent.md` (below) is the answer in progress.
- **a recipe tie-break** for a select that ties (D36 merges tied solutions; `train:chosen maxCount 1`
  then fails at Adopt).
- **the shape surface** — designed, **deferred** ([`shape_surface.md`](notes/shape_surface.md)): a
  shapes-first authoring surface (shape + rule + binding) that unifies the **hub roles**, the
  `cr:RecipeUse`, and the **NL slot** layer (`nl.py`) into one *resolve-late, bound-the-universe*
  move, and makes **D57 intrinsic**. Build only if **the shape-transfer probe** (above) holds. Paths
  are sugar over roles; finite paths must enter D57's read set.

**Intent as data ([`intent.md`](notes/intent.md) §8, freshest direction)**
- First slice: `lp:Want` + one per-source scorer + the floor controller; re-express
  `req:pendingFirst` as a rule writing a want per pending frame; keep the *choices* unchanged;
  assert the **base stays domain-blind**. Then a derived-want rule (two jobs, one machine).

**Falsification (longest-standing)**
- **the human falsification** — the user drives manual sessions on `train-trip`; the analysis
  reconstructs each decision's context from the journal and looks for a context-keyed signal. Run it
  **natural**, record the ask/answer as well as the choice, classify each skip (ranking label /
  coverage gap / direct edit). The synthetic recovery (D51) and the `--replay` dry run (D52) are
  done. ([`agent_net.md`](notes/agent_net.md) §13, [`grounding.md`](notes/grounding.md))

**Vocabulary instrument / acquisition**
- **the vocabulary map** — one model graph (terms × definitions) yielding coverage, liveness, loops,
  counterparts, synonyms; the acceptance criteria for rule acquisition (`slm.md` §2–3). First slice:
  the **coverage check** on `architect`/`review`. ([`vocabulary.md`](notes/vocabulary.md))
- **the model's control flow** — writes enabling reads = a guarded Petri net; SCCs / dead rules /
  sinks, then bounded reachability from a seed. ([`vocabulary.md`](notes/vocabulary.md) §6)
- **the lexicon flywheel, step 2** — a learner aligning spans to terms, emitting candidate
  `skos:altLabel` lines + a check report, **unapplied**; per-pack `lexicon.ttl`.
  ([`vocabulary_learning.md`](notes/vocabulary_learning.md))
- **the paired twin** — a **first slice is built** (`bench_paired_twin.py`, `--check`). Over the
  venv's `site-packages` (**3979 modules, 64 packages**) the twin is **fair** (T1 == T2 on every
  check), generic checks **transfer** (~24 of 64 packages -- not bespoke), and the funnel's AST-kind
  coverage is **closed and dense** (101 kinds, residual → 0, a **2-kind** tail). Next: a **goal** at
  scale (architecture/layering) — expected **bespoke per repo** unless the *shape* is shared.
  ([`expert_cooperation.md`](notes/expert_cooperation.md) §8)

**Experts ([`experts.md`](notes/experts.md) §7)**
- the coverage lint (via `readsets.py`); the manifest vocabulary (capability/cost/risk/scope); a
  reflex-floor member per pool; learning the trust; cross-pool coupling; the UI showing the route;
  **the router memory is session-only** (reconstruct momentum from the journal).

**UI / apps**
- blank cells with grey hints; readable names (the trip is a `gen:` name); authoring checks (refuse
  unknown `lr:`/`sh:` terms and malformed shapes; warn about unbound variables).
- a **genuinely differently-shaped** app (a message deliverable; a non-ordinal choice; an iteration)
  or a two-agent competition — `purchase` confirms transfer but is the same shape as train's.
- D37 proposer UX: the UI doesn't show the net's inner outputs; proposals aren't journaled; a WASM
  tier for proposer code.
- filtering applications in the backend (~1.8 ms each, ~1 s at 600); a "start empty" page; tutorial
  lessons that write a model; export chosen definitions as a pack; `.lr.zip` doesn't carry scripts
  and trust should pin a project tool's hash before it does; `lr serve .` shows a blank project name;
  retake `guide/assets/ui.png` and the README screenshots.
- the **book** (`book/`) — the guided tour (mkdocs Material): the matrix, F1–F3, and a *how a decision
  is made* chapter; **publish** with a push + Pages (`.github/workflows/book.yml`); regenerate the
  audit with `python book/generate.py`.

**Engine / misc**
- the **MCP server** (D25): tools post to `lr:in`, read `lr:out`, run; direct edits per project still
  to build.
- **SHACL's cost** — a native checker for the local subset `split_shapes` already identifies; pySHACL
  stays the reference. A candidate, not the focus.
- query time limits for shared models (D18); `lr:extends` **version pinning** (D28 lets packs extend
  packs; installing/disabling a layer is the real gap); loop detection as a warning (D8); the D36
  temperature of operation preferences at the selection; forbidding variable predicates in
  `lr:where`/guards; a non-cube example; **rubik**: re-map the cube onto a **3d-geometry waist** (a
  geometric coordinate) rather than the facelet encoding (noted 2026-12-28); named graphs (full SPOG)
  and learned controllers — later.
- the CLI isn't covered by tests.

## Working agreements with the user

- **Commits and PRs list only the user as author: no Claude co-author or attribution lines.**
  Overrides any default.
- **Discuss before building big things** — short design discussions with a recommendation, then
  build.
- **Prefer conventions over engine features**: if something can live in the model, it should (D16).
- **Models and controllers are pure data**: no user code; sharing stays safe (D9).
- **Light theme by default** (dark is a toggle); keep screenshots current.
