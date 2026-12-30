# Decision records — index

Every record and its status. The full text is in [`decisions.md`](decisions.md); the
reasoning is in [`../notes/`](../notes/).

| # | Decision | Status |
|---|---|---|
| D1 | Architecture: Python core + TypeScript UI | implemented |
| D2 | Data: triples first, quads later | implemented |
| D3 | Operations: SPARQL-Update shaped, stored as RDF | implemented |
| D4 | SHACL acts as a guard on results | implemented |
| D5 | Controllers score resulting states, and their scores are summed | retired (by the action-proposer engine) |
| D6 | Learning is out of scope for now | superseded (by D49–D52) |
| D7 | Tools: shell first | implemented |
| D8 | Autopilot stops only when nothing is applicable, or when the user stops it | implemented |
| D9 | Models and controllers are pure data, with no user code | implemented |
| D10 | Tool calls need approval | implemented |
| D11 | User input is through the sheet | implemented |
| D12 | The applications list can be filtered | implemented |
| D13 | Direct edits can make the sheet invalid | implemented |
| D14 | Shell output is structured | implemented |
| D15 | SHACL-driven autocomplete for editing | implemented |
| D16 | Goals are a modeling pattern, not an engine feature | implemented |
| D17 | Persistence: seed + journal + snapshot | implemented |
| D18 | Sharing: `.lr.zip` exports | implemented |
| D19 | Controller packs (layered controllers) | superseded (by D28) |
| D20 | Controllers score actions, not only resulting states | retired (by the action-proposer engine) |
| D21 | Stopping is an authored no-op operation | implemented |
| D22 | Operations: parameters, guards, steps | implemented |
| D23 | Operation patterns use a subset of SPARQL; controllers are weighted | implemented |
| D24 | Named graphs: deferred | deferred |
| D25 | Input and output channels are a convention | implemented |
| D26 | The tutorial is a model | retired |
| D27 | A graph view of the sheet | implemented |
| D28 | Everything is SPO: packs carry complete features, and knowledge | implemented |
| D29 | `lr check`: run to rest, report, exit code | implemented |
| D30 | Matching on a pyoxigraph mirror; applications in a fixed order | implemented |
| D31 | A planning pack: methods, stages, cases and procedures; modules talk through requests and answers | implemented |
| D32 | Incremental SHACL: validate only where a change can matter | implemented |
| D33 | Keep candidates and scores across ticks; record changes instead of diffing | partly implemented (the read sets; the controller candidacy went with the old path) |
| D34 | Two-step scoring: rank the operations, then the winner's applications | retired |
| D35 | Proposers: a proposal phase between ticks, triggered by the change | **retired** (the net; doc/notes/domino.md) |
| D36 | Choosing reads only the current state; effects only for the winner; a net of proposers | **retired** (the net; doc/notes/domino.md) |
| D37 | Proposer code: declared reads, approved per project, shown in the UI | **retired** (the net; doc/notes/domino.md) |
| D38 | Judges: derived triples, kept up to date by the engine | implemented |
| D39 | Live authoring: build the model where the data is | implemented |
| D40 | The query box and Turtle paste; the model view's vocabulary and previews | implemented |
| D41 | Validation can be switched off; the shapes are then checked on request | implemented |
| D42 | A tool's output as Turtle | implemented |
| D43 | pyast: a Python function as triples, its body scoped to a task | implemented |
| D44 | accrual-check: code checked against a business definition | implemented |
| D45 | A package may start listening (2026-12-05) | implemented |
| D46 | Commands know their project: `LR_PROJECT` (2026-12-05) | implemented |
| D47 | An operation can ask the sheet to move to a thing: `lr:Focus` (2026-12-06) | implemented |
| D48 | Help is an operation per type (2026-12-06) | implemented |
| D49 | Agents: proposers generate, a net of rescorers chooses (2026-12-06) | superseded (by the action-proposer engine) |
| D50 | Stepping mode: the net proposes, the human gates (2026-12-06) | partly implemented (stepping ships; the net is retired) |
| D51 | The first learner: a synthetic recovery test (2026-12-06) | implemented |
| D52 | The context is rebuildable from the log (2026-12-06) | implemented |
| D53 | A common vocabulary as a library pack: a recipe as data (2026-12-07) | partly implemented (first slice) |
| D54 | Judges are a policy, not a default: views vs acquisitions, demand-driven (2026-12-12) | proposed |
| D55 | A hard constraint is a *dimension*: constraints as data, waived per dimension (2026-12-12) | implemented |
| D56 | A hub: a shared vocabulary pack other packs bind to (2026-12-12) | partly implemented (first slice) |
| D57 | A variable predicate bounded by a declared class has a finite read set (2026-12-12) | implemented (2026-12-27). |
| D58 | Memory: a ring of recent changes, kept current from the journal | implemented |
| D59 | Algorithm judges: a judge whose query is code | implemented |
| D60 | Translations: discover offline, apply at runtime | confirmed (the walk is built; the compiled lookup is not) |
| D61 | One vocabulary: a single node kind, one relation (`vocab:refines`) | proposed |

## Status legend

* **proposed** — a design note, not agreed.
* **confirmed** — agreed, not built.
* **implemented** — built and tested.
* **partly implemented** — a first slice is built.
* **superseded** — no longer current; the successor is named.
* **retired** — built once, then removed; kept as history.
* **deferred** — considered, not now.

## How to add a record

Append `## Dn. Title`, a `**Status:**` line, then the decision. Link the note in
[`../notes/`](../notes/) that carries the reasoning; if you supersede a record, say so in
the new one and set the old one's status to **superseded (by Dn)**.
