# Patterns and antipatterns

> **Design note** — discussion, not a decision.

*Design, not a decision (2026-12-07; the control and safety rows extended 2026-12-10). Names are
descriptive, not a committed vocabulary, and nothing here is built beyond what it cites. Read it with
D34–D52, [`agent_net.md`](agent_net.md) (the shape of agents and the learning story),
[`intent.md`](intent.md) (wants as data — the slot the scorers read) and [`grounding.md`](grounding.md)
(where reasoning bottoms out). The running example is [`examples/train-trip`](../../examples/train-trip)
(`train_planner.md`).*

LoopingRules is a **blackboard**: a shared state (the sheet and the knowledge), local rules
(operations), and a control layer (proposers, rescorers, controllers) that decides. Its promise is
not a better script but a better *composition* — the author names situations and actions separately
and the match generates the combinations a script would have written out. This note collects the
recurring moves that make that work (the **patterns**) and the ways they are undone (the
**antipatterns**), so that authoring is composing named moves rather than filling in code.

Nothing here is a new mechanism. Every pattern is already the repo's own reasoning — D34's "don't
compute cross products", D49's "rescorers only rescore", D45's occasions, the packs' conventions.
The value of the list is that the moves have names, and a name can be checked. A pattern becomes
real in this system when it is a **lint** or a **control** (§7).

---

## 1. The one rule

> **Factor every coupling through the shared state.** A *pattern* moves a coupling out of code — a
> branch, a step, an operation body — into either the **blackboard vocabulary** or a **separate,
> composable layer**. An *antipattern* leaves it glued, which re-materializes the cross-product: as
> code, as hidden state, or as combinatorial matching.

This is the **M+N bet** of [`agent_net.md`](agent_net.md) at the level of authoring. A workflow
writes the (situation × action) product, M×N; a blackboard writes the situations (M) and the actions
(N), and the match generates the product, M+N. Every pattern below is a row of one table:

**Couplings and their factors**

| Glued (M×N) | Factored (M+N) | The move |
|---|---|---|
| situation × action | state predicates (M) + local operations (N) | externalize the situation |
| operation × its candidates | operation-level score + candidate-level score | **filter early, rank late** (D34) |
| possibility × preference | a complete support + one scorer | **split support from score** (`agent_net` §2–§3) |
| reason × choice | reason → preference + preference × candidate → choice | **elicit the why** (`agent_net` §6) |
| request × answer | requests and answers as data | **pull, then push** (D31) |
| world × model | a tool emits triples; operations decide | **the tool boundary** (D42) |
| human affordance × agent decision | `lr:manualOnly` | **declare the affordance** (D49) |

**Pull, then push** is the instance to keep in mind. A computation is a coupling of *requests* and
*answers*; glue them — compute every answer eagerly — and you have written the workflow again. Factor
them: the request for information wins first, the answer to it wins next.

The factoring is *structural and resolved at run time*, which is why it also covers combinations an
author never enumerated. Code can factor too, but only by hand, and frozen at author time; that is
the whole difference.

---

## 2. The catalog

**State — the shared middle (the vocabulary).**

