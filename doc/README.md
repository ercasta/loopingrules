# Documentation

Three kinds of document, kept apart:

| Kind | Where | What |
|---|---|---|
| **Current system** | [`../README.md`](../README.md), [`guide/`](guide/) | What is built today, and how to use it. |
| **Decisions (ADR)** | [`adr/`](adr/) | What was decided, each with a status. |
| **Design notes** | [`notes/`](notes/) | Ideas still being worked through — not decisions. |
| **Working** | [`handoff.md`](handoff.md) | Current tasks and open points only. |
| **The book** | [`../book/`](../book/) | The guided tour: how it works and why. Published to Pages. |
| **History** | [`history/`](history/) | Superseded plans. |

Rule of thumb: a **design note** may change or be dropped; a **decision record** is settled (or
explicitly superseded). When a note settles, it becomes an ADR record and the note stays as the
reasoning it links to.

## Current system — what is built

- [`../README.md`](../README.md) — the front door: what LoopingRules is, how to run and use it, and
  the UI screenshots.
- [`guide/system.md`](guide/system.md) — state, how to run, map of the code, performance, gotchas.
- [`guide/vision.md`](guide/vision.md) — the original vision.
- [`guide/rubik.md`](guide/rubik.md) — a worked example (the cube).
- [`guide/assets/`](guide/assets/) — screenshots.

## Decisions (ADR) — what was decided

- [`adr/README.md`](adr/README.md) — the index: every record (`Dn`) with its status.
- [`adr/decisions.md`](adr/decisions.md) — the records themselves.

Statuses: **proposed** · **confirmed** · **implemented** · **partly implemented** · **superseded** ·
**deferred**.

## Design notes — what we are still discussing

- [`agent_net.md`](notes/agent_net.md) — agents: proposers generate, a net of rescorers chooses;
  learning from traces.
- [`intent.md`](notes/intent.md) — intent as data: wants, a base scorer, a net over wants.
- [`imitation_sample_efficiency.md`](notes/imitation_sample_efficiency.md) — why imitation is cheap:
  the amortization argument.
- [`patterns.md`](notes/patterns.md) — patterns and antipatterns; the recipe language (§4).
- [`domino.md`](notes/domino.md) — the engine's mechanism, settled: operations as waypoints, judges as
  always-on facts, action proposers as self-scored competing moves; the miner and the template library.
- [`mnk.md`](notes/mnk.md) — the m,n,k family: tic-tac-toe and four-in-a-row lowered onto three
  inner packs (`turn`, `grid`, `game`); questions as goals that gate the moves.
- [`games.md`](notes/games.md) — games as the system's testbed: what it adds over a game-engine
  library, the "taking turns" waist, and the place-or-move probe (a slide composes over the derived
  layer; a *restricted* variant forks the `game` pack — the factoring lever).
- [`ask.md`](notes/ask.md) — question answering as a waist: judges pull, a winning action proposer
  commits the answer; the request/answer ports; a sentence's transformations to awaken the protocol.
- [`pack_authoring.md`](notes/pack_authoring.md) — authoring a pack from prose: the sectioned front
  door, the semantic grammar (sentence → shape), the section compile targets, and the two verifiers.
- [`matching.md`](notes/matching.md) — resolving words to shapes with a **cost** (not a distance): the
  closed vocabulary, a type as a **coordinate**, the two collapses, and the probe's controls.
- [`nl_mapping.md`](notes/nl_mapping.md) — the **bridge**: how a **loaded model** supplies the shared
  matcher's four inputs (lexicon, shapes, cues, names). Every element's *read* side is a shape, its
  *write* side a name; slice 1 is the hub half (a role surfaces a slot).
- [`translations.md`](notes/translations.md) — reading a shape as another shape: a judge-shaped pass
  that runs only in a **fallback overlay** when the tick would stall; the chain, its bounds, and the
  M+N it buys.
