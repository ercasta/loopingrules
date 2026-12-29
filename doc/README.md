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
- [`patterns.md`](notes/patterns.md) — patterns and antipatterns; the recipe language (§4).
- [`mnk.md`](notes/mnk.md) — the m,n,k family: tic-tac-toe and four-in-a-row lowered onto three
  inner packs (`turn`, `grid`, `game`); questions as goals that gate the moves.
- [`ask.md`](notes/ask.md) — question answering as a waist: judges pull, a winning action proposer
  commits the answer; the request/answer ports; a sentence's transformations to awaken the protocol.
- [`grounding.md`](notes/grounding.md) — where reasoning bottoms out, and what to share.
- [`expert_cooperation.md`](notes/expert_cooperation.md) — what "scaling" means; the stress ladder;
  the paired twin.
- [`experts.md`](notes/experts.md) — a hierarchical router over the owners of operations.
- [`hubs.md`](notes/hubs.md) — shared vocabulary packs, and the highways through them.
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
- [`code_manipulation.md`](notes/code_manipulation.md) — the code-manipulation plan (paused, not
  dropped).
- [`train_planner.md`](notes/train_planner.md) — the train-trip author-side draft.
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
