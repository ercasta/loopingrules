# 🔁 LoopingRules

**A semantic spreadsheet. You describe the moves; the engine plays them.**

LoopingRules replaces rows and columns with **RDF triples** and replaces hand-written workflows with **operations**. You declare:
- what a valid world looks like,
- which moves are possible (operations),
- who proposes the next move, and which outcomes you prefer (proposers and controllers).

Then you either drive the computation one step at a time, or put it on **autopilot** and watch it loop until there's nothing left to do.

## Why you should keep reading

A workflow describes **one path**. Every new case needs a new script, and the meaning of the data gets lost in the glue code. LoopingRules turns this around: the state is a knowledge graph with explicit semantics, and the moves are small, local and reusable.

But that is the *pattern*. What I have not seen elsewhere is a **cycle**:

> **A person, in ordinary language, at run time, causes a *machine* to be assembled from a *description* — and the same engine then runs it.**

A prompt comes in; the first thing it meets is the **router**. It matches the words against the packs' **vocabulary** and the **machines already on the sheet**, and routes **by vocabulary and context** — to the **assembler** (a **description**, which builds or changes a machine) or to an **assembled machine** (a **command**, delivered to it). So the system works by **assembling a machine at run time**, and then **driving it**:

![The front door: a prompt meets the router, which routes by vocabulary and context — a description to the assembler (which builds or changes a machine), or a command to an assembled machine; so the system assembles a machine at run time and then delivers commands to it](doc/guide/assets/front-door.png)

Four things happen at once, and they are the thing to watch:

- **at run time** — the assembly happens while the system is live, not as a build step;
- **user-driven** — a person steers it, in ordinary words;
- **assembled from a description** — the parts are data; the system *lands* each requirement into a piece, it does not run code;
- **and then it runs** — the assembled machine is executed by the same engine, by the same tick.

Every *ingredient* here is old — production systems, blackboards, Petri nets, Datalog, utility AI, model-driven engineering, controlled natural language — but the neighbours each close only *some* of that cycle:

| | at run time | user-driven | a machine from a description | then runs |
|---|:--:|:--:|:--:|:--:|
| **LoopingRules** | ✓ | ✓ | ✓ | ✓ |
| an LLM prompt / agent | ✓ | ✓ | ~ hidden in the weights | ✓ |
| live programming (Lisp, Smalltalk, hot reload) | ✓ | ✓ | ✗ you write code | ✓ |
| self-adaptive systems (MAPE-K, OSGi) | ✓ | ✗ the system drives it | ~ the parts are code | ✓ |
| model-driven engineering / low-code | ✗ a build step | ~ | ✓ | ✓ |

The two closest are **LLMs** and **live programming**, and neither assembles a machine from a *description*; the systems that *do* (model-driven engineering, low-code) do it **offline**, as a build. And it is worth saying what this machine is **not**: it does not think ahead (when the design wants search, search is a *tool*), it does not rewrite itself (a person assembles and ratifies), and it does not guess (where it cannot proceed, it **asks**).

