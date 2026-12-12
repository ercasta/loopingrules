# Handoff: where LoopingRules stands, and what's next

*Written 2026-11-27, at the end of the first build session.*

*Updated 2026-11-28, at the end of the second session:*
- *The operations/controllers review became D20–D23 and is built.*
- *Performance work is paused after lazy validation and overlays (§5). The next option there is reusing matches across ticks.*
- ***Next focus: the UI and integration wishes in `doc/hmi_improv.md`**: a graph view, `in:`/`out:` channels, a tutorial written as operations, knowledge in packs, an MCP server, and pre-commit hooks.*

*Updated 2026-11-28, third session (`doc/hmi_improv.md` work):*
- *D24 (named graphs) was drafted, then **deferred**. Graphs don't scope names, and none of the planned features needs them.*
- ***D25 is built:** `lr:in`/`lr:out` channels as a convention (`channels.py`), listening autopilot, app mode (`lr:directEdits false`), the Messages panel, `lr run --listen`, and `examples/hello-channels`.*
- ***D26 is built:** the tutorial, `examples/tutorial` + `lr tutorial`, tested end to end in `test_tutorial.py`.*
  - *UI polish that came with it:* the sheet hides message triples (with a checkbox to show them), the Messages panel keeps the newest message in view, and `index.html` is served with `no-cache`.
  - ***Known rough edge:** the sheet scrolls to the first changed row, which in the tutorial is often the tutorial's own bookkeeping (`tut:Lx tut:presented true`), so the learner's `ex:` rows scroll out of view. Possible fixes: scroll only for edits the user made, or prefer changed rows of the user's namespaces.*
