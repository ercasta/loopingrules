# Decision records (ADR)

Decisions taken so far, each with a **status**. Reasoning lives in [`../notes/`](../notes/);
the index is in [`README.md`](README.md).

*Status legend:* **proposed** (a design note, not agreed) · **confirmed** (agreed, not built) ·
**implemented** (built and tested) · **partly implemented** (a first slice) · **superseded**
(no longer current; see the successor) · **deferred** (considered, not now).

## D1. Architecture: Python core + TypeScript UI

**Status:** implemented

- The **Python engine** holds the store, matches operations, validates, scores, executes ticks and runs tools such as shell commands.
- The **TypeScript UI** is the spreadsheet-like grid, the application picker and the autopilot controls. It talks to the engine over HTTP and WebSocket.
- Reason: a browser alone can't interact with the environment.

## D2. Data: triples first, quads later

**Status:** implemented

- v0 works with plain SPO triples.
- G (named graphs) arrives later, with standard RDF quad meaning.
- **Considered in D24 and deferred:** the planned features don't need named graphs.

## D3. Operations: SPARQL-Update shaped, stored as RDF

**Status:** implemented

An operation is an RDF resource whose parts are SPARQL fragments:

```turtle
:moveToDone a lr:Operation ;
  lr:where  """ ?t a :Task ; :status :doing . FILTER NOT EXISTS { ?t :blockedBy ?x } """ ;
  lr:delete """ ?t :status :doing . """ ;
  lr:insert """ ?t :status :done . """ .
```

- Each solution of `WHERE` is one **application**, meaning one binding of the variables.
- `DELETE` and `INSERT`, instantiated with that binding, give the **delta**.
- Operations are stored as data. The model can therefore live in the sheet itself, and later be inspected or generated.
- We are **not inventing a language** for now. If writing raw SPARQL fragments becomes painful, we can add some syntax sugar later.
- Why not SHACL rules (SHACL-AF `sh:SPARQLRule` / `sh:TripleRule`):
  - they are designed for monotonic inference, run to a fixpoint;
  - they only insert and never delete;
  - they have no notion of choosing between alternatives.

  They may still be useful later for *derived* triples, such as computed columns.

> **Note (2026-12-08): the manipulation language, revisited.** The same three reasons rule out **SWRL**:
> it is Horn rules over OWL — monotonic entailment to a fixpoint, insert-only (no delete), no
> negation-as-failure, decidable only in fragments, and it needs an OWL reasoner where D9 wants pure
> data with the engine as the only writer. It conflates "what is entailed" with "what changes next",
> which is exactly the distinction the proposal/selection model (D35) rests on. Beyond the three, what
> keeps SPARQL is: candidates are **bindings** to be ranked, not firings; matching, guard and effect
> stay **separable** (the effect is applied to the winner only); `FILTER NOT EXISTS` is used
> everywhere; and controllers already speak SPARQL (D34), so one language serves both matching and
> scoring. SHACL keeps its correct role as the validity guard (D4), and its rules' only plausible
> niche — *derived* triples — is already D38's, done with plain `CONSTRUCT`. **The improvement axis is
> sugar over SPARQL, not a new engine:** if raw fragments get painful, the answer is the recipe
> vocabulary ([`patterns.md`](../notes/patterns.md) §4), which raises the abstraction while SPARQL stays the
> target semantics.
>
> The *recipe* language is a different question, and is **not a rule language at all**: a vocabulary +
> shapes + an interpreter pack, **interpreted on the tick loop, not lowered to SPARQL**
> ([`patterns.md`](../notes/patterns.md) §4). SWRL and SHACL rules are the wrong category there because they
> have no program counter to pull on — no instruction that is itself a decision, no place for the net
> to steer, no ask.

## D4. SHACL acts as a guard on results

**Status:** implemented

- For each application, the engine computes the potential next state and validates it against the model's shapes.
- An application whose result is invalid is **not offered**: it is either hidden or shown greyed out with the violations.
- This is how the model "filters" which operations are allowed, on top of the `WHERE` pattern.

## D5. Controllers score resulting states, and their scores are summed

> **Retired (2026-12-29).** The controller path (D5, D20, D34, D36) was removed: an operation's moves
> are **action proposers** now ([`domino.md`](../notes/domino.md)), scored by considerations, not by
> state-comparison controllers. Kept as history.

**Status:** retired

- A controller is a scoring function over a **resulting state**, i.e. the current state with the delta applied.
- Each tick runs the same steps:
  1. enumerate applications;
  2. compute each potential state;
  3. drop the invalid ones;
  4. every active controller scores every remaining state;
  5. sum the scores per application;
  6. execute the highest-scoring application.
- The new state may enable new applications, which is where the "looping" comes from.
- v0 controllers are hand-written, probably as SPARQL `SELECT` queries returning a number (see Q2).

## D6. Learning is out of scope for now

**Status:** superseded (by D49–D52)

- Manual driving and hand-crafted controllers only.

## D7. Tools: shell first

**Status:** implemented

- A tool call is a set of triples that follows a tool-calling vocabulary, for example `lr:ShellCall` with `lr:command`, `lr:status`, `lr:stdout`, `lr:stderr` and `lr:exitCode`.
- Tool calls run **between ticks**:
  - **synchronous by default**: the call completes and its result triples are added before the next tick;
  - **asynchronous tools** have their status polled between ticks, and the result arrives when it is ready.

## D8. Autopilot stops only when nothing is applicable, or when the user stops it

**Status:** implemented

- There is no local-optimum stop: autopilot always runs the best application, even when its resulting score is lower than the current state's.
- Consequence: a model can loop forever, for example between two operations that undo each other. The user stopping it is the safety net. We may add loop *detection* later as an indicator, not as a stop condition.
- **Amended by D21:** a model can also let controllers choose to stop, by authoring a no-op operation. Models without one keep the behaviour above.

## D9. Models and controllers are pure data, with no user code

**Status:** implemented

- The goal is that models and controllers can be shared without the risks of sharing code.
- Operations, SHACL shapes and controllers are declarative: RDF + SPARQL + SHACL only.
- Controllers in v0 are SPARQL `SELECT` queries returning a single numeric `?score`. Each runs against the resulting state of an application. We may need something more sophisticated later.
- The only way to affect the environment is through tools, and tools are gated by approval (D10).

## D10. Tool calls need approval

**Status:** implemented

- Before the engine runs a tool call, such as a shell command, the call must be approved.
- v0 approval is per call.
- **Allowlist (implemented):** command *templates* approve matching calls automatically, e.g. `wc -l < '{}'`.
  - Each `'{}'` matches one single-quoted argument without quotes or newlines, and the whole command must match, so nothing can be appended.
  - Regexes were rejected as too easy to make dangerously broad.
- **Trust is stored per user, not per project:** `~/.loopingrules/trust.ttl` (override with `LR_TRUST`), scoped to the project's absolute path. A shared project folder cannot carry its own approvals; this is required by D9.
- "Always allow…" proposes a template by replacing each quoted argument of the command with `'{}'`.
- In autopilot, a call waiting for approval pauses the loop until it is approved or rejected.

## D11. User input is through the sheet

**Status:** implemented

- Operations take no free parameters: every variable is bound from the sheet.
- To provide input, the user creates or edits SPOs directly, then selects an operation that applies to them.

## D12. The applications list can be filtered

**Status:** implemented

- In the UI, the user can filter the applications list by criteria, for example "the resulting state contains SPOs matching pattern P", the operation name, or the bound variables.

## D13. Direct edits can make the sheet invalid

**Status:** implemented

- Direct edits are allowed even when the sheet stops satisfying SHACL; the violations are shown.
- This lets the user build up a valid state step by step.
- **Amended by D25:** a model can turn direct edits off (app mode).
- The SHACL guard (D4) still applies to applications.

## D14. Shell output is structured

**Status:** implemented

- SPARQL cannot split a string into several rows.
- So the shell tool writes stdout one line per resource:
  `?call lr:stdoutLine [ lr:index 0 ; lr:text "a.txt" ]`.
- Operations can then match the lines one by one.

## D15. SHACL-driven autocomplete for editing

**Status:** implemented

The loaded shapes guide the user's editing:
- **Subject.** Suggest existing subjects. For a new subject, suggest `rdf:type` values taken from the shapes' `sh:targetClass`.
- **Predicate.** For a subject of type C, suggest the `sh:path` of the property shapes that target C.
  - Highlight properties that are still missing their `sh:minCount`.
  - Hide properties whose `sh:maxCount` is already reached.
- **Object.** Depends on what the property shape declares:
  - `sh:in`: offer the listed values;
  - `sh:class`: offer existing instances of that class;
  - `sh:datatype`: use a typed literal editor;
  - `sh:nodeKind`: offer only IRIs or only literals, as declared;
  - `sh:pattern`: validate as the user types.
- **"Complete this resource".** One action that pre-fills every required property that is still missing.
- **Engine side.** A `GET /suggest?s=&p=` endpoint that reads the shapes graph.

Implemented in `engine/loopingrules/suggest.py` and `GET /api/suggest?field=s|p|o&s=&p=&q=`.
- The "complete this resource" action is a "still needs" strip of the missing required properties; clicking one fills the predicate.
- Not supported yet:
  - complex `sh:path`s;
  - `rdfs:subClassOf` inference for targets;
  - `sh:targetSubjectsOf` / `sh:targetObjectsOf`;
  - `sh:or` / `sh:and` / `sh:node`.

## D16. Goals are a modeling pattern, not an engine feature

**Status:** implemented

Goal-driven computation needs **no engine support**. A goal is:
- **a typed resource in the sheet** (`ex:g1 a ex:CountLinesGoal ; ex:folder ex:target`), with its parameters as properties. The user creates it like any other SPO, guided by the goal's SHACL shape (D15);
- **an authored "reached" operation** per goal type. Its `WHERE` is the concrete achievement pattern, and it inserts `?goal lr:reached true`;
- **goal-gated operations**: operations require an unreached goal in their `WHERE`. Once the goal is reached, nothing is applicable and autopilot stops under D8;
- **goal-aware controllers**: authored controllers that score only work related to an active goal, plus a large reward for `lr:reached`, so the goal is marked as soon as possible;
- **subgoals** are operations that insert goal resources, much like HTN methods.

Convention (no engine meaning, so the UI can show goals in the future): goal classes are `rdfs:subClassOf lr:Goal`, and achievement is `lr:reached true`.

Lessons from `examples/folder-scan-goal`:
- **The "reached" pattern must not be vacuously true.** "Every .txt file is counted" holds before any file is known, so it also requires that the scan is done and every listed file has been registered and classified.
- **Greedy plateaus remain the author's problem.** Steps that don't raise any controller's score need subgoals with their own controllers.
- **Minted IRIs must be unique per context.** File IRIs now include the folder; without that, a second goal on another folder was blocked by SHACL.

## D17. Persistence: seed + journal + snapshot

**Status:** implemented

- **Authored files are never rewritten by the engine.** This covers `sheet.ttl`, `model.ttl`, `controllers.ttl` and `package.ttl`. `sheet.ttl` is the seed state.
- **Runtime state lives in `.lr/`:**
  - `history.rdfp` is an append-only journal in RDF Patch style. Each transaction is a `TX` … `TC` block with `H` headers (kind, label, bindings, time) and `A`/`D` lines. There is one transaction per tick, edit, tool call result or undo, written immediately, so saving is automatic.
  - `snapshot.ttl` holds the sheet after the first N transactions; its first line is `# lr:snapshot-tx N`. It is written every 100 transactions and on request.
- **Load** = the snapshot, or the seed, plus a replay of the later transactions. An incomplete transaction at the end of the journal (a crash mid-write) is ignored.
- **Undo** appends the inverse of the latest change that hasn't already been undone (header `undoes`), so the journal stays append-only.
- **No blank nodes at runtime.** Fresh nodes from INSERT templates and tool results are minted as `urn:lr:gen:<8 hex>` (prefix `gen:`). Blank nodes in the seed are minted on load, and `_:x` typed in the UI becomes `gen:u_x`. Without this, journal entries could not refer to a node across reloads.

## D18. Sharing: `.lr.zip` exports

**Status:** implemented

- **An export is a zip with a fixed set of files:** `package.ttl` (manifest), `model.ttl`, optional `controllers.ttl`, optional `sheet.ttl` (the seed, the current state, or none), optional `README.md`. The journal and trusted templates are never included.
- **The manifest declares `lr:mayRun` command templates.** Import shows them, and nothing is trusted unless the user asks (`--trust-declared`). A call that matches no declared template still goes through normal approval, but the banner flags it as undeclared.
- **Import is defensive:**
  - exact file names only, so no paths or folders (prevents zip-slip);
  - size limits;
  - every file must parse;
  - operations and controllers must pass the security check (D9);
  - declared templates must be valid trust templates;
  - the destination folder must be new or empty.
- Exports were chosen over git repos as the sharing channel; a registry can come later.
- **Security (D9 addendum):** rdflib executes `SERVICE` and may dereference `FROM` graphs. Both are refused in operations, controllers and UI filters, and `SPARQL_LOAD_GRAPHS` is disabled. Still to do: query time limits.

## D19. Controller packs (layered controllers)

**Status:** superseded (by D28)

*Superseded by D28: packs now carry everything (operations, shapes, controllers, knowledge), as plain triples.*

- **A controller pack is an export with `lr:extends "<base package title>"`** that contains only `package.ttl`, `controllers.ttl` and an optional `README.md`. A model or sheet inside it is refused.
- **Install:** `lr add-layer pack.lr.zip project` puts it in `project/layers/<title>/`. It is checked against the project's own `package.ttl` title and refused if already installed. Remove it by deleting the folder. `lr import` refuses a pack and points the user to `add-layer`.
- **Engine:** a layer's controllers are loaded with `layer=<title>`. Their scores are summed with the project's own controllers like any other controller, and the UI marks them with the pack's name.
- **A pack can only steer; it cannot add behaviour.** So a model that wants to be steerable must *offer* alternatives. `folder-scan` 0.2.0 offers per-file and batch line counting; its own controllers prefer per-file, and the `big-folders` pack prefers the batch above a threshold that is read from the sheet.
- **Observation:** a pack's condition is evaluated on what the sheet knows at each tick, so a decision can flip as knowledge grows. With `big-folders`, the batch wins as soon as the 5th file is registered, even before all files are known. That's fine here, because the batch counts every `*.txt` in the folder anyway.
- **Not yet:** pinning the version of the base package (`lr:extends` matches the title only), packs that extend other packs, and freezing a layer's controllers versus editing them.

## D20. Controllers score actions, not only resulting states

> **Retired (2026-12-29).** Superseded first by D34/D36, and now by the **action-proposer engine**
> ([`domino.md`](../notes/domino.md)). See D5.

**Status:** retired

Goal: be able to say "from this situation, this change looks better than that one", which is a score of Q(before, action), not just V(after). That is what learned controllers need.

Each controller query runs against a dataset that describes one application:

| Graph | Contents |
|---|---|
| default graph | the resulting state (unchanged, so existing controllers keep working) |
| `GRAPH lr:before` | the current sheet (the live graph, not a copy) |
| `GRAPH lr:inserted`, `GRAPH lr:deleted` | the effective delta |
| `GRAPH lr:action` | `lr:this lr:operation <op> ; lr:binds [ lr:var "file" ; lr:value <node> ]`, one `lr:binds` per parameter (D22) |

```sparql
# reward each line count this action records
SELECT (COUNT(?f) AS ?score) WHERE { GRAPH lr:inserted { ?f ex:lineCount ?n } }
```

- Pure SPARQL, so D9 holds.
- **Performance:** a delta-only controller costs O(|Δ|) per candidate. A whole-state aggregate costs O(N) per candidate, so O(N·A) per tick.
  - **Measured** on a single `COUNT`: the delta form costs a constant ~0.35 ms. The state form costs 0.24 ms at 250 triples, 0.56 ms at 2,500 and 3.0 ms at 25,000. Below ~1,000 triples the state form is cheaper, because rdflib's fixed cost per query dominates.
  - In the folder-scan benchmark (≤ 240 triples), scoring is only 7–9% of the time. Delta versions of its controllers gave the same run and no speedup at the time. *Since D33 they're the example's own controllers, and their scores are kept across ticks; the originals are in `engine/benchmarks/folder_scan_whole_state_controllers.ttl` (`--whole`).*
  - **Implementation:** the controller query is evaluated directly, with the resulting state as the default graph. The named graphs come from a `Dataset` subclass that builds each one on first use; `lr:before` is a read-only view of the live sheet, not a copy.
  - **Not yet:** skipping the resulting state altogether when no active controller reads the default graph. It only pays off once validation is lazy (handoff step 1); until then, validation builds the state anyway.
- Controllers must be `SELECT` queries; anything else is refused at load.
- **Learning:** the features are the action, the delta, and the neighbourhood of the bound nodes in `lr:before`. Ranking within a tick only depends on differences, so the user's choices give pairwise preferences: chosen vs. not chosen, stop included (D21).

## D21. Stopping is an authored no-op operation

**Status:** implemented

- **A no-op operation** is an operation with no effects: no `lr:delete`, `lr:insert` or `lr:steps`. Its `WHERE` says when it is available; an empty `WHERE` means always.
- Its applications are kept even though their delta is empty. An operation that *has* effects but produces an empty effective delta for some binding is still dropped (as before).
- Controllers score no-op applications like any other, mostly through `GRAPH lr:action` (D20).
- **Rule: if the winning application changes nothing, autopilot stops.** Applying it wouldn't change the state, so every later tick would choose it again. Stopping is a shortcut for that fixpoint. No halt flag is needed.
- **Ties go to continuing:** a no-op must strictly beat the best application that has effects. It's just a matter of scoring.
- **It's authored, not built in.** If the engine always offered a stop, models that rely on D8 would break. For example, `folder-scan`'s first `scanFolder` lowers the score, so a built-in stop would win on tick 1.
- A model may have several no-ops, e.g. "goal reached" and "give up when stuck". Which one won says why the run stopped.
- **Manual mode:** pressing Stop is recorded as choosing a no-op. That's a training signal.
- **Later, with asynchronous tools (D7):** an empty winner while calls are in flight means "wait", not "stop".
- **Implementation:**
  - `engine.choose` picks the winner, and the UI mirrors the same rule.
  - `Engine.step` returns `stopped` with the winning no-op. `done` still means nothing is applicable, which also happens when a model has no no-op.
  - When only no-ops are applicable, a no-op wins, so a model with an always-available stop ends with `stopped`, not `done`.
  - Applying a no-op by hand changes nothing and isn't journaled. The API logs it ("stop chosen: …"); recording choices for learning comes later.
  - In the UI, no-ops carry a "■ stop" badge and their button reads "Stop".
- **rdflib quirk (fixed in step 1):** rdflib drops solutions that bind no variable. An empty or ground `WHERE` therefore never applied, though SPARQL gives it one empty solution. The engine now appends a marker `BIND` to every `WHERE`.

## D22. Operations: parameters, guards, steps

**Status:** implemented

All three additions are optional and backward compatible.

