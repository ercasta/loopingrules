# The system, as built

*Current documentation: how LoopingRules works today. Ideas still being worked through are in
[`../notes/`](../notes/); settled decisions are in [`../adr/`](../adr/). The front door (what it is,
how to use it, screenshots) is the root [`README.md`](../../README.md).*

## What it is

A utility for "scripting / computing" through data-driven computation that keeps its semantics.
Instead of writing one workflow per task, you describe:

- the **state**: an RDF graph,
- what a **valid state** is: SHACL,
- the **moves** that are possible: operations,
- the **preferences** used to pick a move: controllers.

The engine then drives the computation, either step by step with a human choosing (manual) or
automatically (autopilot).

Prior art it resembles, useful for borrowing ideas: production systems (OPS5, CLIPS) and their
conflict resolution; STRIPS-style planning (preconditions → effects); graph rewriting; greedy
best-first search, where the controllers act as the heuristic.

## State in one paragraph

LoopingRules is a working "semantic spreadsheet".

- **Engine:** Python (rdflib + pySHACL, optional pyoxigraph mirror). Operations are SPARQL
  `WHERE`/`DELETE`/`INSERT`; SHACL guards every result (D41 lets validation be switched off);
  controllers are SPARQL queries whose scores are summed; a net of proposers/rescorers picks
  (D34–D36, D49); derivations keep current consequences without truth maintenance (D38, D54);
  autopilot runs until nothing applies.
- **Interfaces:** a FastAPI server, a React/Vite UI, the headless `lr` CLI.
- **Safety:** shell tools with per-call approval + a per-user template allowlist; `SERVICE`/`FROM`
  refused.
- **Persistence:** an append-only journal with undo; authored files rewritten one statement at a
  time (D39).
- **Sharing:** `.lr.zip` with manifests, plus controller and library packs.

**479 tests green**; the default suite takes ~2–3 min, `pytest --slow` adds the full Rubik solves
(~22 s).

## How to run

```bash
# engine
cd engine && python -m venv .venv && .venv/Scripts/pip install -e ".[dev,server]"
.venv/Scripts/python -m pytest -q                       # add --slow for the Rubik solves
.venv/Scripts/python benchmarks/bench_folder_scan.py    # perf baseline

# run
engine/.venv/Scripts/lr serve examples/architect        # http://127.0.0.1:8765
engine/.venv/Scripts/lr run examples/folder-scan --yes  # headless

# UI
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

- SHACL is ~60% of a tick and per-candidate scoring ~24%; graph copying ~15%. The SHACL cost is
  pySHACL's **fixed per-call overhead**, not the data (D32 already validates incrementally).
- Ticks still grow with the data, so a run is quadratic (folder-scan at 400 files ≈ 10 min). Idle
  operations and irrelevant data are free (D33).
- Next option, decided from numbers: the **native local-SHACL checker**; then incremental matching
  (Rete, or DBSP) or a Rust engine — deferred until the Python algorithms are proven.

## Gotchas worth knowing

- **A controller cannot read an operation's own triples** (definitions aren't in `engine.view`), so
  a per-operation *declared* default is impossible today; list operations in the owning pack's
  controller instead. Unscored candidates fall back to a **tie-break that differs by matcher**.
- **rdflib arithmetic yields `xsd:decimal`.** Cast (`xsd:integer(?x * 2)`) if a shape wants
  `xsd:integer`.
- **Matcher differences:** pyoxigraph canonicalises typed literals and refuses out-of-scope
  substitutions (use `VALUES`); row order can differ. `LR_MATCHER=rdflib` forces rdflib. Benchmarks
  pin `PYTHONHASHSEED=0`.
- **LF everywhere** (`.gitattributes`); write files with explicit `utf-8` / bytes (Windows will
  otherwise emit CRLF or read cp1252).
- **Stopping a background `lr serve`:** kill by port —
  `Get-NetTCPConnection -LocalPort 8765 -State Listen | % { Stop-Process -Id $_.OwningProcess }`.
- **Demos:** run with `LR_TRUST=<scratch file>` and delete the project's `.lr/` for a fresh state.