| Pattern | Rule | Antipattern |
|---|---|---|
| **Occasion** | no operation without a prerequisite; happening uses it up | *free-floating operation* — always-applicable, so every controller must account for it (D45) |
| **Goal in the context** | intent is a triple; the user keeps it current | *hidden goal* (`agent_net` §6) |
| **Everything you condition on is a triple** | Markov discipline | *hidden state* — same sheet, different choices (`grounding` §1) |
| **Foreign key** | a reason is a resource from another domain, read, never redefined | *baked taxonomy* — the model explains its own reasons |
| **Projectible atom** | add a term iff the generalization it supports recurs | *gerrymandered disjunction* — a term that supports none (`grounding` §4) |
| **A term must pay rent** | its reduction in residual > its description length (MDL feature selection, §6) | *dimension bloat* — predicates that add variance, not compression |
| **Extract, don't invent** | promote to a shared pack only when two domains need it | *invented upper ontology* (CYC) (`grounding` §5) |
| **A hub is a shared vocabulary** | a shared concept is a **role** in a library pack; a rule names the role, a domain binds it once | *a per-domain word* — every rule that uses it is rewritten per domain (D56, `hubs.md`) |
| **Additive, never amend** | terms grow; an existing term's meaning is fixed | *redefinition* — silently invalidates every learned weight (D49) |
| **One term, one distinction** | a predicate means one thing | *polysemy* — two matches where one was meant |
| **Name the interface** | the signature a decision reads is a named role, not loose repeated properties | *loose signature* — repeated in four operations, drifts |
| **Reference, don't paste** | pass identifiers, never typed text | *quoting bug* — `L'Aquila` breaks the shell argument (`train_planner` §5) |
| **A constraint is a dimension** | a hard constraint is a value on a **declared dimension**; the filters join over *every* dimension, so a new one is knowledge, not code | *a named constraint* — every decision writes the dimension it checks (D55) |

**Transformation — knowledge sources.**

| Pattern | Rule | Antipattern |
|---|---|---|
| **Precondition + delta** | an operation is local; never a script | *wired order* — the procedure sequenced inside the operations |
| **Conditions are operations** | we don't invent a condition language | *DSL* (`train_planner` §3) |
| **Project, don't convert** | build the abstract view beside the source, scoped, and delete it | *convert in place* — the source is never edited by operations (`code_manipulation.md`) |
| **Declarations by default, facts on demand** | heavy facts materialized by operations, not eager derivations | *derive everything* — too heavy (D38) |
| **Validate your own inputs** | an operation building a command checks the values itself | *trust the shape* — shapes only flag the user's edits (`train_planner` §8) |

**Control — the layer that arbitrates.**

| Pattern | Rule | Antipattern |
|---|---|---|
| **Two-level scoring** | decide *between operations* by the state, *within* by parameters; filter early, rank late | *candidate-dependent comparison between operations* — belongs in `lr:where` (D34) |
| **Pull, then push** | a request for information wins; then an answer to it wins | *eager push* — facts nobody asked for |
| **Rescore-only** | downstream nodes reweight/gate/sum; never add, amend or drop a candidate by identity | *a combiner that transforms proposals* (D49) |
| **Split support from score** | a proposer owns *what is possible* (a complete support); a scorer owns *what is preferred* (an order) | *a proposer that encodes preference* — silent truncation; the winner could be below the cut (`agent_net` §2, §4) |
| **Bias is data, capability is code** | a pure-preference node is a fixed, shared composer over explicit bias-data; content (a solver, a matcher) may be arbitrary code | *bias baked in a query* — unreadable and unsteerable (D49) |
| **Prune by ordering, not truncation** | walk an order lazily; stop at the first valid winner | *soft truncation* — the winner could be below the cut (`agent_net` §4) |
| **Stop is a state property** | a no-op that must strictly beat everything (D21) | *inferring "done" from the policy's shape* |
| **Modules talk through the sheet** | requests and answers as data; a pack never reads the domain's state | *reading internals* (D31) |
| **A pack steers by wrapping** | add a node that reads existing scores and adjusts them | *amending a definition* (§5) |
| **Gates name their inputs** | a gate reads what it wraps; the gated node doesn't know it is gated | *a gate that requires modifying what it gates* (D36) |
| **Steer by slot, not by edit** | a node that can be steered reads a *declared slot*, written by a default, a situation rule, or the user | *a baked knob* — the threshold is a literal only an author can change |
| **Announce before execute** | prefer announcing so the viewer sees every state | *racing ahead* — the `show:wait`/sync deadlock |
| **Coverage is a lint** | every agent-eligible operation is proposed | *owned operation with no proposer* (`agent_net` §2) |
| **Bound the universe** | a dynamic name (a role, a dimension) declares the finite set it ranges over, so the analysis is exact | *an open name* — a variable predicate with no declared class reads everything (D33/D57) |
| **Split support, staging and score** | a candidate is owned by a proposer (*possible*), a **marker** (*the region*), and a scorer (*preferred*); a staging gate is a **named marker**, never a silent filter | *unnamed gating* — the support changes with no inspectable reason (§1.15, D49) |
| **Capability behind a boundary** | an algorithm over the graph is a **pure tool** with declared reads and triples out | *an algorithm written as operations* — slow, and it hides its reads (`algorithm_tools.md`) |

**Elicitation and learning — the thin residual.**

| Pattern | Rule | Antipattern |
|---|---|---|
| **Derive mechanical, elicit judgement** | derivations for computed views; asks for inference | *deriving a judgement* — bakes the mapping and hides it (`agent_net` §6) |
| **Elicit the why** | preference is a triple; the chooser never reads the reason directly | *flat reason → choice* (M×N) (`grounding` §2) |
| **Ask, don't refuse** | structural breakage is a lint; ambiguity is a request (§4) | *refuse-at-load* (can't see the data) and *silent pick* (hidden state) |
| **Fill the gap** | each slot walks specified → default → ask → stop | *ask everything* (nag) and *silent default* (hidden state) |
| **One slot, two tiers** | a steerable input is a declared slot; *soft* ones (wants) order, *hard* ones (constraints) drop — each with the same three writers: default, situation rule, user | *a knob per decision* — a bespoke control for each preference and each constraint |
| **Promote a preference to a constraint** | want → rule → veto: a rule raises a want to a hard filter when it crosses a threshold | *a fitted cutoff* — a boundary no one can read |
| **Share the language, not the values** | ship vocabulary and defaults-as-priors; learn the deviation | *weights as ground truth* (`grounding` §5) |
| **Classify, don't compare** | a discard is a ranking label / a coverage gap / an edit | *training on a manual-only pick as a ranking label* (D50) |
| **Granularity-agnostic imitation** | a skip is fine iff its macro is defined somewhere | *teach-every-step* — you learn the teaching policy (`grounding` §1) |
| **Promote the recurring edit** | a repeated direct edit is a missing operation | *"the learner is confused"* (`grounding` §1) |
| **Full support, user-driven states** | train on the whole applicable set, from manual ticks | *feedback collapse*; off-policy autopilot as labels (`agent_net` §7) |

**Verification and safety.**

| Pattern | Rule | Antipattern |
|---|---|---|
| **Findings, not violations** | report through `lr:Finding`; never by breaking a shape | *making the state invalid to report* (D29) |
| **A veto must be total** | a hard filter that can't empty the support (or dropping the last candidate stops) | *a veto that deadlocks* (`agent_net` §5) |
| **State the constraint, share the filter** | the *filter tier* is domain-blind and total; the *constraint* is data — a default, a situation rule, or the user | *a baked-in veto* (only the author can set it); *a learned veto* (`agent_net` §5) |
| **Show the drop** | a veto removes a candidate from the report, so *why* it dropped must be visible | *silent truncation* — the candidate is simply absent |
| **Shapes type, filters judge** | validity is structural; policy is the filter tier | *policy in shapes* — a preference hidden where the net should score it |
| **A message asks, it doesn't edit** | a post describes only its own new nodes | *a message asserting state facts* (D25) |
| **Trust is the reader's** | per-user, per-project, hash-pinned; tools can't forge `lr:` | *model-carried trust or code* (D37) |
| **Deterministic replay** | the context is rebuildable from seed + journal + tools + version | *nondeterministic tools while recording* (D52) |
| **Explicit retraction** | outdated facts are removed only by operations | *automatic truth maintenance* — surprising deletes (`train_planner` §8) |

---

## 3. Where the catalog has holes

The space is not uniform. These four families are thin or missing, and they are exactly where the
M+N bet is hardest.

1. **The tool/sensing boundary — the coupling that does not factor away.** Getting the world onto the
   blackboard is M×N per source. The pieces exist (D42, `pyast`, `sympy_eq`), but no named pattern.
   Candidates: **tools translate, operations decide** (a tool never returns a decision), and **the
   tool is a sensor, not a knowledge source**. The win is on reasoning, not sensing; be explicit.
   **The human is a sensor too:** English rules → packs, and natural-language input → SPO, are the
   same boundary, treated in [`slm.md`](slm.md).
2. **Semantic interaction — the genuinely unsolved one.** Validity (SHACL) stops *invalid* states;
   nothing stops two *legal* operations from producing an *unintended* one. This is the classic
   expert-system killer, and the catalog has only the bare **Veto** filter against it. The M+N
   savings are *purchased by* accepting emergent interaction; this is where to spend the next design
   thought, not on the engine.
3. **Vocabulary stabilization.** *Extract, don't invent* says *when* to promote an atom; nothing yet
   says how a shared pack stays stable and versioned under D49's weight-pinning (§6).
4. **Provenance and identity.** *Project, don't convert* gives the seed (waist nodes keep a link to
   the source), and minted names give identity; **Provenance link** and **Stable names** are not yet
   named as reusable patterns. They are what makes an abstraction auditable and a journal replayable.

> *A note on SKOS — not a decision, not adopted, nothing built (2026-12-08).* One candidate for the
> **guide** half of a vocabulary — the human-facing documentation of terms, as against the machine
> vocabulary the net matches through — is a **SKOS** layer over the shared packs: a `skos:Concept`
> per shared term with `prefLabel`/`altLabel`, `definition`/`scopeNote`, and
> `mappingRelation`/`closeMatch` to reconcile two packs' terms, kept in a separate graph the
> controllers never read. Scoped that way it adds no inference and no matching dimension — it pays no
> rent in §6's sense, and it redefines nothing — but it is still description length, so it is
> *documentation*, not vocabulary, and best counted as such or explicitly left out. Reusing a
> standard rather than inventing a documentation vocabulary is itself *don't invent*. Three traps if
> it is ever adopted: it is a **third source of truth** (lint the concepts against the predicates,
> §7); it carries a little entailment (`related` is symmetric, `exactMatch` transitive), so it must
> stay out of the query graphs or it becomes a shadow reasoner; and `broader`/`related` must not
> drift into the subsumption the net matches through, nor into the reason → preference **value seam**
> (`grounding` §2, §5). It closes none of this hole: SKOS has no version mechanism, so pinning under
> D49 is still open. Recorded only; adopt deliberately, if ever.

---

## 4. Recipes: procedures as data

A **recipe** is a *macro* — a named, shareable, decomposable procedure (`grounding` §3: a skip is a
compiled macro, fine iff the macro is defined somewhere). Today that exists in three places: D22's
`lr:steps` (ordered steps inside an operation), D31's planning pack (a plan in the sheet, a call
stack, `Repeat`/`Until`), and the "make a plan, list of steps, do them, check each one" pattern of
`code_manipulation.md`. The generalization is to make the recipe a **named object over roles**. The
**substrate** a recipe runs on — how its current step is hoisted as a request and answered by a domain
operation — is the request/answer protocol in [`orchestration.md`](orchestration.md). A first *program* is
built in [`layers/core/program.ttl`](../../examples/train-recipes/layers/core/program.ttl).

*A first slice is built: [`examples/train-recipes`](../../examples/train-recipes) (D53) — a `core` library
pack whose `cr:ask` / `cr:close` / `cr:select` are domain-free, with "take the first train by
departure" as a `cr:Selection` triple. The program interpreter
([`layers/core/program.ttl`](../../examples/train-recipes/layers/core/program.ttl)) is built for
**sequence** (`cr:first`/`cr:next`), **subgoal** (`cr:Call`: the parent parks, a child run serves
the sub-recipe, `cr:finishCall` resumes the parent — the reentrant call of
[`orchestration.md`](orchestration.md) §8), and **roles**: the recipe `cr:pickBest` names only
roles (`rc:link`, `rc:option`, `rc:order`, `rc:lookup`, `rc:commit`), a project binds them with a
`cr:RecipeUse` (a role is bound by a triple whose predicate *is* the role, `?use rc:option
train:Train`), and the interpreter resolves each through the run's use. Tested by a second use over
a different domain (`test_train_recipes.py`: the second-app rule, [`grounding.md`](grounding.md)
§5). **Control** is the last kind: **branch** is built (`cr:Branch` — a role-bound condition takes
the `cr:then` arm when the thing has the property, else `cr:else`; two ops, the shape of
`finish`/`finishCall`), while **`repeat`/`until`** wait on the loop-breaker (`orchestration.md`
§5), since a back-edge that does not converge otherwise spins the autopilot.*

### A domain-free language, interpreted by a pack

> **A recipe language = a vocabulary + SHACL shapes (its grammar) + a pack of operations (its
> semantics).** A recipe is a *program* in that language; the pack is its *interpreter*. The program
> is data; the interpreter is behaviour, installed once.

The language is **domain-free**: instruction *kinds* are `act` (apply a verb-role), `select` (bind a
role by a criterion), `control` (sequence / repeat / until / branch) and `subgoal` (invoke another
recipe), plus the ladder and `lr:Clarify`. Only the **role bindings** name a domain.

```turtle
# A program in the language (placeholder namespace rc:).
rc:takeFirstOf a lr:Recipe ; rdfs:label "take the first {option} ordered by {order}" ;
  lr:roles "option" , "order" , "action" ;
  lr:steps ( [ lr:do rc:Identify ; lr:over "option" ; lr:by "order" ]
             [ lr:do rc:Apply    ; lr:over "option" ; lr:using "action" ] ) .