- ***D27 is built:** the Graph tab (`ui/src/components/GraphPanel.tsx`, lazy-loaded Cytoscape.js). `window.__lrGraph` exposes the Cytoscape instance for `scripts/dev/shot.py`.*
- *Also fixed: the CLI no longer crashes on cp1252 consoles or pipes (`main()` reconfigures the output streams to replace characters they can't encode).*
- ***D28 is built: everything is SPO.** Definitions are recognised by type (`definitions.py`). Everything else is read-only knowledge (`store.Union`, `Engine.view`). Packs carry complete features and can extend packs. Conflicts are refused.*
- ***D29 is built:** `lr check` (`check.py`), with exit codes 0/1/2, findings (`lr:Finding`), and `examples/arch-check`, which checks this repo's layering. Pre-commit and Claude Code hook snippets are in the README.*
- *Next session was going to be the MCP server. It's still open: its tools only post to `lr:in`, read `lr:out` and run (D25). Granting direct edits per project is still to be built.*

*Updated 2026-11-28, fourth session (the Rubik example, `doc/rubik.md`):*
- ***Built:** the four-part example, as a project plus packs:*
  - *`examples/rubik`: the project. The cube is 54 facelet colours; the geometry, frames and method are generated knowledge (`gen_geometry.py`, `gen_method.py`); `turn`, `scramble` and `reset` are operations.*
  - *`examples/rubik-viewer`: a pack plus a Three.js app (`app/`, Vite, port 5180). It only uses the channels, and an ack means "displayed".*
  - *`examples/rubik-show`: a policy pack. It holds the plan with a penalty, so a sync is never blocked.*
  - *The solver's first stage, the white cross (`solver.ttl`): the method is knowledge (cases = needs + algorithms, written with white on D and recognised through 4 frames), and the solver is 4 generic operations.*
- ***Engine fixes along the way:***
  - *an ack wakes a listening autopilot;*
  - *step templates see the operation's parameters even when the step's pattern doesn't mention them (regression test in `test_d22.py`);*
  - *`lr run --listen` runs again after acknowledging `lr:out`.*
- ***Paused at step 4, after stage 1 of 7.** Planning ticks cost ~500–600 ms with 23 cases. Profile: **matching 74%, SHACL 26%**. A full method has ~100 cases, so planning ticks would take ~2 s and solver tests minutes. The suite already went from 83 s to 160 s.*
- ***Next session: performance**, with the new matching-heavy benchmark `engine/benchmarks/bench_rubik_solve.py`. See §5, "Next: pyoxigraph for matching". Then resume `doc/rubik.md` step 4 with the corners stage.*

*Updated 2026-11-28, fifth session (performance):*
- ***D30 is built:** operation `WHERE`s and guards match on an optional pyoxigraph mirror (`mirror.py`, extra `[fast]`). Rubik planning ticks: ~500 → ~85 ms. See §5, "Done: pyoxigraph phase 1".*
- *SHACL validates in place: pySHACL was copying the data graph before every validation (~20% of a Rubik tick).*
- *Applications now come in a fixed order (operation IRI, then parameter values). Ties used to depend on the hash seed, so the same seed could solve in 13 or 17 ticks.*
- *We also discussed Rete and a Rust engine; both are deferred (see §5, "Next options").*
- ***Rubik stage 2 (white corners) is built**, as a stress test: only `gen_method.py` changed; the solver picked up the new stage unchanged. See `doc/rubik.md`, "Step 4, stage 2".*
  - *It drove two more fixes: steps also run on the mirror (D30 phase 2, with substitutions instead of `VALUES` for in-scope bindings: Oxigraph doesn't push `VALUES` into `UNION`s), and a cheap `__bool__` on `Overlay`/`Union` (pySHACL's `if graph:` counted every knowledge triple).*
  - *A Rubik tick now averages ~36 ms (was ~210 at the start of the session).*
- ***Rubik stage 3 (middle layer) is built** too, again knowledge only: 15 cases, 7 of which only take a misplaced edge out to the top layer, and the solver then plans the insertion. Per-tick costs stayed flat with 61 cases.*
- ***Rubik stages 4–7 are built: the operations solve the cube** (169–198 ticks, ~6 s). The last layer uses textbook algorithms written by hand, which is fine: the point is whether operations can express and run a complex procedure, not discovering algorithms. `simulate.py` emulates the operations for quick method design.*
  - *The procedure needed five things the method couldn't express before: negative conditions, any-of conditions, case priority (a controller), a stage that keeps its frame, and explicit operation priority (a controller). See `doc/rubik.md`, "What the procedure needed".*
- ***D31 is built: the planning pack** (`examples/planning`, a library pack, `lr:library true`). Methods, stages, cases and named procedures (`Repeat`, `Until`) run on a call stack. The pack and the domain talk only through requests and answers in the sheet (`pl:Check` → `pl:result`, `pl:doing` → done): the user's design, with no engine change. The cube is solved through it (29–39 s per solve), and a counter domain tests it in `test_d31.py`.*
  - *Pattern-writing guidelines learned on the way (oxigraph): start expensive patterns from a positive triple, keep `UNION` branches self-contained, use star patterns inside `NOT EXISTS`. See D31.*
- ***D32 is built: incremental SHACL.** Local shapes are validated only at the nodes a change can affect, and the others in full. A Rubik solve takes 23–25 s (was 29–35). SHACL is ~38% of a tick now, mostly pySHACL's per-call overhead. The default test suite runs in ~2 min; `pytest --slow` adds the full Rubik solves.*
- ***D33 is built: candidates and scores are kept across ticks.** It uses read sets computed at load, and changes recorded by the sheet's store (no more diffing). Idle operations and irrelevant data are now free. Folder-scan at 400 files is 46 ms per tick (was 333), with its controllers rewritten to read only the change (example 0.3.0). A Rubik solve takes ~20 s.*
- *Also: library packs (`lr:library true`), slow tests behind `pytest --slow`, patterns parsed once at load (engine start 7.7 → 1.5 s), and the scaling benchmark `bench_scaling.py`. The last commit is fc9d250.*

*Updated 2026-11-28, sixth session (controllers):*
- *We broadened the planned read-set work into a rethink of controllers. `benchmarks/survey_controllers.py` classified every (controller, operation) pair by the cheapest level its score needs. Most controllers in the examples turned out to be operation priorities in disguise; only two preferences depend on the candidate itself.*
- *Tiers and bounds over summed scores were considered and rejected (see D34, "Rejected").*
- ***D34 is built: two-step scoring.** `lr:OperationController` ranks operations from the current state; `lr:Controller` ranks the candidates of the winning operation. `pick` matches operations lazily, in ranking order. The examples were migrated with identical runs (tick-by-tick traces). There is a lint (`lint.py`) for controllers that can't rank within an operation, or that read the resulting state.*
  - *Rubik solve 20 → 15 s; folder-scan-goal 38 → 9 ms/tick; folder-scan at 400 files 46 → 35 ms/tick.*
- *The user's design guideline, now in the README: **decide between operations by the state, within an operation by its parameters and change**; a comparison between operations that depends on a candidate belongs in `lr:where`. Like "don't compute cross products".*

*Updated 2026-11-29, seventh session (proposers):*
- *We broadened controllers to their most general form: something that maps the sheet to an application. That became **proposers** (D35) and **a net of proposers** (D36). The user's design points, all built:*
  - *proposing is an engine phase, with **triggers** (constant triple patterns, indexed), so only proposers whose trigger fires are consulted, and only those compete;*
  - *the engine applies **each proposer's softmax** (temperature 0 = argmax), mixes by weight, takes the max or a seeded sample; a missed deadline is an **error**;*
  - ***proposers propose operations with bindings, never deltas**: the engine computes and applies effects (consistency);*
  - ***gates are regular proposers**: each proposer names its inputs (`lr:input`), a gated proposer's raw output never reaches the selection, and one output can feed several proposers (a net);*
  - ***choosing reads only the current state**: `lr:inserted`/`lr:deleted` are retired for controllers, and effects are built only for the candidate being checked.*
- ***D35 is built:** `proposers.py`, `Engine.decide`. A proposer is declared as data; code is registered by the host (`Engine(project, proposers={iri: code})`), never loaded from a model (D9).*
- ***D36 is built**, in five steps, each verified with tick-by-tick traces. Folder-scan builds 1 candidate per tick instead of 36. Query proposers (`lr:query` CONSTRUCT over `GRAPH lr:proposals`) need no code. When a proposer reads the built-in (`lr:builtinProposer`), it outputs every candidate in D34's order (option A); a pass-through reproduces D34 exactly. Controllers outside their operation gate score 0 without running.*
- ***The SPARQL solver is gone.** `examples/rubik-solver` solves the cube with code that reads the colours without SPARQL (131 ticks, 2.2 s, against 490 ticks and 15.6 s). `rubik-show` paces it with a query proposer (`show:pace`). `gen_method.py` became `method.py`. The planning pack (D31) stays, with no example. The slow suite went from 4 min 52 s to 22 s; the default one is ~71 s.*
- *`bench_gil.py`: pyoxigraph releases the GIL (×3.6 on 4 threads); rdflib doesn't.*

*Updated 2026-11-29, eighth session (D37–D40; ended with the user choosing SHACL's cost as the next target):*
- *README and docs say **operations**, never "rules" (the user's wording); the allowlist's entries are **trusted templates** in prose (the code still says `Rule`/`rules()`, and `/api/trust` returns `"rules"`).*
- ***D37 is built:** a code proposer declares `lr:implementation "file.py#Name"` (next to its `.ttl`) and `lr:reads` patterns; the engine gives the code only the matching triples (`read_graph`), never the store, so a WASM sandbox can come later without changing proposers. Code runs only once the user approves it: per project, in the trust file, pinned to the file's SHA-256 (`TrustStore.trust_code`/`code_trusted`; `proposer_code.py` loads it). `lr run` asks at start (y/a/n), `lr serve` has an *Allow* button (Proposers panel, with the last tick's proposals), `lr check` is incomplete with unapproved code (`--trust-code` runs it). The user agreed: sandboxing (WASM) is a later tier, not now.*
- *`mix` no longer counts a part that proposed nothing (the solver's move showed 50% because the idle built-in diluted it); rankings are unchanged.*

- ***D38 is built: derivations.** `lr:Derivation` = a CONSTRUCT (aggregates allowed) whose triples the engine keeps in their own graph, part of the view, recomputed when their read set changes (`Engine._derive`, `refresh`). The user's semantics: **no ownership** (operations may write/delete derived predicates; deleting removes only the stated copy) and **an invalid derived triple disappears, never blocks** (dropped with the reason; comes back when valid). No recursion; template predicates constant; no blank nodes. folder-scan 0.5.0 derives per-folder totals. General SHACL fix: `sh:class` back-links only when a type changed. `doc/ui.png` retaken.*
- *The user's agreed order after D38: **live authoring of operations in the UI**, then **a SPARQL query box and Turtle paste**. The mindset is SPO, never tables (the user rejected a table view).*

- ***D39 is built: live authoring.** The sheet's *model* toggle shows the definitions' triples; edits are written back to the file they came from, rewriting only that statement (`authoring.py`); packs are read-only (the user's decision); a model that doesn't load isn't saved; model edits have their own undo (`.lr/model-history.jsonl`); `lr serve` reloads when files change; SPARQL literals open an editor with a live preview (`/api/model/preview`). The project keeps one graph per file (`Project.files`). Not yet: `lr:` vocabulary autocomplete, controller/shape previews.*

- ***D40 is built:** the Query view (read-only SPARQL on sheet + knowledge + derived, prefixes declared; `/api/query`), Turtle paste into the sheet (one undoable edit, blank nodes minted) or the model (whole definitions; `ex:new a lr:Operation` in the model view opens a template that loads) via `/api/paste`, `lr:` vocabulary autocomplete in the model view (`LR_VOCAB_SHAPES`, `/api/suggest?model=true`), controller and shape previews. The three capability steps the user agreed after the "augmented spreadsheet" question (D38 derivations, D39 live authoring, D40) are done.*

*Updated 2026-11-29, tenth session (D42–D44):* tool output as Turtle (D42), `pyast` (D43), `examples/accrual-check` finds the 365-vs-360 bug (D44). Then the user set the guiding shape for code manipulation: **an hourglass per goal, driven by goal knowledge and thought patterns** (`doc/code_manipulation.md`). See "start here", items 0.4–0.6.

*Updated 2026-11-29, ninth session (D41):*
- *The user asked about validating only at chosen moments instead of every step; we agreed on **a switch the user controls**, not per-shape severity (which stays a possible later refinement).*
- ***D41 is built:** `lr:validate false` on the package is the model's default; `--validate/--no-validate` on `lr run`/`check`/`serve`, a *validate* checkbox and *check now* in the sheet header (`/api/validation`, `/api/check`), `Engine.set_validation`. Off: no SHACL on applications, posts, pastes or derived triples; ticks journaled with `validated "false"`; turning it on re-checks derived triples. Guards, `lr:ensures` and knowledge protection still apply.*
- *Measured with the guard off: folder-scan 8.6 → 5.0 ms/tick, Rubik solve 15.1 → 8.8, with identical tick counts (the guard never refused the chosen candidate in these examples). That's the ceiling the native checker can approach with validation on.*

- ***Then the user changed direction: code manipulation.** The plan is in `doc/code_manipulation.md`. Agreed principles: facts materialized by operations on demand (**not derivations**, too heavy); declarations by default, **ASTs loaded temporarily** (scoped to a task, deleted once the result is kept); tools for parsing and algebra, operations for structure; source never edited by operations. First task: **check that a Python function computes a business definition** written as `math:` expression triples (the accrual example, with a deliberate 365 vs 360 bug).*

*Updated 2026-12-05, eleventh session (using the tutorial, the UI reworked, then a first real application). Last commit a420aec.*

*Fixed:*
- *`lr tutorial` crashed; the journal couldn't be reloaded with multi-line text; the add row accepted a string as subject; autopilot failures were silent (now a "failed" status and banner).*
- ***Engine bug:** applying an operation again created nothing new (kept effects carried the same minted names).*

*The UI, as the user wants it, **the sheet first**:*
- *one operation row (`CommandBar.tsx`) and a tabbed drawer on the right (`Drawer.tsx`);*
- *cells selected by click or keyboard (`selection.ts`): arrows, Page Up/Down, Enter or double-click edits, Delete without confirmation, `/` narrows operations to the selected thing, `n` and a selection fill the add row;*
- *in-place editing (`RowEditor.tsx`) with rename-everywhere (ticked for subjects, not objects);*
- *an empty subject is a new thing; class suggestions show `sh:description`;*
- *sending messages is advanced, off by default (⚙ menu); outputs always show; no font ligatures.*

*D45: `lr:listen true`. D46: `LR_PROJECT` for commands.*

*`examples/train-trip` (read `doc/train_planner.md`), plain operations, no packs. The user's stances, important:*
- ***occasions**: something happens because there is an occasion for it, and uses it up; no operation without a prerequisite; a new search needs a new occasion;*
- ***no automatic truth maintenance**: outdated facts are removed only by operations, proposed and controlled like any other;*
- *the user creates occasions by adding triples (autocomplete), not through dedicated UI operations, for now;*
- *packs should spare authors SPARQL/SHACL; extract them from the app, don't invent them first.*

*Updated 2026-12-06, twelfth session (agents: proposers as rescorers, a learned assembly, and a choicier trip planner). Last commit b9db7a7.*

*Design — a new note, `doc/agent_net.md`, plus `design.md` D49/D50:*
- ***D49 — agents: proposers generate, a net of rescorers chooses.** Proposers are the roots (the built-in matcher is one) and never transform each other's proposals; everything downstream is a **rescorer** — it reweights/gates/sums scores, never adds or amends a candidate. One choke point: the engine's selection. **Arbitration completeness:** given a complete support, rescorers can rank any candidate first. The support is over **agent-eligible** operations — `lr:manualOnly true` marks the human affordances (`help`, `list`, `show`), never proposed to an agent; a load-time lint flags the `manual-only + lr:proposes` contradiction. The net **prunes by ordering, not truncation** (a cheap order the engine walks lazily, generalizing D34); only **hard filters** drop. Agents run in the engine, behind a runtime-agnostic contract.*
- ***D50 — stepping mode** (design, not built): the net proposes, the human approves or discards; on discard the user acts, the net resumes. The **wake** data-collection mechanism — net-driven states, human labels.*
- ***Learning from traces** (§7–§8): frozen agents, a learned **rescorer** (v1 operation-level; the artifact a SPARQL score function, no vectors); train on the **full applicable set**, from user-driven states; a durable activity log; wake–sleep–dream supplies the missing goals.*
- ***Eliciting the why** (§6): a preference must be a triple. Prefer an **ask** (a subgoal the net proposes, answered and recorded) to a derivation — the inference stays a decision, and becomes learned data. The reason is a resource from another domain; the **answerer** is the bridge (M+N).*

*Built:*
- *`lr:manualOnly` + its coverage lint (D49).*
- *The **activity log**: one record per manual apply, holding the **full support**, the model version and the journal position, in `~/.loopingrules/activity.jsonl` (per user, beside trust); `GET /api/activity`; nothing written when the project isn't persistent.*
- *A **choicier `train-trip`**: trains carry `onTime`/`changes`; several trade off; `train:budget`/`train:arriveBy`; competing **also allow a change** (re-search) and **raise the budget by 20**; a **reason** elicits a preference.*
- *The **`travel-reasons` library pack**: plain reason **categories** (`pur:Appointment`/`Holiday`/`Commute`) as knowledge, plus `pur:ReasonShape` so the UI offers `pur:Reason`; the trip's **answerer** is the only bridge.*
- *A **Clear state** button (⚙ menu), confirmed: `POST /api/reset` deletes `.lr/`, reloads the seed (D17), keeps the model files and the activity log.*

*Updated 2026-12-06, thirteenth session: the synthetic recovery test (D51), reconstruction from the log (D52), and a design note on grounding. Last commit `110f3c3`.*

- ***Built: `engine/benchmarks/learn_recovery.py`*** *(D51) — the pipeline of D49/D50 tested before the human sessions. A stand-in user (`P_real`: the in-budget train minimising `price + 40·lateness + 25·changes`, else `allow a change`, else `raise the budget`) is driven headless over `train-trip` check contexts; each decision goes through `record_decision`. Named SPARQL features (5 candidate + a systematic operation-basis) are fit by a **pure-Python conditional logit**, and the artifact is emitted as **two controllers** (`lr:OperationController` + `lr:Controller`) and loaded back — the check is the engine's own `pick()`.*
- ***The negative controls hold:*** *`P_random` and `P_hidden` (a pick keyed on a fact never written to the sheet) sit at chance; `P_real`'s held-out choices are reproduced (agreement and replay ≥ 0.9) and the learned preference direction matches the known weights (cosine > 0.9).*
- ***Three decisions the test settled*** *(D51): the budget is an **authored hard filter**, not fit (filters vs scores, §5); `P_real` is a **softmax sample**, not an argmin (a deterministic policy leaves the weights unidentifiable); the fit is the **two levels the engine composes**, so each is identifiable on its own.*
- ***Also built (D52):*** *the context is reconstructable from the log alone. `Project.sheet_at` replays the seed/snapshot + journal to `journal_tx`, and `activity.reconstruct` verifies the rebuilt graph against the record's `state` hash (refusing a reset journal or an edited model). `learn_recovery.py --replay` is the no-human dry run: it writes real records, rebuilds every context from the journal, recomputes the features from the log, and fits — recovering `P_real` (0.94) with the controls at chance, plus a real tool search reconstructed.*
- ***A Windows bug found on the way:*** *`snapshot()` wrote Turtle in text mode, so a newline inside a multi-line literal became CRLF and was corrupted on the next load; now written as bytes with LF.*
- ***Still open:*** *the human falsification (item 2 below).*
- ***A design note, `doc/grounding.md`:*** *where reasoning bottoms out — human "skips" (compressed choice vs hidden state vs missing structure), the reason → preference → choice chain and the M+N split, Feynman read as a rule about premises, Fodor's over-lowering, and foundational packs that share the language but not the values. It frames the human session: run it natural, instrument the skip classes, and record the ask/answer as well as the choice.*

*Updated 2026-12-07, fourteenth session: design notes (patterns, language models) and the `train-recipes` example. Last commit `b601294`.*

- ***Design note, `doc/patterns.md`*** *(design, not a decision): the blackboard's named moves. One rule — **factor every coupling through the shared state** — with a coupling→factor table (situation×action, operation×candidates, reason×choice, request×answer, …), a pattern/antipattern catalog by layer, §4 the **recipe language** (a program as data — vocabulary + shapes-as-grammar + a pack of interpreter operations — run by pull-then-push, not compiled), §5 **wrap, don't amend** (compose by rescoring, never edit a definition — the rule D49 puts on candidates, applied across layers), and §6 the **G×S / MDL** frame (behavior is exponential in time while description length is additive where a workflow's is multiplicative; vocabulary = an MDL optimum, shapes = a precision/recall optimum). Cross-linked with `agent_net.md` and `grounding.md`.*
- ***Design note, `doc/slm.md`*** *(design, not a decision): a language model fits where the target is small, formal and checkable — (1) **knowledge acquisition** (English business rules → packs; a generate → check → repair loop over `lr check`; **ask, don't guess** and **reuse, don't invent**); (2) **runtime input** (NL → SPO; constrained slot-filling — a small embedder + a constrained-decoding SLM + a reranker; corrections are labels). §3: **acquire, then consolidate** — recipes first (explicit), learned rules later, the recipe kept as teacher, anchor and reference.*
- ***Fix in `doc/grounding.md`:*** *"packs cannot extend packs" was stale (it cited superseded D19). D28 is built and **packs can extend packs**; the real gaps are version pinning on `lr:extends` and installing/disabling a layer.*
- ***Built: `examples/train-recipes` + its `layers/core` library pack (D53)*** *— the train trip recast so the reusable moves are **not train's**. `core` (domain-free): `cr:ask`/`cr:close` (questions as data), `cr:select` (a **recipe as data** — a `cr:Selection`; `cr:via` ties it to a lookup so only *current* options count), `cr:askElicit`/`cr:answerElicit` (elicit a preference from a reason; the mapping is data), `cr:request`/`cr:stale` (the lookup protocol — ready when the occasion and every `cr:needs` are present; discard stale results). The project adds only the train nouns, the declarations, its one **call** (`train:search` — the command is the tool boundary, so it stays the project's) and `train:adoptSelection`. `tests/test_train_recipes.py`; the example joins the D23/D34 sweeps. This is the extraction `train_planner.md` §3/§7 pointed at (`ask`/`lookup`/`choice`), and it is the proving ground `grounding.md` §5 wants a second app to confirm.*
- ***A finding:*** *a **derivation cannot contain a variable predicate** — the D38 read-set analysis can't rule out that it is the derivation's own output, so the recursion guard refuses it. "Ready for a lookup" (which needs `?thing ?need ?value`) is therefore an **operation**, not a derivation.*
- ***Still open:*** *the human falsification (item 2); and the **full recipe interpreter** — a program (ordered steps, branch, sub-goal) run by a fixed request/answer machine (`patterns.md` §4). Everything in `train-recipes` is the "direct generic operation" version D53 flagged.*

*Updated 2026-12-08, fifteenth session: two design notes (a SKOS option, the manipulation-vs-recipe language question) and a review of the common vocabulary through `train-trip`.*

- ***Note on SKOS (`doc/patterns.md` §3).*** *One candidate for the **guide** half of a vocabulary — `skos:Concept` per shared term with `prefLabel`/`definition`/`scopeNote` and cross-pack mapping, in a graph controllers never read. Scoped that way it adds no inference and no matching dimension (pays no rent), is still description length, and reuses a standard rather than inventing a documentation vocabulary. Three traps: it is a **third source of truth** (lint it against the predicates), it carries a little entailment (`related` symmetric, `exactMatch` transitive) so it must stay out of the query graphs, and `broader`/`related` must not drift into the matching subsumption or the reason → preference **value seam** (`grounding` §2, §5). Not adopted; recorded only.*
- ***Note on the manipulation language (`doc/design.md` D3).*** *SWRL fails the same three reasons as SHACL rules (monotonic, insert-only, no choice) plus needing an OWL reasoner where D9 wants pure data with the engine as the only writer; what keeps SPARQL is candidates-as-**bindings**, separable match/guard/effect, `FILTER NOT EXISTS`, and one language for matching and scoring. SHACL keeps its role as the **validity guard** (D4); its only niche (derived triples) is D38's. **The improvement axis is sugar over SPARQL, not a new engine.** The **recipe** language is a different question — a program **interpreted on the tick loop, not lowered** (`patterns.md` §4) — and is **not a rule language at all** (no program counter to pull on, no decision to steer, no ask).*
- ***The common vocabulary, reviewed through `train-trip`.*** *(The vocabulary already exists: `train-recipes/layers/core`, D53; the review is of it.)* *The split holds — the train nouns stay local; ask / elicit / select / lookup are core. The hand-written example shows the antipatterns the vocabulary removes: **one operation per question** (`askFrom`/`askTo`/`askDate`), **reason → preference baked into the body** (`answerRisk` hard-codes `pur:Appointment → riskAversion "high"` — *baked taxonomy* + *deriving a judgement*), and a **controller re-listing core's identities** (`train:automatic` enumerates `cr:ask cr:close …`; core should **declare its own default priority**, tying to D35 `lr:proposes` and the coverage lint). Gaps the review surfaced: **occasion** is a named pattern but not a vocabulary kind; **"adopt the selection"** (`cr:selected` → the domain's choice) is per-project boilerplate; **re-search invalidation** (delete `cr:resolved`, unset the choice) is hand-written in the project's `search`; **rest** and **withdraw** are not generalized. Honest check: `core` is proven by **one** app — the **second-app rule** (`grounding` §5) is what would confirm it.*

*Updated 2026-12-08 (later), sixteenth session: the orchestration protocol — how a computation runs and is interrupted.*

- ***The split.*** *Phase 1 is the plumbing — given a competent driver, can a computation run and be interrupted? (models must talk, state must drive the next step). Phase 2 is the intelligence — which op next, and negotiation. A new design note, [`orchestration.md`](orchestration.md), writes Phase 1 down. It generalizes what the repo already does (D31, `patterns` §4, `core`'s ask/lookup, `agent_net` §6).*
- ***What it is.*** *A computation is a chain of **frames**: a caller posts an `lr:Request` (`lr:wants` the interface, `lr:over` the subject, `lr:caller` the return path), a handler (`?op lr:answers ?interface`) answers it (`lr:answer`, `lr:status lr:Answered`), the caller resumes. Roots have no `lr:caller`, so "the user asks" and "a model calls" are one mechanism.*
- ***Three decisions.*** *(a) the **continuation** — `?job lr:awaiting ?req` first, an explicit call site later (the recipe grammar is then a *compression* of call sites); (b) the **status set** — `Pending/Answered/Declined/Stopped/Stale`, the frame **never deleted** (occasions use it up by *status*, keeping the ask/answer record; invalidation is the same mechanism as interruption); (c) the **driver contract** — **sound + fair**, not optimal: the Phase 1/2 seam, so Phase 1 is testable with a naive fair driver.*
- ***Shapes.*** *The substrate carries any SPO for free; shapes only check. Generic frame shape = structure only, **open**, not `sh:closed`; the **interface owns its return type** and the answer node is typed by the interface (no `sh:if/then`). SHACL limits: no wildcard path, no `sh:closed`, no fixed term types on open fields; SPARQL is the escape hatch (the D4/D23 line).*
- ***Open:*** *negotiation (Phase 2, the load-bearing one); reentrancy/depth-first; frame sharing; answer as node vs subgraph; whether the protocol is an engine convention (like D25) or a tiny shared pack. The minimal proof is built, below.*
- ***Termination, liveness, and the memory (added same session).*** *Two negations. **Global** — "nothing applies" — is the engine's (empty support) and is made **loud** (a finding): the real fix for silent death. **Per-request** — "no answerer" — is *not* free (a fact about the candidate **set**, not the sheet), so it is a **readiness claim** (a positive triple, the `cr:ready` idiom generalized), an engine-surfaced support fact, or the **requester's declared budget** counted by the memory via the journal position (D52) — never a "we did lots of other things" heuristic, which conflates *unanswerable* with *deprioritized*. The memory doubles as the **loop-breaker**: a loop is a **state recurrence** (op-repeat is only the trigger), damped-decaying-scoped (tabu-like), **never a hard stop** (D8/D21) — the first occupant of `agent_net` §7's durable memory.*
- ***Built (minimal two-model proof):*** *[`examples/call-protocol`](../examples/call-protocol) (`tests/test_call_protocol.py`; joins the D23/D34 sweeps). The caller (`cli:ask` posts a `req:Request`, `cli:adopt` resumes), a callee pack (`layers/adder`: `cli:Sum req:servedBy adder:sum`), the protocol pack (`layers/requests`: an **open** `req:RequestShape` + the domain-free `req:pendingFirst` driver), and an interrupt test (step, edit an input, resume). No engine change: the driver is an ordinary `lr:OperationController`, and the interface→operation mapping is **knowledge**, so a controller can read it.*
- ***Built (recipe program — the §4 grammar, on train-recipes):*** *[`examples/train-recipes/layers/core/program.ttl`](../examples/train-recipes/layers/core/program.ttl). A recipe is a **program** (`cr:first`/`cr:next`, **named** instructions — the `D-a` fork resolved), a `cr:Run` walks it, and **the PC is a `req:Request`**: `cr:begin` posts the first step, one interpreter op per kind (`cr:stepSelect`, `cr:stepAdopt`, `cr:finish` via `cr:End`) answers it and **advances**, and the net's `req:pendingFirst` hoists it (soft, so the assembly interleaves mid-program). The train recipe is now `[ select first train, adopt ]`. Additive — core.ttl's one-shot `cr:select` stays. `cr:begin` starts a run only on an **occasion** — not resolved, no *unresolved* run, **and the first step's readiness** (an option exists — the original `cr:select`'s condition) — so an empty or incomplete trip starts no run, and a re-search (which clears `cr:resolved`) re-runs. All 5 `train-recipes` tests pass; test suite 406 passed, 15 skipped. No engine change.*
- ***Driving it found a leak and three pitfalls (same session).*** *A program **leaks** unless swept — each trip and re-search leaves a `cr:Run` + its `req:Request`s. Fixed with `cr:dropFrames`/`cr:dropRuns` (the record is the activity log; `orchestration` §3 notes finished runs are swept). The same run exposed the premature start now folded into `cr:begin`'s gate above — the **free-floating operation** antipattern, `patterns` §2. Three pitfalls for any pack: **(a)** a delete template whose predicate/object is **unbound** (`?run ?c ?d`) instantiates nothing, so the op is dropped as "changes nothing" — bind them in the `lr:where` (`?run ?p ?o`, the `train:discard` idiom); **(b)** a **step** whose where joins across frames (`?req req:caller ?run` against a per-application overlay) matches nothing — the sweep is two plain operations, not one op with steps; **(c)** a readiness **join** binds the option, so the insert mints **one run per option** (3 trains → 3 runs → the recipe ran 3×) — use `FILTER EXISTS` for a check, not a join.*

*Updated 2026-12-09, seventeenth session: the recipe program's **subgoal** — a reentrant call.*

- ***Built: `cr:Call` in [`layers/core/program.ttl`](../examples/train-recipes/layers/core/program.ttl)*** *— the subgoal of `patterns.md` §4 and the reentrancy [`orchestration.md`](orchestration.md) §9 Q2 names. A `cr:Call` instruction parks the parent run at the Call and starts a **child run** (`cr:caller` = the parent, `cr:at` = the sub-recipe's first instruction); a child run is an ordinary run, so `cr:stepSelect`/`cr:stepAdopt` serve it unchanged. `cr:finishCall` resumes the caller (`?parent cr:at ?next`) and leaves the finished child to be swept; the root `cr:finish` gains `FILTER NOT EXISTS { ?run cr:caller ?who }`, and `cr:End` is `req:servedBy cr:finish , cr:finishCall` (the soft driver credits both, the validity gate keeps the one whose precondition holds). No engine change.*
- ***The train recipe became a call:*** *`Select → Call(commit) → end` (later folded into the domain-free `cr:pickBest`, below). `tests/test_train_recipes.py` updated plus a new test that the call runs the sub-recipe, resumes the parent, and leaves no run or frame behind. Both matchers pass (default oxigraph; `LR_MATCHER=rdflib` forced).*
- ***Two decisions made while building:*** *(a) **the child is a run, not a new protocol** — reentrancy needs nothing beyond `cr:caller`; (b) **the continuation is the caller's own node** (`?parent cr:at ?call`), §4's recommended "awaiting first" shape realized. **Rough edge:** `cr:begin`'s readiness gate is still `cr:Select`-specific, so a *root* recipe may not begin with a `cr:Call` (the general readiness is the vocabulary review's "occasion kind").*
- ***Roles built (same session): the recipe is now domain-free.*** *`cr:pickBest` ([`layers/core/program.ttl`](../examples/train-recipes/layers/core/program.ttl)) names only roles (`rc:link`/`rc:option`/`rc:order`/`rc:lookup`/`rc:commit`); a `cr:RecipeUse` binds each role by a triple whose predicate **is** the role (`?use rc:option train:Train`), and the interpreter resolves through the run's use (a variable-predicate join). `cr:begin` reads `?class cr:use ?use ; ?use cr:recipe ?recipe` and carries the use on the run; `cr:stepCall`'s child inherits it; `cr:stepSelect`/`cr:stepAdopt` resolve their roles. The project is now just a use — it writes no train operation for the recipe. **`test_the_same_recipe_serves_another_domain` drives the same recipe over a second vocabulary** — the second-app rule (`grounding.md` §5) in miniature (a use over `pick:` terms, no `rc:lookup`). Suite: **408 passed, 15 skipped**; both matchers.*
- ***The representation choice (recorded):*** *a role is an IRI in a new `rc:` namespace; a binding is `?use <role> ?term` — lean (one triple, one join) over a reified `cr:Binding`. Roles carry no `cr:role` declaration or lint yet ("a recipe with an unbound role" is a lint to add, `patterns.md` §4). `cr:Recipe`/`cr:RecipeUse` live in `cr:`, matching `cr:select`.*
- ***Branch built (same session): the recipe language has sequence, branch, subgoal and roles.*** *`cr:Branch` — `?pc a cr:Branch ; cr:when <role> ; cr:then ?a ; cr:else ?b`; `cr:when` names a role, resolved through the use to a predicate. Two ops, `cr:stepThen` (the thing has the property) and `cr:stepElse` (`FILTER NOT EXISTS`, which also covers an unbound role), so exactly one arm is valid (`cr:Branch req:servedBy cr:stepThen , cr:stepElse`). `cr:begin`'s readiness gate was generalised — "not ready" = a `cr:Select` first with no option — so a Branch- or Call-first recipe starts; the remaining rough edge is *deep* readiness (a `cr:Call`'s sub-recipe isn't checked). The shared recipe `cr:pickBest` branches: prefer `rc:cost` when `rc:constraint` is present, else `rc:order`.*
- ***A tie surfaced (not fixed): the train use leaves the constraint unbound.*** *A budget branch would order by `train:price`, but a line's services all share a price, so the key ties — and a tied select picks **several** options (D36 merges solutions sharing a parameter tuple), which then fails at Adopt (`train:chosen maxCount 1`). That is the README's known tie; so the branch is proven in a **controlled domain** (`test_a_branch_picks_a_different_option`: `pick:` rank vs cost, unique either way), and the train use binds no `rc:constraint`. A recipe-level **tie-break** is an open item.*
- ***Vocabulary review, item 4 built — and a bug found (same session).*** *`core` now ships its own `cr:automatic` controller (a `VALUES` list of core's operations, score 2), so the project lists only its own (`train:automatic`, `train:rest`, `buy:automatic`, `app:automatic`, …). **The first attempt used a new term `lr:defaultScore` on each operation, read by a generic controller — and it was silently inert:** an operation's own triples are *definitions*, not in the state a controller reads (`engine.view` = sheet + knowledge; `eng.view.triples((op, …))` is empty, `?op lr:defaultScore ?s` returns nothing). So the reader scored nothing and the engine fell back to its **zero-score tie-break** — which happened to work for train, and **broke under rdflib for `two-jobs`** (the tie-break differs by matcher). `lr:defaultScore` and its `vocab.py` entry are removed. To make a per-op declaration work later: expose definitions to controllers (a D36 change) or keep the per-pack list. Item 4's *intent* holds: **core owns core's list, not the project.***
- ***The vocabulary review (fifteenth session) — standing:*** *item 2 (generic adopt/commit) was already done by the program work; item 4 is done (a per-pack controller). **Still open: item 1** — a `cr:Occasion` kind (`grounding.md` §5's *event*) and the lint for an operation with **no prerequisite** (the free-floating antipattern); **item 3** — re-search invalidation, generalized out of the project (the trigger is the design question); and the smaller **rest**/**withdraw** generalization.*
- ***The second app — `examples/purchase` (the second-app rule).*** *A purchase request reusing `layers/core` **byte-identical** to train-recipes (a test asserts it), on a different shape: ask → a **quote lookup** with a different command (`suppliers.py`) → `cr:pickBest` (fastest by lead time, or cheapest by total when a budget is set — the same branch, bound to buy roles) → **ask for approval** → a **second model**, `layers/approver`, answers it (yes within budget; over budget it leaves the frame Pending for a human — the stepping mode, D50) → **issue the order** (a produced `buy:Order` + an `lr:out` message). Joins the D23/D34 sweeps; suite **416**.*
- ***Findings from the probe.*** *(a) **`core` transferred unchanged** — the vocabulary is shared, not tied to train's nouns. (b) **Approval is not a core kind**: a decision that needs agreement is the request/answer protocol (`layers/requests`) + project operations + a second pack; `core` has no "a decision requiring agreement" primitive. (c) **`cr:Branch`'s condition is property-existence, not a comparison** — "over budget" (`total > budget`) can't be a branch condition; the app hands the comparison to the approver (or a project op would assert a marker). (d) **What is still not probed:** the purchase flow is *the same shape* as train's (ask → lookup → choose → commit) with an approval added, so it confirms **transfer** but does not strongly test over-fit; and there is still no **two independent intentions** on one sheet — the approver is a *servant* (answers a frame), not a peer, so orchestration **Phase 2** (negotiation) and **semantic interaction** (`patterns.md` §3.2) remain unprobed.*
- ***The two-agent competition probe — `examples/two-jobs` (Phase 2).*** *Two independent jobs on one sheet, both wanting **one machine** (`layers/machine`); each already has a seeded pending frame, so the machine faces **two at once**. Findings: (a) **fairness holds** — both jobs finish, no deadlock, one holder at a time — and the naive driver (`req:pendingFirst`) serves them in **frame-name order** (arbitrary, not a decision). (b) **A priority reorders it**, but only as a **within-operation controller** on the scarce answerer (`job:serveAFirst`/`job:serveBFirst` rank `job:grant`'s frames); there is **no per-requester or per-agent weight**, and no cross-operation arbitration beyond summed scores — exactly the gap Phase 2 names. (c) **The probe found the item-4 bug above** (a zero-score tie-break that differs by matcher). Joins the D23/D34 sweeps; suite **420**.*
- ***Phase 2 (negotiation) is now *probed*, not solved.*** *The naive driver has no notion of intention; a priority lives on the *served* operation, not the *requester*; frame sharing (§9 Q3) is "one frame per job" here. Open.*
- ***Order for what's next:*** *the language has sequence, branch, subgoal and roles; composition is probed twice (train, purchase) and competition once (`two-jobs`). Next: **repeat/until** with the **state-recurrence memory / loop-breaker** (`orchestration.md` §5); the rest of the vocabulary review (items 1 and 3); or **negotiation (Phase 2)** for real — a per-requester/per-agent weight and cross-operation arbitration.*

*Updated 2026-12-09 (later), design discussion: **intent as data** — wants, a base scorer, and a net over wants. New note: [`intent.md`](intent.md).*

- ***The question.*** *After `two-jobs` ("no notion of intention"), the user proposed making "wanting" explicit in the sheet as **priorities**, raised and lowered by ordinary rules, read by simple scorers ("B"), against today's controllers-encoding-intent ("A"). **B fits learning** — wants **are** named features + weights, the shape `learn_recovery`/`agent_net` §7 already fits; `lp:because` is the reason as a label; the emitted artifact is a weight function over named wants, pinnable. **B fits packages** — `grounding.md` §5: the want *kinds* + one scorer are the shared language, the *weights* are the personal tier; D49 pinning then attaches to the want **vocabulary** (a meaningful interface), not to arbitrary state.*
- ***The user's sharp point: the base can't be eliminated.*** *Want-writing rules are operations too, so something must run them; the regress terminates at a **reflex layer** that must stay **domain-blind** — (1) eligibility (occasion + guard), (2) a floor for *eligible* operations with no want, (3) the one scorer. The base owns two things to name, not hide: **who may write a want** (if any pack may, that *is* Phase 2 negotiation; otherwise a D37 trust/policy question) and **the floor's calibration** (a norm, `grounding.md` §5, overridable). The test of "solved nothing": **no domain term in the base**.*
- ***The net, kept.*** *B doesn't flatten the net (`agent_net` §3–4, D36): the engine keeps its one selection (D49); the net is upstream, and its topology becomes **data** — `lp:source` (sum per source, then mix by source weight — D36's "mix by weight"), `lp:gate` (a gated want is ignored), `lp:derivedFrom` (a rule reads wants and writes a want — a *staged* level, where Phase 2 conflict resolution and the loop-breaker live). The combination stays **small** (per-source weighted sum + gating by presence); everything expressive stays in rules — else it is a scoring DSL, which `patterns.md` §2 warns against.*

*Updated 2026-12-10, nineteenth session: the control layer's shareability, a scaling/proof note, and the first real application — `examples/architect`. Last commit `bfc83d4`.*

- ***`doc/patterns.md` grew control and safety rows*** (`9419fe3`): *split support from score* (a proposer owns what is *possible*, a scorer what is *preferred*), *bias is data, capability is code*, *steer by slot, not by edit*, *one slot two tiers* (soft wants *order*, hard constraints *drop*; the same three writers — default, situation rule, user), *promote a preference to a constraint* (want → rule → veto), *state the constraint, share the filter*, *show the drop*. The header now cross-links `intent.md`; open items added: the promotion boundary, the slot vocabulary.
- ***`doc/expert_cooperation.md` (new)*** (`87f4c78`): how to *stress* the system beyond toys. Toys are topologically simple — at N=1 the interaction term is zero. Complex = **a recipe backbone + experts at the joints + a net negotiating each joint**; the residual is a **global constraint no expert owns** (the semantic interaction the M+N bet purchases). A **stress ladder** (rung 1 = N experts, one artifact, one unowned invariant), the **G×S** metrics with the interaction rate, two fixtures (`deck` thin/ask, `refactor` fat/veto), and the **call-graph lemma** — a workflow wires Θ(ρ·M·N) call edges, a blackboard has none (the engine is the only caller), so its description is Θ(M+N) — with the **paired-twin** experiment that would kill it and the monolith control.
- ***theoretical note — context.*** *(The user's closing thought.)* **This way of computing is superior to LLMs because it handles "infinite" context.** The state *is* the context: external, durable and queryable, and each tick reads only the slice it needs (read sets, D33), so it does not degrade as the state grows where a model's window is finite and attention dilutes. Recorded as `expert_cooperation.md` §9, with the honest boundary (the engine holds and selects an exact, unbounded context; a model *understands* prose and fills gaps by judgement — which is what `slm.md` puts at the boundary).
- ***`examples/architect` (new)*** (`83f8b97`, `bfc83d4`): the first *practical* application. A project's requirements pick components from a **catalog** (knowledge, D28); hosting is a hard constraint (a filter in `lr:where`), cheap a preference (a controller); dependencies (`ar:dependsOn`) cascade. **No truth maintenance:** drift is *derived* (`ar:settled`, `ar:unmet`), a **sanity check** reports it as findings on the sheet once the design has settled, and repairs (`ar:resolve`) are operations triggered by those findings; retraction is explicit (`ar:clearResolved`). A cloud-only capability under an on-prem rule is *waived* with a reason then chosen (off track, back on); an unstated hosting is *defaulted*; a need nothing provides stays a finding (`lr check` exits 1). Adds `test_architect.py` and the D34 lint sweep; **427 tests green**.
  - ***the demo that matters:*** adding a requirement is a line in `sheet.ttl`; making it satisfiable is a line in `knowledge.ttl`; the operations, controllers and shapes do not change.
  - ***a pack-authoring pitfall:*** `lr:delete "?f ?p ?o"` deletes **one triple per application** and can **lose its own anchor** before finishing (a finding's `ar:unmet` goes first, leaving a stub `lr:Finding`). Delete a node's triples **by name** in one template, or anchor on a triple you do not delete. (Candidate for `patterns.md` §4's pitfalls.)

*Updated 2026-12-11, twentieth session: the review pack — architecture-review questions as data, and the ask rung. Last commit `9d1ecf0`.*

- ***`examples/architect/layers/review` (new, a pack)*** *— answer architecture-review questions about a design as data. A **question** is a `rev:Review` (a goal in the sheet) naming a `rev:Lens`, which is knowledge — what the review `rev:requires` (a capability gap), `rev:concerns` (a structural risk kind), or `rev:drops` (what a simpler design would not carry). Three **derivations** (`rev:missing`, `rev:excess`, `rev:atRisk`) turn the review and its lens into premises; generic **operations** report or repair them (`rev:reportMissing`, `rev:reportRisk`, `rev:reportExcess`, `rev:trim`), plus the **ask rung** (`rev:askAppetite` posts a `rev:Clarify`; `rev:closeClarify` removes it). Five questions from five lenses: Q2 enterprise grade and Q5 harden security reuse `rev:missing`; Q4 fail under load uses `rev:atRisk` with an **elicited** appetite; Q1 simplify reports `rev:excess`; Q3 prototype applies it (`rev:applies true`). Adds `engine/tests/test_arch_review.py`; **436 tests green**. Untracked when it began: `doc/architecture_pack_questions.md` (the user's five questions, committed with it).*
  - ***the point — M+N for questions.*** *The operations name forms of answer, not questions: a new question of an existing form is **one knowledge line** (a lens), and a new *kind* of premise is **one derivation**; the report/repair/ask backbone does not grow with the questions.*
  - ***the taxonomy, recorded (the user's question).*** *Answering a review question is **knowledge** (a stored fact), **reasoning** (a derivation over the design), the **either** (a premise that can be declared or sensed), or a **judgement** (asked). A tool adds no category; it changes where one premise comes from (declared → sensed) — `patterns` §3.1: a tool senses, operations judge.*
  - ***gotcha — report vs command is data.*** *A first `drops` lens both reported and trimmed; fixed with `rev:applies true` on the review (a review reports, a command acts — Q1 vs Q3).*
  - ***gotcha — a premise must be keyed on the review, not the design.*** *Keyed on the design, an Enterprise review reported "Kafka is not needed by a Enterprise design" — the N-question 2^N leak (`patterns` §6). Fixed by deriving `?r rev:missing …` (the review is the occasion, D45) and stamping each finding `rev:ofReview`.*
  - ***the ask is the primitive.*** *The risk verdict is a judgement, so it is elicited (`rev:tolerates` on the review), not derived; the same slot later takes a declared load, a catalog default, or a tool's measurement (D42). The ladder's `specified → ask` (`patterns` §4).*
  - ***gotcha — one Clarify per review.*** *A blank-node subject in an INSERT is minted **per row**; with `lr:params "r"`-grouped rows that made one Clarify per at-risk component. A bound per-review IRI (`BIND(IRI(CONCAT(STR(?r), "-clarify")) AS ?q)`) collapses the union to one. `rev:closeClarify` uses the "delete a node's triples by name" step idiom (`cr:close`).*

*Updated 2026-12-12, twenty-first session: **experts** — a hierarchical router over the *owners* of operations (nothing to do with the review pack; a new direction the user drove).*

- ***The proposal.*** *Instead of flattening every rule into one pool, organize them by **experts** — each a redistributable artifact that owns a set of rules and a cheap "hand-raise" rule — with a **pool controller** deciding *who to trust* (not which candidate), arranged hierarchically (a pool is itself an expert). The user's point: all mechanisms truncate, and the tree makes the completeness duty **local** and the tuning **within a pool**, not global. Discussed against MoE routing (`doc/experts.md` §6; the classical **HME**, expert-choice vs token-choice, load balancing).*
- ***Built, adapting D34/D35/D36.*** *`engine/loopingrules/experts.py`: `lr:Expert` (owns operations via `lr:owns`; `lr:handRaise` = a proposer-shaped **trigger**, D35; a manifest — `lr:weight` + any pack terms), `lr:Pool` (`lr:member` experts or pools; **Pool ⊑ Expert** so pools nest), `lr:PoolController` — a controller **names the pool it scores** (`lr:pool`, Option B) and the pool **sums** the weighted scores of the controllers that name it (`lr:weight`, `lr:active`; D23/D34 one level up). `lr:query`: `SELECT ?expert ?score` over the current state and `GRAPH lr:hands`, which carries the pool, each raised member **and its own triples** — the manifest (the one deliberate read of definitions, scoped to the ranked experts). The engine routes top-down (`_route`/`_pool_order`/`_pool_run`/`_pool_rank`/`_intensity`/`_raises`); `_pick` and the built-in proposer's `_builtin_all` walk the routed order. The new types join `DEFINITION_TYPES`, so packs carry experts and `.lr.zip` ships them. It also carries **intensity** (`lr:intensity`, default 1; a controller may `SELECT ?intensity`): a pool's hand intensity is its controllers' per-member contribution, else the loudest raised member (a fixed rule), injected into `GRAPH lr:hands` so a parent controller reads `?expert lr:intensity` — **trust** (the pool's opinion, horizontal) and **demand** (from below, vertical) as two channels; nothing combines them automatically. And **inertia**: a decaying momentum per node (`Engine.momentum_decay`; the winning path gains 1 each applied tick, all decay) injected as `lr:momentum` — a controller scores it so a pool doesn't swap experts every tick, while a persistent challenger still wins as the edge fades. **With no `lr:Pool` the tick is byte-identical to D34/D36.***
- ***Why the truncation is safe (the load-bearing argument).*** *A hand must **over-approximate** the owned operations' preconditions (their read sets, D33), so a silent expert is skipped only when it truly has nothing; and an operation no expert owns is never pruned. Then the flat run is reproduced tick for tick, and the flat mechanism's one global "support completeness" duty (`agent_net` §2) **factors into one check per expert** — the M+N structure again.*
- ***Applied: `examples/architect/layers/experts`*** *— a **wrap** (base unedited). The base's three tiers become experts `provide` (3: `select`/`selectWaived`), `repair` (2: `check`/`resolve`), `tidy` (1: `defaultHosting`/`waive`/`clearResolved`) in one pool `ar:designPool`; **four controllers name the pool** — `ar:tierTrust` (reads each expert's `lr:weight`, its summing term), the active-but-inert `ar:steered` (reads the `lr:trust` slot from the **sheet**, so the pool is steerable live), and two off by default, `ar:repairOnDrift` (`lr:active false`; +5 to `repair` when a finding exists) and `ar:inertia` (scores `lr:momentum`). Hands are the union of the owned operations' gates; `repair` is pruned until the design settles or a finding exists. Run unchanged (14 ticks, same components + findings). **`engine/tests/test_experts.py`** (22): the identity, the routed `pick` == the unrouted `choose(applications())`, a synthetic **two-level tree**, hand-raise pruning, a trust flip, **two summed controllers on one pool** and a toggle, **intensity** (declared, a controller computing it, a parent reading a sub-pool's), **inertia** (momentum decays and awards the winning path; a flipper swaps experts every tick, momentum holds the incumbent), **steering** (a sheet `lr:trust` moves the winner live), the two lints, and the load checks (double ownership, unknown member, pool cycle). A second lint, `lint_pools`, warns about a controller that names no pool, or that can't tell its members apart (the D34 lint, one level up). **458 tests green.***
- ***Open:*** *the **coverage lint** (make the hand over-approximation checkable via `readsets.py` — deferred, the user's call); the **manifest vocabulary** (what a parent may read: capability/cost/risk/scope); a **reflex floor** member per pool (an empty node should stop loudly, D21); **learning the trust** from `(context, raised hands, chosen expert)`; **cross-pool coupling** (the partition boundary); the UI showing the route; and **the router memory is session-only** (momentum resets on a model reload — reconstruct it from the journal, which records the applied op each tick; listed in `doc/experts.md` §7). See `doc/experts.md` §7.*

*Updated 2026-12-12, twenty-second session: the review pack's sample grew from five questions to twelve — the scaling ladder, measured. Nothing to do with experts; the user resumed the review pack.*

- ***`doc/architecture_pack_questions.md` is now the classified sample.*** *Five questions proved reuse; the next seven test the ladder, one rung at a time. **Rung 1 — reuse a form (no code):** PCI-DSS, GDPR, MVP, operability, each one `rev:Lens` line. **Rung 2 — a new *kind* of a known premise (no code):** "can it survive a zone outage" names `rev:ZonalOutage`, a new name for a shape the machinery already understands. **Rung 3 — a new *shape* (one derivation):** "will it be hard to evolve" names `rev:HighCoupling`, found by a new `rev:highFanOut` derivation. **Rung 4 — a new *form* (a derivation + a small report):** "are we over budget", a comparison not a gap, so `rev:overBudget` + `rev:reportOverBudget`.*
- ***A mechanism, named: a risk is a *kind* over a *shape*.*** *A `rev:RiskKind` carries `rev:severity` and `rev:shape`; a shape is a derivation (`rev:noRedundancy`, `rev:highFanOut`), a kind is knowledge, and `rev:reportRisk` reports whichever kind the lens named (`rev:concerns`). So a new risk *name* of an existing shape is one knowledge line. `rev:singlePoint` became `rev:noRedundancy` (the shape), producing `?c rev:riskKind ?kind` from the lens; `rev:reportRisk`'s message is now kind-agnostic (it reads `rdfs:label`). No engine change; no new shapes for the ask.*
- ***Measured:*** *12 lenses, 7 operations, 5 derivations — `test_twelve_questions_share_one_backbone` (was `test_five_...`), plus six new tests; **464 tests green** (was 458). Four of the seven new questions cost no code; a fifth costs one knowledge line; the two that cost code are the honest boundaries. The five original questions are answered exactly as before.*
- ***The boundary, honestly:*** *"a new kind of premise costs one derivation" was **understated** — it is a derivation **and** a small report operation, because each report names its premise predicate. Collapsing that (one generic report that reads the form off the lens, `?lens rev:premise ?p`; a variable predicate is allowed and reads ALL) is the next rung. Other candidates: a **parameterized** premise (`rev:obsolete`, a maturity the lens names), an **overlap** premise (two components covering one capability).*

*Updated 2026-12-12, twenty-third session: the review pack's **observation shape** (option A), and **D54** — derivations as a policy. Still the review pack.*

- ***A design note and a decision: [`doc/derivations.md`](derivations.md), [D54](design.md).*** *Why keep derivations, if a pull can replace any? A pull **is** a derivation with the trigger and the retraction written by hand, so the real choice is **automatic vs manual maintenance**. Keep them — they are the one mechanism for **current consequences without truth maintenance** (a derived triple is correct by recomputation), and they are **acyclic**, where a tower of pulls needs the loop-breaker. But bound them: **(a)** decide the *source* by a test — a **view** (pure, cheap, narrow-read, shallow, always-current) is derived; an **acquisition** (a tool, a person, a comparison you must obtain) is **pulled**; **(b)** make a derivation's maintenance **demand-driven** — compute on first read by a live consumer (the union of read sets — D33 used one way up), cache, invalidate on read-set change — so an unread derivation is free and compounding stops costing; **(c)** enforce a budget (a lint for a read set of `ALL` or a deep chain). Design, not built; an engine change like D33.*
- ***Option A, built: the observation shape.*** *The user's point — don't ask "anything" about "anything". A derivation now emits a **`rev:Premise` observation** instead of a per-form triple: `?p a rev:Premise ; rev:ofReview ?r ; rev:form ?form ; rev:target ?x ; rev:text ?text [; rev:kind ?kind]`. The readers match the **shape** — `?p a rev:Premise` is a *constant* read key — so no reader writes `?p ?o`, and **no read set is `ALL`** (the whole point; read sets are keyed by predicate, `readsets.py`). A **form** is knowledge and names its **reaction** (`rev:missing rev:reaction rev:report`, `rev:atRisk rev:reaction rev:judge`, `rev:excess rev:reaction rev:report, rev:act`), so a reader is blind to both the form and the **source** — a view today, a tool or a person later, behind the same shape.*
- ***The reactions: 5 operations, down from 7.*** *`rev:report` files any report form; `rev:reportRisk` judges (the appetite); `rev:askAppetite`/`rev:closeClarify` ask; `rev:trim` acts. The four report forms (missing, excess, overBudget, and the next) share **one** `rev:report`. **A new form is now one derivation + one `rev:reaction` line — and no operation** (the 22nd's `rev:reportOverBudget`/`rev:reportMissing`/`rev:reportExcess` are superseded; same answers, tick for tick). `closeClarify` was made narrow too: it deleted a node's triples by name (`?clarify ?a ?b`, i.e. `ALL`); now it names the predicates it carries.*
- ***A gotcha found on the way: a form and a derivation may not share an IRI.*** *A triple whose **subject** is a definition is not knowledge (D28, `definitions.py` `split`), so `rev:missing rev:reaction rev:report` was silently dropped while `rev:missing` was also `a lr:Derivation` — only `rev:atRisk`'s reaction survived (its derivations are `rev:noRedundancy`/`rev:highFanOut`). Fixed by naming the derivations `rev:deriveMissing`/`deriveExcess`/`deriveOverBudget` and leaving the readable names to the forms.*
- ***Measured:*** *12 lenses, **5** operations, 5 derivations — `test_twelve_questions_share_one_backbone` updated, plus a test that every review reader is form-blind and reads narrowly (`ALL not in eng._op_reads`). **465 tests green** (was 464); the demo is identical.*

**Next session: start here**

***Freshest: experts ([`doc/experts.md`](experts.md))*** *— a hierarchical router over owners, built and applied to architect (twenty-first session). Next: the coverage lint, the manifest vocabulary, a reflex floor, learning the trust.*

***The freshest: `examples/architect/layers/review`, the review pack*** — a question is a `rev:Review` + `rev:Lens` (**the question's content**); a derivation emits a **`rev:Premise` observation** and one operation per **reaction** files, judges or applies it; a new form is a derivation + a `rev:reaction` line, no operation; the sample is twelve, the ladder is measured (twenty-second) and the observe/react split is built (twenty-third). Continue it: the **acquisition** — a *measured* load figure (a `load`/`bench` command, D42) as a **pull** writing the *same* `rev:Premise` shape, so "what fails under load" works whether the load is *stated* or *measured* (D54's view-vs-acquisition boundary, [`doc/derivations.md`](derivations.md)); then the **SLM bootstrap** (English → `ar:` triples, checked and repaired — `slm.md` §2–3). See the twentieth- to twenty-third-session entries above.
0. ***Intent as data (the design discussion above; [`doc/intent.md`](intent.md) §8).*** *The freshest direction, and the one that answers "no notion of intention". First slice: define `lp:Want` + one **per-source scorer** + the floor controller; re-express **`req:pendingFirst`** as a rule that writes a want per pending frame; keep the *choices* unchanged as the test, and assert the **base stays domain-blind**. Then a **derived-want** rule (two jobs, one machine) for the staged path.*
1. ***Before the human falsification: a synthetic recovery test*** *(done, D51; reconstruction and the `--replay` dry run done too, D52)* *(`doc/agent_net.md` §13). Choose a policy with a known answer, drive the engine headless with it, fit a first learner, and check it is recovered — while a **random** and a **hidden-context** policy are not. It needs the first learner: **named SPARQL features + a linear score**, emitted as an `lr:Controller` (data). Ship as `benchmarks/learn_recovery.py`.*
2. *Then the human falsification: the user drives a few manual sessions on `train-trip` (varying `budget`/`arriveBy`/the reason; sometimes `allow a change`/`raise the budget`), and the analysis reconstructs each decision's context from the journal (`journal_tx` + the `state` hash) and looks for a context-keyed signal. Per `doc/grounding.md`: run it **natural** (no forced decomposition), **record the ask/answer** as well as the choice, and **classify each skip** — a ranking label (in the support, below #1) / a coverage gap (not in the support) / a direct edit.*
3. ***The full recipe interpreter*** *(`doc/patterns.md` §4): a recipe as a **program** — ordered steps, branch, sub-goal — run by a fixed request/answer machine in the `core` pack (the `train-recipes` moves are the direct-operation version of this). ***Substrate + a program built*** *— [`orchestration.md`](orchestration.md) (the protocol; its minimal proof [`examples/call-protocol`](../examples/call-protocol)) and the program on train-recipes ([`layers/core/program.ttl`](../examples/train-recipes/layers/core/program.ttl): the PC a `req:Request`; **sequence**, **branch**, the **subgoal** `cr:Call`, and **roles** — `cr:pickBest` is domain-free, a `cr:RecipeUse` binds it). **Remaining: repeat/until with the loop-breaker** (seventeenth session); then fold in the rest of the vocabulary review (fifteenth session) — an **occasion** kind and **re-search invalidation** (generic adopt/commit and core's own controller are done).*
4. *Still open from before: blank cells with grey hints; readable names (the trip is a `gen:` name); authoring checks. **The second app is now built** (`examples/purchase`, reusing `core` unchanged — the second-app rule, `grounding.md` §5), though it is *the same shape* as train's, so a **genuinely differently-shaped** app (a message deliverable; a non-ordinal choice; an iteration) or a **two-agent** competition is what would probe composition and collaboration for real.*

**Older: where the eleventh session pointed**
1. *The train app, as the user plays with it: **blank cells with grey hints** for open questions, together with **readable names** (the trip is a `gen:` name lost among the questions); own things listed first.*
2. *Then extract the `ask`, `lookup`, `choice` packs. A lookup must check the values it puts in a command (shapes only flag the user's edits), and can't take any number of arguments (no aggregates in operations, D23).*
3. *Agreed earlier, postponed: **authoring checks** (refuse unknown `lr:`/`sh:` terms and malformed shapes; warn about unbound variables); `lr:Operaton`, `sh:minCont` and a shape without `sh:path` are accepted silently.*
4. *Also open: filtering applications in the backend (measured ~1.8 ms per application, 1 s at 600); a "start empty" page to create/open projects within a workspace folder; tutorial lessons that write a model; export chosen definitions as a pack; scripts don't travel in `.lr.zip`, and trust in a project tool should be pinned to its hash before they do; `lr serve .` shows a blank project name; the other README screenshots show the old layout.*

*The code manipulation plan below is paused, not dropped.*

**Older: where the tenth session pointed** (code manipulation):

0. **Build the code-manipulation plan, in order** (`doc/code_manipulation.md`; discuss each step briefly before building, as usual):
   1. ~~**Engine: tool output as Turtle**~~ **Done, D42** (tenth session): `lr:stdoutFormat lr:Turtle`, `lr:produced`, refusals (parse, `lr:`, `gen:`, size, shapes when validation is on: the user's choice), `tests/test_d42.py`. `Engine.new_violations` is the shared "what would this add" check (posts, pastes, tool output).
   2. ~~**Tool: `pyast`**~~ **Done, D43** (tenth session): `tools/pyast.py`, `tests/test_pyast.py` (including the engine running it through the shell). D42 now lets a tool refer to minted names that exist (the scope).
   3. ~~**Example: `examples/accrual-check`**~~ **Done, D44** (tenth session). The definition is a formula string (the user's choice; knowledge can't hold blank nodes, D28). 19 operations, `sympy_eq`, sympy as the `code` extra, `tests/test_accrual_check.py` (real tools through the shell, ~24 s: marked slow, run with `pytest --slow`). The shell now runs `python` as the engine's own Python (PATH) and decodes UTF-8.
   4. **Read "The guiding shape: an hourglass per goal" in `doc/code_manipulation.md` first** (agreed with the user after D44): no single working format; each goal has its own hourglass (input variants → funnel → waist → inferences), waists share elements, and **proposers and controllers drive each goal to its waist**; funnel stages are generic operations, not wired to one task type.
   5. **Then the user added: waists are driven by goal knowledge and general thought patterns** (making a plan, a list of steps, comparing via common ground, abstracting to a rule's vocabulary), not by a recipe written per goal. I had proposed one query proposer per goal holding its stage sequence (generic stages with `lr:params "task"`, `lr:proposes`, one project `examples/bank-check` with layers py-stages/accrual/layering); the user interrupted it, since that is still wiring. See the section's last paragraphs.
   5b. **And made explicit: pull, then push.** Computation is driven by controllers making a **request for information** win, then an **answer** to it, and so on; requests spawn sub-requests, answers flow back (requests/answers as data, as in D31). The steps below should be designed around this.
   6. **Next, proposed and not yet agreed (discuss first; the user hadn't chosen when the session ended):**
      1. a vocabulary for **stage descriptions** (what each stage consumes/produces, as data) and **goal knowledge** (what the answer is expressed in), attached to accrual-check's existing stages;
      2. two **thought patterns** as packs: *common ground* (compare) and *plan → execute → monitor* (reusing D31's planning pack for following plans; *making* plans is new);
      3. accrual-check rebuilt on them (same answers, no wired order);
      4. **the test:** a second goal (call-level layering over the same code, with a `pyfacts` tool) added with goal knowledge only.
      - Keep it small: coarse stage descriptions, few patterns, short chains, not search.
      - Facts that matter: layers live in `layers/<name>` per project and packs can't extend packs (D19), so a shared stage pack means one project or copies. Operations named in a proposer's `lr:proposes` are never run by the built-in matching. Query proposers need no code (D36).
      - Measured: ~9 ms/tick engine vs ~0.9 s per tool run (Python start-up).
0b. **SHACL's cost** (native checker for local shapes) was the previous next step; it's now a candidate, not the focus. D41 made validation optional; the default stays on. It's now the largest part of a tick. Measured at the end of the eighth session (`survey_controllers.py folder rubik`, `PYTHONHASHSEED=0`):

   | Workload | ms/tick | SHACL | Calls | Per call |
   |---|---|---|---|---|
   | folder-scan, 100 files | 10.3 | 3.8 (37%) | 149 focused validations in 120 ticks | 2.5 ms for ~1.8 focus nodes, 69 shape triples |
   | Rubik solve (solver proposer, seed 3) | 15.2 | 5.8 (38%) | 132 focused + 132 full | 4.7 ms for ~25 focus nodes; 0.9 ms for the full "other" shape (the scramble list) |

   - **The cost is pySHACL's fixed overhead**, not the data: ~2.5 ms to validate two nodes. Validation is already incremental (D32: only the nodes a change touches, local shapes split from the others).
   - **Recommended approach (discuss first):** a native checker for the *local* subset that `split_shapes` already identifies (a predicate path or its inverse; minCount, maxCount, datatype, class, in, pattern, nodeKind, min/max inclusive/exclusive, length, hasValue, ...). Each constraint is a few lines of Python on the focus node's values: microseconds instead of milliseconds. pySHACL stays for the other shapes and as the reference.
   - **How to keep it right:** compare the native checker's violations with pySHACL's (`violation_key`, messages included) on every example and on random states, as `test_incremental_shacl` does for D32. Report the same messages (`sh:message`, or pySHACL's default wording, which the UI shows).
   - Also worth checking: the baseline (`sheet_violations`, a full validation) runs only when a resulting state has violations; derivations validate once per tick (D38).
1. **Other candidates the user can pick later:** the net's inner outputs in the UI (D37); a WASM tier for proposer code; incremental derivations; a non-cube example.
1. **The rest of D37 / proposer UX:** the UI shows the selection, not the net's inner outputs (what a gate held back); proposals aren't journaled. A WASM tier when a pack's code should run without approval.
2. **A solver tick is now the engine's own work:** the SHACL guard ~6.5 ms, the move's lookup and effects ~5.5 ms (of ~17). Compiling the local SHACL subset to queries on the mirror (§5) is still the SHACL option.
3. **Open in D36:** the temperature of the operation preferences at the selection (T → 0 keeps D34; a finite T lets a strong proposer outvote a weak preference).
4. **Still open from before:** forbidding variable predicates in `lr:where`/guards (most of the built-in's remaining idle matching comes from `?m ?p ?o` steps), the pattern lint, and a non-cube example (now also for the planning pack, which has none).
- **Agreed earlier: don't forbid `NOT EXISTS`** (materializing negation burdens authors).
- **README screenshots:** `doc/ui.png` still shows the old single score and could be retaken.

## 1. State in one paragraph
LoopingRules is a working "semantic spreadsheet":
- **Engine:** a Python engine (rdflib + pySHACL). Operations are SPARQL `WHERE`/`DELETE`/`INSERT`; the SHACL shapes guard every result; controllers are SPARQL queries whose scores are summed; autopilot runs until nothing is applicable.
- **Interfaces:** a FastAPI server, a React/Vite UI, and the headless `lr` CLI.
- **Tools and safety:** a shell tool with per-call approval and a template allowlist stored per user, plus a security guard that refuses `SERVICE`/`FROM`.
- **Persistence:** an append-only journal with undo; authored files are rewritten only by an explicit model edit, one statement at a time (D39).
- **Sharing:** `.lr.zip` exports with manifests, and controller packs (layers).

There are ~465 tests, all green; the default suite takes ~2–3 min, and `pytest --slow` adds the full Rubik solves (~22 s). Every decision is recorded in `doc/design.md` (D1-D54).

## 2. Working agreements with the user (important)
- **Commits and PRs list only the user as author: no Claude co-author or attribution lines.** This overrides any default attribution guidance.
- **Discuss before building big things.** The user likes short design discussions with a recommendation, then builds.
- **Prefer conventions over engine features.** Goals were proposed with engine support, and the user rejected that: they are a pure modeling pattern (D16). No goals panel, no special handling. Apply the same instinct elsewhere: if something can live in the model, it should.
- **Models and controllers are pure data:** no user code, and sharing must stay safe (D9).
- **Light theme by default** (dark is a toggle). Keep the README screenshots up to date when the UI changes.

## 3. How to run things
```bash
# engine
cd engine && python -m venv .venv && .venv/Scripts/pip install -e ".[dev,server]"
.venv/Scripts/python -m pytest -q                       # ~210 tests, ~2 min; add --slow for the full Rubik solves
.venv/Scripts/python benchmarks/bench_folder_scan.py    # perf baseline (see §5)

# UI
cd ui && npm install && npm run build                   # served by `lr serve`
# dev: `npm run dev` (port 5173) proxies /api to `lr serve` on 8765

# run
engine/.venv/Scripts/lr serve examples/folder-scan      # http://127.0.0.1:8765
engine/.venv/Scripts/lr run examples/folder-scan --yes  # headless
```

## 4. Map of the code
| Path | What |
|---|---|
| `engine/loopingrules/engine.py` | tick: `pick` (D34: rank operations, match lazily, score, build and check in order) or `decide` (D35/D36: the net of proposers, the selection, the check); tool phase; journaling (`_journaled`, `edit`, `undo`) |
| `operations.py` | parse operations; `match` (bindings) and `build` (guards + effects, D36); `application_for` (a proposal); templates filled in Python; fresh nodes minted |
| `proposers.py` | D35/D36: `lr:Proposer` loading, triggers (`Dispatch`), the net (`Net`), softmax and mixing, proposals as data (`GRAPH lr:proposals`); D37: `lr:reads`, `read_graph` |
| `derivations.py` | D38: `lr:Derivation` loading, order (no recursion), `faults` (which derived triples a violation is due to); `Engine._derive`/`refresh` keep them |
| `authoring.py` | D39: the Turtle statement splitter, rewriting one definition in its file, `ModelEditor` (edits, rollback, undo, watching the files), `preview` |
| `proposer_code.py` | D37: `CodeRef` (file, name, SHA-256) and `load` for a proposer's declared `lr:implementation` |
| `controllers.py` | SPARQL scoring; `lr:OperationController` (ranks operations) and `lr:Controller` (ranks within one), D34; layers (`layer=` field) |
| `readsets.py` | read sets (D33); controller gates and levels (D34); `controller_problems` (D36: controllers read only the current state) |
| `lint.py` | warnings about how a model is written (D34–D36); `Engine.lint` |
| `validation.py` | pySHACL wrapper; violations compared against the current state (an application is invalid only if it *adds* violations) |
| `store.py` | `copy_graph`, `apply_delta`, `prologue`, **`prepared()` query cache** |
| `project.py` | project folder, `.lr/` journal + snapshot, undo, minting (`gen:`), layers; `sheet_at` rebuilds a past state (D52) |
| `activity.py` | D49/D52: the durable decision log (`~/.loopingrules/activity.jsonl`, beside trust); `record`/`read`, `reconstruct` (journal replay, hash-verified) |
| `package.py` | export/import, manifest (`lr:mayRun`, `lr:extends`), `add_layer` |
| `security.py` | refuses `SERVICE` / `FROM`; disables `SPARQL_LOAD_GRAPHS` |
| `tools/` | `shell.py` (calls; D42 Turtle output), `pyast.py` (D43, a function as triples), `sympy_eq.py` (D44, formula equality) |
| `trust.py` | allowlist templates (`'{}'` = one quoted argument), stored per user; approvals of proposer code (D37) |
| `suggest.py` | SHACL-driven autocomplete |
| `api.py` | FastAPI + WebSocket; `Session._mutate` diffs and broadcasts |
| `cli.py` | `apps`, `run`, `serve`, `export`, `import`, `add-layer` |
| `ui/src/` | `App.tsx`, `components/` (Sheet, Applications, Sidebar, ProposersPanel, ApprovalBanner, Combobox, TermView) |
| `examples/` | `folder-scan` (0.3.0), `folder-scan-goal`, `big-folders` (controller pack), `hello-channels`, `tutorial`, `arch-check`, `train-trip`, `travel-reasons` (library pack), `train-recipes` (+ its `layers/core` library pack, D53), `purchase` (a second app over `core` reused unchanged + `layers/approver`), `two-jobs` (two intentions competing for one machine, Phase 2 probe), `rubik` + `rubik-viewer` (pack + Three.js `app/`) + `rubik-show` (policy pack, `show:pace`) + `rubik-solver` (the solver proposer, D35), `planning` (D31, no example since D36) |
| `engine/benchmarks/` | `bench_folder_scan.py` (growing sheet), `bench_scaling.py`, `bench_rubik_solve.py` (the solver proposer), `survey_controllers.py`, `bench_gil.py`, `learn_recovery.py` (D51/D52: the synthetic recovery test and the `--replay` dry run) |
| `exports/` | downloadable `.lr.zip` examples, generated with `lr export` |
| `scripts/dev/` | `drive.py` (drives a running server via the API), `shot.py` (headless Edge over CDP → PNG) |

## 5. Performance: findings and plan

### Measured (`engine/benchmarks/bench_folder_scan.py`, stub shell, no disk)
| files | ticks | triples | before | after query cache | ms/tick after |
|---|---|---|---|---|---|
| 5 | 16 | 61 | 8.3 s | 0.8 s | 53 |
| 10 | 32 | 123 | 24.6 s | 2.6 s | 82 |
| 20 | 62 | 238 | 91.1 s | 13.7 s | 221 |

- **Before:** profiling showed **~88% of the time was SPARQL parsing and translation**: 1,065 parses of the same few strings in a 32-tick run. That cost had been blamed on SHACL; validation was only 5–12% and graph copying 1–3%.
- **Fixed** (commit "Parse each SPARQL query once"): queries are prepared once (`store.prepared`, an LRU cache), and DELETE/INSERT templates are parsed once and filled in Python.
- **Now: SHACL validation is ~60% of the time** and graph copying ~15%. Cost per tick still grows faster than linearly with sheet size: there are more candidates *and* each candidate costs more.

### Update 2026-11-28: steps 1 and 2 done
| files | ticks | before (eager, copies) | lazy validation | + overlay |
|---|---|---|---|---|
| 20 | 62 | 12.8 s | 5.4 s | 4.1–5.6 s (noisy) |
| 40 | 122 | — | 41.2 s | 19.6 s |

- **Lazy validation** (`Engine.pick`): autopilot scores every candidate and validates in score order, stopping at the first valid one. `test_lazy_pick.py` checks that it matches `choose(applications())` at every tick. `applications()`, used for the UI, still validates everything.
- **Overlay** (`store.Overlay`): resulting states are views, not copies. pySHACL accepts them.
- **New profile at 40 files:**
  - matching operation `WHERE`s: ~57% (rdflib evaluating `FILTER NOT EXISTS`);
  - scoring: ~24%;
  - SHACL: ~18% (one validation per tick, plus the baseline when needed).
- **So steps 3–4 below (incremental SHACL, cross-tick validation cache) now target only ~18%.** The big remaining cost is matching. Options, to be discussed:
  - (a) incremental matching of the D23 subset (Rete-style);
  - (b) match against a pyoxigraph mirror of the sheet;
  - (c) cross-tick reuse of matches for operations the last delta can't affect.

### Next steps, in order (measure after each one with the benchmark)
1. **Validate lazily.**
   - Autopilot only needs the best *valid* application: score every candidate, sort, and validate in descending order, stopping at the first valid one. That turns roughly A validations per tick into about 1.
   - The UI/API still shows validity for all candidates. Compute it lazily or in the background, e.g. return scores first and mark validity "checking", or validate only the visible top K.
   - Careful: today `applications()` scores **only valid** applications, and scoring is cheap, so the order of the two steps flips.
2. **Use an overlay instead of `copy_graph`.** A read-only view of base − deletes + inserts, used for scoring and validation. rdflib needs a small custom Store or a `ReadOnlyGraphAggregate`-style wrapper. Check that pySHACL accepts it, or that it's cheap to materialise only for validation.
3. ~~**Validate incrementally.**~~ Done: D32 (2026-11-28).
   - Pass `focus_nodes` to pySHACL (supported in 0.40) with the nodes the delta touches plus one hop. This is needed because `sh:class` reaches the object's type and `sh:in`/`sh:datatype` reach values.
   - Fall back to full validation when shapes use complex paths or SPARQL constraints.
   - Keep the "only *new* violations" rule (the baseline is the current state's violations, cached per tick).
4. **Cache across ticks.** Most applications survive a tick unchanged. Reuse their validation result when their focus region wasn't touched by the applied delta. Scores are global aggregates, so they can't be reused safely; just re-score.
5. **Only if still needed: a faster store.** Oxigraph (pyoxigraph) for SPARQL, with SHACL Core compiled to SPARQL ourselves, since pySHACL needs rdflib. This is a big step; decide it from numbers.

### Also worth knowing
- **Prologue churn:** `prologue(model, sheet)` text changes whenever the sheet gains a namespace binding, which creates new cache entries. It's harmless but visible in the cache. Consider a stable prologue built from model + controllers only.
- **Journaling diffs:** `Engine._journaled` diffs `set(sheet)` before and after tool calls and edits, which costs O(N) per call. It's fine at current sizes; record the deltas directly if it shows up in profiles.
- **`api.Session._mutate`** also diffs the whole sheet on every mutation, for UI highlighting. Same remedy: have the engine return the delta.
- **Benchmarks:** add a bigger generated case, e.g. 100 and 500 files, once the steps above land, and consider a pytest-benchmark smoke test with a generous threshold so regressions are noticed.

### Next: pyoxigraph for matching (added 2026-11-28, fourth session)
**There are now two benchmarks, with different profiles:**

| Benchmark | Workload | Profile |
|---|---|---|
| `bench_folder_scan.py` | a growing sheet; each tick touches a few triples about one file | matching 57%, scoring 24%, SHACL 18% (at 40 files) |
| `bench_rubik_solve.py` | a small sheet (~360 triples) plus ~1,000 knowledge triples; every turn rewrites 20 colours, and the planning ticks match 23 cases × 4 frames with nested `FILTER NOT EXISTS` | matching 74%, SHACL 26%; turn ~110 ms, planning ~550 ms per tick |

**What each option buys:**
- **(c) Reusing matches across ticks** helps folder-scan, but almost nothing on Rubik: every turn changes colours that every case reads.
- **(b) A pyoxigraph mirror for matching** helps both. Rubik's expensive queries are exactly what rdflib evaluates slowly.
- **(a) Rete** is the bigger build. Keep it for later, if (b) isn't enough.

**Recommended first step: a time-boxed trial of (b).**
- Keep a pyoxigraph store in sync with sheet + knowledge, by applying each delta and loading knowledge once.
- Evaluate operation `WHERE`s, steps and guards there. Controllers and SHACL stay on rdflib.
- Points to check:
  - **overlays:** steps query the state earlier steps left; insert/delete on the mirror and roll back, or materialise per application;
  - **term round-tripping** (literals, datatypes, minted IRIs);
  - **the security check** (`SERVICE`/`FROM` must stay refused);
  - **identical results:** `test_lazy_pick.py` style, comparing against rdflib at every tick.
- **Measure both benchmarks before and after.**
- **SHACL (the remaining 26%):** incremental validation with `focus_nodes` (step 3 above) is the separate fix.

### Done: pyoxigraph phase 1 (2026-11-28, fifth session; design D30)
- **Built:** `WHERE`s and guards on the mirror; equivalence tests at every tick of folder-scan (with and without the pack), folder-scan-goal and a Rubik scramble + solve (`test_mirror.py`).
- **Results:** Rubik average tick 173–216 → 68–81 ms (planning ~500 → ~85 ms); folder-scan, 20 files, 56 → 33 ms/tick.
- **Gotchas found on the way:**
  - **Smart App Control** blocks pyoxigraph 0.5.10–0.5.13 here ("un criterio di controllo dell'applicazione ha bloccato il file"). The venv has 0.5.0.
  - **Oxigraph canonicalises typed literals** when it stores them; the mirror maps them back to the sheet's own terms.
  - **Oxigraph refuses substitutions for variables a pattern doesn't have in scope**, and rdflib binds `initBindings` inside `FILTER NOT EXISTS` too: guards use `VALUES` instead (`test_d22` caught this).
  - **Row order differs between the stores** (and in rdflib, with the hash seed): applications are now sorted by parameters. `bench_rubik_solve.py` still pins `PYTHONHASHSEED=0` for other set orders.
- **Now a Rubik turn (~70 ms) is the slowest tick.** What's left: steps on overlays (rdflib), SHACL (one validation per tick), scoring, and the O(sheet) diff to sync the mirror.

### Scaling, measured (2026-11-28, `benchmarks/bench_scaling.py`)
Growth exponent = log-log slope of ms per tick against size (1 = linear):

| What grows | What pays | Exponent | At the largest size |
|---|---|---|---|
| Files, real work (folder-scan, 25–400) | scoring every candidate, every tick | 1.1 | 400 files: 0.5–0.7 s per tick, ~80% scoring |
| Files, real work | per-candidate bookkeeping (effects, overlays) | 1.0 | ~75–90 ms per tick |
| Irrelevant triples (1k–50k) | the mirror sync (diffs the whole sheet) | 1.06 | 50k: 138 ms per tick |
| Operations that never apply (10–200) | matching every operation | 0.9 | 200: 17 ms per tick |
| Anything | SHACL (D32) | ~0 | flat |

- **Ticks also grow with the data, so a run is quadratic:** folder-scan at 400 files is ~10 minutes.
- **Change-only controllers (D20) are no faster today** (`folder-delta`). The cost is a fixed ~1.5 ms per candidate, whatever the controller computes.
- **Plan:** D33. Keep candidates and scores across ticks when the change didn't touch what they read, and pass changes on instead of diffing the sheet.

### Next options (re-profile first)
1. ~~**Phase 2: steps on the mirror.**~~ Done the same session, with Rubik stage 2. Now: **SHACL ~60% of `pick`**, matching + steps ~35%.
2. **Incremental SHACL** (`focus_nodes`, step 3 above). Validation also re-checks the knowledge every tick, though it can't change.
3. **A bigger folder-scan** (500+ files): the mirror is a constant factor, while cost per tick still grows with the sheet. That's where incremental matching (Rete, or DBSP/Differential Dataflow over the D23 subset) would pay off.
4. **A Rust engine (store + SPARQL subset + SHACL + incremental matching):** discussed and deferred. Prove the incremental algorithms in Python first, then port them, building on Oxigraph's crates (`oxrdf`, `spargebra`) and rudof (SHACL).

## 6. Other open items (not performance)
- Query time limits for shared models (D18 to-do).
- `lr:extends` matches the base package title only: no version pinning, and packs can't extend packs (D19).
- Loop detection as a warning: incremental hash of the state per tick; minted names now make this simpler (D8).
- CLI smoke tests. The CLI isn't covered by tests, and twice a `\n` written through a shell heredoc broke `cli.py` without any test failing.
- Named graphs (full SPOG), and learned controllers (`doc/info.md`): later.

## 7. Gotchas from this session
- **A controller cannot read an operation's own triples.** Definitions (`lr:Operation`, its `lr:where`, any annotation on it) are *not* in `engine.view` (sheet + knowledge), which is what a controller scores against — so `?op lr:defaultScore ?s` returns **nothing** and a per-operation *declared* default is impossible today. Either expose definitions to a named graph controllers may read (a D36 change) or list the operations in the owning pack's controller (`cr:automatic`). `examples/two-jobs` found this; it also means an unscored candidate is chosen by a **tie-break that differs by matcher**.
- **rdflib arithmetic yields `xsd:decimal`.** `BIND(?x * 2 AS ?d)` is a decimal under rdflib, so a shape requiring `sh:datatype xsd:integer` rejects it and the operation looks "not applicable" (it applies under pyoxigraph). Cast it: `BIND(xsd:integer(?x * 2) AS ?d)`. `tests/test_d41.py` has a **pre-existing rdflib-only failure** of exactly this kind (`?n * 2` → `Literal(10)` vs a decimal).
- **Line endings: LF everywhere**, enforced by `.gitattributes` since 2026-11-28. Before that the repo mixed CRLF and LF, and edits on Windows kept flipping whole files. If `git diff --stat` shows a whole-file change for a small edit, check the endings. The normalization commit is listed in `.git-blame-ignore-revs`.
- **Shell heredocs vs escapes.** Writing Python through `cat <<'EOF'` / `python - <<'EOF'` turned `"\\n"` into real newlines several times. Prefer the Edit/Write tools for code that contains escapes.
- **Stopping `lr serve` started in the background:** stopping the bash wrapper can leave the Python child holding port 8765. Kill by port, e.g. `Get-NetTCPConnection -LocalPort 8765 -State Listen | % { Stop-Process -Id $_.OwningProcess }`.
- **Demos and screenshots:** run demo servers with `LR_TRUST=<scratch file>`, so the user's real `~/.loopingrules/trust.ttl` isn't touched, and delete the demo project's `.lr/` for a fresh state.
- **Headless screenshots** (`scripts/dev/shot.py`) need `Emulation.setFocusEmulationEnabled`, or focus/blur events (and so the dropdowns) misbehave.
- **The UI top bar has `backdrop-filter`, so it needs `position: relative; z-index`** or its menus get painted over by the panels.
- **The `lr` launcher in Git Bash** can fail with "Permission denied"; `python -m loopingrules.cli` always works.
- **rdflib SPARQL strings:** avoid backslash escapes in regexes inside Turtle `"""…"""` blocks; use character classes (`[.]`, `[^0-9]`).

### Gotchas from the fifth session
- **pyoxigraph and Windows Smart App Control:** versions 0.5.10–0.5.13 are blocked on this machine ("un criterio di controllo dell'applicazione ha bloccato il file"). The venv has 0.5.0. `mirror.describe()` and `lr serve` say which matcher runs; `LR_MATCHER=rdflib` forces rdflib.
- **rdflib keeps a translated `FILTER (NOT) EXISTS` in the attribute `graph`.** The dict key `graph` still holds the parse tree, without its nested filters. Anything that walks the algebra (`readsets.py`) must follow attributes too.
- **Rewriting files from Python scripts:** `Path.write_text` on Windows writes CRLF, and `read_text` without `encoding="utf-8"` reads cp1252, which garbled a `∪` once. Use `read_text(encoding="utf-8")` and `write_bytes(s.encode("utf-8"))`.
- **Run the test suites one at a time.** Running both matchers' suites in the background together ran the machine out of memory, and Claude Code killed them.
- **Oxigraph pattern guidelines** (D31):
  - start expensive patterns from a positive triple, since filters are applied after building rows;
  - keep `UNION` branches self-contained;
  - use star patterns inside `NOT EXISTS`, since `EXISTS` bodies don't use the outer bindings.
- **Benchmarks pin `PYTHONHASHSEED=0`** (`bench_rubik_solve.py` re-executes itself with it). Engine choices are deterministic now, but other set orders still vary.

### Gotchas from the sixth session
- **`pick` no longer calls `_enumerate`** (D34). A tick is `_begin` (drain the change, sync the mirror, mark stale operations) followed by `_candidates(op)` per operation reached. Instrumentation that wrapped `_enumerate` must wrap these two instead (see `survey_controllers.py`).
- **Checking that a change keeps runs identical:** record the applied operation and bindings at every tick before the change, then compare after it, with minted names masked (`gen:`). That's how D34's migration was verified on four workloads. Keep `PYTHONHASHSEED=0`.
- **An `lr:Controller` comparing operations** (for example by counting in the resulting state) is silently weaker under D34: it only ranks within each operation. The lint warns about it, so read `lr check`'s lint lines after writing controllers.

### Gotchas from the seventh session
- **Two choosing paths.** `step` calls `pick` when no active proposer is runnable, and `decide` otherwise. Tests that compare `pick` with a from-scratch run cover only the built-in; with proposers, step with `eng.step()` (see `test_reuse.test_rubik_with_posts`).
- **Candidates are unbuilt until checked** (D36). `_candidates` returns matched applications (`built=False`); `_build` adds guards and effects. Anything that needs deltas for every candidate (the UI list) goes through `applications()`, which builds them all.
- **CONSTRUCT templates:** constant triples are produced for every solution. A proposal that only one branch should make needs a variable that only that branch binds. Evaluate per-tick conditions in a subquery, not per input row (the pacer went from 74 to 14 ms).
- **A proposer that is held back is consulted again next tick.** Code proposers should keep their state and re-propose, not recompute (the solver used to re-plan, ~250 ms per held tick).
- **Undeclared inputs are empty, with a lint warning.** `rubik-show` without `rubik-solver` warns about `rs:solver`; `test_d34`'s lint-free test expects exactly that.
- **Traces:** the scratch `trace.py` approach (operation + bindings per tick, minted names masked, `PYTHONHASHSEED=0`) verified every D36 step. Its Rubik cases used `rk:Solve`, which no longer exists.

### Gotchas from the eighth session
- **Code proposers get `read_graph(view, pr.reads)`, not the view.** A code proposer without `lr:reads` sees an empty graph (lint warns). Host-registered code (`Engine(proposers=)`) gets the same, but needs no approval.
- **Packs from `.lr.zip` never carry `.py`.** To use `rubik-solver` from the CLI, copy the folder into `layers/`; its `proposer.py` finds `simulate.py` in the project folder (or `examples/rubik`).
- **Loaded proposer modules stay in the process** (`proposer_code._loaded`, keyed by file + hash); revoking an approval stops calling the code but doesn't unload it.
- **Demo:** `LR_TRUST=<scratch>/trust.ttl lr serve <copy of rubik with layers/rubik-solver>`; the screenshot is `doc/ui-proposers.png`.

- **Derived triples are refreshed after each applied tick and by the API's sheet view** (`Engine.refresh`). It drains the store's change record and carries it to the next `_begin`, so staleness, triggers and the mirror still see it. Anything that reads `eng.view` right after an `edit()` outside those paths should call `eng.refresh()` (tests call `_begin()`).
- **Derivations query the mirror** when it's synced (`Mirror.construct`); `refresh` syncs it first. Their triples are in the mirror (`sync_derived`), and a sheet removal keeps a triple that's still derived.
- **Violations carry `terms` only when asked** (`validate(..., terms=True)`); `Engine.blocking` drops the derived-caused ones and strips `terms` before they reach JSON.
- **Authored files are now rewritten by model edits (D39)**, one statement at a time. `Project.files` holds one graph per file; never parse a file into it again without rebuilding the model (`rebuild_model`), or blank-node labels the UI holds stop matching. Tests that write a model file by hand and expect a reload must bump its mtime (see `test_d39`).
- **`_:id` in model edits is that exact blank node** (`model_term` in api.py); in sheet edits `_:x` still mints a `gen:` IRI.
- **Heredocs mangle `\n`:** a `\n` written through a bash heredoc into a file can arrive as a real newline, and a backslash-newline continuation gets joined. Write TypeScript or Python with escapes through the Edit/Write tools, or use `chr(10)` / `String.fromCharCode(10)`.