*(The [book](https://ercasta.github.io/loopingrules/) animates this diagram step by step, and [Part VIII](https://ercasta.github.io/loopingrules/part-8-machines-that-build-machines/) takes the cycle apart.)*

![LoopingRules web UI: the row of operations, the sheet, and the drawer open on the applications with their delta previews and scores](doc/guide/assets/ui.png)

*Above: the `folder-scan` example in mid-run, the sheet filtered to the folder. The **sheet** has the screen; the folder's totals (`ƒ`) are **derived**, kept up to date by the engine. Under the top bar, one row finds and applies **operations**, and shows what autopilot would do next. The drawer on the right is open on **Operations**: each application with its delta and its scores, autopilot's pick outlined.*

**Working with the sheet:**
- **Edit it directly.** Add triples in the row at the bottom, or paste Turtle. Double-click a cell (or press **✎**) to change a triple in place; **×** deletes it. Changing a name offers to rename that thing everywhere in the sheet. Every edit can be undone.
- **Apply operations** from the row under the top bar: type part of an operation's name or of a value, see what it would change, press Enter. You choose among the ways each operation matches the sheet; you don't type its arguments.
- **Say it in words.** Select a thing, then type a sentence in the **💬** row at the bottom (**w** jumps there): it becomes triples *about* the selected thing — checked against the shapes, shown for you to confirm, as one undoable edit. The **Graph** tab has the same row for the selected node. The vocabulary is the model's own: `rdfs:label`/`skos:altLabel` in the pack's `lexicon.ttl`, and what a thing accepts in `nl.ttl` (see [`examples/architect`](examples/architect)).
- **Open the drawer** from the tabs on the right: Messages, Operations, Controllers (and proposers), Activity, Trusted commands. It's resizable, and closed it leaves the sheet the full width.
- **Keys:** click a cell to select it, then **↑ ↓ ← →** and **Page Up / Down** move, **Enter** edits, **Delete** removes the triple, **Esc** clears. **/** goes to the operation row, narrowed to the operations on the selected thing; the row at the bottom takes the selected row's subject, so adding a property only needs its predicate and value (**n** jumps there); **w** goes to the **words** row.
- **Sending messages** to a model is an advanced feature, off until you turn it on in the **⚙** menu (models in app mode have it on). What a model says shows either way.

The example lists the files in a folder with `ls`, registers and classifies each one, and counts the lines of the `.txt` files with `wc`. There is no workflow script: it's 5 operations, a few SHACL shapes and 2 scoring queries.

> **New here?** Run `lr tutorial`. It's an interactive tutorial that is itself a LoopingRules model ([more below](#learn-by-doing-the-tutorial)).

---

## How it works

| Concept | What it is | Written in |
|---|---|---|
| **Sheet** | The current state: a set of triples. | RDF (Turtle) |
| **Model** | What a valid state is, plus the available operations. | SHACL + SPARQL |
| **Operation** | A precondition plus a delta, i.e. which triples it deletes and which it inserts. | SPARQL `WHERE` / `DELETE` / `INSERT` |
| **Application** | One concrete match of an operation against the sheet. | — |
| **Controller** | A query that **scores** an operation or an application, from the current state. | SPARQL `SELECT ?score` |
| **Proposer** | Something that **proposes** applications: the engine's own matching, a query, or code such as a solver. The engine checks every proposal. | SPARQL `CONSTRUCT`, or approved code |
| **Judge** | Triples **computed from the state** (counts, sums, anything SPARQL can say) and kept up to date by the engine, like a spreadsheet's formulas. | SPARQL `CONSTRUCT` |
| **Tool** | A way to act on the outside world: the sheet requests a call, the engine runs it, the result becomes triples. | RDF |

**Who decides what.** Operations say what *can* happen. Proposers say what *should* happen next: each proposes applications (an operation and its bindings), never effects. The engine is the only one that writes: it checks a proposal against the shapes, computes its effects and applies them. Controllers are preferences: they score operations and candidates.

```
               ┌ built-in proposer: operation controllers → match → controllers ┐
current sheet ─┼ query proposers (SPARQL CONSTRUCT)                              ├─ net ─► select ─► check ─► apply
               └ code proposers (solvers, planners, models)                      ┘
```

**One tick:**

1. 📣 **Propose.** The proposers whose triggers fire read the current sheet and propose. The engine's own matching is one of them, the **built-in proposer**: operation controllers rank the operations, the operations are matched in that order, and controllers rank each operation's candidates. Operations ranked below the winner are never matched.
2. 🕸️ **Combine.** Proposers form a net: a proposer can read other proposers' proposals and pass them on, change them, or hold them back. Only the proposals nobody reads reach the selection.
3. 🏁 **Select.** Operation controllers' preferences rank every proposal, whoever made it; then each proposal's probability.
4. 🛡️ **Check, in that order.** The engine computes a proposal's effects only when its turn comes. A proposal whose result breaks the SHACL shapes is skipped, and the next one's turn comes.
5. ▶️ **Apply.** In manual mode you choose; on autopilot the first valid proposal wins.
6. 🔧 **Tools.** Between ticks, the shell commands requested in the sheet are approved, run, and their output is written back as triples.

With no proposers declared, only the built-in proposes: a model needs nothing but operations and, if it wants, controllers.

Autopilot keeps going until no operation is applicable, until a **stop** wins, or until you stop it. A stop is just an operation with no effects; operation controllers score it like any other operation, and it has to strictly beat every operation that has something to do:

```turtle
ex:stop a lr:Operation ; rdfs:label "stop" ; lr:where "" .   # always available

ex:enoughIsEnough a lr:OperationController ;
  lr:query """SELECT (10 AS ?score) WHERE {
                GRAPH lr:action { lr:this lr:operation ex:stop }
                GRAPH lr:before { ?goal lr:reached true } }""" .
```

### An operation

```turtle
ex:classifyFile a lr:Operation ;
  rdfs:label "classify file" ;
  lr:where """
    ?file a ex:File ; ex:name ?name .
    FILTER(CONTAINS(?name, "."))
    FILTER NOT EXISTS { ?file ex:extension ?any }
    BIND(LCASE(REPLACE(?name, "^.*[.]", "")) AS ?ext)
  """ ;
  lr:insert "?file ex:extension ?ext ." .
```

Operations can also declare which variables identify an action, named guards, postconditions, and several ordered steps:

```turtle
ex:forgetFolder a lr:Operation ;
  lr:params "folder" ;                     # one application per folder, not per file
  lr:where  "?folder a ex:Folder ; ex:scanned true ." ;
  lr:requires [ rdfs:label "no scan in progress" ;
                lr:ask "FILTER NOT EXISTS { ?c ex:scanOf ?folder ; lr:status lr:Pending }" ] ;
  lr:steps (
    [ lr:where "?f ex:inFolder ?folder ; ?p ?o ." ; lr:delete "?f ?p ?o ." ]   # every file of the folder
    [ lr:delete "?folder ex:scanned true ." ]
  ) .
```

A blocked application is still listed, with the reason ("blocked by: no scan in progress"). Operation patterns use a subset of SPARQL (no subqueries, aggregates, `MINUS`, property paths or `GRAPH`), so that matching can become incremental later.

### Controllers: what to do, then which one

Controllers are how the built-in proposer chooses, and operation controllers also rank every proposal at the selection. Scoring has two steps. **Operation controllers** decide *what to do*: they score operations, from the situation. **Controllers** decide *which one*: they rank the candidates of the operation that won.

```turtle
# prefer finishing work over starting more shell calls
ex:preferFewPendingCalls a lr:OperationController ;
  lr:query """SELECT ?score WHERE {
                GRAPH lr:action { lr:this lr:operation ?op }
                VALUES (?op ?score) { (ex:scanFolder -1) (ex:countLines -1) } }""" .
```

An operation controller sees the sheet as it is now (its default graph, also `GRAPH lr:before`), and `GRAPH lr:action { lr:this lr:operation <op> }`. Its scores are kept from one tick to the next until what it reads changes.

A controller ranks one operation's candidates. It sees the sheet as it is now, and the candidate through `GRAPH lr:action { lr:this lr:operation <op> ; lr:binds [ lr:var "file" ; lr:value <node> ] }`. Controllers never see a candidate's effects: the engine computes effects only for the candidate it's about to check.

```turtle
# the planning pack: among the cases that apply, the one with the higher priority
pl:casePriority a lr:Controller ;
  lr:query """SELECT ?score WHERE {
                GRAPH lr:action { lr:this lr:operation pl:planCase ;
                                  lr:binds ?b . ?b lr:var "case" ; lr:value ?case }
                ?case pl:priority ?score }""" .
```

**In short:** decide between operations by the state, and within an operation by its parameters. A comparison between operations that depends on a candidate's details belongs in the operations' `lr:where`. `lr check` warns about controllers that can't tell an operation's candidates apart (they were meant as operation controllers).

### Proposers: when something else knows what to do

Matching every operation and scoring the candidates is the built-in proposer's way to choose. Sometimes something else knows better: a solver, a planner, a model. A **proposer** proposes applications among the operations the model declares, never effects, so it can't break the sheet's consistency: the engine checks every proposal like any application, and computes and applies its effects itself.

```turtle
rs:solver a lr:Proposer ; rdfs:label "solver" ;
  lr:proposes rs:move , rs:done ;     # only proposers propose these
  lr:trigger [ lr:subject rs:job ; lr:predicate rdf:type ; lr:object rs:Solving ; lr:on lr:state ] .
```

- **Triggers decide who's consulted.** A trigger is a triple pattern: `lr:on lr:change` fires when a tick's change touched it, and `lr:on lr:state` fires while it holds. Only consulted proposers compete.
- **A proposer is a query or code.** A query proposer is a SPARQL `CONSTRUCT` of `lr:Proposal`s, so it's pure data. A code proposer names a Python file next to its `.ttl` (`lr:implementation "proposer.py#Solver"`), and is given only the triples it declares it reads (`lr:reads`), never the store.
- **Code runs only once you approve it.** Approvals are yours, not the project's: they're stored per project in your trust file and pinned to the file's hash, so a changed file asks again. `lr run` asks at start, `lr serve` shows an *Allow* button, and `lr check` reports unapproved code as incomplete (or runs it with `--trust-code`). Exports never carry code.
- **Proposers form a net.** A proposer can read others' proposals (`lr:input`, including `lr:builtinProposer`, the engine's own matching), and its output replaces theirs. Only proposals nobody reads reach the selection, where the operation controllers still apply.
- **Example:** `examples/rubik-solver` solves the cube with code that proposes one move per tick. `rubik-show`'s query proposer reads the solver's moves and holds each back until the viewer has shown the last one.

![The Proposers panel: the solver's code, approved, and the last tick's proposal it won with](doc/guide/assets/ui-proposers.png)

*The Rubik cube with the solver pack, mid-solve. The **Proposers** panel shows the solver's code, approved for this project, and the last tick: who was consulted, and each proposal that reached the selection with its probability and fate.*

### Judges: values that follow the state

Operations change the world; a **judge** says what follows from it. It's a SPARQL `CONSTRUCT`, aggregates included, and the engine keeps its triples up to date as the sheet changes:

```turtle
ex:txtFiles a lr:Judge ; rdfs:label "txt files per folder" ;
  lr:query """CONSTRUCT { ?folder ex:txtFiles ?n }
              WHERE { SELECT ?folder (COUNT(?f) AS ?n)
                      WHERE { ?f ex:inFolder ?folder ; ex:extension "txt" } GROUP BY ?folder }""" .
```

- **Derived triples are part of what everything reads:** operations, controllers, proposers and shapes see them like any triple. They're never saved: they're recomputed from the state, only when what they read changes.
- **They follow the state, nothing else.** A judge may read another's triples (they run in order), but not its own, even through others.
- **A derived triple that breaks a shape simply disappears,** with the reason shown, and comes back when it's valid again. It never blocks an operation.
- **No ownership:** an operation may state a triple a judge also makes. Deleting it removes the stated copy; the derived one stays while the judge makes it.
- **A judge is for a *view*** — a cheap, pure consequence you want always current. Something *acquired* (a tool's measurement, a person's judgement, an expensive comparison) belongs in an operation on an occasion, materialized on the sheet. See [`judges.md`](doc/notes/judges.md) (D54).

`examples/folder-scan` derives the number of `.txt` files and the total lines per folder.

### Live authoring: the model is triples too

Tick **model** in the sheet and it shows the model's own triples: operations, controllers, proposers, judges and shapes, each marked with its file. Edit them like any triple. A SPARQL literal (`lr:where`, `lr:query`...) opens an editor that shows, as you type, what the draft would do on the current sheet: the applications an operation would have, the triples a judge would make.

![Editing an operation's lr:where: the live preview shows the application it has right now](doc/guide/assets/ui-authoring.png)

- **An edit goes back into the file it came from.** Only that definition's statement is rewritten; the rest of the file, comments included, stays as it was. A model that doesn't load isn't saved, and the last model edit can be undone.
- **Edits made in your text editor count too:** `lr serve` reloads the model when a file changes.
- **Packs are read-only:** to change what a pack does, change the project.

### Ask the sheet: the query box, and Turtle paste

The **Query** view runs read-only SPARQL on everything the engine reads: the sheet, the knowledge and the derived triples, with the model's prefixes already declared. `SELECT` gives rows of terms, `CONSTRUCT` gives triples, `ASK` gives true or false.

![The query box: files and lines per extension, counted in SPARQL](doc/guide/assets/ui-query.png)

**Paste…** (next to the add row) adds Turtle in bulk, checked as you type: in the sheet as one undoable edit, or in the model view as whole definitions. In the model view, typing `ex:new a lr:Operation` opens it with the smallest operation that loads, to start from.

### Calling the shell, from the data itself

```turtle
_:call a lr:ShellCall ; lr:command "wc -l < 'notes.txt'" ; lr:status lr:Pending .
#   ... approved, executed between ticks, and it becomes ...
_:call lr:status lr:Done ; lr:exitCode 0 ;
       lr:stdoutLine [ lr:index 0 ; lr:text "42" ] .
```

A tool that prints Turtle declares `lr:stdoutFormat lr:Turtle`: its output is added to the sheet as triples (with the model's prefixes, blank nodes minted), and `lr:produced` counts them. Output that doesn't parse, uses `lr:` terms or breaks the shapes is refused, and the call is `lr:Failed`.

## Goal-driven, without a goal engine

Goals are just data plus a few authoring habits:
- **A goal is a resource in the sheet**, e.g. `ex:g1 a ex:CountLinesGoal ; ex:folder ex:target`.
- **Operations require an unreached goal**, so nothing happens until you state what you want.
- **An authored "goal reached" operation** sets `lr:reached true` when the goal's condition holds.
- **An operation controller rewards reaching the goal**, so autopilot marks it as soon as it can, and then stops, because nothing is applicable any more.
- **Subgoals** are operations that insert more goals.

```turtle
ex:countLinesReached a lr:Operation ;
  lr:where """
    ?goal a ex:CountLinesGoal ; ex:folder ?folder .
    FILTER NOT EXISTS { ?goal lr:reached true }
    ?call ex:scanOf ?folder ; lr:status lr:Done .          # scanned (else: vacuously true!)
    FILTER NOT EXISTS { ?t ex:inFolder ?folder ; ex:extension "txt" .
                        FILTER NOT EXISTS { ?t ex:lineCount ?c } }
    ...
  """ ;
  lr:insert "?goal lr:reached true ." .
```

See [`examples/folder-scan-goal`](examples/folder-scan-goal). Add a goal in the UI (autocomplete knows the goal's shape) and press ▶ Autopilot.

## Share models, not code

Models and controllers are **pure data**: RDF, SPARQL and SHACL. Sharing one carries none of the risks of sharing a script. The only way a model can touch the outside world is through tool calls, and **every tool call needs approval**. Autopilot pauses until you decide.

![A shell call awaiting approval, with the "always allow" template](doc/guide/assets/ui-approval.png)

**Trusted commands** let autopilot run unattended. Click *Always allow…* and LoopingRules proposes a template such as `wc -l < '{}'`:
- each `'{}'` matches exactly one single-quoted argument;
- an argument cannot contain quotes or newlines;
- nothing can be appended to the command.

So `wc -l < 'x'; rm -rf /` never matches. Trust belongs to **you**, not to the project: trusted templates are stored in `~/.loopingrules/trust.ttl` (or `$LR_TRUST`), scoped to the project's path. A shared project can't bring its own approvals. The headless `lr run` honours the same templates.

## Your shapes are your autocomplete

The SHACL shapes that guard the state also **guide your editing**:
- **Predicates.** Type a subject and you get the properties its shapes allow. Required ones come first, with their `sh:description`; full ones are struck through.
- **Objects.** These come from `sh:in`, from existing instances of `sh:class`, or from `sh:datatype`. Your input is checked against the datatype and `sh:pattern` before it's sent.
- **"Still needs".** A strip lists the properties the subject is still missing. Click one to fill it in.

![SHACL-driven autocomplete: required properties first, with descriptions](doc/guide/assets/ui-autocomplete.png)

## Nothing is lost, everything can be undone

Every change is **saved automatically** in an append-only journal, `.lr/history.rdfp`: each tick, edit and tool result is one transaction in RDF Patch style (`A`/`D` lines).
- **Restart** the server and you continue exactly where you were.
- **↶ Undo** reverts the latest change, also across restarts. It does this by appending the inverse change, so the journal itself is never rewritten.
- **Your files are rewritten only when you edit the model,** and then only the edited definition's statement. Running never touches them: `sheet.ttl` is just the starting point, and the state lives in `.lr/`. Delete `.lr/` to start over — or use **Clear state** in the ⚙ menu.
- **Minted names, not blank nodes.** Things the engine creates get stable names like `gen:3f2a9c1e`, so the journal can always refer to them.

## Packs: share complete features, as plain triples

**Everything is SPO.** Operations, shapes and controllers are already RDF, so a project or a **pack** is just a set of Turtle files, and file names don't matter. The engine sorts the triples by convention:
- a subject `a lr:Operation`, `a lr:OperationController`, `a lr:Controller`, or a shape (`sh:NodeShape`, `sh:targetClass`, …) is a definition, together with the blank nodes it uses;
- `a lr:Package` is the manifest;
- **everything else is knowledge:** read-only facts that sit beside the sheet. Operations, controllers and shapes can see them, but nothing can change them, and they're never journaled.

A **pack** declares what it extends, and can carry anything except state: new operations, shapes, controllers, knowledge. It's a complete feature you can share. Packs stack on the base project, and can also extend other packs.

```turtle
<urn:lr:package> a lr:Package ;
  dcterms:title "big-folders" ; lr:version "0.1.0" ;
  lr:extends "folder-scan" .
```

```bash
lr import exports/folder-scan-0.5.0.lr.zip my-scan
lr add-layer exports/big-folders-0.2.0.lr.zip my-scan    # → my-scan/layers/big-folders/
```

`lr add-layer` refuses a pack that doesn't fit:
- one that extends something not installed;
- one that redefines an operation, shape or controller already defined;
- one that binds a prefix to a different namespace.

A pack's declared commands are trusted only with `--trust-declared`. To remove a pack, delete its folder under `layers/`.

**The example: steering.** The base model, [`folder-scan`](examples/folder-scan), offers two ways to count lines: one `wc` call per file, or a single batch `wc -l 'folder'/*.txt`. The pack [`big-folders`](examples/big-folders) adds two controllers: *"if a folder has more than N files, batching is worth it"* (an operation controller) and *"batch the big folders first"*. With 7 files, autopilot makes **one** batch call; with 3, nothing changes.

![A pack steering the choice: batch counting wins because of the big-folders controller](doc/guide/assets/ui-layers.png)

Knowledge rows show up in the sheet marked with their source (`⧉ knowledge`, or the pack's name), and can't be edited. An operation that would delete knowledge is invalid. Names are global, so knowledge and state describe the same resources: below, `arch:validation`'s layer comes from `knowledge.ttl`, and its file and imports come from the run.

![arch-check after a run: each module's layer is read-only knowledge, next to the facts the run collected about it](doc/guide/assets/ui-knowledge.png)

## Check your code: `lr check`

`lr check` runs a project to rest, starting fresh from its seed and writing nothing, then reports. It's made for CI, pre-commit and coding-agent hooks:

| Exit | Meaning |
|---|---|
| 0 | passed |
| 1 | failed: SHACL violations in the final state, or **findings** (`lr:out` messages of type `lr:Finding`) |
| 2 | incomplete: a command that isn't trusted, the tick limit reached, or a project that doesn't load |

[`arch-check`](examples/arch-check) is LoopingRules checking LoopingRules:
- **Architecture:** its layering is knowledge. There are five ranked layers, from core to front, and each module has a layer.
- **Facts:** two declared commands, `ls` and `grep`, collect each module's imports.
- **Findings:** operations report any import from a higher layer, and any module without a layer.

```bash
$ lr check examples/arch-check --trust-declared
lr check examples/arch-check: ✓ passed (87 ticks)
```

**As a pre-commit hook** (`.pre-commit-config.yaml`):

```yaml
repos:
  - repo: local
    hooks:
      - id: arch-check
        name: architecture check (LoopingRules)
        entry: lr check examples/arch-check --trust-declared --quiet
        language: system
        pass_filenames: false
        files: ^engine/loopingrules/.*[.]py$
```

**As a Claude Code hook** (`.claude/settings.json`). Exit code 2 sends the report back to the agent, so it fixes the layering before it stops:

```json
{ "hooks": { "Stop": [ { "hooks": [ { "type": "command",
  "command": "lr check examples/arch-check --trust-declared --quiet --stderr || exit 2" } ] } ] } }
```

`--json` gives machine-readable output. See design D29.

### Checking code against business definitions

[`accrual-check`](examples/accrual-check) checks that Python functions compute what the business defines: accrued interest is `principal * rate * days / 360`. Types and linters can't check that.
- **Tools do the parsing and the algebra.** `pyast` prints a function as triples, its body scoped to the task. `sympy_eq` compares two formulas.
- **Operations do the structure.** They resolve names through assignments, inline helpers, map parameters and fields to the definition's variables, write the expression out, then report and delete the temporary AST.

```bash
$ lr check examples/accrual-check --trust-declared
lr check examples/accrual-check: ✗ failed (42 ticks)
  finding Loan.accrued_interest does not compute accrued interest (ACT/360): it computes
          ((principal * (rate / 365)) * days), the definition is principal * rate * days / 360
          (the code gives 72/73 of it)
  note accrual_360 computes accrued interest (ACT/360).
```

It needs sympy (`pip install -e "engine[code]"`). See D42–D44 and [`code_manipulation.md`](doc/notes/code_manipulation.md).

## See it as a graph

The **◈ Graph** tab shows the same triples as a graph, live, built with [Cytoscape.js](https://js.cytoscape.org/).

- **Nodes are resources.** Literals stay inside their subject's card, and `rdf:type` is shown as the node's colour, so the picture doesn't turn into a hairball.
- **Links are ordinary triples** whose object is another resource. Show them as **edges**, or as **chips** inside each card for large sheets.
- **Navigate:**
  - pan, zoom, and fit;
  - double-click a node to **expand** it with all its properties;
  - search, and hide types, namespaces or messages;
  - **focus** on a node's neighbourhood within N hops.
- **The details panel** lists a node's properties, its links and what points to it, with each link clickable. *Show in sheet* jumps to its rows.
- **It stays live:** changed nodes glow, and nodes with SHACL violations get a red border.

![The graph view of a folder-scan run: files point to their folder, shell calls to their output lines; the folder's details panel lists what points to it](doc/guide/assets/ui-graph.png)

![The same graph with links as chips inside expanded cards](doc/guide/assets/ui-graph-chips.png)

## Talk to a running model: `lr:in` and `lr:out`

Humans and tools send **messages** to a model, and the model answers with messages. A message is just a resource on a channel. There is no new engine concept, only a convention:

```turtle
# you post this to lr:in ...
[] a cmd:Hello ; cmd:name "Ada" .

# ... an operation consumes it and answers on lr:out
gen:7b7e31e6 lr:channel lr:out ; a lr:Say ;
  lr:text "Hello, Ada! Nice to meet you." ; lr:replyTo gen:5cf580d1 .
```

- **A message asks; it doesn't edit.** A post may only describe its own new nodes, so it can't change the state directly. The model's operations decide what happens.
- **Commands are checked by your shapes.** A post that breaks them is refused, with the violations.
- **Listening.** With *listen* on, autopilot doesn't stop when nothing is left to do: it waits for the next message.
- **App mode.** A package can declare `lr:directEdits false`. The sheet becomes read-only, and input goes through the Messages tab. You can still unlock editing for a session.
- **Validation off.** A package can declare `lr:validate false`, or you can pass `--no-validate` (or untick *validate* in the sheet's header). The shapes then stop guarding each step: operations may break them, and violations are found only when you ask (*check now*, or at the end of `lr run` and `lr check`). Turning it back on is safe: existing violations don't block, only new ones do.

![A model in app mode, listening: answers in the Messages tab, and a malformed command refused by its shape](doc/guide/assets/ui-channels.png)

The same works headless, as a pipe: messages in on stdin, answers out on stdout, all as Turtle.

```bash
printf '[] a cmd:Hello ; cmd:name "Ada" .\n' | lr run examples/hello-channels --listen
```

See [`hello-channels`](examples/hello-channels) and design D25. The sheet hides message triples by default, since they appear in the Messages tab; a checkbox in the sheet header shows them.

## Learn by doing: the tutorial

```bash
lr tutorial            # copies it to ./lr-tutorial and serves it on http://127.0.0.1:8765
```

Tick **listen**, press **▶ Autopilot**, and follow the messages. Nine short lessons teach you to *think in SPOs*:
1. triples and messages;
2. adding a triple;
3. properties and literals;
4. links;
5. shapes;
6. operations (you apply one by hand);
7. controllers (you switch them and watch autopilot change course);
8. commands, by message (advanced, optional);
9. a wrap-up.

You do the exercises in the sheet, read the tutorial in the Messages tab, and apply **next lesson**, **hint** or **skip the lesson** from the row under the top bar.

![The tutorial at lesson 4: the shape flags ex:grace, who has no name yet, and the tutorial explains why](doc/guide/assets/ui-tutorial.png)

**The tutorial is itself a LoopingRules model**, with no special engine support:
- lessons and your progress are triples in the sheet;
- operations present each lesson, answer messages, and check each exercise with a pattern;
- the operations of the learner's world are unlocked lesson by lesson by guards (`lr:requires`);
- a no-op *wait* lets autopilot rest until you act;
- controllers decide that the tutorial answers first, and that autopilot waits instead of applying "introduce" for you.

Read [`examples/tutorial`](examples/tutorial) once you've finished: it's the best example of how a model is put together. It's also tested end to end (`engine/tests/test_tutorial.py`). Design: D26.

## Share models, controllers and examples

![The export menu](doc/guide/assets/ui-export.png)

**Export** from the UI menu, or with `lr export my-project`. You get a single `.lr.zip` containing:

| File | |
|---|---|
| `package.ttl` | the manifest: title, version, description, author, license, and **`lr:mayRun`**: every command the model may ask to run |
| `*.ttl` | definitions and knowledge: usually `model.ttl`, `controllers.ttl`, `knowledge.ttl` |
| `sheet.ttl` | optional: your example seed sheet, the current state, or nothing |
| `README.md` | optional |

Your journal and your trusted commands are **never** exported.

**Import** with `lr import some-model.lr.zip my-copy`. LoopingRules shows the manifest and the commands the model may run. Nothing is trusted unless you pass `--trust-declared`. If a model ever asks to run a command its manifest didn't declare, the approval banner flags it.

Importing is defensive:
- only the files listed above are accepted, with size limits;
- everything must parse;
- **queries that could reach the network (`SERVICE`, `FROM`) are refused**, so a shared model cannot leak your data.

👉 **Try it:** download one of the [example exports](exports/) and import it.

A minimal manifest:

```turtle
@prefix lr: <https://loopingrules.org/ns#> .
@prefix dcterms: <http://purl.org/dc/terms/> .

<urn:lr:package> a lr:Package ;
  dcterms:title "folder-scan" ; lr:version "0.1.0" ;
  dcterms:description "Lists a folder and counts the lines of its .txt files." ;
  dcterms:creator "Your Name" ; dcterms:license "MIT" ;
  lr:mayRun "ls -1p '{}'" , "wc -l < '{}'" .
```

## Quick start

```bash
# 1. the engine
cd engine
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]"     # on Linux/macOS: .venv/bin/pip
.venv/Scripts/pip install -e ".[fast]"    # optional: native pattern matching, several times faster
                                          # (Windows Smart App Control: pip install pyoxigraph==0.5.0)

# 2. the web UI
cd ../ui
npm install
npm run build

# 3. serve a project and open http://127.0.0.1:8765
cd ..
engine/.venv/Scripts/lr serve examples/folder-scan

# or start with the tutorial
engine/.venv/Scripts/lr tutorial
```

The UI starts in a light theme. The ☾ button switches to dark, and the choice is remembered.

For UI development, run `npm run dev` in `ui/` (port 5173) while `lr serve` is running. Vite proxies the API to it.

### Headless

```bash
# list what could happen right now
engine/.venv/Scripts/lr apps examples/folder-scan

# put it on autopilot (it asks before every shell command)
engine/.venv/Scripts/lr run examples/folder-scan
```

![The headless CLI running autopilot](doc/guide/assets/screenshot-cli.svg)

### Sharing from the command line

```bash
engine/.venv/Scripts/lr export examples/folder-scan            # → folder-scan-0.1.0.lr.zip
engine/.venv/Scripts/lr export examples/folder-scan --sheet none
engine/.venv/Scripts/lr import exports/folder-scan-0.5.0.lr.zip my-copy [--trust-declared]
engine/.venv/Scripts/lr add-layer exports/big-folders-0.2.0.lr.zip my-copy
```

| Option | Effect |
|---|---|
| `--yes` | approve every call automatically |
| `--max-ticks N` | stop after N ticks |
| `--save` | also write a snapshot (every change is journaled anyway) |
| `--explain` | explain each tick: the judges that woke the proposer, and each consideration's contribution |
| `--svg out.svg` | export the console output as an SVG |

To scan a different folder, edit `ex:path` in `examples/folder-scan/sheet.ttl`. On Windows, shell calls go through Git Bash. You can override this with the `LR_SHELL` environment variable.

Run the tests with:

```bash
.venv/Scripts/python -m pytest          # ~2 min
.venv/Scripts/python -m pytest --slow   # also the slow ones: five more full Rubik solves, and a whole solve compared on both matchers
```

## Architecture

```
engine/   Python: rdflib + pySHACL engine, FastAPI server, `lr` CLI
ui/       TypeScript: React + Vite, talks to the engine over /api and a WebSocket
examples/ ready-to-run projects
```

## A project is just a folder

```
my-project/
  sheet.ttl         # the seed state (yours, never rewritten)
  model.ttl         # SHACL shapes + lr:Operations      ┐ any *.ttl: sorted by type,
  controllers.ttl   # controllers, both kinds (D34)     │ so names are just habits
  knowledge.ttl     # read-only facts                   │
  package.ttl       # optional manifest, for sharing    ┘
  README.md         # optional
  layers/<pack>/    # packs added with lr add-layer: any *.ttl but a sheet
  .lr/              # runtime state: journal + snapshot (delete to reset)
```

## Roadmap

- [x] Engine core: operations, SHACL guard, scoring controllers, autopilot
- [x] Shell tool with per-call approval, and the headless CLI
- [x] HTTP + WebSocket API
- [x] Spreadsheet-style web UI: edit triples, filter applications (including by a SPARQL pattern on the end state), preview deltas, approve calls
- [x] Autocomplete for editing, derived from the SHACL shapes
- [x] Goal-driven computation as a modeling pattern (no engine changes)
- [x] Automatic persistence with an append-only journal, and undo
- [x] Sharing through `.lr.zip` exports with a manifest of declared commands
- [x] Packs that carry complete features (operations, shapes, controllers, knowledge) as plain triples
- [x] Performance, step 1: each SPARQL query parsed once (7–10× faster)
- [x] Performance, step 2: lazy validation and overlays
- [ ] Performance: incremental matching, incremental SHACL (see [`guide/system.md`](doc/guide/system.md#performance-summary-measure-with-a-benchmark))
- [x] Input/output channels (`lr:in`/`lr:out`), listening autopilot, app mode
- [x] An interactive tutorial, written as a model (`lr tutorial`)
- [x] A graph view of the sheet (pan, zoom, filter, expand/compact, edges or chips)
- [ ] An MCP server, so coding agents can use LoopingRules as a tool
- [x] `lr check` for CI, pre-commit and agent hooks; `arch-check` checks this repository
- [ ] Named graphs (full SPOG quads): deferred, see D24
- [x] An allowlist for approving tool calls automatically
- [ ] Controllers learned from your manual choices (anti-unification, RIPPER)
- [x] Proposers: solvers, queries and gates that propose what to do, in a net; the engine checks every proposal (D35, D36)
- [x] Proposer code declared by the project, given only what it reads, approved per project; proposals in the UI (D37)
- [x] Experts: a hierarchical router over the *owners* of operations — pools, hand-raise, a pool controller that decides who to trust (see [`experts.md`](doc/notes/experts.md))
- [ ] A WASM tier for proposer code that runs without approval
- [x] Judges: derived triples (aggregates included) kept up to date by the engine (D38)
- [ ] Judges, bounded: a *view* stays derived but demand-driven; an *acquisition* is pulled (D54; [`judges.md`](doc/notes/judges.md))
- [x] Live authoring: the model edited in the sheet, written back to its files, with a live preview (D39)
- [x] A SPARQL query box and Turtle paste; the `lr:` vocabulary in the model view (D40)
- [x] Code checked against business definitions: tool output as Turtle, `pyast`, `accrual-check` (D42–D44)
- [ ] Code manipulation, next: conditionals, call-level architecture checks, concept tracing, change requests (`code_manipulation.md`)

The documentation is mapped in [`doc/README.md`](doc/README.md): the **current system**
([`guide/`](doc/guide/)), the **decision records** ([`adr/`](doc/adr/)), the **design notes** still
under discussion ([`notes/`](doc/notes/)), and history. The current tasks and open points are in
[`handoff.md`](doc/handoff.md).

## License

MIT © Antonio Castaldo D'Ursi