- [`interpretations.md`](notes/interpretations.md) — the state is free and **meaning is a reading**: a
  pack reaches material it does not name by **authored translations the engine searches** (not a role
  binding); there are only packs; the search is a delta stack with a per-node cursor and a visited set.
- [`rule_ir.md`](notes/rule_ir.md) — the **composable fragment** of a rule and its composition law:
  why full SPARQL resists composition, and what to borrow from Datalog and compilers.
- [`rule_triples.md`](notes/rule_triples.md) — rules as **first-class data**: a rule is a
  **`when / then`** pair — a declarative pattern *condition* and an imperative **graph-edit** *action*
  (`add` / `remove` / `swap` / `collapse` / `interpose`, each costed); SPARQL is dropped entirely and the
  pattern is matched directly; a computed value (a `COUNT`) is a **tool**, not a rule.
- [`assembly.md`](notes/assembly.md) — **the tower**: a prompt *assembles* a machine from waists and
  points it at a goal; a pack has three faces (machine / assembler / assembly-language) and four verbs
  (run / assemble / analyze / query); assembly recurses to the **machinery** (there is no algebra in the
  engine — a machine is simpler than its concept); **a theory is a machine**; the machines are **Petri
  nets** (the language is bounded; a tool is the Turing seam); and very different machines compose because
  the substrate is **uniform *and open***.
- [`conflict.md`](notes/conflict.md) — the **choice's home**: most machines decide almost every tick by
  *structure* (a gate, a bucket, a harmless tie), not by comparing scores — so prefer **engineering**
  the choice at assembly time to *tuning* it at run time, and keep the tuning surface small and named.
  The probe (`bench_conflict.py`) measures the four kinds of tick, the two widths, and a priority made
  into a gate with a byte-identical run.
- [`assemble.md`](notes/assemble.md) — **the assembler**: the spine. One noun (a machine: parts + judges +
  moves) and one dial (assemble · configure · score · ask); every other word — *goal, plan, contingency,
  repair* — is a name over judges (a view, or an acquisition when it must persist). The assembler is a
  **role** (a machine about machines, a pack like any other); the pipeline is **prompt → description →
  machine**; the check tests **form and meaning**; and an RDF class is added **only where the engine
  dispatches** (so: no class for "machine"). Built end-to-end (`bench_assemble` / `bench_derive` /
  `bench_bind` / `bench_prompt`): a landing is **select / bind / compute** (rules vs a tool), and the **NL
  lowering is the assembler run the other way** — one vocabulary, one cost, one ask. Folded as a **tool +
  a CLI verb** (`lr assemble`; `engine/loopingrules/assemble.py`); the six steps are now
  inventory / land / glue / adapt / check / configure, and the landings write **data only** (no definition,
  so assembly does not change the model or its version).
- [`machine building machines.md`](notes/machine%20building%20machines.md) — a **checkpoint**: the recap of
  the whole system audited line by line against what is built (**built / half / planned / claim**) — the
  assembler as a pack, the incomplete-requirement lowering, the glue and the adapt decision, the
  data-only machine — and the lines still ahead: judge/proposer activation, examples driving the
  search, and a search among candidate readings.
- [`router.md`](notes/router.md) — **the router**: the *first* thing a prompt meets (not the assembler) —
  which machine is it for, and what does it want? **Vocabulary-first** routing: a small fixed routing
  vocabulary decides the verb, each context's **surface vocabulary** (derived on the fly, re-exposing the
  packs it uses) decides the context, and a shared word is the honest **ask**. Built
  (`loopingrules/router.py`; `bench_router.py` / `test_router.py`): two machines on one sheet, precision@1
  5/5, and a shared word asks. **And the geometry** (`loopingrules/geometry.py`): a person names a
  **position** ("the upper left corner"), the `grid` pack exposes its axes as data, and the local parse
  composes them into a cell — one cell lands, a whole row asks.