# The domain binds the roles (knowledge: no blank nodes, D28).
train:takeFirstTrain a lr:RecipeUse ; lr:recipe rc:takeFirstOf ;
  lr:roleOption train:Train ; lr:roleOrder train:departs ; lr:roleAction train:choose .
```

### Interpretation is runtime pull-then-push, not compilation

The recipe is **interpreted on the tick loop**, not lowered to SPARQL:

- the **program counter is a request** — the current instruction is what the next pull is about;
- an **instruction kind is not a dispatch table in code** but the precondition of an interpreter
  operation, so the pack's operations *are* the interpreter and the plan is the program+environment.

Three consequences a compiler would not give: **partial programs are executable** (a gap becomes a
request, §below); **the assembly interleaves during execution** (defaults, clarifications and
rescorers act mid-program — the recipe is a skeleton the net steers); and **the correctness burden
moves to the ladder, the validity gate and the lints**, not compiler correctness. It also keeps
D28's unopened box shut: a recipe is a *program*, while the language and interpreter are
*definitions* (a pack) — so "definitions inside the sheet" stays undecided.

### Ask, don't refuse — and fill the gaps

"Take the first train" is not one instruction: `take` is an **act** (a bindable operation) and
`the first train` is a **select** (enumerate, order, pick) — an act with an underdetermined object.
The heart of it:

> An instruction is a *goal*, not a call. The engine resolves it by refinement, never by
> pattern-matching the phrase. "First" is not understood; it is *named*.

A select that cannot rule the candidates out **posts a request instead of an answer** — the
ordinary ask of `agent_net` §6, triggered by a pull the push could not satisfy:

```turtle
# The select could not rule it out: a request, not an error.
gen:c1 a lr:Clarify ; lr:from train:takeFirstTrain ; lr:over train:Train ;
  lr:by train:departs ; lr:among gen:FR9612 , gen:ICE8823 ; lr:status lr:Pending .

