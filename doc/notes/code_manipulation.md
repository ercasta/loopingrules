# Code manipulation

> **Design note** — a paused plan, not a decision.

I work a lot with python software. I'd like to leverage loopingrules to perform analysis and modification tasks in a goal oriented way.
My idea is to have:

- A SPO representation of the software I need to analyze / modify. This representation could comprise both software concepts (like classes, methods, etc) and business concepts (like "accrual computation")
- External tools like ast manipulation libraries, language server protocols to avoid having to deal with source code directly
- Operations to perform analysis / changes / inference e.g. deriving more abstract concepts based on lower level concepts (and putting them back in the sheet)
- Controllers, of course, to drive the tool.

---

# The plan

*Agreed 2026-11-29 (ninth session), to be built in the next sessions. Decisions get D numbers when they're built (D42 onwards).*

## Principles (agreed with the user)

- **Facts are materialized by operations, on demand.** Not derivations (D38): a code model kept up to date by the engine would be too heavy. An operation asks a tool for the facts a goal needs, when it needs them, and the answer is stated in the sheet.
- **Declarations by default, ASTs when needed, and only temporarily.** The usual level is modules, classes, functions, parameters, imports and calls. When a task needs statements and expressions, an operation loads that part of the AST as triples, the analysis runs, its results are kept and the AST is deleted.
- **Source text is never edited by operations.** Analysis results are triples; changes, later, are change requests as triples that a tool (libcst, rope) applies, with approval (D10), after which the touched code is extracted again.
- **Tools do what operations are bad at** (parsing Python, algebra); **operations do the structure** (what to load, linking, rewriting graphs, deciding what's next). Controllers and goals (D16) drive.
- **First tasks are ones ordinary tools don't do:** checking code against a business definition, not types or style.

## The guiding shape: an hourglass per goal

*Agreed 2026-11-29 (tenth session), after D44. This guides every later step.*

**The shape.** Seen along the flow of a computation, it's a horizontal hourglass. On the left, the inputs come in many minor variations (code written in different ways, a formula written in different ways). A funnel brings them to a *working format*, the waist, and on the right, actions and inferences run on the waist only. Variation is absorbed once, by the funnel, so the inferences stay simple, and the whole computation is less brittle. The funnel doesn't remove brittleness; it moves it to one explicit, testable place.

**There is no single hourglass.** Each goal needs its own, because a funnel loses information, and which information may be lost depends on the question:
- *Does this function compute the accrual definition?* Math and code meet on common ground: a `math:` expression whose leaves are business variables. Float rounding may be lost (`/` becomes exact `math:div`).
- *Does rounding happen once, at the end?* The same code needs a waist that keeps exactly what the first one dropped.
- *Does the domain layer reach persistence only through the repository?* Modules and "depends on" edges: imports, calls and dynamic loads all become one kind of edge, and arithmetic doesn't matter.

Different waists can share elements (the `py:` declarations, `math:` expressions), and the hourglass recurs: the waist of one level is an input of the next (code → expressions → "this function computes accrual" → concept tracing, impact).

**Proposers and controllers drive each goal to its waist** (the user's point). Choosing a waist is a control decision, not something wired into operations:
- **Funnel stages are generic operations,** reusable by any goal that needs them: load (`pyast`, `pyfacts`), resolve names, inline helpers, map to a vocabulary, write out, normalize. They shouldn't be guarded on one task type.
- **The goal selects and orders the stages:** controllers, operation controllers and proposers (D34–D37) read the goal and prefer the stages that lead to its waist, and leave aside the ones it doesn't need (no `math:` write-out for an architecture goal). A proposer can also propose the uncertain steps, such as a mapping from code names to business terms.
- **Goal-specific knowledge stays in the goal's pack:** the definition, its variables, `chk:codeName`, the report.

**Waists are driven by knowledge of the goal and by general thought patterns** (the user's addition). Not a recipe written per goal, which is still wiring, one level up. Three kinds of knowledge combine:
- **goal knowledge:** what the goal is about and what its answer is expressed in (conformance: comparing expressions over the definition's variables; layering: a rule over module dependencies);
- **stage descriptions:** what each funnel stage consumes and produces, in vocabulary terms, as data;
- **thought patterns,** general and domain-free: *compare via common ground*, *abstract to the rule's vocabulary*, *make a plan, a list of steps; do them, check each one, replan or say stuck*, *decompose into subgoals*.

The waist follows from the goal knowledge, a pattern chains stages to it, and the result is an explicit plan in the sheet, visible and editable, which execution follows. D31's planning pack covers *following* a plan; *making* one from stage descriptions is new. Kept small: coarse stage descriptions, few patterns, short chains, not search. **The test: a new goal should need only goal knowledge**, with no new stages, proposer or recipe.

**The engine of it: pull, then push** (the user, made explicit). A computation advances as alternating requests and answers:
- the controller makes a **request for information** win (pull: what do I need to know next?);
- then it makes an **answer** to that request win (push: provide it);
- and so on. Answering a request may need new requests first, so requests become sub-requests (demand-driven, like backward chaining), and answers flow back up.

So requests and answers are data in the sheet (as in D31's checks and answers between modules), and the controllers' job is to choose which request to raise next and which answer to give or accept. The waist emerges from this: the goal raises a request in its own terms ("is the function's expression equal to the definition's?"), and answering it pulls sub-requests ("what is the function's expression over the definition's variables?") down to the point where a tool or a stage can answer. Thought patterns are general ways to split a request into sub-requests; goal knowledge says what a request means.

**Consequences for the design:**
- **Project, don't convert.** The source stays; each goal builds its waist next to it as a view scoped to the task (`py:scope`) and deletes it afterwards. Waist nodes keep a link to the source they came from (provenance), so a consumer can act, for example name the line of the `365`, and later change it.
- **A shared waist element means the same thing in every goal that uses it.** `math:div` is exact division everywhere; a goal that cares about float or `Decimal` behaviour uses another element (`py:floatDiv`, say), not a reinterpretation.
- **A funnel may say "doesn't fit".** A waist is normal enough for its questions, never complete. Forcing input through gives confident wrong answers; `chk:Unchecked` is the honest answer.
- **Brittleness concentrates at the mapping step,** where code names meet business terms. That's where authored knowledge, and later learned or LLM proposals (proposers), belong.
- **Waists are found, not designed up front:** a second goal over the same code shows which stages are really shared. If it reuses them unchanged, the decomposition is right; if it has to fork them, we learn where the boundaries are.

**accrual-check today** is one hourglass, but its steering is wired into its operations: every stage is guarded on `chk:Conformance` and runs in whatever order applies. Making the stages generic and the steering goal-driven is the next refactoring, and the second goal is its test.

## Conventions

### Temporary ASTs: the scope
- Every AST node a tool emits for a task carries `py:scope ?task` (the task's IRI, given to the tool on its command line).
- Results (findings, mappings, links to code entities) never carry the scope.
- A cleanup operation, once the task has its result: `DELETE { ?n ?p ?o } WHERE { ?n py:scope ?task ; ?p ?o }`. Every AST triple has an AST node as subject, so nothing dangles. Code entities (`py:Function`, ...) aren't scoped and stay.
- The journal records the load and the delete. Fine at this size; watch it if ASTs get big (a possible later option: an `lr:transient` journal flag).

### Expressions: one `math:` vocabulary for specs and code
- A binary node: `math:op` (`math:add`, `math:sub`, `math:mul`, `math:div`, `math:pow`), `math:left`, `math:right`; a unary one: `math:op math:neg ; math:arg`.
- Leaves: `math:var <spec variable>` in a spec; `math:const 360` anywhere; in code, `py:Name` (`py:id "x"`) and `py:Attribute` (`py:attr "annual_rate"` on a node) until mapped.
- The extractor turns Python's `BinOp`/`UnaryOp` into exactly these nodes, so a spec and a function compare as graph against graph.
- Binary trees, not RDF lists: SPARQL walks `math:left`/`math:right` easily, and lists are awkward to match.

### Business definitions
In a knowledge file, for example:

```turtle
acc:accrual a math:Definition ;
  math:result acc:accruedInterest ;
  math:expr [ math:op math:div ;
              math:left  [ math:op math:mul ;
                           math:left [ math:op math:mul ; math:left [ math:var acc:principal ] ;
                                                          math:right [ math:var acc:rate ] ] ;
                           math:right [ math:var acc:days ] ] ;
              math:right [ math:const 360 ] ] .
acc:principal rdfs:label "principal" .
acc:rate      rdfs:label "rate" ; chk:codeName "annual_rate" .
acc:days      rdfs:label "days" .
```

## Step 1 (engine): tool output as Turtle

*Built: D42 (2026-11-29). Also refused: minted (`gen:`) names, and output that adds shape violations when validation is on.*

The only engine change the first example needs. D14 splits stdout into lines, which works for one fact per line (arch-check) and is painful for anything richer.

- A call declares `?call lr:stdoutFormat lr:Turtle`. On exit code 0 the shell tool parses stdout as Turtle and adds the triples to the sheet, instead of `lr:stdoutLine`s (stderr stays lines).
- Prefixes: declared by the output itself (a tool prints its own `@prefix` lines); the sheet's and the model's prefixes are prepended, as for posts, so short outputs stay short.
- Blank nodes become minted `gen:` IRIs, as for pastes (the journal needs names).
- **Refused, the call marked `lr:Failed` with the reason in `lr:stderrLine`:** output that doesn't parse; `lr:` terms (a tool can't forge calls, statuses or messages, the same rule as posts, D25); output over a size limit (say 100,000 triples, a setting).
- `?call lr:produced n` (the triple count) so operations can tell an empty answer from an unanswered one.
- Tests: a stub executor printing Turtle; refusals; minting; a run of arch-check unchanged.

## Step 2 (tools): `pyast`

*Built: D43 (2026-11-29). Entities are `<urn:py:module.qualname>`, params `<...#name>`; the body hangs from a scoped `py:Body`; `x: T = e` and `x op= e` are assignments; calls' arguments are `py:arg [ py:index | py:keyword ; py:value ]`.*

`python -m loopingrules.tools.pyast <file> <qualname> --scope <task IRI>`, stdlib `ast` only. It prints, as Turtle:
- the function as a code entity (not scoped): `py:Function`, `py:qualname`, `py:inFile`, `py:line`, its `py:param`s (`py:name`, `py:index`);
- its body (scoped): statements with `py:index`, `py:Assign` (`py:target "x"`, `py:value ?expr`, simple names only at first), `py:Return` (`py:value`), `py:Call` (`py:func` as a dotted name, `py:arg` with `py:index`), expressions in the `math:` vocabulary, `py:Name`, `py:Attribute`, `math:const`.
- Unsupported constructs (`if`, loops, comprehensions, ...) are emitted as `py:Unsupported` nodes with their line, so operations can report "can't check this yet" instead of a wrong answer.

A sibling, `pyfacts <file>`, prints declaration-level facts for a whole module (classes, functions, imports, calls by dotted name). The first example needs only `pyast`; `pyfacts` comes with the call-level architecture check.

## Step 3 (example): `examples/accrual-check`

*Built: D44 (2026-11-29). **Changed from the plan:** the definition is a formula string (`math:formula`, variables by `rdfs:label`), because knowledge may not contain blank nodes (D28). pyast got `py:stmt`, `py:calls`, `py:field` and `--site`. Results: `chk:result` Conforms/Differs/Unchecked/Error. Measured: ~9 ms per tick for the engine, ~0.9 s per tool run (Python start-up).*

**The code under check** (written for the example, since the user has no real one): `code/loans.py`, a small realistic module:
- `class Loan` with `principal`, `annual_rate` and a `day_count` attribute;
- `accrued_interest(self, days)` calling a helper `_daily_rate(self)`;
- **a deliberate bug:** the helper divides by 365 while the definition says ACT/360;
- one function that does conform (for example a plain `accrual_360(principal, rate, days)`), so the example shows both outcomes.

**The goal:** `[] a chk:Conformance ; chk:spec acc:accrual ; chk:function "loans.Loan.accrued_interest"` (in the seed or posted on `lr:in`).

**Operations, in the order a run needs them (controllers prefer finishing a task over starting another):**
1. **Load:** a `pyast` call for the task's function, scoped to the task (`lr:stdoutFormat lr:Turtle`).
2. **Resolve names (symbolic execution, straight-line code):** a `py:Name x` used in statement *i* is pointed at the value of the last `Assign` to `x` before *i* (`FILTER NOT EXISTS` for an assignment in between). Expressions become a DAG: nothing is copied.
3. **Inline helpers:** a `py:Call` to a method or function of the same module, with no result yet: load its AST into the same scope, and point the call's node at the helper's return value, binding its parameters to the call's arguments (`self` to `self`).
4. **Map variables:** a code leaf is linked to a spec variable (`chk:maps`) when its name or attribute name matches the variable's `rdfs:label` or `chk:codeName`. An authored link wins. Mappings are results: they stay.
5. **Write out:** bottom-up, a node gets `math:text` once its children have theirs (`CONCAT("(", ?l, " * ", ?r, ")")`). Mapped leaves are written as the spec variable's name, unmapped ones as `code_<name>` so a difference names them.
6. **Compare:** a `sympy_eq` call (`python -m loopingrules.tools.sympy_eq <task> "<spec>" "<code>"`), which prints Turtle: `<task> chk:equivalent true`, or `false` with `chk:difference "<simplified spec - code>"` and `chk:ratio` when it's a constant factor (365/360 here).
7. **Report:** an `lr:Finding` on `lr:out` when not equivalent (so `lr check` fails), a plain `lr:Say` when it conforms, and "can't check yet" when the body had `py:Unsupported` nodes.
8. **Clean up:** delete the scope.

**Package:** `lr:mayRun` templates for `pyast` and `sympy_eq` (D18), so `lr check --trust-declared` runs end to end.

**Tests** (`test_accrual_check.py`): `lr check` on the example reports exactly one finding, naming 365 vs 360; the conforming function reports conformance; after the run no `py:scope` triple is left, and the mappings are.

**Dependencies:** sympy, as an optional extra (`pip install loopingrules[code]`); tests skip without it.

## Later steps (candidates, in a likely order; reordered after the hourglass discussion)

1. **A second goal over the same code: architecture at call level.** `pyfacts` for every module, then operations over calls instead of imports: "the domain layer reaches persistence only through the repository module". arch-check (imports, grep) is the starting point. It has its own waist (modules, depends-on edges), and tests which funnel stages are shared with accrual-check.
2. **Goal-driven steering:** accrual-check's stages made generic (packs: load, values, math), with controllers/proposers that take each goal to its waist. Done together with step 1, or right after it.
3. **Provenance through the funnel:** waist nodes linked to their source, so a finding names the line (the `365`), the first thing a consumer needs to act.
4. **Conditionals and loops — done.** `if`/`else` and `a if c else b` are one `math:Cond` (a comparison is a `math:op`), written `Piecewise((then, cond), (otherwise, True))` and compared through `sympy.Piecewise`; simple loops (sums over periods) are one `math:Sum`, written `Sum(term, (index, from, to))`. Both are **funnel extensions, not a redesign**. ([`waists.md`](waists.md) §11–12)
5. **Concept tracing and impact:** which functions take part in computing `acc:accruedInterest` (the mappings, followed through calls); what a change to the day-count rule touches. The hourglass's next level.
6. **Units and dimensions:** unit types on spec variables (rate per year, days), checked through the same expression trees.
7. **Domain rules over data flow:** "money is `Decimal`, never `float`", "rounding happens once, at the end": goals that need a different waist from accrual-check's over the same code.
8. **Changes:** change requests as triples (`py:Rename`, `py:ReplaceConstant`), applied by libcst/rope behind approval, then the touched code extracted again. A fix for the 365 bug is a natural first one (it needs provenance).
9. **A language server**, when a task needs cross-file references a one-shot tool can't give. It's a long-lived process, so a new kind of tool (D7's asynchronous tools). A long-lived process also removes the ~0.9 s start-up per tool run.

## Open questions

- **Where tasks come from:** seeded goals, posts on `lr:in`, or an operation that creates a conformance task for every function mapped to a definition. Start with seeded goals.
- **Partial results:** when `sympy_eq` says "not equivalent", is the difference enough, or should the report point at the code node responsible (the constant 365, by line)? Possible: compare subtrees bottom-up and report the first one that differs.
- **The size limit and the journal** for big temporary ASTs: measure on the example before deciding anything.
