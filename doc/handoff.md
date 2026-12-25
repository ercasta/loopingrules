# Handoff for development

## Current tasks (pick one)
- **purchase's bridge** — a derivation placing the chosen quote's `buy:total` on the request, so `hub:budget` gets a second real binder and the hub pays rent (the "road must have the same shape" wall).
- **D57's slice: the domain-aware read set** — `readsets.py` resolves a **bounded universe** at load (`reads(query, universe)`): a dynamic name bounded by a declared class (a dimension, a role) has a finite read set, `ALL` only when the universe is genuinely open. Flip the two `ALL` assertions (D55/D56) and keep the D33 equivalence test green. ([`readsets.md`](readsets.md))
- **patterns as bundles** — a few architecture patterns (event-driven, hexagonal, …) as a `rev:Lens` + a `cr:RecipeUse`-like role binding, so a review both *reports* and can *apply* one.
- **the rule-aware lexicon** — `nl.py` follows the hub binding, so a hub word surfaces a slot in every domain; plus a double-binding lint.

## Open points

**Language / orchestration**
- **repeat/until + the loop-breaker** (a state recurrence, not op-repeat; [`orchestration.md`](orchestration.md) §5) — the last piece of the recipe program.
- **vocabulary review, still open:** item 1 — a `cr:Occasion` kind and the lint for an operation with **no prerequisite**; item 3 — re-search invalidation, generalized out of the project; plus the smaller **rest**/**withdraw** generalization.
- **negotiation (Phase 2)** — probed once (`examples/two-jobs`), not solved: a per-requester/per-agent weight and cross-operation arbitration. `intent.md` (below) is the answer in progress.
- **a recipe tie-break** for a select that ties (D36 merges tied solutions; `train:chosen maxCount 1` then fails at Adopt).

**Intent as data ([`intent.md`](intent.md) §8, freshest direction)**
- First slice: `lp:Want` + one per-source scorer + the floor controller; re-express `req:pendingFirst` as a rule writing a want per pending frame; keep the *choices* unchanged; assert the **base stays domain-blind**. Then a derived-want rule (two jobs, one machine).

**Falsification (longest-standing)**
- **the human falsification** — the user drives manual sessions on `train-trip`; the analysis reconstructs each decision's context from the journal and looks for a context-keyed signal. Run it **natural**, record the ask/answer as well as the choice, classify each skip (ranking label / coverage gap / direct edit). The synthetic recovery (D51) and the `--replay` dry run (D52) are done. ([`agent_net.md`](agent_net.md) §13, [`grounding.md`](grounding.md))

**Vocabulary instrument / acquisition**
- **the vocabulary map** — one model graph (terms × definitions) yielding coverage, liveness, loops, counterparts, synonyms; the acceptance criteria for rule acquisition (`slm.md` §2–3). First slice: the **coverage check** on `architect`/`review`. ([`vocabulary.md`](vocabulary.md))
- **the model's control flow** — writes enabling reads = a guarded Petri net; SCCs / dead rules / sinks, then bounded reachability from a seed. ([`vocabulary.md`](vocabulary.md) §6)
- **the lexicon flywheel, step 2** — a learner aligning spans to terms, emitting candidate `skos:altLabel` lines + a check report, **unapplied**; per-pack `lexicon.ttl`. ([`vocabulary_learning.md`](vocabulary_learning.md))
- **the paired twin** — price the blackboard (and a hub: `k+m` vs `k·m`); it does not exist yet. ([`expert_cooperation.md`](expert_cooperation.md) §8)

**Experts ([`experts.md`](experts.md) §7)**
- the coverage lint (via `readsets.py`); the manifest vocabulary (capability/cost/risk/scope); a reflex-floor member per pool; learning the trust; cross-pool coupling; the UI showing the route; **the router memory is session-only** (reconstruct momentum from the journal).

**UI / apps**
- blank cells with grey hints; readable names (the trip is a `gen:` name); authoring checks (refuse unknown `lr:`/`sh:` terms and malformed shapes; warn about unbound variables).
- a **genuinely differently-shaped** app (a message deliverable; a non-ordinal choice; an iteration) or a two-agent competition — `purchase` confirms transfer but is the same shape as train's.
- D37 proposer UX: the UI doesn't show the net's inner outputs; proposals aren't journaled; a WASM tier for proposer code.
- filtering applications in the backend (~1.8 ms each, ~1 s at 600); a "start empty" page; tutorial lessons that write a model; export chosen definitions as a pack; `.lr.zip` doesn't carry scripts and trust should pin a project tool's hash before it does; `lr serve .` shows a blank project name; retake `doc/ui.png` and the README screenshots.

**Engine / misc**
- the **MCP server** (D25): tools post to `lr:in`, read `lr:out`, run; direct edits per project still to build.
- **SHACL's cost** — a native checker for the local subset `split_shapes` already identifies; pySHACL stays the reference. A candidate, not the focus.
- query time limits for shared models (D18); `lr:extends` **version pinning** (D28 lets packs extend packs; installing/disabling a layer is the real gap); loop detection as a warning (D8); the D36 temperature of operation preferences at the selection; forbidding variable predicates in `lr:where`/guards; a non-cube example; named graphs (full SPOG) and learned controllers — later.
- the CLI isn't covered by tests.

## Decisions (standing)
- **Everything is recorded in [`doc/design.md`](design.md) (D1–D57).** Design notes: [`agent_net.md`](agent_net.md), [`intent.md`](intent.md), [`patterns.md`](patterns.md), [`grounding.md`](grounding.md), [`expert_cooperation.md`](expert_cooperation.md), [`experts.md`](experts.md), [`hubs.md`](hubs.md), [`readsets.md`](readsets.md), [`vocabulary.md`](vocabulary.md), [`vocabulary_learning.md`](vocabulary_learning.md), [`slm.md`](slm.md), [`orchestration.md`](orchestration.md), [`derivations.md`](derivations.md), [`code_manipulation.md`](code_manipulation.md) (paused, not dropped).

**Working agreements with the user**
- **Commits and PRs list only the user as author: no Claude co-author or attribution lines.** Overrides any default.
- **Discuss before building big things** — short design discussions with a recommendation, then build.
- **Prefer conventions over engine features**: if something can live in the model, it should (D16).
- **Models and controllers are pure data**: no user code; sharing stays safe (D9).
- **Light theme by default** (dark is a toggle); keep screenshots current.

## State in one paragraph
LoopingRules is a working "semantic spreadsheet".
- **Engine:** Python (rdflib + pySHACL, optional pyoxigraph mirror). Operations are SPARQL `WHERE`/`DELETE`/`INSERT`; SHACL guards every result (D41 lets validation be switched off); controllers are SPARQL queries whose scores are summed; a net of proposers/rescorers picks (D34–D36, D49); derivations keep current consequences without truth maintenance (D38, D54); autopilot runs until nothing applies.
- **Interfaces:** a FastAPI server, a React/Vite UI, the headless `lr` CLI.
- **Safety:** shell tools with per-call approval + a per-user template allowlist; `SERVICE`/`FROM` refused.
- **Persistence:** an append-only journal with undo; authored files rewritten one statement at a time (D39).
- **Sharing:** `.lr.zip` with manifests, plus controller and library packs.

**479 tests green**; default suite ~2–3 min, `pytest --slow` adds the full Rubik solves (~22 s).

## How to run
```bash
cd engine && python -m venv .venv && .venv/Scripts/pip install -e ".[dev,server]"
.venv/Scripts/python -m pytest -q                       # add --slow for the Rubik solves
.venv/Scripts/python benchmarks/bench_folder_scan.py    # perf baseline
engine/.venv/Scripts/lr serve examples/architect        # http://127.0.0.1:8765
engine/.venv/Scripts/lr run examples/folder-scan --yes  # headless
cd ui && npm install && npm run build                   # served by `lr serve`; `npm run dev` proxies to :8765
```

## Map of the code
| Path | What |
|---|---|
| `engine/loopingrules/engine.py` | tick: `pick` (D34: rank operations, match lazily, score, check in order) or `decide` (D35/D36); tool phase; journaling (`_journaled`, `edit`, `undo`) |
| `operations.py` | parse operations; `match`/`build` (guards + effects, D36); `application_for`; templates filled in Python; fresh nodes minted |
| `proposers.py` | D35/D36: `lr:Proposer`, triggers, the net, softmax/mixing, proposals as data; D37 `lr:reads`/`read_graph` |
| `experts.py` | a hierarchical router over operation owners: `lr:Expert`/`lr:Pool`/`lr:PoolController`, hand-raise, intensity, inertia |
| `derivations.py` | D38: `lr:Derivation` loading, order, `faults`; `Engine._derive`/`refresh` |
| `authoring.py` | D39: statement splitter, rewriting one definition in its file, `ModelEditor`, `preview` |
| `proposer_code.py` | D37: `CodeRef` (file, name, SHA-256) and `load` of `lr:implementation` |
| `controllers.py` | SPARQL scoring; `lr:OperationController` (ranks operations) and `lr:Controller` (within one), D34; layers |
| `readsets.py` | read sets (D33, D57); controller gates/levels (D34); `controller_problems` (D36) |
| `lint.py` / `validation.py` | model warnings (D34–D36); the pySHACL wrapper (a violation only if an application *adds* one) |
| `store.py` | `copy_graph`, `apply_delta`, `prologue`, `prepared()` query cache |
| `project.py` | project folder, `.lr/` journal + snapshot, undo, minting (`gen:`), layers; `sheet_at` (D52) |
| `activity.py` | D49/D52: the durable decision log (`~/.loopingrules/activity.jsonl`); `record`/`read`, `reconstruct` |
| `package.py` | export/import, manifest (`lr:mayRun`, `lr:extends`), `add_layer` |
| `nl.py` | runtime NL→draft converter (shapes + a pack lexicon + `lr:InputGoal` registry) |
| `security.py` / `trust.py` | refuse `SERVICE`/`FROM`; allowlist templates + proposer-code approvals |
| `suggest.py` / `api.py` / `cli.py` | SHACL-driven autocomplete; FastAPI + WebSocket; `apps`/`run`/`serve`/`export`/`import`/`add-layer` |
| `tools/` | `shell.py` (D42 Turtle output), `pyast.py` (D43), `sympy_eq.py` (D44) |
| `ui/src/` | `App.tsx`, `components/` (Sheet, Applications, Sidebar, ProposersPanel, ApprovalBanner, Combobox, TermView) |
| `examples/` | `folder-scan`, `architect` (+ `layers/review`, `layers/hub`, `layers/experts`), `hub` (library pack), `train-trip`, `train-recipes` (+ `layers/core`), `purchase`, `two-jobs`, `call-protocol`, `tutorial`, `rubik`/`rubik-viewer`/`rubik-show`/`rubik-solver`, `planning` |
| `engine/benchmarks/` | `bench_folder_scan.py`, `bench_scaling.py`, `bench_rubik_solve.py`, `survey_controllers.py`, `learn_recovery.py` (D51/D52), `bench_nl_input.py`, `learn_vocabulary.py` |
| `scripts/dev/` | `drive.py` (drives a running server), `shot.py` (headless Edge → PNG) |

## Performance (summary; measure with a benchmark)
- SHACL is ~60% of a tick and per-candidate scoring ~24%; graph copying ~15%. SHACL cost is pySHACL's **fixed per-call overhead**, not the data (D32 already validates incrementally).
- Ticks still grow with the data, so a run is quadratic (folder-scan at 400 files ≈ 10 min). Idle operations and irrelevant data are free (D33).
- Next option, from numbers: the **native local-SHACL checker** (above); then incremental matching (Rete, or DBSP) or a Rust engine — deferred until the Python algorithms are proven.

## Gotchas worth knowing
- **A controller cannot read an operation's own triples** (definitions aren't in `engine.view`), so a per-operation *declared* default is impossible today; list operations in the owning pack's controller instead. Unscored candidates fall back to a **tie-break that differs by matcher**.
- **rdflib arithmetic yields `xsd:decimal`.** Cast (`xsd:integer(?x * 2)`) if a shape wants `xsd:integer`.
- **Matcher differences:** pyoxigraph canonicalises typed literals and refuses out-of-scope substitutions (use `VALUES`); row order can differ. `LR_MATCHER=rdflib` forces rdflib. Benchmarks pin `PYTHONHASHSEED=0`.
- **LF everywhere** (`.gitattributes`); write files with explicit `utf-8` / bytes (Windows will otherwise emit CRLF or read cp1252).
- **Stopping a background `lr serve`:** kill by port — `Get-NetTCPConnection -LocalPort 8765 -State Listen | % { Stop-Process -Id $_.OwningProcess }`.
- **Demos:** run with `LR_TRUST=<scratch file>` and delete the project's `.lr/` for a fresh state.