# The reason is the survivors' shared value on lr:by — structure, never free text.
gen:FR9612 train:departs "08:10:00"^^xsd:time .
gen:ICE8823 train:departs "08:10:00"^^xsd:time .
```

- **Reason is structure, not prose.** There is no `lr:why` field; the reason *is* the criterion, the
  survivors, and the value they share. If a sentence is wanted, it is rendered (a `lr:Say`).
- **Every gap walks the same ladder:** `specified → default → ask → stop`. Defaults fill the
  conventional gaps (a `norms` pack, overridable, `grounding` §5); the ask handles the values; the
  stop (D21) makes the ladder total, so it can never deadlock. A gap-fill is itself a decision and is
  **recorded** (`gen:c1 lr:resolvedBy tl:defaultOrder`), or it is hidden state.
- **The answer is data, and may be a recipe.** A clarification carries a value *or* a sub-recipe
  (`gen:c1 lr:answer tl:byCheapestThenEarliest`); both execute through the same machinery, so
  resolution can recurse (bounded by the call stack and "an answer must change the state, else
  default or stop").
- **Resolve-first is procedure-independent.** One generic controller makes a pending request win;
  the *task* declares what it consumes, so no domain vocabulary appears:

```turtle
lr:resolveFirst a lr:OperationController ; rdfs:label "resolve pending requests first" ;
  lr:query """SELECT (5 AS ?score) WHERE {
     GRAPH lr:action { lr:this lr:operation ?op }
     ?c a lr:Clarify ; lr:status lr:Pending .
     ?op lr:resolves ?c }""" .