- **`lr:params`** lists the variables that identify an action.
  - One application per distinct parameter tuple; the other variables are local.
  - `WHERE` rows that share a tuple are merged, and their instantiated effects are unioned. That's SPARQL Update semantics with the parameters pre-bound, so "for every file in this folder" needs no new construct.
  - The application id hashes the parameters only.
  - Without `lr:params`, every variable is a parameter (today's behaviour). Identical solutions are still merged.
  - Spelling: `lr:params "folder file"`, `"?folder, ?file"`, or repeated values. Each name must be a variable `lr:where` binds; otherwise the operation is refused at load.
  - Only the parameters are an application's bindings: they're what the UI shows, what `GRAPH lr:action` lists (D20), and what guards, postconditions and steps see.
- **`lr:requires`**: named guards (`rdfs:label` + `lr:ask`), evaluated per parameter tuple with the parameters pre-bound.
  - `WHERE` is still a precondition. Guards add explanation: the UI can list matched-but-blocked applications as "blocked by: …".
  - They're also clean features for learning, and cheaper than finding out through SHACL after building the resulting state.
  - A guard can also be written as a plain string, `lr:requires "?folder ex:scanned true"`, labelled by its own text.
  - A blocked application is still listed, invalid, with "blocked by: <label>". Its delta isn't computed, so it shows none.
- **`lr:ensures`**: optional postconditions specific to one operation, checked on the resulting state. SHACL stays the global invariant (D4).
  - Same shape as guards. They're checked before SHACL, since they're cheaper; a failure makes the application invalid, and it still shows its delta.
- **`lr:steps`**: an ordered `rdf:List` of `[ lr:where ; lr:delete ; lr:insert ]` steps for transformations that one pattern can't express.
  - The operation's own `lr:delete`/`lr:insert`, over the solutions of `lr:where`, act as the first step.
  - Each step runs against the state left by the previous steps. Within a step, every delete happens before every insert (SPARQL Update order), and rows are unioned as above.
  - **Only the parameters carry over between steps** (revised from "the parameters and earlier bindings"). A step's other variables are local to it. With several rows per step, "earlier bindings" would be ambiguous; to refer to something an earlier step created, match it again, e.g. `?n ex:about ?folder`.
  - A step without `lr:where` runs once, with the parameters only. A step without effects is refused at load.
  - The net delta is tracked as steps apply: a later step can undo an earlier one, and an application whose net delta is empty is dropped.
  - Only the final state is validated, so intermediate states may be inconsistent.
  - Operations without steps keep the fast template path. With steps, the engine works on a copy of the sheet, to be replaced by an overlay (handoff, performance step 2).
- **Fixed on the way:** an operation that deletes and re-inserts the same triple used to remove it. It now keeps it, following SPARQL Update order.
- **Moved to load time:** the "no blank nodes in DELETE templates" check.

```turtle
ex:forgetFolder a lr:Operation ;
  lr:params "folder" ;
  lr:where  """ ?folder a ex:Folder ; ex:scanned true . """ ;
  lr:requires [ rdfs:label "no scan in progress" ;
                lr:ask """ FILTER NOT EXISTS { ?c ex:scanOf ?folder ; lr:status lr:Pending } """ ] ;
  lr:steps (
    [ lr:where """ ?f ex:inFolder ?folder ; ?p ?o . """ ; lr:delete """ ?f ?p ?o . """ ]
    [ lr:delete """ ?folder ex:scanned true . """ ]
  ) .
```

## D23. Operation patterns use a subset of SPARQL; controllers are weighted

**Status:** implemented

- **No new language.** Structure is RDF (params, guards, steps); expressions stay SPARQL.
- **Operation patterns use a subset.** This applies to `lr:where`, `lr:ask` and step `lr:where`; the subset is checked at load.
  - **Allowed:** triple patterns, `FILTER` (with `EXISTS`/`NOT EXISTS`), `BIND`, `OPTIONAL`, `UNION`, `VALUES`, and the expression functions.
  - **Refused:** subqueries, aggregates and `GROUP BY`, `MINUS`, property paths other than a plain predicate, and `GRAPH` (plus `SERVICE`/`FROM`, as in D18).
  - **Why:** this subset can later be compiled to incremental matching (Rete-style). That turns "re-run every `WHERE` every tick" into "update the matches the delta touched". Full SPARQL on rdflib can't make that jump.
  - The current examples already fit the subset.
- **Controllers stay full SPARQL.** Their cost is handled by delta scoring (D20).
- **`lr:weight`** (number, default 1) on a controller: the total is Σ weight × score.
  - It's an extra lever when authoring: rebalance controllers without editing queries. A layer can also re-weight.
  - Learning can tune weights over existing controllers before growing new ones.
  - `lr:active false` still means "not evaluated". A weight of 0 still evaluates the controller (useful to show its score).

## D24. Named graphs: deferred

**Status:** deferred

*Deferred** (2026-11-28). The sheet stays triples-only (D2). The analysis below is kept for when a real need appears.*

**Why deferred:**
- Named graphs don't scope names. IRIs are global, and namespaces already prevent clashes. A graph only groups *statements*, so that a set of statements can be referred to as a whole. That serves provenance, handling a batch as one unit, keeping views that disagree, and access control.
- None of the planned features needs that:
  - `in:`/`out:` channels are a convention (D25). `GRAPH in: { ?m a cmd:X }` and `?m lr:channel lr:in ; a cmd:X` are nearly the same pattern.
  - Pack knowledge can be a read-only layer that the engine tracks internally, so models never see `G`.
  - Provenance is already recorded per transaction in the journal.
  - Intended vs. observed facts are better modelled with different predicates (`:mayImport` vs `:imports`).
- **Graphs don't even isolate data here.** Once SHACL looks across graphs (which we wanted), a message must use its own node anyway.
- **They would cost a lot:** decisions about the default graph, reserved names, merged vs. per-graph views for controllers, consistency of the merged delta, minting for loaded knowledge, and a G column in the UI. That's complexity for its own sake, as goals were in D16.
- **Revisit if** we need statement-level provenance, or views that disagree about the same resource. Even then, shapes would need to apply per graph (see below).

*The proposal as it was drafted:*

**Why now, and not later:**
- Four of the planned features (`doc/hmi_improv.md`) depend on how data is shaped: the `in:`/`out:` channels, knowledge in packs, the graph view, and the MCP server. If we build them on triples, each one has to be reworked once quads arrive.
- The triple-only code is still small and contained: the overlay, operation templates, the journal, the snapshot, export/import, autocomplete, and the sheet rows in the API and UI.
- The journal format already supports quads: an RDF Patch `A`/`D` line takes an optional 4th term. Existing journals stay readable.
- If we build incremental matching on the D23 subset, it should handle `GRAPH` from the start. Adding it to an existing Rete matcher would be much harder.
- Only our own examples and exports use the current format.

**Model:**
- The sheet is an RDF dataset: one **default graph** plus any number of **named graphs**. Graph names are IRIs; minted `gen:` IRIs are fine, blank nodes are not (D17).
- **A pattern without `GRAPH` sees the default graph only, not the union.** Other graphs are reached with `GRAPH <iri> { … }` or `GRAPH ?g { … }`.
  - Every existing model, operation and controller keeps working unchanged, because today's sheet becomes the default graph.
  - Content in a named graph never mixes into the state by accident. For example, an `in:` command saying `:task1 :status :done` is a request, not a fact.
  - Rejected: making the default graph the union of all graphs. It's handy for reading knowledge, but it brings back exactly that mixing. A model that wants knowledge reads it with `GRAPH`.
- **`GRAPH ?g` ranges over the sheet's named graphs only.** The reserved graphs below are reachable only by name.
- As in RDF, a named graph exists while it has triples. Deleting its last triple removes it.

**Reserved graph names:** the `lr:` namespace is reserved for graph names.
- Sheet data can't be written into an `lr:` graph. Edits, templates and tool results that try are refused.
- The names in use are the controller graphs from D20: `lr:before`, `lr:inserted`, `lr:deleted` and `lr:action`.

**Operations (amends D23):**
- `GRAPH <iri>` and `GRAPH ?g` are now **allowed** in operation patterns (`lr:where`, `lr:ask`, step `lr:where`). Naming an `lr:` graph there is refused at load: operations see the sheet, not the controller graphs.
- `lr:delete` and `lr:insert` templates accept `GRAPH <iri> { … }` and `GRAPH ?g { … }` blocks, as in SPARQL Update. In a template, `?g` must be bound by the pattern or be a parameter. Triples outside a block go to the default graph.
- An application's delta becomes a set of quads. The rules for the effective delta and the empty delta (D21, D22) are unchanged, just applied per quad.

**SHACL (D4): shapes look across graphs.**
- The guard validates the **union** of the default graph and every named graph, a read-only merged view, against the model's shapes. The reserved `lr:` graphs aren't part of it.
- So shapes look across graphs. For example, a `sh:class` check on a value in the default graph is satisfied by a type declared in a knowledge graph.
- **This is deliberately different from matching.** Operation patterns are scoped (no `GRAPH` = default graph only), because an operation must know what it reads. Validity is global, because it's a statement about everything the sheet knows.
- **Consequences:**
  - Graph boundaries don't hide anything from the guard. A shape targeting `ex:Task` applies to an `ex:Task` wherever it is declared, including one inside an `in:` message.
  - That's often useful, e.g. a shape on a command class validates commands. But a message mustn't use state classes for anything that isn't meant to be validated as state.
  - The same triple in two graphs counts once.
- The rule that an application is invalid only if it *adds* violations stays the same, compared on the union.
- **Reporting:** a violation names its focus node, as today. The UI also shows which graphs the focus node appears in.
- **Rejected:** validating each graph separately, which is pySHACL's own behaviour for a dataset. Knowledge in one graph couldn't satisfy a shape in another.
- **Later, if needed:** shapes that apply only to one graph's nodes (e.g. `lr:graph <g>` on a shape), while values are still read from the union. Not in the first cut.

**Controllers (amends D20):**
- The default graph is still the resulting default graph, and `GRAPH <g>` gives the resulting named graph `<g>`.
- `lr:before` is still the current *default* graph. The current state of a named graph is reached as `GRAPH <g>` in the resulting state, or through the delta.
- `lr:inserted` and `lr:deleted` hold the triples inserted or deleted in **any** graph, without saying which. Existing delta controllers keep working.
- `lr:action` also lists `lr:this lr:touches <g>` for each named graph the application changes. The default graph isn't listed.
- **Not yet:** a delta that keeps track of which graph each change belongs to (e.g. one `lr:inserted` graph per graph). We'll add it when a controller needs it.

**Files and persistence (D17, D18):**
- The seed is either `sheet.ttl` (default graph only, as today) or `sheet.trig` (default plus named graphs). A project with both is refused.
- Journal: `A s p o g .` for a quad in named graph `g`; a 3-term line is the default graph, so old journals replay unchanged.
- The snapshot becomes `snapshot.trig`. The `# lr:snapshot-tx N` header stays, and an existing `snapshot.ttl` is still read.
- Exports follow the same naming rule: `sheet.ttl` or `sheet.trig`, never both. Import checks the same way.
- `model.ttl` and `controllers.ttl` stay triples.

**Tools (D7, D14):** shell call results still go to the default graph. A tool that writes to its own graph can come later.

**API and UI:**
- Each sheet row gets `g`, which is `null` for the default graph.
- The Sheet panel gets a G column, hidden while the sheet has no named graphs.
- An edit has an optional graph, with autocomplete from the existing graph names.
- The applications list shows deltas as quads.

**Implementation notes:**
- **Dataset class:** keep the default graph a plain rdflib `Graph`, and keep named graphs in a dict of `Graph`s (a small `Sheet` class) rather than in rdflib's `Dataset`/`ConjunctiveGraph`, which is slower. Present a `Dataset` view only where SPARQL needs one, as `store.NamedGraphs` already does for controllers.
- **Overlay:** `store.Overlay` becomes one overlay per graph the delta touches; untouched graphs are passed through as they are.
- **Union view for SHACL:** a read-only `Graph` subclass that chains the default graph's and named graphs' (or their overlays') `triples()` and drops duplicates. pySHACL already accepts the overlay, which is built the same way. With no named graphs, validation gets the default graph directly, so the cost doesn't change.
- **Performance:** a model that uses only the default graph should run the folder-scan benchmark at the same speed. Measure before and after with `bench_folder_scan.py` (and `--delta`).

**What this enables (separate decisions, later):**
- `in:` and `out:` as named graphs: input/output channels.
- Pack knowledge as a read-only named graph loaded from the layer.
- A graph view where nodes are resources and the graph is shown on statements. A node can't sit in a single graph's box, since its statements can be spread over several graphs.

**Open issues found before deferral:**
- **`lr:before` covers only the default graph** in the draft above, while `lr:inserted`/`lr:deleted` merge all graphs, which is inconsistent. The preferred fix:
  - `lr:before` and a new `lr:after` merge all graphs;
  - the merged delta is *defined* as `lr:after − lr:before` (and the reverse), because the same triple can sit in two graphs;
  - moving a triple between graphs then shows only through `lr:touches`.
- **Loaded knowledge needs deterministic IRIs for its blank nodes.**
- **A knowledge graph's prefixes must not enter the query prologue.**

## D25. Input and output channels are a convention

**Status:** implemented

*Built (2026-11-28). The `in:` and `out:` of `doc/hmi_improv.md` are the resources `lr:in` and `lr:out`. Example: `examples/hello-channels`.*

**Goal:** humans and tools send commands to a running model, and the model answers, all as SPOs. This is the base for the tutorial, the MCP server and tool integration.

**A message is a resource on a channel:**
```turtle
gen:m1 lr:channel lr:in ;  a cmd:AddTask ; cmd:title "write D25" .              # a request
gen:m2 lr:channel lr:out ; a lr:Say ; lr:text "Added." ; lr:replyTo gen:m1 .     # an answer
```
- **Vocabulary:**
  - `lr:channel` takes `lr:in` or `lr:out`.
  - `lr:text` is optional human-readable text, which the UI shows. It's the same property shell output lines use (D14).
  - `lr:replyTo` links an answer to the request it answers.
  - `lr:Say` is a plain text message.
  - Every other message class and property belongs to the model (`cmd:`, `tut:`, …).
- **A message is a request, not a fact.** It describes itself with its own node and never restates facts about state subjects. `gen:m1 cmd:task :t1 ; cmd:status :done` asks for a change; `:t1 :status :done` inside a message would *be* the change. SHACL sees messages like everything else, so shapes on message classes validate commands.
- **It's just triples in the sheet.** Matching, SHACL, controllers, the journal and undo need no changes.

**Posting to `in:`** (UI I/O panel, `POST /api/in`, `lr send`, and later MCP):
- The poster sends a Turtle snippet whose **subjects are all blank nodes of the snippet**, e.g. `[] a cmd:AddTask ; cmd:title "write D25"`.
  - There must be exactly one **root**: a blank node that isn't the object of another triple in the snippet. The engine adds `lr:channel lr:in` to it.
  - Blank nodes are minted as `gen:` IRIs (D17), and the poster gets the root's IRI back, to match answers via `lr:replyTo`.
- **A post only adds triples, and only about its own new nodes.** So a post can't edit state: it can only ask. This is what makes `in:` safe to open to tools.
- **A post that would add SHACL violations is refused**, with the violations. Unlike a direct edit (D13), there's no reason to accept a malformed command, and the tool needs the feedback.
- Each post is one journaled transaction of kind `input`.

**Consuming `in:`:** it's done by the model's own operations.
- An operation matches `?m lr:channel lr:in ; a cmd:X` and acts on it.
- It deletes the message in the same application, using `lr:params "m"` and `?m ?p ?o` (D22). The journal keeps the history.
- Unrecognised messages: a model may author a catch-all operation that answers with an `lr:Say` and drops the message. Otherwise the message just stays there.
- Controllers decide when input is handled; usually it's preferred, e.g. by rewarding deleted `lr:in` messages through `GRAPH lr:deleted` (D20).

**Producing `out:`:** operations insert messages, e.g. `[ lr:channel lr:out ; a lr:Say ; lr:text "…" ]`. Blank nodes in INSERT templates are minted fresh (D17).

**Reading `out:`** (UI, `GET /api/out`, the WebSocket, `lr receive`, MCP):
- Messages are returned with what they say about themselves, plus the triples of `gen:` nodes they point to.
- **Order:** messages are listed in the order they appeared, i.e. by the transaction that added them. The API knows this from the journal, so order isn't stored in the data. Operations can't compute "max + 1" anyway: aggregates are outside D23.
- **Acknowledging** deletes the message: a journaled edit of kind `ack`.
  - Programmatic readers (`lr receive`, MCP) ack by default.
  - The UI panel shows `out:` as a log and acks only when the user clears it.
  - Unacknowledged messages stay in the sheet, visible like any SPO.

**Listening autopilot (the one engine change):**
- Today autopilot stops when nothing is applicable, or when a no-op wins (D8, D21).
- In **listening** mode, it waits instead, and resumes on the next post or edit.
- UI: a "listen" toggle next to autopilot.
- CLI: `lr run --listen` reads messages from stdin (Turtle snippets, one per blank-line-separated block) and prints `out:` messages as they appear. That gives a pipe interface with no server.
- **Approval (D10) is unchanged.** A tool call that needs approval still pauses the loop. Over stdin with no human attached, unapproved calls are refused unless they match the allowlist.

**Direct edits: the model chooses, and tools are limited to `in:`:**
- **Edits stay allowed by default.** A project without a declaration keeps direct edits (D11, D13, D15), because the spreadsheet is the product and authoring needs to change the state directly.
- **App mode:** a model can declare `lr:directEdits false` in `package.ttl`.
  - The Sheet becomes read-only, and input goes through the I/O panel.
  - All state changes then come from operations, tool results and posts, so the SHACL guard holds for the whole run (if the seed is valid).
  - The model's command classes are its interface. Import (D18) shows the declaration.
- **The human can unlock it.** An "unlock editing" toggle with a warning turns editing on for the current session. It resets on reload, and edits made while unlocked are journaled as usual.
  - It's a guardrail, not a security boundary: the project files and the journal belong to the user.
  - Undo stays available in app mode, since it only reverses journaled changes.
- **Tools get `in:` only, whatever the model says.**
  - The tool fronts (the MCP server, `lr run --listen` on stdin) can post, read `out:` and run, but can't edit the sheet directly.
  - The user can grant direct edits to tools for one project. That grant is stored per user in `~/.loopingrules/trust.ttl`, like command templates (D10), so a shared project can't grant it to itself.
  - Here the restriction *is* a boundary: a tool may ask, but not rewrite.
  - The HTTP API serves the UI, so its edit endpoints follow the app-mode lock, not the tool rule. It listens on localhost by default (`--host`).
- ~~The tutorial ships in app mode.~~ **Revised in D26:** the tutorial keeps direct edits on, because its exercises are edits to the sheet, which a post can't make.
- **Amends D13:** direct edits can still make the sheet invalid, but only where direct edits are allowed.

**Implementation notes (as built):**
- `channels.py` parses and checks posts, and lists messages; `Engine.post`, `Engine.messages` and `Engine.ack` do the journaled work.
- **A post may not use `lr:` terms**, except `lr:text`, `lr:replyTo` and `lr:Say`. Otherwise a tool could post, for example, an `lr:ShellCall` with status `lr:Pending`, or a message that claims to be on `lr:out`.
- **A message's parts** are the minted (`gen:`) nodes that only the message and its other parts refer to, like blank nodes in Turtle. A minted node that anything else refers to is shared state: it isn't returned with the message, and acknowledging doesn't delete it.
- **How an operation consumes a message.** Answer in the operation's own `lr:insert`, and delete the message in a step: `lr:steps ( [ lr:where "?m ?p ?o" ; lr:delete "?m ?p ?o" ] )`. Don't put `?m ?p ?o` in the main `lr:where`. Rows are merged by `lr:params`, but each row mints its own `[]`, so the answer would be repeated once per triple of the message.
- **API:**
  - `POST /api/in` returns 422 with the violations when a post is refused.
  - `GET /api/messages?channel=in|out` lists messages, and `POST /api/out/ack` acknowledges them (all of them without `ids`).
  - `POST /api/autopilot/listen` switches listening on or off, and `start` takes `listen` too. The new status is `listening`.
  - Edit endpoints take `force` for "unlock editing".
- **`lr run --listen`:**
  - stdout carries only Turtle: `lr:out` messages, plus `# posted <iri>` and `# refused: …` comments. The log goes to stderr.
  - A tool call that needs approval and doesn't match the allowlist is refused; `--yes` approves everything.
  - If a call is still left pending, the command exits with code 1.
- **Not built yet:** the per-project grant of direct edits to tools. No tool front can edit yet; it comes with the MCP server.

**Not in this decision:** the tutorial (it builds on this), the MCP server, and any routing beyond the two channels. More channels would just be more resources than `lr:in`/`lr:out`; nothing in the engine assumes there are only two.

## D26. The tutorial is a model

> **Retired (2026-12-29).** The tutorial example and the `lr tutorial` command were removed with the
> old path; there is no `examples/tutorial`.

**Status:** retired

*Built (2026-11-28): `examples/tutorial`, `lr tutorial`, `engine/tests/test_tutorial.py`.*

**Goal:** get used to thinking in SPOs, by doing. The tutorial is an ordinary project, `examples/tutorial`, built only from data, operations, shapes and controllers. The only code added is the `lr tutorial` command.

**Direct edits stay on (this revises D25).** The exercises are edits to the sheet, such as `ex:me ex:knows ex:grace`, and a post can only describe its own new nodes. So you practise in the sheet and talk to the tutorial with messages, which teaches both ways of giving input.

**Lessons are data in the sheet:**
```turtle
tut:L3 a tut:Lesson ; tut:order 3 ; tut:next tut:L4 ;
  tut:intro "…" ; tut:hint "…" ; tut:praise "…" .
tut:progress tut:current tut:L3 .
```
- Progress is a triple too. Editing it is allowed, and that's a lesson in itself: the tutorial's state is your data.
- `tut:` is the tutorial's own machinery; `ex:` is the learner's world.
- The first message, a welcome on `lr:out`, is in the seed, so it shows up before anything runs. It asks the learner to tick *listen* and start autopilot.

**Operations:**
- **Generic ones work for any lesson:**
  - *present* says the current lesson's intro, once (`tut:presented true`);
  - *hint* answers `[] a tut:Hint .`;
  - *next* answers `[] a tut:Next .`, on reading lessons only (`a tut:Reading`);
  - *skip* answers `[] a tut:Skip .`;
  - *not understood* answers any other message.
- **One check operation per lesson.** Its `WHERE` is the exercise, written as `FILTER EXISTS { … }` so it binds no extra variables. When it matches, the check says the praise text and moves `tut:current` on.
  - Lessons can't store their check as data, because an operation can't evaluate a pattern it reads from the sheet. That would be an engine feature, and we prefer conventions.
- **The learner's world has its own operations:** *introduce*, *greet formally*, *greet casually*, and the handler for the `ex:Introduce` command. Each is guarded (`lr:requires`, D22) by the lesson that unlocks it, so before then the UI shows them as "blocked by: unlocked in lesson N".
- **A no-op *wait* (D21)** lets autopilot rest while there's nothing the tutorial should do by itself. Listening (D25) then waits for the learner's next edit, message or manual application.

**Controllers (they're also lesson material):**
| Controller | Scores |
|---|---|
| tutorial first | 2 for the tutorial's own operations and the command handler |
| fallback | 1 for *not understood*, so a specific answer always wins |
| rest | 0.5 for *wait* |
| prefer formal (active) | 3 for *greet formally* |
| prefer casual (inactive) | 3 for *greet casually* |

Operations in the learner's world score 0. So *wait* beats *introduce*, and the learner applies it by hand in lesson 5. In lesson 6, switching the controllers over changes what autopilot does.

**Curriculum:**
| # | Lesson | Exercise / check |
|---|---|---|
| 0 | Messages | read it, then send `[] a tut:Next .` |
| 1 | A triple | some `?x a ex:Person` |
| 2 | Properties and literals | a person with an `ex:name` |
| 3 | Links | `?a ex:knows ?b`, where `?b` is also an `ex:Person` |
| 4 | Shapes | a shape requires names; at least two people, and none without a name |
| 5 | Operations | apply *introduce* by hand; check: some `ex:introduced` |
| 6 | Controllers | switch to casual, then add a person; check: some `ex:greetingStyle "casual"` |
| 7 | Commands | post `[] a ex:Introduce ; ex:who … ; ex:to … .`; check: some `ex:Introduction` (the record of a request, which is a fact) |
| 8 | Wrap-up | reading only, with pointers to the other examples |

**Delivery and checks:**
- `lr tutorial [dir]` copies `examples/tutorial` to `dir` (default `./lr-tutorial`) unless it already exists, and serves it. Running it again resumes where the learner left off.
- A test plays the whole tutorial with scripted edits, posts, a manual application and a controller switch. That keeps lesson changes from breaking the flow, and documents the intended solutions.
- **Small API change:** a manual application, an undo and a controller switch now wake a listening autopilot, like posts and edits do.

## D27. A graph view of the sheet

**Status:** implemented

*Built (2026-11-28).*

A **Graph** tab next to the Sheet shows the same triples as a graph, built with Cytoscape.js. It's UI only: no API or engine changes.

- **Nodes are resources** (IRIs and minted nodes), drawn once each. A node isn't "in" anything: it's just everything the sheet says about it.
  - **Literals stay inside their subject's card.** They're values, not things, so they don't become nodes.
  - **`rdf:type` is shown as the node's colour and badge,** not as edges. Otherwise every instance would be wired to its class, and the picture would become a hairball.
  - An IRI that is only ever an object (e.g. `ex:Greeter` used as a value) still gets a node, a smaller one.
- **Links between subjects** are ordinary SPOs whose object is an IRI. A toggle chooses how they're shown:
  - **edges:** arrows labelled with the predicate;
  - **chips:** no arrows. The links are listed in the details panel of the selected node, and clicking one selects and centres the target. This keeps large sheets readable.
- **Expand / compact:**
  - Compact shows the name and type.
  - Expanded also lists the literal properties and, in chip mode, the links.
  - Double-click toggles one node; buttons expand or compact all of them.
- **Filters:**
  - text search, which dims what doesn't match;
  - types and namespaces, which can be hidden;
  - messages, hidden by default as in the sheet (D25);
  - **focus:** the selected node's neighbourhood within N hops.
- **Details panel:**
  - the selected node's outgoing triples and the links pointing to it, with clickable resources;
  - "show in sheet", which switches to the Sheet tab filtered on that subject.
- **Live:**
  - The view follows the sheet. Triples the last change added are highlighted, as in the sheet, and nodes with SHACL violations have a red border.
  - Existing nodes keep their positions when the sheet changes. New nodes are placed next to a neighbour, and "re-layout" runs the full layout again.
- **Loading:** the graph code is loaded only when the tab is opened, so the sheet view doesn't pay for Cytoscape.

## D28. Everything is SPO: packs carry complete features, and knowledge

**Status:** implemented

*Built (2026-11-28). Supersedes the controller-only packs of D19.*

**Goal:** share complete, usable features. A pack can add operations, shapes, controllers and facts, not just steer.

**Convention: definitions are recognised by their type.** Operations, shapes and controllers are already RDF. So a project or a pack is just a set of Turtle files, and file names no longer matter (only `sheet.ttl` keeps its special meaning, as the state). The engine reads every triple and sorts it:

| The triples describe… | Role |
|---|---|
| a subject `a lr:Package` | the manifest |
| a subject `a lr:Operation` | an operation |
| a subject `a sh:NodeShape` or `sh:PropertyShape`, or with `sh:targetClass`, `sh:targetNode`, `sh:targetSubjectsOf`, `sh:targetObjectsOf`, `sh:property` or `sh:path` | a shape |
| a subject `a lr:Controller` | a controller |
| everything else | **knowledge** |

- **A definition includes the blank nodes reachable from it,** such as `sh:property [ … ]`, `lr:requires [ … ]` and `lr:steps ( … )`. So "everything else" is well defined.
- **The existing files keep working.** `model.ttl` and `controllers.ttl` are only triples. A project may also put everything in one file.
- **Side effect:** non-definition triples in a model file, such as `ex:Person rdfs:label "Person"` or `rdfs:subClassOf`, become knowledge that operations and controllers can query. Before, only SHACL saw them.

**Knowledge is read-only data that sits beside the sheet:**
- **Who sees it:** operations, guards, controllers and SHACL see the sheet plus the knowledge, through a read-only combined view (`store.Union`). Writes only ever go to the sheet.
- **It isn't journaled.** It's reloaded from its files at every start, so removing a pack removes its knowledge.
- **An application that would delete a knowledge triple is invalid** ("would delete knowledge from <source>"). Deleting nothing silently would mislead. A direct edit that removes knowledge is refused too.
- **Inserting a triple that's already known changes nothing,** as with any triple already present.
- **Knowledge may not contain blank nodes.** It's never journaled, so its nodes need names that are the same on every load (D17). Definitions may use blank nodes freely, because nothing in the journal refers to them.
- **UI:** knowledge rows are shown in the Sheet and Graph, marked with their source (`knowledge` for the project, otherwise the pack's title). They can't be edited, and a checkbox hides them.

**Packs (layers):**
- A pack is an export with `lr:extends "<title>"`. It may contain any `.ttl` files except `sheet.ttl`, plus a `README.md`.
- `<title>` is the base project's title, or the title of a pack that is already installed. So packs can extend packs.
- `lr add-layer` installs a pack into `layers/<title>/`, as before. It now also loads the project with the new layer, and refuses the pack (removing it again) if it conflicts.
- Operations from a pack are marked with the pack's name in the UI, like its controllers.

**Conflicts are refused at load and at install:**
- the same operation, controller or shape IRI defined in two sources;
- the same prefix bound to two different namespaces in two sources.

**Safety is unchanged (D9, D10, D18):**
- A pack's operations and controllers pass the same checks: the security check and the D23 subset.
- A pack's `lr:mayRun` templates are shown at install and trusted only with `--trust-declared`.
- A tool call counts as "declared" if the project or any installed pack declares it.

**Not yet:**
- disabling a pack without deleting its folder;
- version constraints on `lr:extends`;
- definitions inside the sheet itself, which would let operations rewrite operations. That's a separate, bigger decision.

## D29. `lr check`: run to rest, report, exit code

**Status:** implemented

*Built (2026-11-28). Example: `examples/arch-check` checks this repository's layering.*

**Goal:** use a model as a check in CI, pre-commit, and coding-agent hooks. For example: "the code respects the architecture", with the architecture written as knowledge (D28).

`lr check <project> [--trust-declared] [--max-ticks N] [--json] [--quiet] [--stderr]`:
- **It starts fresh from the seed and writes nothing:** it doesn't read the journal, and no `.lr/` folder appears. The same commit always gives the same result.
- **It runs autopilot until it rests** (D8, D21).
- **Tool calls run only if they're trusted:** they must match the user's trusted templates (D10), or, with `--trust-declared`, the `lr:mayRun` templates of the project and its packs. Anything else is refused, because nobody is there to approve it.
- **Exit codes:**
  - **0 passed;**
  - **1 failed:** SHACL violations in the final state, or findings;
  - **2 incomplete:** a refused tool call, the tick limit reached (default 1000), or a project that doesn't load.
- **Severities:** `sh:Warning` and `sh:Info` results are reported but don't fail the check.
- **Output:** a human summary by default, or `--json` with status, exit code, ticks, violations, warnings, findings, notes and refused calls. `--stderr` writes the report to stderr, for agent hooks.

**Findings are how a check model reports problems.** The SHACL guard (D4) means an operation can never make the state invalid. So a model that checks something can't report a problem by breaking a shape: the operation that recorded it would never be offered.
- **Convention:** a model reports a problem as an `lr:out` message of type **`lr:Finding`** (D25), with `lr:text`. `lr check` fails on any finding. Other `lr:out` messages are printed as notes.
- **SHACL violations in the final state still fail the check.** Since operations can't create them, they come from the seed or from tool results.
- **A post can't fake a finding.** `lr:Finding` isn't one of the `lr:` terms a post may use (D25).

**Hooks:**
- **pre-commit:** a `repo: local` hook with `entry: lr check <project> --trust-declared --quiet`, `language: system` and `pass_filenames: false`. There's no packaged `.pre-commit-hooks.yaml` yet: that needs `lr` installable from the repository root, and the package lives in `engine/`.
- **Claude Code:** a `Stop` hook that runs `lr check <project> --trust-declared --quiet --stderr || exit 2`. Exit code 2 sends the report back to the agent, so it fixes the problem before stopping.
- **Other agents' hooks:** any hook that runs a command and reads its exit code works the same way.

**Dogfooding: `examples/arch-check`:**
- **Facts:** `ls` lists `engine/loopingrules`, and `grep` collects each module's relative imports.
- **Architecture (knowledge):** five ranked layers (core, model, runtime, sharing, front), and each module's layer.
- **Findings:**
  - an import from a higher layer;
  - a module with no layer.
- **Limitation:** imports are found with a regular expression on `from .x import` lines, so other forms of import are missed.

## D30. Matching on a pyoxigraph mirror; applications in a fixed order

**Status:** implemented

*Built (2026-11-28). Code: `engine/loopingrules/mirror.py`; tests: `test_mirror.py`.*

**Why:** after lazy validation and overlays, matching operation patterns was most of a tick (74% on the Rubik solver). rdflib evaluates SPARQL in pure Python, and nested `FILTER NOT EXISTS` over knowledge is its slowest case. pyoxigraph (Oxigraph, in Rust) gave identical results on every operation pattern, 8–15× faster.

**What runs where:**
- **On the mirror:** operation `lr:where`s and guards (`lr:requires`), against sheet + knowledge; and steps (`lr:steps`, phase 2). A step runs with its state's net delta applied to the mirror, which is reverted right after.
- **On rdflib, as before:** postconditions (`lr:ensures`); controllers, which read the `lr:before`/`lr:inserted`/… graphs (D20); SHACL, since pySHACL needs rdflib. rdflib stays the source of truth.

**How:**
- **Sync:** the knowledge is loaded once per model load. The sheet is synced before each enumeration by diffing it against the last snapshot: O(sheet), but no write path (edits, tools, undo, acks) can be missed.
- **Terms map back to the rdflib terms they came from**, so templates instantiate exactly what's in the sheet. Oxigraph stores some typed literals in canonical form (`"1.50"^^xsd:decimal` as `"1.5"`), and the map accounts for that. *Limitation:* two sheet literals with the same canonical form are one term in the mirror.
- **Parameters (guards, steps)** must be bound everywhere, as rdflib's `initBindings` are:
  - **variables in scope** go in as Oxigraph substitutions, which also reach `UNION` branches. A `VALUES` join is evaluated after the union, and made a step 80× slower;
  - **variables only inside `FILTER (NOT) EXISTS`**, which substitutions refuse, are joined in with `VALUES`;
  - a blank node that would need `VALUES` (which can't hold one) falls back to rdflib.
- **Anything Oxigraph can't parse runs on rdflib**, and is listed in `Mirror.unsupported`. The equivalence tests assert that the examples have none.
- **Security is unchanged:** patterns are checked at load time (D11, D23), before either store sees them.

**Optional dependency:** `pip install -e ".[fast]"`. Without pyoxigraph, or when it can't load, the engine uses rdflib, with the same results. `LR_MATCHER=rdflib` forces it, and `lr serve` prints which matcher runs. *Windows:* Smart App Control blocks unsigned native modules without a reputation. pyoxigraph 0.5.0 and 0.4.11 load; 0.5.10–0.5.13 were blocked (2026-11-28).

**Applications come in a fixed order.** Within an operation, applications are sorted by their parameter values. Before, they came in the store's row order, which in rdflib follows Python's set order, so it changed with the hash seed. Oxigraph's order differs again. Ties go to the first application (Q3), so the same project could take different paths on different runs, and with different matchers. Now ties go to the operation IRI, then the parameter values in order.

**Measured** (`bench_rubik_solve.py`, seeds 3–5; `bench_folder_scan.py`, 20 files):

| | rdflib | mirror |
|---|---|---|
| Rubik, planning tick | 450–620 ms | 73–97 ms |
| Rubik, average tick | 173–216 ms | 68–81 ms |
| folder-scan, per tick | 56 ms | 33 ms |

Validating in place (pySHACL no longer copies the data graph) gave ~20% before this.

*Update (same day, Rubik stage 2):* with steps on the mirror and a cheap `__bool__` on `Overlay`/`Union` (pySHACL's `if graph:` was counting every knowledge triple), a Rubik tick averages ~36 ms (turns ~27 ms, planning ~65 ms) over two stages and 46 cases. See `rubik.md`.

## D31. A planning pack: methods, stages, cases and procedures; modules talk through requests and answers

**Status:** implemented

*Built (2026-11-28). Code: `examples/planning` (a library pack); tests: `test_d31.py` (a counter domain). Until D36, `test_rubik.py` solved the cube through the pack; since D36 the cube is solved by a proposer, and the pack has no example. It's still tested, and waits for a non-cube example. Input: the Rubik solver (`rubik.md`, "What the procedure needed"), and two points from the user: algorithms should be written as named procedures, and modules should talk by depositing requests and answers in the graph.*

**Goal:** a general pack for following a *method*: reach a series of subgoals, each by recognising the situation and carrying out a known procedure. It's procedural knowledge, written as data, as in a textbook. It's not search.

**Vocabulary** (`pl:`, `https://loopingrules.org/planning#`). The domain writes it as knowledge:

| Term | Meaning |
|---|---|
| `pl:Method` | `pl:firstStage`, `pl:view` (the views cases are recognised through) |
| `pl:Stage` | `rdfs:label`, `pl:goal` (conditions that must hold in every view), `pl:next` (none for the last stage) |
| `pl:Case` | `pl:stage`, `pl:when` (conditions), `pl:do` (a procedure), `pl:priority` (default 0) |
| `pl:Procedure` | `rdfs:label`, `pl:steps` (a list) |
| a step | one of: a **procedure** (call it); `pl:Repeat` (`pl:times`, `pl:do`); `pl:Until` (`pl:until` conditions, `pl:do`: check first, then run it again until they hold); anything else is a **primitive action**, for the domain |

**Modules talk through the sheet: requests and answers** (the user's design). The pack never reads the domain's state, and the domain never reads the stack:

| The pack deposits | The domain answers |
|---|---|
| `[] a pl:Check ; pl:run ?r ; pl:about ?x ; pl:condition ?c ; pl:view ?v` | `?check pl:result true\|false`, all pending checks in one application (`lr:params ""`) |
| `?run pl:doing ?action` | carries it out and deletes `pl:doing` in the same application, so the pack never asks about a state that hasn't changed yet |

- **This replaced the proposed engine feature (named patterns).** The domain's knowledge of how a condition is checked stays in the domain, with no engine change.
- **What it gives besides decoupling:**
  - the questions and answers are visible in the sheet;
  - anyone can answer: operations, a tool, or a person through `lr:in`.

**Orchestration:**
- **The order is in the preconditions.** Every operation waits through its own pattern: nothing pending, nothing being done, the right phase. The run's phase is `pl:Look`, then `pl:Question`.
- **A round of questions** takes 5 ticks:
  1. look;
  2. ask about the stage's goal and every case's conditions, in every view;
  3. the domain answers;
  4. decide: next stage or finish, plan a case, or stuck;
  5. forget the answers.
- **A procedure runs on a call stack of frames.** Call, repeat, until, dispatch an action and return are one tick each. `Until` asks about its conditions in the run's view, with the same request/answer round.
- **The only controller is `pl:casePriority`:** the highest-priority matching case goes first. Everything else is exclusive by its preconditions. Nothing depends on the order of names any more.

**Library packs** (engine change, `package.py`): a manifest with `lr:library true` and no `lr:extends` is a pack for any project. `lr add-layer` installs it anywhere, and importing it as a project is refused. The Rubik project carries an installed copy in `layers/planning`, and a test keeps it equal to `examples/planning`.

**The Rubik method on the pack:**
- The last layer is written as the textbook writes it, with named procedures: `sexy`, `sune`, `yellowCross` = (`F`, `sexy`, `F'`), and so on.
- Stage 7 is one case: *repeat 4 times: (until yellow is up: twist the corner), turn the top; then until aligned: turn the top*. The three cases, their priorities and the "same frame" rule of the previous version are gone. A case's procedure runs in the view it was planned in.
- The cube's side is three operations:
  - `rk:solve` starts a run;
  - `rk:answer` reads the cube for every pending check;
  - `rk:do` makes the move, and records `rk:Executed`, so the viewer and show packs keep working.

**Performance: what the build taught** (one solve, seed 3):

| Change | Solve |
|---|---|
| first working version | 111 s |
| decisions only mark `pl:decided`; `pl:forget` clears the ~1000 triples of answers (deleting them inside each candidate decision cost seconds per candidate) | 214 s* |
| expensive operations start from a positive phase triple; the cube's answer has self-contained `UNION` branches | 106 s |
| checks carry `pl:about`, so "a false check about this case" is one star pattern | **28 s** |

\* Slower at that step, because the phase fix wasn't in yet: every tick paid for the planning patterns.

**Guidelines for authors** (also in the pack's README). Oxigraph builds every candidate row before applying `FILTER NOT EXISTS`, and evaluates a `UNION` (and `EXISTS` bodies) without the outer bindings:
- start an expensive pattern from a positive triple that's missing when it doesn't apply;
- keep `UNION` branches self-contained;
- prefer star patterns on one node to joins inside `NOT EXISTS`.

A possible engine improvement: rewrite patterns to follow these guidelines, or evaluate `EXISTS` with the outer bindings.

**Cost now:** a Rubik solve is ~490–550 ticks, 29–39 s (the direct solver took ~170–200 ticks, ~6 s). Each move takes 2 ticks of ~50–60 ms, and moves are most of the solve. Options, if it matters:
- fold dispatch into the domain's action, which would be a second, direct protocol;
- make each tick cheaper: every tick matches ~20 pack operations plus the domain's.

**Bug found by the tests:** a run and a case both use `pl:stage`. A pattern that said `?case pl:stage ?stage` without `?case a pl:Case` matched the run itself, so "stuck" never fired. Patterns over cases now say `a pl:Case`.

## D32. Incremental SHACL: validate only where a change can matter

**Status:** implemented

*Built (2026-11-28). Code: `validation.py` (`split_shapes`, `affected_nodes`, `validate_change`); tests: `test_incremental_shacl.py`. This is step 3 of the performance plan in `doc/handoff.md` §5.*

**Rule kept:** an application is invalid only if it *adds* violations (D13). New violations can only appear where the change can alter a result, so only those places need validating. The baseline (the sheet's own violations) is still computed in full, once per tick and only when needed.

**Where a change can matter.** At model load the shapes are split in two:
- **Local shapes:** paths are a predicate or `[ sh:inversePath p ]`, and constraints look only at the focus node and its direct values (counts, datatype, class, `in`, pattern, ranges, `hasValue`, closed, the property-pair constraints, …). These are validated with pySHACL's `focus_nodes`, at the **affected nodes**:
  - the subjects and IRI objects of the deleted and inserted triples (targets, values, inverse values);
  - for `sh:class`, one step back: the nodes whose value along a class-constrained path is a changed node, since that node's `rdf:type` may have changed.
- **Every other shape** (complex paths, `sh:node`, logical, qualified or SPARQL constraints, rules) is validated in full, on its own. Only that shape's own triples (and the shapes it names) are in its graph, so it's small. In the examples, that's the Rubik scramble shape, whose path runs down a list.
- **Fall back to full validation** when the change touches `rdfs:subClassOf` (class targets and `sh:class` follow subclasses in the data), or when an affected node is a blank node (pySHACL focuses only on IRIs).
- Applications (`_Tick.check`) and posts (`Engine.post`) use it. `Engine.incremental_shacl = False` switches it off, which is how the tests compare both ways.

**Correctness test:** at every tick of folder-scan (with and without its pack), folder-scan-goal, the planning pack's counter domain and the start of a Rubik solve, every candidate application must get the same *new* violations both ways. Synthetic cases cover the subtle spots, each one adding a real violation:
- a value's type removed (`sh:class`, one step back);
- an inverse path;
- `maxCount`;
- a type removed deep in a list (complex path);
- a subclass added in the data;
- a blank node;
- a sheet that already has violations.

**Measured** (Rubik solve through the planning pack, seeds 3 and 4): 28.8 → 23.4 s and ~35 → 25.2 s. Under the profiler, SHACL went from 31 s (53%) to 18 s (38%). Folder-scan, 20 files: 27 → 21 ms per tick.
- **A first version was slower on big changes:** asking the overlay for `(?, ?, n)`, one step back, scans its added triples on every call. Lookups now go to the base by predicate and object, plus one scan of the added triples.
- **What's left is pySHACL's own per-call cost:** building the shapes graph, enumerating each shape's targets, and Python-level evaluation. A possible next step is checking the local subset ourselves, compiled to queries on the mirror, with pySHACL only for the rest.

## D33. Keep candidates and scores across ticks; record changes instead of diffing

**Status:** partly implemented (the read sets and the journal record; the controller *candidacy* went
with the old path)

*Built (2026-11-28). Code: `store.RecordingStore`, `readsets.py`, `Engine._enumerate`, `_Tick.score`; tests: `test_reuse.py`. Input: `benchmarks/bench_scaling.py` (handoff §5, "Scaling, measured").*

**Problem:** every tick redoes everything for everything:
- every operation is matched again, even those the last change can't affect (linear in the number of operations);
- every candidate's effects are built and its score computed again, at a fixed ~1.5 ms per candidate even for change-only controllers (linear in the candidates, which grow with the data);
- the mirror is synced by diffing the whole sheet (linear in the sheet).

Ticks grow with the data too, so a run is quadratic: folder-scan with 400 files takes ~10 minutes.

**Idea:** most of a tick's results are still valid after a small change. Keep them, and redo only what the change could affect. *Could affect* is decided by **read sets**, computed once at load from the parsed patterns.

**1. Record changes where they happen.**
- The sheet's rdflib store becomes a recording memory store: every `add` and `remove` is logged as a net change (an add then a remove cancels out). Recording at the store catches every path: operations, edits, posts, acks, undo, journal replay, and the shell tool's direct writes.
- The engine drains the log at each tick: **the change since the last tick**.
- The mirror syncs from that change instead of diffing the sheet (O(change), not O(sheet)). `_journaled` and the API's highlighting can use it too.
- Loading a project, or reloading the model, invalidates everything.

**2. Read sets.** For each operation, the triple patterns of `lr:where`, its guards and its steps; for each controller, its patterns on the state (the default graph, and `GRAPH lr:before`). A read set is a set of keys:
- a constant predicate `p` reads key `p`;
- `?x a C` (constant class) reads `(rdf:type, C)`; `?x a ?c` reads every `rdf:type` key;
- a variable predicate reads **everything** (the safe answer) — see D57: a predicate
  **bounded by a declared class** (a dimension, a role) has a *finite* read set, so it is the
  analysis, not the language, that makes it `ALL`;
- patterns inside `FILTER (NOT) EXISTS`, `OPTIONAL` and `UNION` count too.

A changed triple `(s, p, o)` touches key `p`, and `(rdf:type, o)` when `p` is `rdf:type`. Knowledge never changes between loads, so reading it costs nothing.

**3. Keep candidates.** If the change touched nothing in an operation's read set, its candidates from the last tick are still its candidates: same parameters, same guard results, same effects. They're kept, including their minted names. Otherwise the operation is matched again, as today.

**4. Keep scores.** A kept candidate keeps a controller's score if the change touched nothing in that controller's read set. A controller that reads only `lr:inserted`, `lr:deleted` and `lr:action` has an empty state read set, so its scores are always kept. That finally gives change-only controllers (D20) the advantage they were meant to have. Whole-state controllers are re-scored whenever what they count changes, which is correct, and costs what it costs today.

**What's never kept:**
- **Validation:** SHACL and postconditions run on the resulting state, which depends on the whole sheet. `pick` already checks only the top candidates (lazy validation), and incrementally (D32).
- **Anything after a reload.**

**Correctness:** the same test as for the mirror and lazy validation. At every tick of every example, `pick()` with reuse must choose the same application, with the same total and the same validity, as `pick()` without it. A flag turns reuse off, like `incremental_shacl`. Synthetic cases cover:
- a change that matters only through a `NOT EXISTS`;
- a variable predicate;
- a type change;
- a tool result written directly;
- an undo.

**Expected, to be measured:**
- **folder-scan, 400 files:** with change-only controllers, a tick should cost about what one new candidate costs, a few ms instead of 0.5–0.7 s. With the original whole-state controllers, the gain is smaller (they're re-scored), which is a reason to recommend change-only controllers to authors.
- **Idle operations:** zero cost once matched.
- **The sync:** flat.
- **Rubik through the planning pack:** smaller gains. Most ticks change things the pack reads (`pl:` state), but the cube's `rk:colour` changes don't touch the pack's operations, and vice versa.

**Open points:**
- **Read sets are per predicate**, so `?x ex:status ex:Done` and `?x ex:status ex:Pending` share a key. That's coarse but safe; we can refine to (predicate, constant object) later if measurements call for it.
- **What the UI's `applications()` shows:** it validates every candidate, and that stays as is. Only matching and scoring are reused.

**As built: what changed from the proposal.**
- **A re-matched operation still keeps its unchanged candidates.** Folder-scan's main operation is re-matched on almost every tick, because each line count touches what it reads, yet nearly all its candidates come back the same. A candidate that comes back with the same id, the same guard result and the same change keeps its earlier object, minted names included, and so its scores.
  - "The same change" allows for freshly minted names, compared up to a consistent renaming. Ties in that renaming can only miss a reuse, never cause a wrong one.
- **rdflib keeps nested `FILTER (NOT) EXISTS` in an attribute.** After preparing a query, the translated inner pattern is in the attribute `graph`, while the dict key `graph` still holds the parse tree, minus its nested filters. The read-set walk follows attributes too. Without that, "plan a case" (D31) missed `pl:result` and was never re-matched.
- **Folder-scan's controllers now read only the change** (example 0.3.0). They rank the same way, so the run is the same, and their scores are kept. The originals are in `engine/benchmarks/folder_scan_whole_state_controllers.ttl`.

**Measured** (`bench_scaling.py`, ms per tick at the largest size; exponents in brackets):

| Workload | Before | After |
|---|---|---|
| 200 operations that never apply | 19.5 (0.9) | **2.3** (0) |
| 50k irrelevant triples | 140 (1.06) | **1.8** (0) |
| folder-scan, 400 files, change-only controllers | 333 (1.05) | **46** (0.55); scoring 278 → 1.5 |
| folder-scan, 400 files, whole-state controllers | 508 (1.01) | 272 (1.04) |
| Rubik solve through the planning pack | 23.4–25.2 s | 20.0–20.4 s |

**What still grows:** the per-candidate work of a re-matched operation (its candidates' effects, then copying candidates), ~34 ms at 400 files. Removing it needs matching at the level of single candidates: incremental matching proper (Rete, DBSP).

## D34. Two-step scoring: rank the operations, then the winner's applications

> **Retired (2026-12-29).** The two-step controller scoring was removed: an operation's moves are
> **action proposers** ([`domino.md`](../notes/domino.md)), which compete by score in buckets. See D5.

**Status:** retired

*Built (2026-11-28, sixth session). Amends D20, D21 and D23. Code: `controllers.py` (`lr:OperationController`, `operation_view`), `Engine._begin`/`_candidates`/`pick`, `engine.choose`, `readsets.py` (levels), `lint.py`; tests: `test_d34.py`, and `test_reuse.py` now picks first. Input: `engine/benchmarks/survey_controllers.py`.*

**Problem:** controllers score every candidate of every operation. Every candidate is built (matched, effects computed, resulting state), and every controller runs on it. The cost grows with the number of operations loaded *and* the number of candidates, even though most controllers can't tell most candidates apart.

**Survey** (`survey_controllers.py`, before this decision): for every (controller, operation) pair in the examples, the cheapest level its score needs, given what the controller reads and what the operation can write:

| Project | Pairs | Gated out by operation | Same for all the operation's candidates | Parameters | Change | Resulting state |
|---|---|---|---|---|---|---|
| folder-scan (+ big-folders) | 21 (28) | 0 | 14 (19) | 0 | 7 | 0 (2) |
| folder-scan-goal | 18 | 0 | 12 | 0 | 0 | 6 |
| tutorial | 85 | 69 | 16 | 0 | 0 | 0 |
| rubik + rubik-show | 52 | 49 | 2 | 1 | 0 | 0 |

The change- and state-level pairs in the folder-scan family turn out to be **operation priorities in disguise**: each operation's change is fixed by its template, so "count inserted line counts" or "count pending calls" gives the same value for every candidate of an operation. Across all the examples, exactly two preferences depend on the candidate itself: the planning pack's case priority (D31) and big-folders' "batch the big folders".

Per tick: in folder-scan-goal, 70% of the time is whole-state scoring. In folder-scan (100 files), building 85 candidates is ~50%, with 36 of them tied at the top. In Rubik, scoring is ~1%: its cost is matching and SHACL.

**Decision: scoring has two steps.**
1. **Operation controllers** (`a lr:OperationController`) score operations.
   - They see the current state: the default graph and `GRAPH lr:before` are both the sheet plus knowledge. `GRAPH lr:action` holds only `lr:this lr:operation <op>`.
   - They may not read `lr:binds`, `GRAPH lr:inserted` or `GRAPH lr:deleted`. Load refuses that, as it refuses non-`SELECT` controllers.
   - Weights apply (D23). An operation's score is the weighted sum.
2. **Controllers** (`a lr:Controller`, as today, D20) score applications, but only **within one operation**: they rank the candidates of the operation step 1 chose.

**Choosing** (`pick`, and the same rule for `choose`):
- Rank the operations by score, highest first.
  - Ties go to effects over no-ops (D21: a no-op must strictly win), then to the operation IRI (D30).
- Go down the ranking. For each operation:
  - match it and build its candidates;
  - score them with the controllers and validate them lazily in that order;
  - the first valid one wins.
- An operation with no valid candidate passes to the next one. A no-op operation that has a candidate stops the run (D21).
- **Operations ranked below the winner are never matched or built.**

**Why this split:**
- **Choosing *what to do* and choosing *which one* are different questions.** The first is about the situation (goals, phases, what's pending). The second is about the candidates.
- **The guideline it encodes:** decide between operations by the state, decide within an operation by its parameters and effects. A comparison between operations that depends on a candidate's details belongs in the operations themselves (`lr:where`, `lr:requires`), not in a controller. This is the same kind of rule as "don't compute cross products in a query": filter early, rank late.
- **Goals fit (D16):** an operation controller reading the goal in the sheet is the natural "what matters now". Operations that don't serve the goal are never built.

**Cost per tick:**
- one score per operation, kept across ticks unless the change touches what the controller reads (D33's read sets, on the state only);
- matching and building only for the winner and any operations ranked above it that had no valid candidate;
- controllers run on one operation's candidates.

So loading more packs adds operations whose cost is mostly one cached score each. A large fan-out *within* one operation still builds all its candidates. Pruning those (a parameter-level first round pushed into matching) is a later refinement inside step 2, if a workload needs it.

**Migration** (behaviour expected unchanged except where noted; to verify tick by tick against the current run):
- **tutorial:** its five controllers only read `lr:action`'s operation. They become operation controllers, with no other change.
- **rubik + rubik-show:**
  - `show:holdThePlan` becomes an operation controller.
  - `pl:casePriority` stays a controller within `pl:planCase`.
  - Rubik has no operation-level preference, so the operation order decides, as now. Measured: in 281 of 490 ticks of a solve more than one operation is applicable, and the winner is always the first by IRI.
- **folder-scan:** its three change-only controllers become operation controllers that keep their names, each a `VALUES` table of the change its operations always make:
  - progress: classify +1, record count +1, record batch count +1;
  - pending calls: scan −1, count lines −1, count batch −1;
  - per-file counts: count batch −2.

  Ties go to IRI order, as now, so the run should be identical.
- **big-folders:** "batch when big" becomes two controllers:
  - an operation controller: `countLinesBatch` +5 when the sheet has a scanned folder above the threshold with uncounted text files and no batch;
  - a controller within `countLinesBatch`: prefer folders above the threshold.

  **Difference:** if the big folder's batch is invalid, a small folder's batch can now win. Today it would lose to counting file by file.
- **folder-scan-goal:** "goal reached" becomes `countLinesReached` +100, and "goal progress" and "pending calls" become operation priorities: classify +1, record count +1, scan −1, count lines −1. Whole-state scoring goes away.
- **Tests** that rank across operations with `lr:Controller` (`test_d20`, `test_d21`, `test_d23`, `test_lazy_pick`, `test_d28`) are rewritten to the split. `test_d20` keeps the action/change/state graphs, now within one operation.
- **README and `plan-v0.md`:** the controller examples are updated.

**A lint** (in `lr check` and at load, as warnings, with D34's analysis moved into `readsets.py`):
- **a `lr:Controller` that can't vary within any operation**, because it reads only the operation or only state that operation doesn't write: "it can't change which application wins; did you mean `lr:OperationController`?" This catches migration mistakes.
- **a controller that reads the resulting state:** suggest the change-based form (`GRAPH lr:inserted`/`lr:deleted`) when it counts.

**The UI:**
- The Applications panel shows the operation ranking with each operation's score, and within an operation, the applications with theirs.
- `applications()` still builds every candidate, for display.
- Manual mode is unchanged.

**Learning (D20):** the user's choices give two levels of preference. Between operations, the chosen operation is preferred over higher-ranked ones that were applicable. Within an operation, the chosen application is preferred over the operation's other candidates.

**As built:**
- **Matching is lazy across ticks too.** A tick starts by taking the change and syncing the mirror (`_begin`); an operation is matched only when the ranking reaches it (`_candidates`). An operation the change touched stays stale until it's matched, however many ticks later. `test_reuse.py` now calls `pick` before the full enumeration, so operations `pick` skipped are checked against a from-scratch run too.
- **The no-op check** in `pick` validates a no-op on the sheet, as before; ties between operations go to effects, then to IRI order, in both `pick` and `choose` (and the UI's copy of the rule).
- **Load refuses** an operation controller that reads `lr:binds`, `GRAPH lr:inserted`/`lr:deleted` (also inside `FILTER (NOT) EXISTS`), or a graph named by a variable.
- **The lint** runs at load (`Engine.lint`); `lr check` reports it (and `--json` has it), `lr run` prints it, and `lr serve` logs it to the Activity panel. It never changes an exit code. The examples are lint-free (tested).
- **The UI** shows "operation score · score within" on each application, the operation controllers' rows first, and tags each controller "operations" or "within". The API adds `opScores`/`opTotal` and each controller's `kind`; log entries carry the operation's score (`score`) and the score within (`within`).
- **The migration changed no run:** tick-by-tick traces of folder-scan, folder-scan + big-folders, folder-scan-goal and a Rubik scramble + solve are identical before and after. Examples bumped: folder-scan 0.4.0, big-folders, folder-scan-goal, tutorial and rubik-show 0.2.0; exports regenerated.
- **`benchmarks/folder_scan_whole_state_controllers.ttl`** (D33's originals) are `lr:Controller`s that compare operations by the resulting state, which D34 doesn't allow: they now rank only within each operation, so `bench_scaling.py folder-whole` runs a different sequence and its numbers aren't comparable with earlier ones. The lint flags them, as it should. They're kept for `test_reuse.py`, which only needs reuse to match a from-scratch run.

**Measured** (same machine, before → after):

| Workload | ms per tick | Candidates built per tick |
|---|---|---|
| folder-scan, 100 files (`survey_controllers.py`) | 17.4 → **11.7** | 85 → 36 |
| folder-scan, 400 files (`bench_scaling.py folder`) | 46 → **35** | |
| folder-scan-goal, 30 files | 38.4 → **8.6** (scoring 27 → 0) | 17 → 7 |
| Rubik solve, seed 3 (`bench_rubik_solve.py`) | 20.0–20.4 s → **15.2 s** (31 ms/tick); matching 17 → 9 ms/tick | 1.7 → 1.1 |

Rubik gains through lazy matching alone: its operations rank by IRI, and the ones after the winner aren't matched any more.

**Rejected:**
- **Inferring the kind from what a controller reads.** A stray read of the resulting state would silently move a controller to step 2 and change the run. Declaring it costs one triple, and a mistake becomes a load error or a lint warning.
- **Tiers or bounds over summed scores.** The survey found no example where a cheap first round tells candidates apart, and in folder-scan-goal tiers changed the winner in 70 of 92 ticks. The two-step split gets the pruning from the structure instead.

## D35. Proposers: a proposal phase between ticks, triggered by the change

> **Retired (2026-12-29).** The proposer net (D35–D37) was removed from the engine: an
> operation's moves are **action proposers** now (doc/notes/domino.md). Kept as history.

**Status:** retired

*built, as an experiment (2026-11-29, seventh session): the engine, not yet the CLI, API or UI. Generalizes D20 and D34; keeps D4, D9, D30 and D33. Code: `proposers.py`, `Engine.decide`, `operations.application_for`, `lint.lint_proposers`; the pack `examples/rubik-solver`; tests: `test_d35.py`. Benchmarks: `bench_gil.py`, `bench_rubik_proposer.py` (since D36, `bench_rubik_solve.py`).*

*Amended by D49: a combiner/router is a **rescorer** — it may reweight or gate, never add or amend a proposal — so the net is a DAG of score functions, and support is over **agent-eligible** operations (some are manual-only). See [`agent_net.md`](../notes/agent_net.md).*

**Problem:** controllers score candidates the engine has already found by matching every `lr:where`. Some choices are better made by something that *proposes* directly:
- a solver that knows the next Rubik move;
- an LLM reading the sheet;
- a learned or random policy;
- the user, who already proposes through manual apply.

Matching everything to then keep one is also the main cost of a Rubik tick.

**The most general form:** a controller maps the sheet to an application (operation + bindings). Each tick, N black boxes produce candidates with scores, and the engine chooses one: the best, or a sample.

**Decision (proposed): proposing is an engine phase.** A tick becomes:

```
change ─► dispatch index ─► consulted proposers (in parallel) ─► distributions ─► arbiter ─► validate ─► apply
```

1. **Proposers** are declared as data: what they are (built in, a tool, an endpoint), a **trigger**, a **temperature** and a **weight**.
2. **Triggers decide who is consulted, and only consulted proposers compete.** A proposer the engine didn't consult doesn't take part in choosing the winner that tick, and nothing is carried over.
   - A trigger is one or a few **triple patterns with constants**, such as `?s rk:facelet ?o` or `ex:target ?p ?o`: no joins, filters or SPARQL. Triggers compile into a dispatch index from predicate, subject and object to proposers, so deciding who to consult costs time proportional to the change, not to the number of proposers.
   - **Edge triggers** fire when the tick's change (D33) touched a pattern. **Level triggers** fire when a pattern matches the current state (one index lookup), for "consult me whenever a goal is open".
   - The test for a trigger: it must be much cheaper than computing the proposal. Anything that needs a query belongs inside the proposer.
3. **"Consulted" is the engine's decision; "recomputed" is the proposer's own.** A proposer may memoize. The built-in matcher keeps D33's candidate reuse inside itself.
4. **Each proposer's output is a softmax.** The proposer returns raw scores for its proposals, and the engine applies the softmax with the proposer's temperature, so a black box can't break the guarantee.
   - **An abstain option ("pass")** may be included in a proposer's softmax. Without it, a proposer with one mediocre proposal would report it at 1.0. With it, weak proposals give most of their probability to "pass".
   - **Temperature → 0 is argmax.** It gives one proposal probability 1.
5. **The arbiter mixes the distributions by proposer weight:** P(a) = Σ_p w_p · softmax_p(a) / Σ_p w_p. Weights are data and can be toggled, like controllers.
   - **Max mode** takes the argmax of the mix, breaking ties by proposer IRI, then D30's order.
   - **Sample mode** draws from the mix with a seeded RNG, and the log records the seed.
6. **The engine is the referee.** Every proposal is validated against the current sheet: `lr:where` with the given bindings (one ASK, no enumeration), the effects, and the SHACL guard (D4).
   - An invalid proposal is logged with its reason, and its probability goes to "pass": a proposer that keeps proposing illegal applications loses visibly. (The alternative, renormalizing within the proposer, hides that.)
   - If the winner turns out invalid, the next one is tried, in max mode by probability, in sample mode by drawing again without it.
7. **A deadline per phase.** A proposer that misses it is an **error**: its output is dropped for that tick, and the log and UI name it and the time it took. Nothing arrives late.
8. **Two run modes:**
   - **Deterministic:** no deadline; the engine waits for every consulted proposer. Traces, tests, benchmarks and `lr check` use this mode.
   - **Live:** with the deadline.

   Replay (D17) works in both, because the journal records what was applied.
9. **Provenance:** each tick records its proposals as data (proposer, score, probability, valid or rejected and why, chosen or not). The log and the Applications panel show it. It is not written into the sheet, so ticks don't churn the sheet.

**Today's engine is a special case.** The built-in proposer is D34 (operation controllers, then controllers within the winner, with lazy matching) at temperature → 0, so it proposes its winner with probability 1. Its trigger is a level trigger: "an operation has candidates, or the change touched its read set". With only the built-in proposer, every run is unchanged.

**Parallelism:**
- CPython 3.13 and later has a free-threaded build (PEP 703; officially supported since 3.14), but it isn't the default. Our venv is the default 3.13 build, with the GIL.
- Native code that releases the GIL runs in parallel anyway. Measured with `bench_gil.py`, 4 threads, on 8 logical cores:

  | Library | Serial | 4 threads | Speed-up |
  |---|---|---|---|
  | pyoxigraph (Rust) | 17.4 s | 4.8 s | ×3.6 |
  | rdflib (pure Python) | 22.5 s | 26.0 s | ×0.9 |

- So pyoxigraph releases the GIL while it queries. **What runs in parallel:**
  - proposers that query the mirror;
  - native, out-of-process or remote proposers.

  **What doesn't:** rdflib and pySHACL work, including the guard, which is the largest part of a Rubik tick. Making that parallel, or simply fast, means moving it to native code, not threading the Python.
- Within D9 ("models and controllers are pure data"), external proposers are tools: they need trust (`LR_TRUST`) and approval (D10), like the shell.

**Open choices:**
- How an external proposer is declared and called: a tool call with a reply format, or an in-process plug-in for trusted native code.
- Whether D34 controllers can also rank proposals from external proposers. Scores within the built-in proposer stay as they are.
- What the trigger language includes beyond constant triple patterns. For example, "a subject of type X" needs a join; it may be worth supporting through a type index.
- Learning (D6, D20): sample mode plus provenance is the data a learned proposer would need.

**First test:** a Rubik solver as an external proposer with an edge trigger on facelet changes, against today's search by controllers. Compare ms per tick, moves, and the share of proposals rejected by validation. It exercises triggers, validation without enumeration, the softmax mix and the deadline.

**As built:**
- **Declaration as data, code from the host (D9).** `a lr:Proposer` is a definition, so packs carry it:
  - `lr:proposes`: the operations it proposes, which the built-in matching then skips;
  - `lr:trigger [ lr:subject / lr:predicate / lr:object ; lr:on lr:change | lr:state ]`;
  - `lr:temperature` (default 0) and `lr:weight` (default 1).

  The implementation is registered by whoever runs the engine: `Engine(project, proposers={iri: callable})`. The callable gets the view (sheet + knowledge, read only) and returns `[Proposal(operation, bindings, score)]`, or `(proposals, pass score)` to abstain in part.
- **Load refuses:**
  - a proposer with no trigger, or a trigger with no constant;
  - `lr:on` other than `lr:change` or `lr:state`;
  - a negative weight or temperature;
  - unknown proposed operations.

  **The lint** warns about a proposer with no code registered: it's never consulted, and nothing proposes its operations.
- **The tick** (`Engine.decide`, used by `step` when an active proposer has code):
  - `_begin` (D33) takes the change;
  - the dispatch index decides who is consulted (on the first tick, with no change known, every change trigger fires);
  - the built-in proposer is D34's `pick` (`_pick`), always consulted, with probability 1 for its winner and weight `Engine.builtin_weight`;
  - the arbiter mixes by weight. In max mode, ties go to the proposer IRI, then the application. Sampling is `Engine.sampling` with the seeded `Engine.rng`.
- **Checking a proposal** (`application_for`):
  - `lr:where` with the bindings bound (on the mirror, falling back to rdflib);
  - the bindings must be exactly `lr:params`;
  - then guards, effects, knowledge (D28), `lr:ensures` and SHACL, as for any application.

  The reason for a rejection goes into the tick's report.
- **Modes:** `Engine.deadline = None` (deterministic) consults one proposer after the other, after the built-in one. With a deadline, the external proposers run in a thread pool while the built-in one runs in the engine's thread. A missed deadline, or an exception, is an error in the report, and that proposer's proposals are dropped.
- **Provenance:** `StepResult.report` lists who was consulted and every proposal: proposer, score, mixed probability, and status (chosen, invalid with why, not checked). It isn't journaled or shown in the UI yet.
- **With no proposer code registered, the engine runs exactly as before:** `step` calls `pick`. The 243 earlier tests pass, and the Rubik planning solve takes the same 490 ticks.

**Measured** (`bench_rubik_proposer.py`, same scrambles, same beginner method, so the same turns):

| Seed | Planning pack (D31) | Solver proposer | Turns |
|---|---|---|---|
| 3 | 490 ticks, 15.6 s | **131 ticks, 2.4 s** | 129 |
| 7 | 452 ticks, 14.9 s | **122 ticks, 2.3 s** | 120 |
| 11 | 612 ticks, 15.8 s | **174 ticks, 3.6 s** | 172 |

- The solver plans once per solve; reading the cube and proposing costs **0.3 ms** a tick.
- A proposer tick costs about 19 ms:
  - the SHACL guard on the move: about 7;
  - **the built-in proposer finding it has nothing: 5–6**;
  - the proposal's `lr:where` and effects (the steps' SPARQL): about 4.5;
  - apply and journal: about 0.7.
- The planning pack's extra ticks (checks, stack, stages) are gone. Each remaining tick is a move.

**Learned:**
- **Always consulting the built-in proposer costs most of a tick when an external proposer is driving.** Every move touches the colours, so every operation that reads them goes stale. With no winner, `_pick` falls through and re-matches all of them. Options:
  - give the built-in proposer real triggers (its operations' read sets, through the dispatch index), so it's consulted only when they change;
  - consult it lazily, only when no external proposal is valid. This changes the mix: its weight would only count when it's consulted.
- **"Bypass SPARQL" holds for proposing, not for checking.** What's left of a tick is the engine's own SPARQL and SHACL: `lr:where` and the effects' steps, then the guard. Effects that need no query (a known permutation of colours) and the SHACL work are the next costs, as in the handoff's §5.
- **Not done:** `lr run`/`lr serve` can't register proposer code yet (a trusted `--proposer IRI=module:name`, scoped like `LR_TRUST`), and the UI doesn't show proposals.

## D36. Choosing reads only the current state; effects only for the winner; a net of proposers

> **Retired (2026-12-29).** The proposer net (D35–D37) was removed from the engine; see D35.
> Kept as history.

**Status:** retired

*Built (2026-11-29, seventh session). Amends D20, D31 (its only example is gone), D34 and D35; retires D20's change and result graphs for scoring. Code: `operations.match`/`build`, `Engine._candidates`/`_build`/`decide`/`_builtin_all`/`_run_query`, `proposers.Net`, `readsets.controller_problems`; `examples/rubik-show` (`show:pace`), `examples/rubik-solver`; tests: `test_d36.py`, `test_d20.py` (rewritten). Input: D35's measurements.*

*Amended by D49: the "net" is of **rescorers**, not proposers-with-inputs; `show:pace` becomes a rescorer. See [`agent_net.md`](../notes/agent_net.md).*

**Problem:**
- **Work that isn't needed.** To choose one application, the engine computes the effects of every candidate of the operations it matches, and sometimes a resulting state for each, only for controllers to read them. Folder-scan builds 36 candidates per tick to apply one.
- **External proposals skip the model's preferences.** In D35 they bypass the operation controllers. So `rubik-show`'s pacing (hold the next move until the viewer has shown the last) doesn't apply to the solver proposer.

**Decision (proposed; revised the same day: gates are regular proposers, each proposer names its inputs, and the topology is a net):**
1. **Choosing reads only the current state.**
   - Proposers, operation controllers and controllers see the sheet plus knowledge, and the application's operation and bindings (`GRAPH lr:action`).
   - `GRAPH lr:inserted`, `GRAPH lr:deleted`, and the resulting state as the default graph are retired for scoring. Load refuses a controller that reads them, as D34 refuses it for operation controllers.
   - In the examples this changes nothing. No controller reads the change. `pl:casePriority` reads `pl:priority`, which is knowledge, so the current state gives the same answer.
2. **Proposals are operations, effects are the engine's** (at every proposer).
   - A proposer proposes an operation the model defines, with its bindings. It never proposes a delta, which could break consistency.
   - The engine computes the effects from the operation's own templates and steps, and applies them.
3. **Effects only for the winner.**
   - Matching yields bindings only: `lr:where` solutions grouped by `lr:params`.
   - Going down the ranking, the engine checks one candidate at a time: guards (`lr:requires`), effects, knowledge (D28), `lr:ensures`, SHACL (D4). The first that passes is applied.
   - A candidate whose delta turns out empty fails this check ("changes nothing") and the next one is tried. The winner is the same as D21's rule, which dropped such candidates before ranking.
   - D33 keeps bindings instead of built candidates, which is cheaper.
   - `applications()`, for the UI's full list, still builds and checks everything, on demand.
4. **A net of proposers.**
   - **A proposer names its inputs:** `show:pace lr:input rs:solver , lr:builtinProposer`. The proposers it reads don't know about it. So the gate supplies the configuration, and a pack that adds a gate needs nothing from the packs it gates.
   - **The topology is a net, not a chain.** One proposer's output can be the input of several proposers, and a proposer can have several inputs. Cycles are refused at load. The engine runs it in topological order, with the proposers of one level in parallel (D35's deadline applies to each).
   - **The input is the graph plus the input proposals, as data** (D35's softmax per input, mixed by the inputs' weights):

     ```turtle
     GRAPH lr:proposals {
       [] a lr:Proposal ; lr:operation rs:move ; lr:binds [ lr:var "mv" ; lr:value mv:R ] ;
          lr:probability 1.0 ; lr:by rs:solver . }
     ```

   - **A proposer's output is consumed or selected.** Only outputs that no proposer takes as input (the sinks) reach the winner selection, mixed by weight as in D35. **A gated proposer's raw output never reaches the selection,** only what the gate returns. A proposal reaching the selection along two paths adds up (D35).
   - **A proposer may propose what its inputs didn't,** as the pacer does with `show:wait`. It's checked like any proposal.
   - **Not consulted:**
     - a proposer with inputs whose trigger doesn't fire passes its inputs through unchanged;
     - one without inputs proposes nothing (D35);
     - a proposer that fails or misses the deadline outputs nothing, and the proposers fed by it still run, on the rest. The report says so.
   - **Built-in proposers and the model's preferences:**
     - `lr:builtinProposer` is the matcher; within an operation, D34's controllers rank its candidates.
     - **The operation controllers (D34) rank at the winner selection,** over everything that reaches it. Each proposal's probability is multiplied by exp(operation score / T) and renormalized. With T → 0 the operation score decides first, which is D34's two steps. So the model's preferences apply to every proposal, whoever made it.
   - **Query proposers (data).** Besides host-registered code (D35), a proposer can be `a lr:Proposer ; lr:query "CONSTRUCT { …proposals… } WHERE { … }"`. It reads the current state and `GRAPH lr:proposals`, and the engine runs it like a controller query. Packs then stay pure data (D9).
   - **The display pacer is a query proposer:** `show:pace lr:input rs:solver , lr:builtinProposer`. When an unacknowledged `viz:Turn` is waiting, it returns `show:wait` (a D21 no-op; a listening autopilot rests until the viewer's ack). Otherwise it returns its input. This interleaves "move, show, move, show" without the solver knowing about displays, and `rubik-show` stays a model-only pack. Its `show:holdThePlan` operation controller is retired.
5. **Drop the SPARQL Rubik solver.** D35 showed that a solver as code is the right tool for the cube.
   - From `examples/rubik`, remove `solver.ttl`, `method.ttl`, `layers/planning` and `rk:Solve`. Keep `gen_method.py` as the method's source for `simulate.py` and the proposer.
   - Solving is `examples/rubik-solver`; `rubik-show` becomes a gate over it.
   - The planning pack (D31) stays as a generic pack, without an example, until a non-cube example uses it.
   - Tests, benchmarks (`bench_rubik_solve.py`, `survey_controllers.py`) and `rubik.md` follow.

**Expected:**
- folder-scan builds one candidate's effects per tick instead of 36.
- A Rubik solver tick loses the planning operations' re-matching (about 3 of the built-in's 5 ms). Its cost becomes the winner's effects and SHACL.
- The no-op check and D21's tie rule hold as before. Folder-scan, big-folders, folder-scan-goal and tutorial should run identically tick by tick, checked by trace as for D34.

**Open:**
- **The temperature for operation preferences:** T → 0 keeps D34. A finite T lets a strong proposer outvote a weak preference.
- **Gating the built-in proposer:** settled as option A (see As built, item 3).
- **The UI:** how to show a tick's net (proposals at each proposer, then the selection and the check).

**As built** (in five steps, each checked against tick-by-tick traces of folder-scan, big-folders, folder-scan-goal, rubik, rubik-show and the solver proposer: all unchanged, except where step 5 removed the SPARQL solver):
1. **Current state, effects only for the winner.** Matching yields bindings (`match`); guards and effects come with `build`, when a candidate is checked. A candidate built in one tick stays built while its operation isn't stale. Load refuses a controller reading `lr:inserted`, `lr:deleted` or a graph named by a variable. The lint's "reads the resulting state" warning and the controller levels "delta" and "state" are gone.
2. **The net.**
   - `lr:input` names inputs, `lr:builtinProposer` included. `Net` orders proposers into levels, refuses cycles, and finds the sinks.
   - An undeclared input is empty, with a lint warning. `rubik-show` names `rs:solver` without requiring its pack.
   - A proposer with inputs and no trigger is consulted on every tick.
   - Code proposers with inputs get `impl(view, inputs)`. Query proposers (`lr:query`, a `CONSTRUCT`) get the inputs as `GRAPH lr:proposals`, with IRIs (`urn:lr:proposal:N`) so they can pass through unchanged. A proposer may return probabilities instead of scores, as a pass-through does; they're only renormalized.
3. **The built-in proposer (option A).** When nobody reads it, it outputs its D34 winner, already checked, as before. When a proposer reads it, it outputs every candidate, unbuilt, in D34's order, carried as `rank`, with equal probabilities. Passed through unchanged, that reproduces D34's runs exactly (tested on folder-scan, big-folders and folder-scan-goal).
4. **The selection** ranks by operation preference (D34's operation controllers, over every proposal), then effects before a no-op, then probability, proposer IRI and rank.
5. **Controllers skip operations outside their gate.** D34's static analysis gives each controller the operations a required `lr:this lr:operation` allows. For any other operation its query has no row, so it scores 0 without running. `rubik-show`'s controller was running on 31 operations per tick; a paced tick went from 146 to 52 ms.
6. **The pacer** is a query proposer in `rubik-show`. Each "move, announce, wait for the ack" cycle is tested.
   - The solver now proposes a move again when it wasn't made, instead of planning again; planning again took ~250 ms per held tick.
   - **Pitfall for query authors:** a `CONSTRUCT` template's constant triples are produced for *every* solution. A proposal that only some branch should make needs a variable that only that branch binds (`BIND(show:waiting AS ?w)`).
   - Evaluating "is a turn unshown?" in a subquery, once per tick, took the pacer from 74 to 14 ms.
7. **The SPARQL solver is removed:**
   - `examples/rubik` loses `solver.ttl`, `method.ttl` and `layers/planning`;
   - `gen_method.py` becomes `method.py`;
   - `bench_rubik_solve.py` now times the proposer solve;
   - the Rubik cases in `test_mirror`, `test_incremental_shacl` and `test_reuse` solve through the proposer.

**Measured:**

| Workload | Before D36 | After |
|---|---|---|
| folder-scan, 100 files (`survey_controllers.py`) | 11.2 ms/tick, 36 candidates built | **8.1 ms/tick, 1 built** |
| folder-scan-goal, 30 files | 8.5 ms/tick | 8.1 ms/tick |
| Rubik solve, solver proposer, seed 3 | 18.5 ms/tick (the built-in idle: 5.4) | **16.9 ms/tick** (the built-in idle: 2.0) |
| rubik-show + viewer + solver, a paced tick | 146 ms | **52 ms** |
| Test suite: default / slow (6 Rubik solves) | ~2 min / 4 min 52 s | **71 s / 22 s** |

**Still open:**
- the temperature of the operation preferences (T → 0 keeps D34);
- the UI for a tick's net (D37 shows the selection, not yet the net's inner outputs);
- `lr run`/`lr serve` registering proposer code (D37);
- a solver tick's cost is now the engine's own work: the SHACL guard (~6.5 ms) and the move's lookup and effects (~5.5 ms).

## D37. Proposer code: declared reads, approved per project, shown in the UI

> **Retired (2026-12-29).** The proposer net (D35–D37) was removed from the engine; see D35.
> Kept as history.

**Status:** retired

*Built (2026-11-29).* Until now only a Python caller could give a proposer its code (`Engine(project, proposers={iri: code})`), so `lr run`, `lr serve` and the UI couldn't use the solver. D37 lets a project name its proposer code, runs it only once the user has approved it, and gives the code only what it declares it reads, so that a sandbox can come later without changing any proposer.*

**Declared reads.** A code proposer lists the triples it reads as patterns, like triggers (constants; any of subject, predicate, object may be left out):

```turtle
rs:solver a lr:Proposer ;
  lr:reads [ lr:predicate rk:colour ] , [ lr:predicate rk:homeColour ] ;
  lr:implementation "proposer.py#Solver" .
```

- The code gets a graph holding only the matching triples of the sheet and the knowledge, never the store. With no `lr:reads` it gets an empty graph, and `lr check` warns.
- Query proposers are unchanged: the engine runs them, so they read the whole state.
- **Why now:** a sandbox (WASM, or a separate process) can't read the engine's store; the engine has to hand it the data. With declared reads, proposers already work that way, so a sandbox only adds a runtime. Reads also say what a proposer depends on (a later step: don't call it when nothing it reads changed).
- **Cost:** the solver's 60 triples are copied per call, well under a millisecond. A proposer that reads most of a large sheet should be a query.

**Declared code.** `lr:implementation "file.py#Name"` names a Python file in the folder of the `.ttl` that declares the proposer (the project's, or the pack's under `layers/`), and a name in it: a class is instantiated with no arguments, a function is used as it is.
- Exports carry no code (`.py` files are refused, as before), so code only arrives by the user putting it in the folder (a copy, a `git clone`).
- Code registered by a Python caller (`Engine(..., proposers=)`) still takes precedence, and needs no approval: the caller chose it.

**Approval, per project.** Declared code runs only once approved. The approval is stored in the user's trust file (`~/.loopingrules/trust.ttl` or `$LR_TRUST`, as for trusted templates, D10), scoped to the project's path, and pinned to the file's SHA-256: when the file changes, the engine asks again.
- It covers the file, not what the file imports: the approval says "I trust the code in this folder".
- Until approved, the proposer isn't consulted, and the UI and `lr check` say why ("needs approval").
- `lr run` asks at start (yes, no, always); `lr serve` shows an *Allow* button; `lr check` and `lr run --listen` use stored approvals, or `--trust-code` to approve and store them.

**The UI shows the proposers and the last tick's proposals:** each proposer's kind (built-in, query, code), status (ready, needs approval, no implementation), who was consulted, every proposal that reached the selection with its probability and what became of it (chosen, invalid and why, not checked), and the tick's errors (a failure, a missed deadline).

**Later: a WASM tier.** A pack's code compiled to WASM (C, Rust) could run without approval: no file, network or clock access unless granted, and fuel (counted instructions) gives deadlines that fail at the same point on every machine. With declared reads, the interface is already the one a module needs. Python compiled to WASM (Pyodide) is possible but slow to start.

## D38. Judges: derived triples, kept up to date by the engine

**Status:** implemented

*Built (2026-11-29).* The spreadsheet's other half. Operations change the world one tick at a time; nothing kept a value computed *from* the world up to date. Operation patterns can't aggregate (D23), and nothing retracted a derived value when what it was computed from changed. So "this folder has 12 `.txt` files" couldn't be said, or went stale.*

```turtle
ex:txtFiles a lr:Judge ; rdfs:label "txt files per folder" ;
  lr:query """CONSTRUCT { ?folder ex:txtFiles ?n }
              WHERE { SELECT ?folder (COUNT(?f) AS ?n)
                      WHERE { ?f ex:inFolder ?folder ; ex:extension "txt" } GROUP BY ?folder }""" .
```

**What a judge is.** A SPARQL `CONSTRUCT` over the current state (sheet, knowledge, and other judges' triples), with full SPARQL: aggregates, subqueries, `MINUS`, paths. Its result is the **derived** triples. Operations stay what they are, changes to the world; judges are views on it (the spreadsheet's value/formula split, in SPO).

**How the engine keeps them.**
- Derived triples live in their own graph, part of the view (`sheet + knowledge + derived`). They're never journaled or saved: they're computed on load, and after any change (`Engine.refresh`, called after each applied tick and by the API before it shows the sheet; the next tick still sees the change as its own, for D33's staleness, the triggers and the mirror).
- A judge runs again only if the change touched its read set (D33's `reads`) or its predicates. The difference in derived triples joins the tick's change, so operations, controllers and proposer triggers see a derived value change like any other change.
- **Order:** a judge that reads another's predicates runs after it. **No recursion:** a cycle, or a judge reading its own predicates, is refused at load (stratified, so no fixpoint; transitive closure can still be written with a property path).
- Template predicates must be constants (that's how the order is known), and templates make no blank nodes (derived nodes must stay the same nodes when recomputed).

**What may touch them (the user: no restrictions beyond that).**
- Operations and edits may write any predicate, derived or not: a triple can be both stated and derived, and the view shows it once. Deleting it removes only the sheet's copy, so deleting a triple that is *only* derived isn't an effect (an operation whose only effect it is changes nothing).
- The UI marks derived triples (`ƒ` and the judge's name) and offers no delete button for them.

**An invalid derived triple disappears; it never blocks.** After a recomputation, the derived triples a shape violation is due to are dropped, with the reason (`Engine.dropped_judges()`, the sheet's "ƒ n dropped" badge). A violation is due to a derived triple when its focus, path and value are that triple, or (no value, e.g. `sh:maxCount`) when the triple is a derived value at that focus and path; a triple also stated in the sheet or the knowledge is never the one dropped. When the state changes so that a dropped triple is valid again, it comes back. Since derived triples yield, checking a candidate ignores the violations they cause, and needs no recomputation (one SHACL call per tick for all judges, before; none per candidate).

**As built:**
- `judges.py`: loading, order, `faults` (which derived triples a violation is due to). `Engine._derive` runs the touched judges in order, then validates their changes once; drops; reruns those that read a dropped triple (rare).
- A judge's triples are validated only if a shape can see them: its predicates appear in the shapes, it makes types, or some shape isn't local (validated in full anyway).
- Judges run on the pyoxigraph mirror when it's in sync (aggregates are much faster there), else on rdflib. The mirror holds the derived triples too (`Mirror.sync_derived`).
- **Found on the way, a general fix:** incremental SHACL re-validated every node pointing to a changed node along an `sh:class` path, whatever the change. Only a change of that node's `rdf:type` can change a referrer's `sh:class` result, so the back-links are now followed only then. (A derived total on a folder had triggered validating all its 100 files.)
- `examples/folder-scan` (0.5.0) has `judges.ttl`: `.txt` files and lines per folder, with a shape. Its choices are unchanged, tick by tick (tested).

**Measured** (`survey_controllers.py folder`, 100 files): 7.6 ms/tick without judges; with the two: 19.3 ms at first, then 10.6 ms (one validation for all; validate only what a shape can see; the `sh:class` fix; queries on the mirror). The remaining cost is the two aggregates over all files on each tick that changes a file, and validating the folder's totals. Per-group incremental maintenance is a later step if a workload needs it.

## D39. Live authoring: build the model where the data is

**Status:** implemented

*Built (2026-11-29). The user agreed to 1 and 2, and decided that **packs are read-only** (6).* Operations, controllers, proposers, judges and shapes are triples, but today they can only be changed in the `.ttl` files, and `lr serve` must be restarted to see the change. A spreadsheet's power is the tight loop: write a formula, see its value. Here: write an operation, see what it matches.*

**1. Where you edit: in the sheet, as triples (recommended).**
- A **model** toggle (like *known*) shows the definitions' triples in the sheet, grouped by subject, marked with their file (`model.ttl`, or the pack). They're added, edited and deleted like any triple, with autocomplete from a built-in shape of the `lr:` vocabulary (an operation has `lr:where`, `lr:insert`...).
- A literal that holds SPARQL (`lr:where`, `lr:insert`, `lr:delete`, `lr:query`, `lr:ask`) opens a multi-line editor instead of the one-line cell.
- *Rejected:* a separate form per kind of definition. It would duplicate the sheet, and the mindset is SPO.

**2. Where an edit goes: into the file it came from, rewriting only that definition (recommended).**
- The engine finds the definition's statement in its file (a small Turtle statement splitter: strings, `"""` literals, comments and IRIs respected) and replaces just that span with the new triples, pretty-printed in the files' style. Everything else in the file (other definitions, comments between them, prefixes) is byte-for-byte unchanged. Comments *inside* the edited statement are lost; that's the price.
- A new definition is appended to the project's `model.ttl` (controllers to `controllers.ttl`, judges to `judges.ttl`, when those files exist).
- **Undo:** each model edit is journaled in `.lr/` with the statement's text before and after, so *Undo* restores it (text, not triples: the comments come back too).
- This changes "authored files are never rewritten by the engine" to "never rewritten except by an explicit model edit, and then only the edited statement".
- *Rejected:* keeping model edits only in the journal, over unchanged files. The files would silently differ from the running model, `git diff` would show nothing, and an edit in a text editor would conflict with them.

**3. Edits in your editor count too: the engine watches the files (recommended).** `lr serve` checks the project's and packs' `.ttl` modification times between ticks (a cheap poll) and reloads the model when one changes. Editing in VS Code and seeing the applications change in the UI is the same loop, for those who prefer text.

**4. Live preview while you type, before saving.** The multi-line editor sends the draft to `/api/preview`, which answers without changing anything:
- an operation's `lr:where` (or a whole draft operation): its applications against the current sheet, with their deltas, or the error (parse error, outside the D23 subset, `SERVICE`);
- a judge's `lr:query`: the triples it would derive;
- a controller's `lr:query`: the score it gives each current candidate;
- a shape: the violations it would report.

**5. Reloading.** A saved edit reloads the model between ticks, under the session lock: candidates, scores and the net are rebuilt, judges recomputed, the mirror kept (its knowledge is rebuilt if knowledge changed). A model that doesn't load (a conflict, a cycle, a bad query) isn't saved: the editor shows why, and the file keeps its last good text.

**6. Packs and app mode.**
- **Packs are read-only** (the user's decision): their definitions show in the model view, marked with the pack, with no delete and no editor. To change what a pack does, change the project.
- In app mode (`lr:directEdits false`, D25) model editing is off until unlocked, like the sheet.

**As built:**
- `authoring.py`: `statements` (the Turtle statement splitter), `render`/`rewrite` (one definition's statements replaced; rdflib's serializer for the block, prefix lines stripped), `ModelEditor` (edits grouped by definition, new definitions by type to `model.ttl`/`controllers.ttl`/`judges.ttl`, `@prefix` lines added when a definition uses a namespace its file doesn't declare, blank nodes an edit detaches removed, rollback when the model doesn't load, `.lr/model-history.jsonl` for undo, `check_files` for edits made elsewhere), `preview`.
- The project keeps one graph per authored file (`Project.files`), so blank nodes keep their identity between what the UI shows and what is edited; the model is their union.
- Checked on every example: each of the 440 definitions is found, and rewriting it unchanged gives back the same triples.
- API: `GET /api/model`, `POST /api/model/edit`, `/api/model/undo`, `/api/model/preview`; `lr serve` polls the files every second.
- UI: the sheet's **model** toggle; a definition's literal opens the editor with the live preview; undo of the last model edit in the model view (the sheet's Undo stays for the sheet).
- **Then, in D40:** autocomplete from shapes of the `lr:` vocabulary, and previews of a controller's scores and a shape's violations.

## D40. The query box and Turtle paste; the model view's vocabulary and previews

**Status:** implemented

*Built (2026-11-29).* The third of the agreed steps after D38 and D39: exploring and entering triples in bulk, in SPO terms.*

**The query box** (a third view, next to Sheet and Graph):
- Read-only SPARQL on the view: the sheet, the knowledge and the derived triples (D38), with the model's and the sheet's prefixes already declared. `SELECT` gives rows of terms (an IRI shows in the sheet on click), `CONSTRUCT`/`DESCRIBE` give triples, `ASK` gives true or false. The first 500 rows or triples are shown.
- Refused: updates (it's a query box), `SERVICE` and `FROM` (D18). No time limit: a query runs in the engine's lock, between ticks.
- The last 20 queries are kept in the browser.

**Turtle paste** (the *Paste…* button by the add row):
- Into the sheet: one journaled edit, so *Undo* reverts it whole. Blank nodes become minted names (`gen:`), as the journal needs. Checked as you type: what would be added, and the violations it would cause (shown, not refused, like any direct edit).
- Into the model (in the model view, D39): definitions, written to their files. A definition is added whole, since its type alone doesn't load (an operation needs `lr:where`): adding `ex:new a lr:Operation` in the model view opens the paste dialog with the smallest definition of that type that loads.
- App mode: needs unlocking, like any direct edit.

**D39's leftovers:**
- The model view's autocomplete comes from shapes of the `lr:` vocabulary (`LR_VOCAB_SHAPES`): an operation suggests `lr:where`, `lr:insert`, `lr:params`...; `lr:proposes` suggests operations. These shapes are never used to validate a model: loading checks definitions itself, with better messages.
- Previews: a controller's score on each current candidate (an operation controller: on each operation); a shape's violations in the current sheet. Editing a literal under a blank node (a guard's `lr:ask`, a shape's property) previews the whole definition it belongs to.

## D41. Validation can be switched off; the shapes are then checked on request

**Status:** implemented

*Built (2026-11-29).* The SHACL guard (D4) is on by default, but a model or a user may not want it on every step: the shapes may only describe data quality, or a run may need to pass through invalid states.*

**The switch:**
- **The model's default:** `lr:validate false` on the package (`package.ttl`), next to `lr:directEdits` (D25). Exports keep it.
- **A session's override:** `lr run`, `lr check` and `lr serve` take `--validate` / `--no-validate`; the UI has a *validate* checkbox in the sheet's header (`POST /api/validation`, `on: null` follows the model). The override survives model reloads (D39). `Engine.set_validation(on | None)`.

**When it's off:**
- Applications aren't validated: every match a guard (`lr:requires`) and the postconditions (`lr:ensures`) allow is valid. Guards, postconditions and protected knowledge (D28) still apply: they belong to operations, not to the shapes.
- Posts to `lr:in` and pasted triples aren't checked.
- Derived triples (D38) are kept as computed, never dropped.
- Violations are found only on request: *check now* in the UI (`POST /api/check`; the result holds until the sheet changes), and `lr run` and `lr check` at the end of a run. `lr check` fails on them as before.
- Each tick's journal entry carries `validated "false"`, so the history shows which steps ran unguarded.

**Turning it back on** is safe: only violations an application *adds* block it (D13), so a sheet that became invalid doesn't freeze; autopilot just stops making it worse. Derived triples are all checked again at that moment, and the invalid ones are dropped.

**Not done:** per-shape control (e.g. `sh:Warning` shapes never guarding). One switch for the whole project is enough for now.

**Measured** (`survey_controllers.py folder rubik`, the guard switched off): folder-scan, 100 files, 8.6 → 5.0 ms per tick; the Rubik solve 15.1 → 8.8 ms. Both runs take the same number of ticks as with validation on: in these examples the guard never refuses the chosen candidate.

## D42. A tool's output as Turtle

**Status:** implemented

*Built (2026-11-29).* D14 splits a tool's stdout into `lr:stdoutLine`s. That's right for one fact per line (arch-check), and painful for anything richer, such as the code facts and temporary ASTs of `code_manipulation.md`.*

**The convention:** a call declares `?call lr:stdoutFormat lr:Turtle` (the default is `lr:Lines`). On exit code 0, the shell tool parses stdout as Turtle and adds its triples to the sheet, with `?call lr:produced n`: the number of triples that were new, so operations can tell an empty answer from an unanswered call. stderr is still written as lines. With a non-zero exit code, nothing is parsed and stdout is kept as lines, for diagnosis.

**Parsing:**
- **Prefixes:** the model's and the sheet's prefixes are declared before the output, as for posts (D25), so short outputs stay short. The output's own `@prefix` lines redefine them.
- **Blank nodes become minted `gen:` names**, as for pastes (D40): the journal needs names.
- **Unlike a post, the output may describe existing IRIs.** A code tool states facts about entities (`py:` functions) that other operations also refer to.

**Refused:** the call becomes `lr:Failed`, the reason is added after the tool's own stderr lines, and nothing from the output is added, when the output:
- doesn't parse;
- uses `lr:` terms (a tool can't forge calls, statuses or messages; the same rule as posts);
- uses minted (`gen:`) names that aren't in the sheet: a tool may refer to a minted name it was given (a task's IRI, as a scope), never mint its own, which could collide with the engine's;
- has more than `ShellTool(max_triples=)` triples (100,000 by default);
- **adds violations of the shapes**, when validation is on (D41). It is checked as a paste is (`Engine.new_violations`, which the paste endpoint now also uses), because shapes guard every change, and a tool must not leave operations blocked by violations they didn't cause. This was the user's choice.

The call, its status and the added triples are one journaled `tool` transaction, which undo reverts. `PendingCall` carries the format (`format`, and `"format"` in `as_dict()`); the approval banner doesn't show it yet.

## D43. pyast: a Python function as triples, its body scoped to a task

**Status:** implemented

*Built (2026-11-29).* Step 2 of `code_manipulation.md`. `python -m loopingrules.tools.pyast <file> <qualname> --scope <task IRI> [--module <name>]` prints Turtle for a call with `lr:stdoutFormat lr:Turtle` (D42). It uses only the standard library's `ast`.*

**Two layers, two lifetimes:**
- **The code entity, not scoped.** `<urn:py:{module}.{qualname}>` is a `py:Function` with `py:module`, `py:qualname`, `py:name`, `py:inFile`, `py:line`, `py:inClass` (a `py:Class` with the same naming), and `py:param <...#name>` (a `py:Param` with `py:name`, `py:index`, and `py:kind` for `vararg`, `keywordOnly` and `kwarg`). The IRI is fixed by the code's own names, so every load lands on the same entity, and links to it (mappings, findings) stay valid across loads. The module defaults to the file's stem.
- **The body, scoped:** every node has `py:scope <task>` and `py:line`. A `py:Body` has `py:function` and `py:statement`s with `py:index`. Every triple's subject is either an entity or a scoped node, so the cleanup (`DELETE { ?n ?p ?o } WHERE { ?n py:scope ?task ; ?p ?o }`) leaves nothing dangling.

**Statements:** `py:Assign` (`py:target "x"`, `py:value`) for `x = e`, `x: T = e`, and `x op= e` (as `x = x op e`); `py:Return`. A docstring and `pass` are skipped.

**Expressions** use the `math:` vocabulary shared with business definitions: `math:op` `math:add|sub|mul|div|pow` with `math:left`/`math:right`, `math:neg` with `math:arg`, `math:const` for int and float literals. Code leaves: `py:Name` (`py:id`), `py:Attribute` (`py:attr`, `py:value`), `py:Call` (`py:func` as a dotted name, `py:arg [ py:index | py:keyword ; py:value ]`).

**Anything else** (`if`, loops, comparisons, subscripts, string constants, ...) is a `py:Unsupported` node with `py:kind` (the `ast` class name), in place of the statement or expression. Operations can then report "can't check this yet" instead of a wrong answer.

**Namespaces:** `py:` = `https://loopingrules.org/py#`, `math:` = `https://loopingrules.org/math#`, outside `lr:`, which D42 refuses from tools.

**D42 adjusted:** a tool may refer to a minted (`gen:`) name that is already in the sheet, because a task's IRI, used as the scope, is usually minted. It still may not make up minted names.

## D44. accrual-check: code checked against a business definition

**Status:** implemented

*Built (2026-11-29).* Step 3 of `code_manipulation.md`: `examples/accrual-check`, `tests/test_accrual_check.py`.*

**Definitions are formulas, not trees (the user's choice).** Knowledge may not contain blank nodes (D28), so the plan's `[ math:op … ]` tree in `knowledge.ttl` wouldn't load. Instead:

```turtle
acc:accrual a math:Definition ; math:formula "principal * rate * days / 360" ;
  math:uses acc:principal , acc:rate , acc:days .
acc:rate rdfs:label "rate" ; chk:codeName "annual_rate" .
```

Variables are named in the formula by their `rdfs:label`. Business people can read and write this. The code side is still a `math:` tree: operations write it out as text, with mapped leaves named after the variables, and `sympy_eq` compares the two. When a node-by-node diff is wanted, a tool can load the formula as a scoped tree, as `pyast` does for code.

**`sympy_eq`** (`python -m loopingrules.tools.sympy_eq <subject> <spec> <code>`) prints `<subject> math:equivalent true`, or `false` with `math:difference` (spec − code, simplified) and, when code ÷ spec is a constant, `math:ratio`. Formulas are parsed with `ast` and built into sympy here, with only `+ - * / **`, unary minus, numbers and names; they're never `eval`ed (sympy's own parser would). sympy is the `code` extra.

**pyast, amended (D43)**, so operations can do their part without property paths:
- every node inside a statement has `py:stmt` (its statement);
- `py:calls <helper>` on a call that resolves within the module (`self.m()` in a method, or a module function `f()`), and on the function entity;
- `py:field <urn:py:m.C.x>` on `self.x`: a `py:Field` entity (`py:name`, `py:inClass`), so a mapping survives the cleanup;
- `--site <call node>`: a helper loaded for one call site, so its parameters bind to that call's arguments (a method's `self` excepted).

**The operations** (19 of them; see the example's README): load, resolve names (an earlier assignment, a parameter, or a call's argument), inline calls, map by label or `chk:codeName` (an authored `chk:maps` wins), write out bottom-up, compare, report, clean up. Points worth keeping:
- **A leaf waits for the mapping:** it's written as `code_<name>` only when no variable of the definition can match it, so the order of operations doesn't change the answer.
- **Nothing is guessed:** `py:Unsupported` nodes, and calls that don't resolve in the module, make the result `chk:Unchecked` with a note naming the line. A tool that fails makes it `chk:Error`, with a finding.
- **Results:** `chk:result` (`Conforms`, `Differs`, `Unchecked`, `Error`), the comparison, `chk:codeFormula`, the mappings, the code entities and the messages stay. Every `py:scope` triple goes.
- No controllers: the tasks are independent, and every operation is guarded on its own state.

**The shell runs `python` as the engine's Python:** `subprocess_executor` puts `sys.executable`'s folder first on `PATH`, so `python -m loopingrules.tools…` works without activating a venv. It also decodes output as UTF-8 (with replacement); it used to use the locale's encoding.

**Measured:** 42 ticks; the sheet goes from 11 triples to a peak of 291 and ends at 125; the journal has 47 transactions and ~500 triple changes; the engine takes ~9 ms per tick. The five tool runs take ~4.6 s of 5.0, about 0.9 s each, which is mostly Python starting. Temporary ASTs are cheap at this size; process start-up is the cost to attack first, for example with a long-lived tool process (D7).

**Known limits:** recursion between helpers isn't detected (the tick limit stops it); a run that stops with nothing applicable and no result (a construct none of the operations handles and `pyast` doesn't mark) ends silently. The tests cover the cases known so far.


## D45. A package may start listening (2026-12-05)

**Status:** implemented

`lr:listen true` on the package: `lr serve` starts autopilot with *listen* on, so an application reacts to the user's edits without being told to. Stop still stops it. Tool calls need the same approval or trusted template as ever, but a command that matches a trusted template now runs on opening, with no click. `lr run` is unaffected (it has `--listen`).

With it, a convention for applications: **occasions**. Something happens because there is an occasion for it, and happening uses it up, so no operation is without a prerequisite (an always-applicable one is a candidate every controller must account for). The user creates an occasion by adding a triple: an empty subject in the add row is a new thing, and class suggestions show the shape's `sh:description`. See `train_planner.md`.

## D46. Commands know their project: `LR_PROJECT` (2026-12-05)

**Status:** implemented

Every shell command has `LR_PROJECT` set to the project's folder, so a project can ship a tool and call it as `python "$LR_PROJECT/trains.py"`. The folder commands run in is unchanged (where the engine was started), since `folder-scan` lists it. Exports still carry only `.ttl` files and the README, so such a tool doesn't travel yet.

## D47. An operation can ask the sheet to move to a thing: `lr:Focus` (2026-12-06)

**Status:** implemented

An operation inserts `?f a lr:Focus ; lr:focus ?thing ; lr:status lr:Pending` (and optionally `lr:text "why"`), for example to lead the user to the thing that needs an answer or more data. It is a convention, like a tool call, and **the UI is a tool for it**: the sheet selects `?thing` as if the user had moved there, scrolls to it, shows the reason, and reports back (`POST /api/focus`). The engine then sets the status to `lr:Done`, journaled as a `tool` entry (`Engine.focus_done`), not as a user edit. There is no acknowledgement step: the request is consumed by being carried out. It stays in the sheet as the record, as a finished tool call does; operations clear the done ones.

- **While the user is typing** (a field focused, a row being edited, a modal open) the jump waits until they stop.
- **Several pending requests:** the last one wins; all are reported done.
- **A filter that hides the thing is cleared.**
- A built-in shape (`lr:FocusShape`) requires one IRI `lr:focus` and a status of `lr:Pending` or `lr:Done`.

## D48. Help is an operation per type (2026-12-06)

**Status:** implemented

There is no generic help feature. A model writes an operation named `help` that keys on one of its types (`?trip a train:Trip`) and says what that type is and what is still open, as `lr:Say` messages. Select a thing, press `/`, and only the `help` of its type is offered. A generic help that reads the shapes was tried and dropped: operations see the sheet and the knowledge, not the definitions (D28), and the model knows its types best. `examples/train-trip` has one for `Trip` and one for `Station`. A `help` has no prerequisite, so it needs the model to rest (a no-op operation, D21) or autopilot would repeat it; models proposing their own rest is still open, with D35/D36.

*Amended by D49: `help` — like `train-trip`'s `list` and `show` — is **manual-only**: offered to the user, never a candidate for an agent. That is what keeps "support completeness" (D49) true over the agent-eligible operations.*

## D49. Agents: proposers generate, a net of rescorers chooses (2026-12-06)

> **Superseded (2026-12-29).** The proposer net was removed; the engine's moves are **action
> proposers** ([`domino.md`](../notes/domino.md)). Kept as the reasoning that led there.

**Status:** superseded (by the action-proposer engine)

*Design, not built. Amends D35, D36 and D48. The full picture, the learning story and the open questions are in [`agent_net.md`](../notes/agent_net.md); the driving example is `examples/train-trip` (`train_planner.md`).*

The proposer/controller model (D34–D37) is fixed into one shape:

- **Proposers generate; rescorers choose.** Proposers are the roots — the built-in proposer (D34/D36) is one — and never transform each other's proposals. Everything downstream is a **rescorer**: it may reweight, gate, sum or mix scores, but **never add, amend or drop a candidate by identity**. So the net is a DAG of score functions, and it stays pure data (D9): a rescorer is an `lr:Controller` at heart. `rubik-show`'s `show:pace` becomes a rescorer — it downvotes the solver's move while a turn is unshown, and the built-in's `show:wait` (D21) wins.
- **Arbitration completeness.** Given a complete support, rescorers alone are a complete arbitration mechanism: for any candidate in the support there is a scoring that ranks it first. Two preconditions are kept honest: the support is complete, and the scores are **expressible** in the rescorer's hypothesis language (the induction is Open; operation-level for v1).
- **Support is over agent-eligible operations; some are manual-only.** The built-in proposes every operation except the `lr:proposes`-owned (D35) and the **manual-only** ones — human affordances never offered to an agent: `help`, and `list`/`show` in `train-trip`. "Coverage" — every agent-eligible operation proposed by the built-in or by a registered proposer — is a load-time lint; the manual-only declaration's name is Open.
- **The net prunes by ordering, not truncation.** A soft layer may not drop candidates, since the winner could be below the cut; a cheap layer produces a global order the engine walks lazily (generalizing D34). Only **hard filters** drop: D4's SHACL guard is the validity filter, and policy **vetoes** join it as authored hard filters, parallel to the soft scores.
- **Agents run in the engine**, behind a runtime-agnostic contract (a read-only subgraph and proposals, as triples); WASM or ONNX are adapters, not the core.

Learning the rescorers from user activity traces — **frozen agents, a learned wrapper** — is a separate design in [`agent_net.md`](../notes/agent_net.md) §7–§9. Nothing but the shape is built.

## D50. Stepping mode: the net proposes, the human gates (2026-12-06)

> **Partly retired (2026-12-29).** Stepping ships (manual ticks); the *net* was removed — the engine's
> moves are action proposers ([`domino.md`](../notes/domino.md)).

**Status:** partly implemented (stepping ships; the net is retired)

*Design, not built (the UI has a step button, but not the gate or the log). Related to D10 and D25 — another gate beside tool approval; the mechanism is in [`agent_net.md`](../notes/agent_net.md) §9.*

Autopilot gets a third run mode: the engine computes the step the net proposes (`pick`/`decide`) and **does not apply it**; the user **approves** (the engine applies the net's pick) or **discards**.

- **It is the data-collection mechanism** for the learned rescorer (D49, [`agent_net.md`](../notes/agent_net.md) §7): the net drives, so the states are the policy's; the human labels them — the DAgger shape, and better than watching a human drive, which only visits the human's states.
- **On discard, the user just performs the operation** (the existing UX), and the net resumes at the new state. More practical than picking from a list; the true action is the label.
- **The discard is classified** against the recorded support: in the support but ranked below #1 → a ranking label; not in the support → a manual-only operation or a coverage gap, *not* a ranking label; several actions or an edit → the first is the label, the edit is a modelling signal. Without this, a discard would train the net on the manual-only operations.
- **Toggles:** *next-best* (re-propose down the ranking) and *uncertainty-only* (step only when the net is unsure; paired with a random floor, since that biases the data toward hard states). The mode and the uncertainty are recorded per step.
- **Cheap:** choosing and applying are already separate, so it is "autopilot with a confirmation gate" — the same shape as D10's tool approval. Headless as `lr:Approve`/`lr:Discard` on `lr:in`.
- **The record** goes to the durable activity log (`agent_net.md` §7), model-version pinned: the context, the full support, the net's report, the decision, the mode, the uncertainty.

## D51. The first learner: a synthetic recovery test (2026-12-06)

**Status:** implemented

*Built (the mechanism only; nothing shipped in the engine). Code: `engine/benchmarks/learn_recovery.py`. Design: [`agent_net.md`](../notes/agent_net.md) 13.*

The learning story of D49/D50 - capture, a first learner, a falsification - is tested before the human sessions, on a policy whose answer is known. `benchmarks/learn_recovery.py`:

- **A stand-in user** over `examples/train-trip`'s agent-eligible operations. `P_real`: among the `train:choose` candidates inside the trip's `budget`, the least `price + k*lateness + m*changes` (k=40, m=25); when none is in budget, `also allow a change` if changes are not allowed yet, else `raise the budget`. Two negative controls: `P_random` (uniform) and `P_hidden` (a deterministic pick keyed on a fact never written to the sheet).
- **Fitted as data.** Named SPARQL features - candidate level (`price`, `changes`, `late` vs `arriveBy`, `onTime` reliability, `inBudget`) and operation level (a systematic operation-indicator x state-condition expansion, so `P_real`'s branch is expressible without re-encoding it). The learner is a **conditional logit** (the engine's own softmax) fit in pure Python; the artifact is emitted as an `lr:OperationController` and an `lr:Controller` (D34's two levels) and loaded back, so the check is the engine's own `pick()`.
- **Decisions made on the way.** (1) The budget is a **hard filter**, authored as a large constant and not fit, so the candidate weights are fit among the in-budget trains alone and don't confound with `price` (the filters-vs-scores split of D49). (2) `P_real` is a **softmax sample**, not an exact argmin: a deterministic policy leaves the weights unidentifiable (every separating direction fits equally), and the noise is what makes "weights matching the known ones" a checkable statement. (3) The fit is the two levels the engine composes, so the op weights and the candidate weights are each identifiable on their own.
- **The check.** The controls sit at chance (about 1/|support|); `P_real`'s held-out choices are reproduced (agreement and engine replay at least 0.9) and the learned preference *direction* matches the known weights (cosine above 0.9, scale-free as softmax requires).
- **Still open** (unchanged): reconstruction from the log alone (D52, now built) and the human falsification.

## D52. The context is rebuildable from the log (2026-12-06)

**Status:** implemented

*built. Code: `Project.sheet_at`, `activity.reconstruct`; tests: `test_activity.py`, `test_journal.py`; the dry run is `benchmarks/learn_recovery.py --replay`.*

The learning story (D49/D51) claims the context is reconstructable from `(seed + journal + recorded tool results + model version)` because the engine is a deterministic replay. This makes it real:

- **`Project.sheet_at(tx)`** rebuilds the sheet from the seed or a snapshot plus the journal up to `tx`, never the live sheet. A snapshot newer than `tx` is ignored (replay from the seed).
- **`activity.reconstruct(project, record)`** returns that graph and **verifies it against the record's `state` fingerprint**, refusing a reset journal (D17) or an edited model (the record's features no longer apply). So one durable record is enough to recreate the context the learner needs.
- **The dry run** (`benchmarks/learn_recovery.py --replay`) is the no-human rehearsal: it drives the engine and writes real records, then rebuilds every context from the journal, recomputes the features from the log, and fits -- the same recovery as the in-memory synthetic test, plus a real tool search.
- **A bug found on the way:** `snapshot()` wrote Turtle through text mode, so on Windows a newline inside a multi-line literal became CRLF and the literal was corrupted on the next load. Fixed to write bytes with LF (the same Windows gotcha the handoff already lists).

The remaining gap before the human sessions is small: the dry run uses scripted stand-ins; nothing here has met a real person.

## D53. A common vocabulary as a library pack: a recipe as data (2026-12-07)

**Status:** partly implemented (first slice)

*first slice built. `examples/train-recipes` (with its `layers/core` library pack), `tests/test_train_recipes.py`; the example joins the D23 and D34 sweeps. Design: [`patterns.md`](../notes/patterns.md) §4, [`slm.md`](../notes/slm.md) §3.*

The train trip is recast so the reusable moves are **not train's**. A **library pack, `core`** (D31), carries the common vocabulary; the project adds only nouns (`train:Trip`, `train:Train`, `train:Station`, and the timetable tool).

- **`cr:ask` / `cr:close`** — a question is data (`?class cr:asks ?q` ; `?q cr:property ?p ; cr:text "…"`). The mechanism opens one for every missing value and closes it when the value is filled. The project writes no operation for asking.
- **`cr:select`** — a **recipe as data**: `?sel a cr:Selection ; cr:about ?subjectClass ; cr:option ?optionClass ; cr:of ?link ; cr:order ?key`. It picks the least `?key` option of the subject and writes `?subject cr:selected ?option` and `?subject cr:resolved ?sel`; the project turns "selected" into what it means (`train:adoptSelection` sets `train:chosen`). `cr:via ?look` (optional) ties it to a lookup, so only **current** options count (those matching the subject on the lookup's `cr:needs`): a re-search re-resolves on the new results.
- **`cr:askElicit` / `cr:answerElicit`** — a reason from another domain (the `travel-reasons` pack) implies a preference; the **mapping is data** (`train:byAppointment cr:when train:reason ; cr:match pur:Appointment ; cr:preference train:riskAversion ; cr:value "high"`). The mechanism asks (records the subgoal) and answers (writes the preference), so the ask/answer is data — the D49 *elicit the why*.
- **The lookup** — a tool call splits into gating, the command, and staleness. Only the command (the tool boundary, `patterns.md` §3.1) is arity-bound and stays the project's; the rest is arity-free via variable predicates and moves to core: **`cr:request`** marks a thing ready for its lookup (the occasion holds and every declared `cr:needs` is present), and **`cr:stale`** discards results whose recorded inputs no longer match the thing (a chosen result is kept — the shape blocks it). The project declares the lookup (`train:searchTrain a cr:Lookup …`) and keeps its call.
- So *"take the first train by departure"* is a **triple** — `train:firstTrain a cr:Selection …` — not an operation.

No engine change (a library pack, D31). The example is lint-free; the recipe chooses the earliest train; a reason elicits a preference; and stale results are discarded.

**A first slice, not the design.** The built `cr:ask`/`close`/`select`/`askElicit`/`answerElicit`/`request`/`stale` are direct generic operations; the fuller design — a recipe as a program interpreted by a fixed request/answer machine ([`patterns.md`](../notes/patterns.md) §4) — and the learned consolidation of recipes into rules ([`slm.md`](../notes/slm.md) §3) are not built. *(Update 2026-12-09: the program interpreter is built, additively, as `examples/train-recipes/layers/core/program.ttl` — the PC is a `req:Request`, with **sequence**, the **subgoal** `cr:Call` (a reentrant child run, [`orchestration.md`](../notes/orchestration.md) §8), and **roles** built: the recipe `cr:pickBest` is domain-free over `rc:` roles, a `cr:RecipeUse` binds them (`?use rc:option train:Train`), and the interpreter resolves each through the run's use — a second use drives it over another domain unchanged. **Branch** is built too (`cr:Branch`: a role-bound condition, then/else, tested over a controlled domain); **`repeat`/`until`** (which need the loop-breaker) remain.)* Open: the lookup supports the common command shape only — a project with an unusual one writes its own call; and a re-search re-resolves the recipe but leaves the stale results in the sheet unless **tidy up automatically** is on.

## D54. Judges are a policy, not a default: views vs acquisitions, demand-driven (2026-12-12)

**Status:** proposed

*Design, not built (2026-12-12). Design: [`judges.md`](../notes/judges.md). Extends D38; an engine change like D33 when built.*

A pull can replace any judge — a pull *is* a judge with the trigger and the retraction written by hand — so the real choice is **automatic vs manual maintenance**, not derive vs materialize. We keep judges: they are the one mechanism for **current consequences without truth maintenance** (a derived triple is correct by recomputation, so nothing must be retracted), and they are **acyclic by construction**, where a tower of pulls is a workflow that needs the loop-breaker.

The concern that a derived layer **compounds** (view size, recompute-on-touch, towers, silent disappearance) is answered by **bounding** it, not removing it:

- **Source by a test.** A judge is right only if the answer is a *pure*, *cheap*, *narrow-read*, *shallow* function of the state that should be *always current*; otherwise it is an **acquisition** and is **pulled** (an operation on an occasion, materialized, retracted explicitly). One line: a view answers from what you have; an acquisition obtains what is not there.
- **Maintenance becomes demand-driven.** Keep the declaration; compute a judge on **first read by a live consumer** (the union of the read sets of the operations, controllers, triggers and shapes in play — D33's `reads`, used one way up), cache it, invalidate it on a read-set change, and let its delta join the tick's change (D38's contract). An unread judge is never run, so compounding stops costing.
- **A budget, enforced.** A lint for a judge that reads `ALL` (a variable predicate, a path, a variable class) or whose chain is too deep; a demand report — who reads what, and a derived predicate no one demands is dead weight.

Applied: the review pack's `rev:missing`/`rev:excess`/`rev:overBudget`/`rev:noRedundancy`/`rev:highFanOut` stay *views* (now demand-driven); "what fails under load", when the load is *measured*, is an *acquisition* — a request answered by a tool (D42), written as a materialized observation. The **observation shape is the interface**, so a premise can move derived ↔ pulled as a source swap with no reader change (`slm.md` §2's "declared → sensed"; `code_manipulation.md`'s "materialized on demand, not judges, too heavy").

## D55. A hard constraint is a *dimension*: constraints as data, waived per dimension (2026-12-12)

**Status:** implemented

*Built (2026-12-12). Design: this entry; applied in `examples/architect` (the base `select`/`waive`/`resolve` and a second dimension, `ar:license`). Related: D28 (knowledge), D33 (read sets), D34 (two-level scoring), D38 (judges), D54 (views vs acquisitions), [`patterns.md`](../notes/patterns.md) §1/§6, [`expert_cooperation.md`](../notes/expert_cooperation.md) §8.*

A **dimension** is a declared hard constraint a design states a value on and a component declares its own value on the same predicate (`ar:hosting` in OnPrem/Cloud/Any; `ar:license` in OpenSource/Commercial/Any). Compatibility is the **join over every dimension** (`?d ?dim ?wanted . ?dim a ar:Dimension . ?c ?dim ?have . FILTER(mismatch)`), and the operations name no dimension — only `?dim` — so:

- **adding a dimension is knowledge**, not code: one `a ar:Dimension` line, its values, each component's value, and (optionally) one shape clause and one `rev:Lens`. The selection, repair, waive and default operations do not change. A hand-written designer edits every decision that names a dimension (the M+N bet, [`expert_cooperation.md`](../notes/expert_cooperation.md) §8).
- **a waiver is scoped to the dimension it relaxes.** `ar:waive` writes an `ar:Waiver` naming the capability **and** the dimension (`?d ar:waived ?w ; ?w ar:waives ?cap ; ar:dimension ?dim`), and `select`/`resolve` ignore a dimension only where it is waived for that capability. Relaxing hosting must **not** silently relax licensing — the interaction a single `ar:waived ?cap` flag could not express (two dimensions on one capability take two waivers).

Two honest costs, both kept visible:

- **Genericity costs the read set (D33).** The variable `?dim` makes the selection operations read `ALL`, so they are re-matched every tick rather than pruned when irrelevant. For a small catalog that is free; the alternative — a per-dimension clause — keeps constant predicates but re-introduces the fork (edit every decision). The fix is **D57**: a predicate bounded by a declared class (`?dim a ar:Dimension`) has a *finite* read set, so the generic operations need not read `ALL` (and the "factor it into a judge" path is blocked regardless — D38 forbids variable predicates in judges).
- **A dimension is not entirely free.** It adds a matching dimension ([`patterns.md`](../notes/patterns.md) §6 ceiling 2), so its values must be stated or it is silently unconstrained; and a per-dimension *repair* is where the design work lives (the waiver had to become generic and scoped, not one `waive` per dimension).

Applied: `examples/architect` gains `ar:license` (a second dimension) with **no operation, controller or judge touched** — `select`, `resolve`, `waive` and `defaultDimension` are generic; `defaultHosting` generalized to `defaultDimension`. `test_architect.py` gains four tests (a second dimension is knowledge-only; a waiver relaxes only its own dimension; a licence-only mismatch waives only the licence; the generic filter's read set is `ALL`, the honest cost). 474 tests green.

## D56. A hub: a shared vocabulary pack other packs bind to (2026-12-12)

**Status:** partly implemented (first slice)

*First slice built (`examples/hub`, `examples/architect/layers/hub`, `engine/tests/test_hub.py`). Design: [`hubs.md`](../notes/hubs.md). Related: D28 (knowledge/definitions), D31/D53 (library packs; roles via `cr:RecipeUse`), D55 (dimensions), [`patterns.md`](../notes/patterns.md) §2/§5/§6, [`grounding.md`](../notes/grounding.md) §5, [`agent_net.md`](../notes/agent_net.md) §6.*

A shared concept — a **budget**, a **cost**, a **deadline** — belongs to no domain; left in each, every rule that uses it is written per domain. A **hub** is a **library pack** of **roles** (`hub:budget a hub:Role`) and **rules** that name only roles; a domain **binds** a role to its own predicate, in knowledge (`ar:Design hub:budget ar:budget ; hub:cost ar:totalCost`), and the same rule runs unchanged. It is `cr:RecipeUse` (D53) one level down — a role is a predicate whose object is the domain's term — for a single rule and shared **attributes**, not a recipe and verbs. A hub is the **shared sub-path** of [`agent_net.md`](../notes/agent_net.md) §6 and an articulation point of [`vocabulary.md`](../notes/vocabulary.md) §6: a highway.

- **The rule names no domain word** — the adaptive half. `nl.py` already resolves a surface form against the available lexicon; a rule resolves a **role** against the available **binding**. The same move, two duals: runtime/lexical (input) and load/structural (rules).
- **The walls.** *Extract, don't invent* (bind a role only when a second domain needs it, [`grounding.md`](../notes/grounding.md) §5); *share the word, never the value* ([`grounding.md`](../notes/grounding.md) §2/§5); **the road must have the same shape** — a role binds a predicate, but the rule also fixes the **join shape**, so `hub:overBudget` fits architect but not purchase, whose cost is on another node; a class bound twice to one role is a **lint**; and role resolution is a variable-predicate join, so the rule reads `ALL` (D33) — D55's cost again, fixed by **D57** (the role's universe is declared, so the read set is finite and the rule stays generic and pruned).
- **Built:** `examples/hub` (`hub:budget`, `hub:cost`, `hub:overBudget`), installed as `examples/architect/layers/hub`; architect's own over-budget operation is removed (the hub provides it, one knowledge line binds the roles). `test_hub.py` drives the byte-identical pack over a **second synthetic domain** with only a binding line changed, and checks the rule text carries no domain word.
- **Next:** purchase's **bridge** (a judge putting the chosen quote's total on the request — the shape wall paid), the **role-aware lexicon** (`nl.py` follows the binding, so a hub word surfaces a slot in every domain), and the **`paired_twin`** so "one rule, many domains" is measured.

## D57. A variable predicate bounded by a declared class has a finite read set (2026-12-12)

**Status:** implemented (2026-12-27)

*Design, not built. Design: [`readsets.md`](../notes/readsets.md). Extends D33 (read sets); explains the cost D55/D56 paid. Related: D38 (judges forbid variable predicates), D23 (the pattern subset and its lint), D3 (sugar over SPARQL), [`patterns.md`](../notes/patterns.md) §6/§7, [`vocabulary.md`](../notes/vocabulary.md) §6.*

D33's read set returns `ALL` for a **variable predicate**, so a generic rule — `?d ?dim ?wanted` for dimensions (D55), `?x ?role ?value` for hub roles (D56) — is re-matched every tick. The finding: **this is the analysis, not the language.** `?p` is unbounded because **RDF is schemaless**; SPARQL is only where an unbounded name *appears*. Our dynamic names are in fact **bounded**: `?dim a ar:Dimension`, or `?role` the object of an immutable `hub:budget`, with the members in **knowledge** (immutable, D28). So the universe is finite at load, and the read set is a small set of keys:

> `?x ?p ?o` bounded by `?p a C` reads `{ (rdf:type, C) } ∪ { p | (p, rdf:type, C) ∈ knowledge }`.

It is **sound**: a change that adds/removes a member touches `(rdf:type, C)` (in the set → re-match); a change to a member's value touches that member's predicate (in the set); any other predicate is genuinely irrelevant.

- **It keeps D33's shape** (predicate keys, not `ALL`), keeps the generic rules *generic* **and** pruned, and keeps a new dimension/role knowledge-only.
- **A different language does not help** except by *closing the universe* — Datalog/SQL by a schema, Rete/DBSP by plan order — which is the same effect by another route. The improvement is **sugar/analysis over SPARQL, not a new engine** (D3), and it is a step D23's incremental matching anticipates.
- **It corrects D55/D56's "middle path."** Factoring the coupling into a judge of `ar:compatible` **cannot** be generic: D38 forbids variable predicates in judges, so the judge would enumerate dimensions by hand. The operation-level domain-aware read set is strictly better.
- **The residual, and a lint:** a genuinely open `?s ?p ?o` (a delete-by-name, `cr:close`) still reads `ALL`, correctly. The guidance is not *never a variable predicate* but **bound the universe** — a lint for a variable predicate not bounded by a declared class.
- **First slice:** `readsets.py` resolves the universe at load (`reads(query, universe)`); the tests that today assert `ALL` for `ar:select`/`hub:overBudget` (D55/D56) flip to the small set; the D33 equivalence test (`pick()` with reuse == without) still holds on every example.
- **Built (2026-12-27):** `reads(query, universe)` with the universe the **knowledge** graph; bounds by class membership, by binding, by **chaining** (a role resolved through a use) and by a **finite path**; `unbounded_names`/`lint_unbounded` (scoped to the project's own operations; a delete by name is exempt). `ar:select` and `hub:overBudget` now read their small sets, the recipe interpreter is bounded too, `test_reuse` and the whole suite are green. Result + residual: [`readsets.md`](../notes/readsets.md) §10.

## D58. Memory: a ring of recent changes, kept current from the journal

**Status:** implemented

*Built (2026-12-29). Code: `engine/loopingrules/memory.py`, `Engine._sync_memory`; the mirror holds it (`Mirror.sync_memory`); tests: `test_memory.py`; bench: `bench_memory.py --check`. First of the two pieces agreed with the user (`orchestration.md` §5's *memory*, `agent_net.md` §7's durable memory).*

A judge is a *pure function of the current state* (D38), so it cannot say what *just happened*. Most decisions want that anyway — "the last change was a commit", "this state repeats" (the loop-breaker, [`orchestration.md`](../notes/orchestration.md) §5) — and the journal already records every change. **Memory** materializes the last handful of journal transactions as triples in the view, so judges, action proposers and operations can *read* them, and nothing new has to be invented for the read: it is ordinary SPO.

- **It is a projection of the journal, not state.** It is rebuilt from `project.journal` (the tick, edit, tool, ack and undo transactions), never journaled, and it lives beside the knowledge and the derived triples as a **read-only part of `Engine.view`** — not in the sheet. Putting it in the sheet would journal the memory itself (the journal grows with it), make `undo` revert memory writes, and corrupt replay; as a projection it is correct under undo and replay by construction (D52), and the observer rule holds.
- **A circular buffer.** A fixed pool of `lr:size` slots, reused as it wraps, with a cursor (`lr:memory lr:head`) pointing at the newest. A slot holds `lr:seq` (the journal position: monotone, so readers can order and age slots), `lr:index` (its position in the ring), `lr:kind` (`lr:Added` / `lr:Removed` / `lr:Modified` / `lr:Changed`), the transaction's own `lr:source`/`lr:label`, `lr:about` (the subjects touched) and the changed triples restated with **RDF's own reification** (`rdf:Statement` / `rdf:subject` / `rdf:predicate` / `rdf:object`) under `lr:added` / `lr:removed`. So a **removed** triple survives in its slot — the *backup* the board no longer holds.
- **Off unless declared.** A model turns it on in knowledge: `lr:memory a lr:Memory ; lr:size 64`. Undeclared, the engine produces nothing and the view is byte-for-byte what it was — every existing model is unchanged (the discipline of D38's migrations). Default size 32.
- **Kept current incrementally.** The engine updates only the new transactions and the slot each evicts (`_sync_memory`), so the cost is what changed, not the ring's size; and it **syncs the mirror** (`Mirror.sync_memory`), because a rule's `lr:where` is matched there (D30). A memory change joins the tick's change, so a rule that reads `mem:` is woken like any other reader.
- **The `Union` was flattened.** Adding a fourth layer to the view exposed a cost: the nested two-graph union made `len()` and every lookup walk the chain. `store.Union` now takes any number of graphs (`Union(sheet, knowledge, derived, memory)`), which also cut the per-tick overhead of the ring from ~0.2 ms *per slot* to ~3 ms flat.
- **Measured** (`bench_memory.py --check`; a 200-item run, memory off → on): the run is **identical** (ticks and sheet), a judge reads the change, the ring stays bounded, and the overhead is **~3 ms/tick, flat in `lr:size`** (16 / 64 / 256).
- **Read beside the UI.** Memory triples are marked in `/api/sheet` and shown with a "memory" toggle in the sheet (like knowledge, D28), read-only.
- **Next:** the **loop-breaker** is the natural first reader — a recurrence of *state*, not of operation, is a computation awkward in SPARQL (canonicalize minted `gen:` names, compare states) and is exactly the *algorithm judge* of the second agreed piece ([`algorithm_tools.md`](../notes/algorithm_tools.md)): the memory is the data, the algorithm is the compute. The request ladder's count (`orchestration.md` §5) reads the same ring.

## D59. Algorithm judges: a judge whose query is code

**Status:** implemented

*Built (2026-12-29). Code: `engine/loopingrules/code.py` (load + hash), `judges.py` (loading), `Engine._algorithm`/`_load_algorithms`/`trust_algorithms`, `trust.py` (approval), `lint.py`; tests: `test_algorithms.py`; bench: `bench_algorithms.py --check`. Second of the two pieces agreed with the user; the contract is [`algorithm_tools.md`](../notes/algorithm_tools.md) §2 and the decisions are its §9. The first reader is meant to be the loop-breaker over the memory (D58).*

A judge is a pure function of the state (D38). For a **traversal, a fixpoint, a matching, a betweenness** that function is awkward or impossible to write as one SPARQL CONSTRUCT. An **algorithm judge** is the same role with *code instead of a query*:

```turtle
ex:reach a lr:Judge ; rdfs:label "reachable" ;
  lr:algorithm "graph.py#reachable" ;    # a function in the folder of the .ttl
  lr:reads  [ lr:predicate ex:link ] ;   # the slice it may see
  lr:derives ex:reachable .              # the predicates it writes
```

The engine gives the function the **declared slice as a set of triples** and takes back a **set of triples** — no string is parsed and no query runs for it. Its facts join the **derived** layer and are kept current exactly like a CONSTRUCT judge's (D33's read sets; a judge that reads another's predicates runs after it; a cycle is refused), because the declared `lr:derives` gives the predicates the order and the staleness need.

The load-bearing choices:

- **The effect is bounded, not the content — no shape check.** This is the user's call. An algorithm may build through facts no shape would accept; **its output is kept as it is** (contrast D38, where a CONSTRUCT judge's invalid triple is dropped). The engine still bounds the *effect*: the facts go to the derived layer, never the sheet, and never the journal; a run's bad output yields nothing rather than breaking the tick.
- **The output is a set of triples, well-formed.** Real three-part facts; **no blank nodes** (they would not stay the same node across recomputation, so a reader would see churn); and only the predicates the judge declared (`lr:derives`) — anything else is refused, so the declaration stays honest. This is D42's spirit without D42's parsing; a `lr:query` and an `lr:algorithm` on one judge is a load error.
- **Approved per project, hash-pinned.** The code is the author's own — exports carry no `.py`, so it arrives only by a copy or a clone — and it runs only once the user approves the file's **bytes** (`trust.TrustStore`, user-level, scoped to the project). Change the file and the approval is withdrawn. `lr run`/`lr check --trust-code` approve and store; `lr check` without it reports the run **incomplete** rather than running a model dishonestly. **This is not a sandbox:** it isolates the *effect*, not the *compute*.
- **The substrate is deferred.** Python in-process is the reference. The dreamed substrate is our **own declarative language** — pure data, checkable at load (D23's posture) and fast (it can compile to the mirror), which fits D9 better than WASM; WASM stays the option for general/imperative code, behind the same loader seam ([`algorithm_tools.md`](../notes/algorithm_tools.md) §9).

**Measured** (`bench_algorithms.py --check`): over a chain of 60 nodes it derives the **full closure (1830 facts) in one evaluation**, where a tick-per-step SPARQL fixpoint would take ~60 ticks; it is **inert until approved**, **not shape-checked** (a shape forbidding the predicate does not drop the facts), and **deterministic** across loads.

**Not yet:** algorithm **controllers** (a code-computed *score* on an action proposer) - facts first (the agreement); the **loop-breaker**; and a UI surface for approving code (the engine method and `--trust-code` are the first cut).

## D60. Translations: discover offline, apply at runtime

**Status:** confirmed (2026-12-30). Both runtime tiers are built - the compiled lookup and the bounded walk.

A tick **never composes a *new* translation**. It **applies** the translations it already has - the authored `lr:Translation`s plus the **compiled** macros - and nothing more. **Discovery** (the *multiround*: promote a found chain to an atomic translation, verify it, search again) is an **offline build step**, alongside the compile: run on the traces, **demand-driven**, verified against its expansion (the differential test), and **pinned to the model version** (D52).

At runtime the tick moves in three tiers, and only the third is forbidden:

| runtime move | what it does | verdict |
|---|---|---|
| **lookup** | apply one **compiled macro** (a hot pair) | best -- cheapest |
| **bounded walk** | apply up to N **already-enabled** translations (the search) | the fallback |
| **promotion** | compose a *new* atomic translation | **offline only** |

Why: **determinism/replay** (D52) - a tick that promoted would grow the enabled set mid-run, so a replay could not reproduce it; **"the engine reads; it must not cause"** ([`policy_engine.md`](../notes/policy_engine.md) §1.19) - promoting writes a translation, an authoring act; **bounded tick cost** - the multiround composes the whole pair set (O(L²)); and the **review boundary** - a promoted macro is a new declared thing to ratify, not to grow silently. The honest outcome when neither a macro nor a walk reaches the shape is the **stall** (and the ask), never an invented reading.

**Built.** The **compiled lookup** (`engine/loopingrules/compile.py`): the engine composes the authored translations, up to the flat depth N, into direct **macros** - joined on a shared predicate, the intermediate produced (never read), only the **final** shape written, the cheapest composite per (input shape, output shape) pair, an authored direct edge beating a longer chain. Only the **conjunctive, BGP-only** subset is composed (a subset of F0); anything else (a FILTER, UNION, path, aggregate) is **refused**, never guessed. Each macro is **verified against its chain** on a sample (the differential test; a wrong macro is dropped). Off unless the model asks (`lr:translations lr:macros true`), so every existing model is unchanged; `Engine.macros` is the table. At a stall the tick moves in the three tiers: the **lookup** (one hop per macro), then the **bounded walk** (the greedy depth-N read), then the **search**. The **bounded walk** - a stalled `Engine.decide_actions` searches the enabled readings and applies **one** winning action, recording the chain (`bab8a57`). **Probes:** `bench_translation_compile.py` now drives the engine's own compile; `bench_search_rounds.py` (the multiround, geometric reach `R**k`). **Notes:** [`translations.md`](../notes/translations.md) §6/§9, [`interpretations.md`](../notes/interpretations.md) §5.

## D61. One vocabulary: a single node kind, one relation

**Status:** proposed (2026-12-30). The `vocab:refines` **compile is built** (the first slice); the two-relation taxonomy is not yet retired.

Every concept - a class-like node and a token/predicate alike - is a single node kind, `a vocab:Vocabulary`; there is no "class vocabulary" beside a "token vocabulary", and **usage is position**, not kind. One relation refines them, `vocab:refines`, whose **entailment is position-determined**: a node used as a `rdf:type` object entails `?x a Super`, a node used in the predicate slot entails `?s Super ?o`. The compile emits one **constant-predicate** judge per (edge, side), so every read set stays **bounded** (D57) and the side the position does not use is inert. It is the same move the design already walks - *facet = feature = port = signature* ([`waists.md`](../notes/waists.md) §3), *word → term* and *role → predicate* are one resolve-late move ([`hubs.md`](../notes/hubs.md) §1), a type is a coordinate ([`matching.md`](../notes/matching.md) §3) - taken one step further: the class/property split is itself a carve ([`reuse.md`](../notes/reuse.md) §7).

**Probed** (`bench_shape_language.py` --check): a class-like and a token refinement are the **same** `swap` kind; a **closure over the declarations** finds the shape adaptation (the edit distance, *what we found*) and the engine confirms it on a **sample graph**, with no composite built. **Stressed** (`bench_shape_stress.py` --check): the closure over-accepts **exactly** the off-axis class (the sample rejects them), the compile stays bounded and roughly linear, a `refines` **cycle** is refused at load (D38), and a **punned** node gets both entailments. **Built (2026-12-30):** the engine compiles `vocab:refines` itself (`taxonomy.py`) — one **constant-predicate** judge per **side** per edge, the **ordered** derive chaining the edges (2N for N edges, no closure), a cycle or a self-loop refused at load (D38), a punned node getting both entailments, every read set bounded (D57), and a model with no `vocab:refines` compiling none. Both probes now **declare the relation and let the engine compile it** (`test_refines.py`). **Still open:** the older two-relation taxonomy (`rdfs:subClassOf`/`subPropertyOf`) is kept beside it, and the **matcher** does not yet read the refinement (the shape-surface on-ramp, §8 approach). **Notes:** [`shape_surface.md`](../notes/shape_surface.md) §5.