- [`channel_routers.md`](notes/channel_routers.md) — **tentative, for discussion**: the channel-and-router
  architecture as the user put it — machines communicating over **channels**, with **shapes** flowing in
  them, and **a router at the receiving end of every channel** that either **delivers** the shape to the
  machine there or **interprets it to spawn** a new machine (usually *at* that channel, its input; several
  inputs obtained by **asking** on the others), with **the descriptions of the machines to build in packs**.
  It maps each piece to what exists (D25's channels built; the receiving router new; the spawn half), lists
  what is missing, and ends with **six open questions to settle before anything is built**.
- [`nl_machines.md`](notes/nl_machines.md) — **the end goal, in the settled form**: everything is natural
  language, in a **controlled form** — a small closed set of **keywords** gives each sentence its
  **form** (`when … then …` builds a rule, `requires …` a requirement, `call … with …` a tool call), and the
  registry of kinds is itself a **pack** (data, with a verifier per kind; the authoring sections and the
  recipe's control words are the same object, one level up and down). **And the point is the *binding***:
  a pack's terms are bound to **lower packs' terms by the vocabulary itself**, at run time, when a
  statement arrives on a channel — nothing declares which pack lowers to which (D61's `vocab:refines`, the
  readings' cost and fidelity, D60's compiled lookup, the ask threshold). A **first version can carry
  triples** (D25's messages: a *request*, never a fact), because the design point is the **channel**, not
  the payload. **The picture (§2a):** machines talk over channels and a **shape** flows in a channel; a
  **router sits at the receiving end of every channel** and either **delivers** the shape to the machine
  there or **interprets it to spawn** one (usually at that channel, so the channel becomes its input —
  several inputs by **asking** on the others); the **descriptions of the machines to build are in packs**;
  and there are **two routing levels** (the *sending* router picks the channel; the *receiving* router
  delivers or spawns). A pack is a set of **statements**
  (an identity + a surface, an offer or an ask); a project is **preprocessed** into a **map** of the
  vocabulary's dependencies (with **weights** — the learned part); the router and the assembler are
  driven by the map, and a statement that needs a computation **calls** it: ***call* the tool T *with*
  its arguments** is a **form** of its own — the one action that had no form — with the tool's declared
  slots as its **ports**, and the tool's **purity flag** choosing the phase (a pure tool computes while
  the machine is built; a tool that is not pure is a **run-time call**, a synchronization point,
  journalled). Works at run time too — a machine takes a message in at a **port** and gives new messages —
  and **the design point is the *channel*, not the payload** (a first version carries **triples**: D25's
  messages are *requests*, never facts). So a **statement is a message** (D25, built), and the ports are
  **channels** (`lr:in` / `lr:out`, `lr:text`, `lr:replyTo`), a
  post may only add (it can ask, never edit), and the user's command channel is **one seed among many**.
  The **floor** is of two kinds: a leaf is a **shape** (a rule or a library primitive, derived) or
  **code** (a pack's own algorithm judge, or a declared tool's **call**). And the flow **causes** the
  build: a statement whose terms are all floor is **computed**, one carrying a higher pack's term
  **builds** machinery (the vocabulary's **height strictly decreases** — the termination argument, and
  the compile's refusal), and only the **engine** builds (a post may ask, never build). The probe
  (`examples/nl-machine/` + `bench_nl_machine.py`) and its falsifiers (F1–F14) are §10.
- [`grounding.md`](notes/grounding.md) — where reasoning bottoms out, and what to share.
- [`expert_cooperation.md`](notes/expert_cooperation.md) — what "scaling" means; the stress ladder;
  the paired twin.
- [`experts.md`](notes/experts.md) — a hierarchical router over the owners of operations.
- [`hubs.md`](notes/hubs.md) — shared vocabulary packs, and the highways through them.
- [`subsumption.md`](notes/subsumption.md) — subsumption as the **safe translation** (`rdfs:subClassOf` /
  `subPropertyOf`, always on), compiled into derived triples; the operand ladder for the first packs.
- [`boolean.md`](notes/boolean.md) — the first **pack**: boolean algebra (`and` / `or` / `not`) over
  predicates, compiled into derived booleans; the worked case on tic-tac-toe.
- [`shape_surface.md`](notes/shape_surface.md) — a shapes-first authoring surface over RDF (designed,
  deferred): NL, roles and paths as one "resolve-late, bound-the-universe" move; what decides it.
- [`waists.md`](notes/waists.md) — the waist as a **facet lattice** between business and code: facets
  = features = ports = signature; the number of waists as an MDL/rent optimum, per goal; the
  define-vs-discover method.
- [`reuse.md`](notes/reuse.md) — the design that maximizes reuse: the sheet's state space as a **map**,
  a goal as a **bundle of judges**, **judges vs controllers** (structured deltas), the **reuse ledger**
  and the **closure rule**; and **support, not bridges** (the CYC contrast). Designed, not built.
- [`readsets.md`](notes/readsets.md) — read sets, the `ALL`, and the closed universe (D57).
- [`vocabulary.md`](notes/vocabulary.md) — the vocabulary map as a model analysis.
- [`vocabulary_learning.md`](notes/vocabulary_learning.md) — learning the vocabulary from usage
  (the lexicon flywheel).
- [`slm.md`](notes/slm.md) — small language models: knowledge acquisition and NL input.
- [`orchestration.md`](notes/orchestration.md) — requests and answers; the recipe program.
- [`judges.md`](notes/judges.md) — judges as a policy: views vs acquisitions (D54).
- [`policy_engine.md`](notes/policy_engine.md) — the design hub for the policy layer: a judge never
  competes, only a *move* does; markers, the knowledge-cost objective, the language boundary.
- [`mvp_code_markers.md`](notes/mvp_code_markers.md) — the marker MVP through its four rungs (flat /
  scoped / staged / learned): calibration and tractability.
- [`multi_tick_utility_via_opaque_markers.md`](notes/multi_tick_utility_via_opaque_markers.md) — a
  seed: multi-tick reasoning via opaque markers (folded into `policy_engine` §1.13–1.14).
- [`markers_operations_cause_effect_maps.md`](notes/markers_operations_cause_effect_maps.md) — a seed:
  effects, dimensions and interference (folded into `policy_engine` §1.13–1.14).
- [`recap_and_layers.md`](notes/recap_and_layers.md) — a raw recap of the goal and the layers; the seed
  `policy_engine` was written from.
- [`code_manipulation.md`](notes/code_manipulation.md) — the code-manipulation plan (paused, not
  dropped).
- [`code_machine.md`](notes/code_machine.md) — Python as a value-producing machine, and assembling it:
  the next session's investigation (the rule language, the assembler's symbolic execution + examples,
  the round-trip printer, one accrual rule in a game and in code).
- [`train_planner.md`](notes/train_planner.md) — the train-trip author-side draft.
- [`example_traces.md`](notes/example_traces.md) — the retired examples kept as a high-level trace, to
  recreate on the new mechanism.
- [`architecture_pack_questions.md`](notes/architecture_pack_questions.md) — the review pack's
  question sample (data).
- [`algorithm_tools.md`](notes/algorithm_tools.md) — capability behind a boundary: pure algorithm
  tools over the graph, and when a WASM substrate earns its place.
- [`effects_scaling.md`](notes/effects_scaling.md) — scaling the effects map: the wide-deep probe,
  and what its outcome decides.
- [`vocabulary_delta.md`](notes/vocabulary_delta.md) — does knowledge-as-data scale? the
  vocabulary-delta experiment (a second goal / a second domain), and the `k + m` slope.

## History

- [`history/plan-v0.md`](history/plan-v0.md) — the v0 build plan (done).
- [`history/autotraining.md`](history/autotraining.md) — a seed: calibrate controllers by negative
  reinforcement from judges (folded into [`intent.md`](notes/intent.md)).