```

A pending clarification is an **occasion** (D45): the resolve operation requires it and uses it up,
so the request is a candidate only while it exists, and consuming it resumes the procedure. The same
shape as D10's tool approval and `show:pace` holding the solver back: **the control layer prefers
pending requests, and consuming one resumes the flow.**

### The trust boundary

**Pack the behaviour, post the content.** Because a recipe is a *program* interpreted by an installed
pack, a user-supplied recipe at runtime is **data** — a paste (D40) or a message (D25) — not a model
edit. It needs no unlock, and it is as safe as a controller (D9). The only step that stays gated is
the **effectful** one: a recipe that reaches the world still needs tool approval (D10). The boundary
does not vanish; it relocates to the outside world, where it belongs.

### Lints

As in §7: a recipe with an unbound **role**, an instruction with no **kind**, a `select` with no
**home** (deterministic in `lr:where`, or soft as a controller), a `subgoal` with no recipe — each is
a load-time lint. This is where the static checks live; *ambiguity* is not refused here, it is asked
at runtime.

---

## 5. Wrap, don't amend

Higher layers **add and wrap**; they never edit a lower layer's definitions.

- It is the same rule D49 already imposes on candidates — a rescorer "never add, amend or drop a
  candidate *by identity*; they only change scores." Amending a definition is the *static* analog of
  amending a proposal, and forbidding one while allowing the other would be inconsistent.
- It already works for proposers: D36's "a pack that adds a gate needs nothing from the packs it
  gates" (`show:pace lr:input rs:solver`). The base is untouched.
- **The vocabulary especially** must be *additive, never amended*: existing terms are depended on, and
  D49 pins learned weights to the model version, so redefining a term silently invalidates them. If a
  term's meaning truly must change, that is a new **pinned version**, not an override.
- **The one thing to build:** let the **net wrap controllers**, not only proposers. D49 already calls
  the net "a DAG of score functions"; completing it means a higher layer can neutralize or reweight a
  base controller by inserting a node, without editing the base or even `lr:active false`. A base
  controller is then never *removed*, only *neutralized* — so its score and the wrapper's effect are
  both visible in the net's report, which is the explainability a blackboard needs.

> *Doc fix:* `grounding.md` §5 said packs cannot extend packs (D19). That is stale: D28 is built and
> says *"packs can extend packs."* The real gaps are version pinning on `lr:extends` and
> installing/disabling a layer without deleting it.

---

## 6. Efficiency: generativity × selectivity, and MDL

The M+N bet has a number. Model the system as a labelled transition system — states are valid sheets,
rules are operations. For a rule set *R* of description length *D*, with branching factor *b* and
tick limit *L*:

> **Generative efficiency G ≈ L·log₂ b / D** — bits of trajectory per bit of rule.

Rules are **linear in *D*; behavior is exponential in time**. So "huge trajectories from few rules"
is generic, not special. The M+N claim is an accounting identity: a workflow's description length is
proportional to the **(situation, action) pairs it writes**, M·N; a blackboard's to the
**situations it names (M) plus the actions it writes (N)**, M+N. The gain is the average number of
actions relevant per situation — D34's "don't compute cross products", as arithmetic.

Generativity alone is noise, so the meaningful quantity is a product:

> **E ≈ G × S**, where *S* is **selectability** — how cheaply the net steers to the desired subset.

**The two knobs are dual.**

- **Vocabulary = the generative axis (raises the ceiling of G).** Its optimal size is an **MDL**
  optimum: minimize `L(V) + L(traces | V) + λ·Maint(V) + μ·Interact(V)`. Below the required atoms is
  a **bias floor** (Fodor's ceiling, `grounding` §4); above them, description length, maintenance
  (each term is a versioned dependency) and interaction (each predicate is a matching dimension)
  grow. The optimum is where the floor meets that slope. Computable as a proxy: **add a term iff it
  lowers total description length**, with the *two-domain* rule as the regularizer.
- **Shapes = the selective axis (raise the precision floor of S).** A shape is a predicate over
  states that *removes* trajectories. Its optimum is a **precision/recall** tradeoff:
  `validation cost + α·FP·(cost of blocking) + β·FN·(cost of noise)`. Too loose and *S* collapses
  (the expert-system death); too tight and *G* drops, to the point of deadlock. **A shape earns its
  keep iff the trajectories it prunes are all undesired.** Structural shapes are near-zero false
  positives; policy vetoes are the deliberate precision tier (`agent_net` §5); and *local* shapes
  (D32) bound the validation cost.

**Ceilings, kept honest.** (1) **Vocabulary**: no number of rules reaches a kind not in the atoms
(Fodor). (2) **Interaction**: *N* independent rules give 2^*N* interacting subsets, so *S* degrades
as *N* grows unless validity, vetoes and arbitration grow with it. (3) **Undecidability**: rule sets
are Turing-complete, so *B* and termination are bounded and estimated, never computed. (4)
**Runtime cost**: a succinct generator is expensive to evaluate — matching is ~O(|R|·|S|), which is
what RETE/DBSP-style incremental matching attacks. The trade is authoring (M+N) bought with compute.

**Measurement is the same two-number experiment the repo can already run:** the **dream** (D49 §8)
estimates **G** (distinct reachable/solvable trajectories per rule); **replay agreement** (D51)
estimates **S**. The vocabulary sets the ceiling of both; the shapes set the precision floor.

---

## 7. Patterns are lints

A pattern becomes real when it is **checkable at load**, and the repo already does this: *coverage*
is a lint (D49), *a controller that can't rank within an operation*, *a controller that reads the
resulting state* (D34/D36), and the CLI's lint (D29). Antipatterns that can be named should become
lints — a recipe with an unbound role, an instruction with no kind, a `manual-only` operation that is
also `lr:proposes`-owned, a vocabulary term defined in two sources.

And the patterns that *cannot* be checked — **semantic interaction**, **when to ask**, **which
default is conventional** — are honest open questions, not rules. They are where the design should
stay a *judgement*, and where `grounding.md` §3's is–ought seam lives.

---

## 8. Open questions

1. **Semantic interaction** (§3.2): is there a pattern — beyond vetoes and arbitration — that bounds
   the unintended trajectories two legal rules can produce? This is the load-bearing one.
2. **The tool/sensing boundary** (§3.1): name it, and say plainly where the M+N win stops.
3. **Vocabulary stabilization** (§3.3): how a shared pack stays versioned and stable under D49's
   weight-pinning.
4. **Layered override** (§5): confirm the answer is *wrap, never amend*, and build the net that wraps
   controllers.
5. **The ladder's ordering** (§4): what makes a gap *conventional* (default) rather than *a value*
   (ask) — declared, not computed.
6. **The vocabulary optimum** (§6): how *close* the MDL proxy can be computed, and how a shared term
   is retired once it stops paying rent.
7. **The promotion boundary** (§2, *Promote a preference to a constraint*): when does a want become a
   veto — what rule, on what threshold, and how is the promotion made visible and undoable?
8. **The slot vocabulary** (§2, *One slot, two tiers*): how want slots and constraint slots are named,
   typed and versioned together, so a pack ships both without shipping values.
