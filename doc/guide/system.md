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
  controllers are SPARQL queries whose scores are summed; judges keep current consequences
  without truth maintenance (D38, D54); an action proposer (doc/notes/domino.md) whose
  consideration score wins commits its change;
  autopilot runs until nothing applies.
- **Interfaces:** a FastAPI server, a React/Vite UI, the headless `lr` CLI.
- **Safety:** shell tools with per-call approval + a per-user template allowlist; `SERVICE`/`FROM`
  refused.
- **Persistence:** an append-only journal with undo; authored files rewritten one statement at a
  time (D39).
- **Sharing:** `.lr.zip` with manifests, plus controller and library packs.

**96 tests green** (2026-12-29; the m,n,k example, `test_mnk.py`, added 12).

## How to run

```bash
# engine
cd engine && python -m venv .venv && .venv/Scripts/pip install -e ".[dev,server]"
.venv/Scripts/python -m pytest -q                       # add --slow for the Rubik solves
.venv/Scripts/python benchmarks/bench_assembly.py --check   # the assembled-operation probe

# run
engine/.venv/Scripts/lr serve examples/architect        # http://127.0.0.1:8765
engine/.venv/Scripts/lr run examples/folder-scan --yes  # headless

# UI
cd ui && npm install && npm run build                   # served by `lr serve`; `npm run dev` proxies to :8765
```

## Map of the code

| Path | What |
|---|---|
| `engine/loopingrules/engine.py` | the tick is `decide_actions` (action proposers compete, doc/notes/domino.md) + the tool phase; `applications()` (a display); journaling (`_journaled`, `edit`, `undo`) |
| `actions.py` | action proposers (`lr:ActionProposer`): considerations, combine, buckets/thresholds, the squeeze |
| `operations.py` | parse operations; `match`/`build` (effects, D36/D21); `application_for`; templates filled in Python; fresh nodes minted |
| `patterns.py` | the SPARQL subset allowed in operation patterns (D23) |
| `definitions.py` | D28: sort a project's or a pack's triples into definitions and knowledge |
| `judges.py` | D38: `lr:Judge` loading, order, `faults`; `Engine._derive`/`refresh` |
| `memory.py` | D58: a ring of the most recent changes, kept current from the journal |
| `fragments.py` | which tier of SPARQL a rule is written in, F0–F4 (doc/notes/rule_ir.md) |
| `translations.py` | `lr:Translation`: read a shape as another shape, only when the tick would stall |
| `taxonomy.py` | the safe translation: `rdfs:subClassOf`/`subPropertyOf` compiled into derived triples (doc/notes/subsumption.md) |
| `boolean.py` | boolean algebra: `bool:And`/`Or`/`Not` expressions over predicates, compiled into derived booleans (doc/notes/boolean.md) |
| `authoring.py` | D39: statement splitter, rewriting one definition in its file, `ModelEditor`, `preview` |
| `readsets.py` | read sets (D33, D57): what a pattern or judge reads, `unbounded_names` |
| `lint.py` / `validation.py` | model warnings (D57, domino.md); the pySHACL wrapper (a violation only if an application *adds* one) |
| `store.py` | `copy_graph`, `apply_delta`, `prologue`, `prepared()` query cache |
| `mirror.py` | matching operation patterns on a pyoxigraph mirror of sheet + knowledge (optional, `[fast]`) |
| `project.py` | project folder, `.lr/` journal + snapshot, undo, minting (`gen:`), layers; `sheet_at` (D52) |
| `activity.py` | D49/D52: the durable decision log (`~/.loopingrules/activity.jsonl`); `record`/`read`, `reconstruct` |
| `reports.py` | the per-tick selection report: who was consulted, each candidate's fate, and the structured **explanation** (the proposer's gloss, the judges that woke it, each consideration's contribution) |
| `package.py` | export/import, manifest (`lr:mayRun`, `lr:extends`), `add_layer` |
| `nl.py` | runtime NL→draft converter: the focus's `lr:input` property shapes, matched against the sentence |
| `geometry.py` | the geometry vocabulary: a **position** word ("the upper left corner") composed into a cell, from the packs' `lr:Axis` data (doc/notes/router.md §7) |
| `mapping.py` | the bridge: a loaded model → the shared matcher's inputs (lexicon, shapes, cues; the hub half; `names` deferred) |
| `semantic.py` | the shared matcher: a sentence → shapes, pure (doc/notes/matching.md) |
| `security.py` / `trust.py` | refuse `SERVICE`/`FROM`; the shell-command template allowlist |
| `channels.py` | D25: input and output channels (`lr:in`/`lr:out`), a convention plus helpers |
| `check.py` | D29: `lr check` — run a project to rest and report (the exit codes) |
| `code.py` | D59: a Python algorithm declared as data (the `lr:algorithm` judge) |
| `vocab.py` | the `lr:` vocabulary and the built-in tool-call shapes |
| `suggest.py` / `api.py` / `cli.py` | SHACL-driven autocomplete; FastAPI + WebSocket; `apps`/`run`/`serve`/`export`/`import`/`add-layer` |
| `tools/` | `shell.py` (D42 Turtle output), `decl.py` (a declared `lr:Tool` and its `lr:pure` flag; `Engine.run_tool`), `math_eval.py` (the `math` pack's pure evaluator), `pyast.py` (D43), `sympy_eq.py` (D44) |
| `ui/src/` | `App.tsx`, `components/` (Sheet, Applications, Sidebar, ApprovalBanner, Combobox, TermView) |
| `examples/` | `call-protocol` (the new form), the library packs `hub`, `travel-reasons`, `boolean`, `turn`, `grid`, `game`, `requests`, and the games `tic-tac-toe`, `four-in-a-row` (the m,n,k family — [`mnk.md`](../notes/mnk.md), [`ask.md`](../notes/ask.md)); the rest were retired on the old-path removal — see `doc/notes/example_traces.md` |
| `engine/benchmarks/` | `bench_authoring.py`, `bench_fragments.py`, `bench_mapping.py`, `bench_translation_compile.py`, `bench_subsumption.py`, `bench_boolean.py`, `bench_slide.py`, `bench_corners.py`, `bench_effects_coding.py`, `bench_algorithms.py`, `bench_memory.py`, `bench_assembly.py`, `bench_bootstrap.py`, `bench_paired_twin.py`, `bench_gil.py` (each with `--check`; the rest retired with the examples) |
| `scripts/dev/` | `drive.py` (drives a running server), `shot.py` (headless Edge → PNG) |

## Performance (summary; measure with a benchmark)

- Measured **by phase** (2027-01-01, `benchmarks/bench_profile.py`): the wall is the machine's **judge
  queries** — 72% of a four-in-a-row run, four judges' native CONSTRUCTs on the mirror; then the
  scoring (~9%) and the SHACL validation (~6%). Tic-tac-toe is spread over the same phases (a 3×3
  board makes the queries cheap and the per-tick overheads visible).
- `pyoxigraph` as a *store* is ~0%; `rdflib`'s term/namespace layer is down to ~14% — a *custom
  engine* is the case for that layer, and it is now small.
- Ticks still grow with the data, so a run is quadratic (folder-scan at 400 files ≈ 10 min). Idle
  operations and irrelevant data are free (D33).
- Next option, decided from numbers: **fewer / cheaper native judge queries per tick** — an
  incremental match over the derived layer (the mirror is the matcher
  [`rule_triples.md`](../notes/rule_triples.md) §9 anticipates), or a model whose negation
  operand stays small; then the **pyshacl** overhead. A Rust engine is not indicated.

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
