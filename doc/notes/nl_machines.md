# NL machines: statements, a compiled map, and ports

> **Design note** — the end goal, and its point is the **binding** (§4a): everything in natural language,
> where a pack's terms are bound to **lower packs' terms by the vocabulary itself, at run time**, so packs
> compose without knowing each other and a lower pack is swappable with no consumer changed. Each pack
> carries a set of **statements**; a project is **preprocessed** into a **map of the vocabulary's
> dependencies**, which carries **weights** — where the **learned** part has its place; a statement that
> needs a computation **calls** a tool (§3b), and one a machine cannot take **spawns** a machine (§5a).
> The **architecture** (machines over channels, a router at each receiving end) is its own note,
> [`channel_routers.md`](channel_routers.md) — **tentative, and to be settled first**. Nothing here is
> built beyond the pieces named in §8; this note fixes the form and the probe (§10). 2027-01-01.

*Read with [`router.md`](router.md) (the vocabulary-first router),
[`assemble.md`](assemble.md) (the six steps, the landings, the voice, the ask threshold),
[`translations.md`](translations.md) §6/§9 with D60 (compile the paths, look them up at run time),
[`machine building machines.md`](machine%20building%20machines.md) #12/#14,
[`hubs.md`](hubs.md) and [`nl_mapping.md`](nl_mapping.md) (the bridge: the packs are the grammar), and
[`patterns.md`](patterns.md) §4 (the ladder).*

## 1. The form, in one page

- **a pack is a set of statements.** A statement is written in natural language and has two faces: an
  **identity** (a term, so the machine can key on it) and a **surface** (the words, so a sentence can
  reach it). A pack's statements are either **offers** ("an empty cell in a live game is playable") or
  **asks** ("I need to know which cells a player may take");
- **a project is assembled from packs**, and then **preprocessed** into a **map**: which ask another
  pack's offer answers, and how many steps the answer takes to reach the **floor**. The map carries
  **numbers** — a weight per answer, a cost per step — because that is the only thing a learner needs
  to touch;
- **and the point of all of it is the *binding* (§4a)**: a pack's terms are bound to **lower packs'
  terms by the vocabulary itself**, at run time, when a statement arrives on a channel — **nothing
  declares which pack lowers to which**. That is what makes packs composable without knowing each other,
  a lower pack swappable with no consumer changed, and "the floor" something *this* project's packs
  decide;
- **at run time the router reads a sentence and the map answers two questions**: *which statement is
  this?* (the surface match, with weights) and *what is the path from here to the floor?* (the map's
  edges, with costs). The **assembler** then fires the steps along that path, in order;
- **the floor is the few library packs and the tools**, so the regress is finite. A statement with no
  path to the floor is the **ask** — never a guess;
- **a tool is *called*, and it has a form of its own.** A statement can say so explicitly — **call** the
  tool **T with** its arguments — and a pack may also wire one of its offers to a tool it declares, so a
  speaker need not name it. The map then has an edge **statement → a call**, which the loop performs
  (§3b: the one action that had no form);
- **a port is a named place a statement reads or writes.** A **step** is a transducer: statements in,
  statements out — or an output onto the floor. So a machine is a dataflow of statements, and a rule is
  a *statement* transducer. This is the spine we already have (a rule is a shape transducer, a machine
  a dataflow of shapes), with **statements in place of triple patterns**.

## 2. The first version: triples as data, and the channel is the design point

**The core of this design is what happens in a channel between machines — not what a channel carries.**
And a first version can carry **triples**, as the engine already does: D25's own sentence is *"It's just
triples in the sheet. Matching, SHACL, controllers, the journal and undo need no changes."* The property we
wanted from "the payload is not RDF" — that the content is not *shaped* into state — is already achieved
by **what a message is**, not by a different substrate:

> **A message is a request, not a fact.** It describes itself with its own new nodes and never restates
> facts about state subjects. `gen:m1 cmd:task :t1 ; cmd:status :done` *asks* for a change;
> `:t1 :status :done` inside a message would *be* the change.

So in the first version: **the content of a channel is a message (triples about its own new nodes), the
surface a person reads and writes is `lr:text` (D25's optional human-readable text, D14), and the design
point is the channel**: who consumes a message, and what that consumption *does*. The *text* payload —
a message whose content is a sentence rather than a small graph — is a **separate axis**, deferred: it
changes what a message *holds*, not how the channel behaves. And the **controlled form** (§3a) is then
what turns a person's sentence into a message in the first place — the sentence → shape → triples bridge
that already exists (`nl.py`, `mapping.py`, D23) — not a form of the payload.

The structure/content split remains, stated for this substrate:

| | the structure and the envelope | the content |
|---|---|---|
| **what** | packs, statements (their identities), ports, wires, tools, weights, and a message's channel, class and reply-to | the message's own new triples (a request: its parts) |
| **form** | RDF — ordinary model data: loadable, shareable, inspectable | RDF — but a **message**, never a claim about state (and `lr:text` for the human surface) |
| **read by** | the loader, the preprocessing, the loop's dispatcher | the consumers at the channel |
| **checked by** | the shapes and the signature (fit, rent) — and the shapes on a message's own class (D25: a shape validates a *command*) | the trace, and the description's **examples** |

**And the ports are channels, which is D25, already built.** The engine has had input and output channels
since D25 (2026-11-28, `channels.py`, the API's `POST /api/in`, `lr send`, `get_messages`): a **message
is a resource on a channel** — `gen:m1 lr:channel lr:in ; a cmd:AddTask ; lr:text "write D25"` — the
model's *operations consume `lr:in` messages and insert `lr:out` messages*, a reader acknowledges an
`lr:out` message by deleting it, and `lr:Say` with `lr:text` and `lr:replyTo` is how a machine **answers
in words**. Two properties of that convention matter here:

- **a post may only add triples about its own new nodes**, so a message can **ask but never edit the
  state** — which is exactly the discipline a *statement* needs, and why `lr:in` is safe to open;
- **`lr:in` is not privileged**: a person's command, a tool's call and another machine's post all arrive
  the same way. The user's channel is **one seed among many** (a special case only in that it is fed from
  outside), which is the composability claim stated in the smallest possible way.

So **a statement *is* a message**, and the four pieces of §3 are its four faces: the message's **node
and type** are the statement's identity, its **`lr:text`** is the surface, the **envelope** (`lr:channel`,
`lr:replyTo`) makes it an offer, an ask or a call, and its **parts** (`channels.parts`, the minted nodes
it owns) are its slots. Nothing in this design needs a second object for "a statement".

And **a machine's port is a channel** in the same sense: a machine reads the messages that arrive and
inserts the messages it speaks. What is new is only *what is done with a message no machine claims*:
the fallback ladder **process → route → assemble → ask** — a machine's own rules first, then the
**router** (which machine *is* this for?), then the **assembler** (there is no such machine: build one),
and the **ask** when all three decline. That is the same shape as the tick's own ladder
(**match → translate → search**), one level up.

## 2a. The picture: machines, channels, shapes — and a router at each receiving end

The architecture, as stated: **the system is a set of machines that talk over channels, and what flows in a
channel is a shape.** At the **receiving end of every channel there is a router**; it processes the shape
and does one of two things: it **delivers** it to the machine at that channel, or it **interprets** it to
**spawn a new machine**. A spawned machine is usually spawned *at that channel* — so the channel becomes its
**input** — though not always: some machines need **several inputs**, and then the spawn binds more than one
channel. **The descriptions of the machines to build are in packs.**

In the vocabulary the repo already has:

| the picture | the vocabulary |
|---|---|
| a **shape** on a channel | a **message** (D25): its own new nodes — a *request*, never a fact |
| a **channel** | `lr:channel` with a port term (D25's `lr:in` / `lr:out` are the **edge** pair) |
| the **receiving router** | a component at that channel — one per channel (the router's *receiving* half) |
| **deliver** | the machine's own rules consume the message (D25: the model's operations)
| **interpret to spawn** | a pack's machine **description**, matched by the shape's vocabulary; the spawn is a **journalled state write** (`assemble.md` §8: the mid-run activation, data-only, no version change) |
| **the descriptions are in packs** | the `asm:` description vocabulary with the landings, shipped per pack (`assemble.py`) |

**Two levels of routing — keep them apart, and both exist already:**

- **which channel?** — the *sending* decision. A person's sentence arrives on the boundary channel
  (`lr:in`), and the global router (`router.py`: vocabulary-first; a shared word asks) puts it on the
  channel of the machine it is *for*. That is "which machine is this for?", decided **before** the shape
  moves;
- **deliver or spawn?** — the *receiving* decision, at the channel. The shape is already at the right place;
  the channel's router only decides whether a machine is there to take it (**deliver**) or whether one must
  be built (**spawn**). And when neither can be done — no machine, and no description whose vocabulary
  matches — the outcome is the **ask**.

So the four-step ladder from §2 collapses: **deliver | spawn | ask**, decided **per channel**, with "route"
living on the *sending* side. That is also why the payload does not matter to the mechanism: a channel
either has a consumer or it does not.

**A spawn wires channels, and that *is* the "several inputs" case.** A description says what the machine
needs; the spawn connects **a channel per input**. Normally one of them is the channel whose router spawned
it. The others must be **obtained**, and the vocabulary already has the answer: **post a shape on the
missing input channel** — a request (D25: a post may only add, so it asks and never edits), which whatever
machine sits at that channel answers, with `lr:replyTo` relating the answer to the request. So a spawn
obtains its other inputs **by asking for them** — the same protocol the ask waist uses (`ask.md`,
`req:Request`), and what the recipe's `rc:asks` does at the step level. In other words: **the ask is how a
spawn gets its other inputs**; the multi-input case needs no new mechanism.

Two consequences of that substrate, both deliberate:

1. **the content is not shape-checked** — the envelope is (SHACL sees a message like anything else, so a
   shape on the message's class validates a *command*: D25 says so), but `lr:text` is a plain literal and
   no shape constrains its meaning. So the content's correctness comes from the **trace** (which step did
   what) and from the **check** (the examples that must hold after the flow rests);
2. **the run is explainable by its trace and its channels**, not by a graph dump: which message sat on
   which channel, which machine consumed it, what it put on which channel — the same record the per-tick
   explanation and the diagnostic machine already keep for triples, one level down.

## 3. A statement: identity, surface, kind, slots

Four pieces, and three of them exist today:

- **identity** — a term (an IRI). The map is keyed on it, so routing is decidable and the map is
  shareable between projects. *(Today: a term with `asm:says` is exactly an offer; an ask is a
  `lr:requires` term, which has **no words** — the gap.)*
- **surface** — the words, with `?name` holes whose values are declared slots. *(Today: `asm:says`
  with the shared number words, `asm:word` / `asm:number`; the prompt parser is already a fixed loop
  over surfaces, no table in code.)*
- **kind** — offer or ask. Both are statements: an ask is a statement nobody in *this* pack answers.
  *(Today: offers have surfaces; asks do not.)* **And the kind is not free: it is the sentence's
  *form*, introduced by a keyword — see §3a.*
- **slots** — typed arguments (a number, a term, a cell) that the surface's holes fill, and that the
  step passes on. This is what keeps the text from being shapeless: the *transducer* declares its
  input and output slots, in structure.

So a pack is a pair of sets (offers, asks) over one vocabulary, and the **map's edges are ask → offer**,
found by the vocabulary on the shared term — never written by the pack author.

## 3a. The controlled form: keywords, and the registry is a pack

The sentences are **free in their terms, not in their grammar.** A small, **closed** set of **keywords**
gives each statement its **form**, and the machinery reads the form to know what it is looking at. The
keywords are the *machinery's own* — never a domain word (the router's existing rule: *"a domain word
would let a command misroute as a description"*) — while the words *between* them are the pack's, matched
by the surfaces and expanded (§5). So "NL" here means **controlled NL**: a keyword leads, the vocabulary
fills.

The forms, with what each **builds** and the engine concept it lowers to. Almost none of this is new —
it is the *authoring* form of things that already exist:

| a sentence led by | builds | the concept it lowers to (and its state) |
|---|---|---|
| ***when*** A, ***then*** B (B is a **fact**) | a **judge** — a rule with an input port and a derived output port | an `lr:Judge` carrying `rl:when` / `rl:then`; **built** (`rules.py`, `judges.py`) |
| ***when*** A, ***then*** do B (B is a **change**: delete/insert) | a **move** — a scored change that competes | an `lr:ActionProposer` carrying `rl:when`; **built** (`read_action`; a judge is add-only, `rule_triples.md` §6) |
| ***requires*** X / ***needs*** X | a **requirement** — a port left open, in words | `lr:requires` **with a surface**; **half** (the term exists, the words do not) |
| X ***is*** Y / a pack ***offers*** X | an **offer** — what it can answer | `lr:provides` + the voice (`asm:says`); **built** |
| ***prefer*** A ***over*** B / ***weight*** n | a **preference** — a number on an edge | `lr:weight`, `asm:cost` / `asm:fidelity`; **built** (weights as data) |
| ***ask*** who / what / how many … | an **ask** — a question | the ask waist (`req:Request`); **built** |
| ***call*** the tool T ***with*** its arguments | a **call** — a computation outside the rules (a synchronization point on the edge) | `lr:Tool` (`lr:command`, `lr:pure`) with `Engine.run_tool` (a **pure** tool, run while the machine is built) or the **call** component (a tool that is not pure, run at run time, journalled); see §3b |
| ***first*** … ***then*** / ***next*** … ***if*** … ***else*** … | a **sequence** — a step order | the recipe pack (`rc:first` / `rc:next` / `rc:when` / `rc:then` / `rc:else` / `rc:asks`) and its interpreter machine; **built** (`examples/recipe`) |

Three properties make this the right seam:

1. **the keyword decides the *form*, and only the form.** Which concept a sentence becomes (a rule, a
   move, a requirement, a tool call) is read off its leading keyword; *what it means* is entirely the
   pack's terms. So the grammar stays tiny and closed, and the vocabulary can grow without touching it —
   exactly the house law (*the language never grows: you add a kind, and it composes*; one loop, N
   kinds);
2. **a form carries its own ports.** A `when / then` reads what its `when` names and writes what its
   `then` names, so its **input port and output port are computable** from the sentence — the engine
   already does exactly this for a judge (`readsets.py` computes a rule's read set and its derived
   predicates from the text). So a statement declaring ports is *derived*, not extra authoring;
3. **the recursion happens at the ports.** A rule's ports name **terms**, and a term is a statement: it
   is matched against the packs' surfaces and expanded in turn (§5). So "when a player forms a line of 4,
   then the player wins" expands its own two ports — "a line of 4" (the `grid` pack's line) and "the
   player wins" (the `game` pack's win) — and the rule that comes out is the one the game pack already
   ships. That is the recursive expansion, working *through the sentence's own form*.

**And the registry is a pack** (data, not code): each kind declares its **keyword and aliases**, the
**role** it builds, the **engine concept** it lowers to, and its **verifier** (form *and* meaning). The
authoring path already has precisely this object at the *document* level — `authordoc.py`'s section
kinds, in a registry meta-pack, each with an element kind, a target layer and a verifier — and the recipe
pack already has the control words at the *step* level. This design's move is to put the same registry
**inline in the sentence**: the heading becomes a keyword, and the sentence keeps its words. A **new
kind** is then a data change to the registry pack (with its verifier), which is how a language grows
here: not by growing a grammar in code, but by adding a kind as data.

What the machinery needs from the registry, per kind: (a) **what it builds**; (b) **where its ports
are** (computed from the sentence, for a rule); (c) **when it may fire** (a judge on its read set's
staleness, a move in the competition, a requirement only at assembly time); (d) **how it is verified**
(the form's lint and the meaning's example).

## 3b. The call: the one action that had no form

Every *action* a step can take is now a form — **derive** (`when / then`, facts), **change**
(`when / then`, a delta), **require**, **offer**, **ask**, **prefer** — except one: **performing a
computation outside the rules**. That was left as a *hint in the words*, which is the weakest place for
it, because a hint is matched and can be missed or half-read. Give it its own keyword — ***call*** the
tool **T with** its arguments — and it becomes a **form**: decided by the keyword, verified by the
registry, refused when it cannot be honoured, never guessed. It is also the *sentence form of the
assembler's own third grade*: `assemble.md` §10 already has *select* / *bind* / **compute**, and
*compute* is exactly "the caller names the tool".

Three things make the call a good kind rather than a special case:

1. **its ports are the tool's slots.** The tool is declared the ordinary way (`lr:Tool` with
   `lr:command` and `lr:pure`, D59), so the statement's arguments are that tool's declared arguments
   (`Engine.run_tool(tool, args, state)`); the **input port** is the argument set and the **output port**
   is the result. A call whose arguments do not line up is a **refusal at the compile**, with the reason;
2. **the purity flag already decides which phase it belongs to.** A **pure** tool may run
   **speculatively**, while the machine is *being built* (the build-time call — the *compute* grade, `run_tool`
   with `lr:pure`: it returns facts and commits nothing, `bench_tool_purity.py`). A tool that is **not**
   pure is a **side effect**, so it belongs to the **run**, as a **call component** — the
   synchronization point on a clock edge that the circuit note still owes (snapshot the arguments, act
   outside, inject the result, journal it). So one kind, two phases, and **no new flag**: `lr:pure` is
   read once more;
3. **the floor wins where the floor can answer.** A word like *count* or *sum* should reach a **library
   pack's offer** (the floor), which already computes it with its own in-process tool — not a `call`.
   The map's costs decide: the floor's offer is cheap (and declarative), a declared tool is dearer, so
   the library is preferred unless it has no answer. That keeps the claim honest — the machine bottoming
   out at **library packs, and tools** as the escape hatch, not the first resort.

So the complete set of actions a statement can take is: **derive, change, require, offer, ask, prefer,
call** — plus the **sequence** words that order them. That is the whole vocabulary of the substrate, and
the call was the piece missing an explicit form.

## 4a. The point: binding a pack to lower packs at run time, through common vocabulary

This is what the design is *for*. Today a pack's lowering is **declared**: `lr:requires` names a term, an
assembly pack ships the landings, and `lr assemble` compiles them once into `assembled.ttl`. The claim here
is that the lowering should be **found from the vocabulary** and **applied when a statement appears**:

- **a binding is a reading** — a costed path from a *higher* term to a *lower* one. A `vocab:refines` edge
  is a cost-0 swap, an `lr:Translation` a collapse or an interpose with its `asm:cost` / `asm:fidelity`, a
  hub **role** the degenerate cost-0 case. The machinery exists and is proved: the one-vocabulary relation
  compiled into judges (D61), the readings' bounded search with cost and fidelity, the **compiled lookup**
  (D60: compose offline, verify by a differential test, tie to the version, **look up first** at run time),
  the **ask threshold** past which a lossy binding is refused, and the glue's *cheapest* reading;
- **the unit changes, and it gets simpler.** Today a reading is between *shapes* — a graph pattern read as
  another graph pattern, with joins and filters. Here it is between a **statement's vocabulary** and a
  lower vocabulary: a message names a finite set of classes and predicates, so a binding is a small,
  **enumerable** resolution — no graph matching at all. (The sentence → shape → triples bridge already
  turns a person's words into that finite set: `nl.py`, `mapping.py`, D23.)
- **the binding happens *at the channel*** — when a message arrives. So a channel *is* **the place a
  binding is chosen**: its consumers resolve the message's vocabulary to their own, to another machine's,
  to a lower pack's leaf — or to nothing (then the **build**, or the **ask**). That is why "what happens in
  a channel" is the design point (§2), and why the channel is essentially the only new thing needed.

What that buys, each with the law already in the house:

| the claim | the echo |
|---|---|
| **swapping a lower pack changes nothing above** | *the places are the contract* — the substrate swap, and no consumer changed (`state.md`) |
| **one higher pack binds to *different* lower packs in different projects** | normal **pluralism**: meaning is per-machine, per-project (`bench_coordinate.py`) |
| **two packs that never met compose when their words meet** | the substrate is *uniform* and *open*; composition is place-sharing (`assembly.md` §7) |
| **a binding is costed; a lossy one past the threshold asks** | `asm:cost` / `asm:fidelity`, the ask threshold (`assemble.md` §3.3) |
| **"floor" is relative to *this* project's packs** | the map is per-project: assemble the packs, then preprocess |
| **the learned part lives on the bindings** | the map's weights — which reading, which path — fitted, not hand-tuned |

And the honest boundary: a binding that *invents* (an interpose) or *loses* (a collapse) is exactly what
the ask threshold exists for; and a binding the vocabulary cannot find is the **build** (the engine makes
the machine) or the **ask** — never a guess.

## 4. The preprocessing: the map, and why it is a compile

The preprocessing takes the project's packs and produces a **map**:

- for each **ask**: the offers that answer it, ordered by the weights on the pack's statements, with
  the **cost** of the step that does it;
- for each statement: the **paths** to the floor (a **shape** leaf — a library pack's primitive — or a
  **code** leaf: a pack's own algorithm judge, or a declared tool's call), with the composed cost;
- the **refusals**: an ask nobody answers, a path that would revisit a statement (a cycle), a step whose
  slots do not line up — each reported with its reason, never guessed.

This is **a compile, and the system already has that pattern exactly**: `compile.py` (D60) composes the
authored translations pairwise into **verified macros**, keeps the cheapest composite per pair, checks
each against the chain it replaces (a **differential test**), and ties the table to the **model
version**. At run time the tick **looks the macro up**, then falls to the bounded walk, then to the
search — "look up, walk, search, never promote". The vocabulary map is that same step, one level up:
compose the statements, keep the cheapest path, verify by walking the same expansion, tie it to the
version. So there is no new machinery to invent — the *shape* of the invention is already in the code.

And the **weights** live on the map's edges. That is the learned part: not a model of language, but a
set of numbers over the vocabulary — which answer, which path, how costly — fitted from what works.

## 5. The run: the loop at the ports

- the **state** is a bag of statements: tokens, each with an identity and its slots filled;
- the **loop**: take a token, look it up in the map, fire the step, push what it produced (new
  statements, a floor value, or a call), and record the step in the trace; stop when only floor tokens
  remain; the **visited set** stops a statement being expanded twice and the **depth bound** stops a
  runaway;
- **the clock applies, unchanged.** A step is a component; a **pick** decides where several answers
  compete; a **call** is the tool — a **synchronization point** (snapshot the arguments, act outside,
  inject the result), which is the one component the circuit note still owes. This is why the design is
  not a second engine: it is *the same clocked machine*, with statements as the tokens, and the
  payload text carried on the wires instead of triples;
- **a machine can be an NL transformer** (the router is the first one: text in, a decision out), so the
  same loop serves "process this sentence" and "build me the machine for this sentence". That is the
  recursion: what happens to the prompt happens at every port.

## 5a. The flow *causes* the build — and the vocabulary's height decides compute or build

A statement is **data flowing in the system**; nothing about it is imperative. But the system has
consumers that act on it, and two of them are machines about machines — the **router** (which machine is
this for?) and the **assembler** (there is no such machine: build one). So routing and assembling are not
*decisions only*, they are **effects**: a statement consumed by them **causes a machine to be built**, as a
**journalled state write** — which is exactly the mid-run activation already built (`assemble.md` §8: a
judge diagnoses, an override move fires, the write commits; assembly is data-only, so no model edit and no
version change).

What decides **whether** a statement is *computed* or *built for* is **the height of its vocabulary**:

- a statement whose terms are **all floor** (the library packs and their tools) is **computed**: the map
  has a **leaf**, the engine derives it (a shape) or calls it (code), and **nothing is built** — a value,
  or a spoken text, comes out;
- a statement carrying a **higher pack's** term has **no leaf**: the map has **steps**. Consuming it
  **materialises machinery** — the pack's offer becomes a **component**, its ports become **channels**,
  and the statements it emits are routed in turn. *That* is the recursive build of "more complex
  machinery", and it *terminates* because each step's output is **lower**: the height **strictly
  decreases** towards the floor.

Three things follow, and each one strengthens the design:

1. **termination is a well-founded order, not a depth bound.** The base case is your first case
   (library-only → computed); the step is your second (higher → built). So the compile can **refuse** a
   pack whose expansion does not descend — the cycle rule, made sharp: *a cycle is an expansion that does
   not strictly descend*. The run-time visited set then becomes a safety net, not the argument;
2. **the map's most important edge label is *leaf* or *step*** — so "compute or build" is a **lookup**,
   not a search (D60's look-up-first, one level up). The map is a **stratified dependency graph**: leaves
   at the bottom, steps above, each edge costed and weighted;
3. **the outside can *ask*; the engine *builds*.** D25's posting rule is the protection: a post may only
   add about its own new nodes, so **a message can ask for a build but never perform one** — the
   *assembler* consumes the statement, and the build is the **engine's act**: journalled, undoable, and
   subject to the user's approval for effects and for code bytes (D10 / D37 / D59). "A statement causes a
   machine to be built" never means "a poster builds machines".

So the whole thread is one substrate: some components **derive** facts (a judge), some **compete** over a
change (a move), some **call** code (a tool), and some **build** components (the router and the
assembler) — the same tick, the same channels, the same rule (one driver per place).

## 6. The floor: a leaf is a shape or a code

The floor is where the expansion stops, and **a leaf is of two kinds** — the same dichotomy the engine has
had from the start:

- **a shape** — a *declarative* leaf: a rule or a pattern over the structure (a judge's query or its
  `when / then`, a library pack's primitive: a value, a count, a sum, a set, a period). It is *matched*:
  the structure carries the answer, and the engine derives it. Cheap, inspectable, and the preferred end;
- **code** — an *imperative* leaf: a computation the declarative part cannot express. It is *called*, and
  it comes in the two forms the repo already has: **a pack's own code**, running inside the pack (an
  `lr:algorithm` judge — D59, the `state` pack's in-process tally, `plan`'s longest path, `time`'s union
  sweep), and **a declared tool** (`lr:Tool`, with `lr:command` and `lr:pure`), which is the `call` kind
  of §3b. The pack's own code is its private business: the map sees an ordinary offer, and the code is
  *inside*.

Three consequences, and they are all the repo's existing law:

1. **the declarative part stays small; the computation is reached, not written.** "A `COUNT` is exactly
   what a composable rule cannot express, so it is code" (`state.md`); "a landing that must enumerate or
   calculate is a tool" (`assemble.md` §10). The NL design must not try to *express* a computation in
   words — it must **reach a leaf that performs it**. So the floor is not optional decoration: it is what
   keeps the NL honest;
2. **prefer the declarative leaf where the rule can express it.** The map's costs decide, and a shape is
   cheaper than a call (and needs no trust). A statement a library pack can derive must **not** be wired
   to code that could also do it — the same preference as §3b's *floor wins where it can*, now stated for
   both leaf kinds. The trace says which leaf answered, so the choice is visible and refutable;
3. **a code leaf is never guessed.** A tool must be **declared** (`lr:Tool`), its arguments must line up
   with its slots (§3b's refusal), and the code that runs is the user's approval (D59/D37 trust, the
   shell allowlist). A pack's own algorithm judge is the same contract, one level in: declared in the
   pack, approved by the user, and *bounded* (its facts go to the derived layer and are not shape-checked,
   D59).

So "the few library packs and the tools" is not a slogan: the library packs are the **shape** floor, the
tools and algorithm judges are the **code** floor, and every path in the map must end on one of the two —
which is exactly what makes the whole expansion finite.

## 7. Failure modes, and the answers

| failure | answer |
|---|---|
| an **ask nobody answers** | the ask, never a guess; the report names the words and the term (the residual, as the diagnostic machine already derives it) |
| **ambiguity** — two offers, equal words | the ask; or, with weights on the edges, the heavier one wins *and the trace says so* |
| **a cycle** (A asks B asks A) | refused at the compile (as `compile.py` refuses what it cannot compose), or terminated by the visited set at run time |
| a **step whose slots do not fit** | a refusal at the compile; at run time, the ask (a type mismatch is a gap, not a silent coercion) |
| **the text drifts** (a step consumes words it half-understood) | the surface is the *only* coupling, so a partial match is visible in the trace; and the description's examples must still hold |
| the **map is stale** | tied to the model version, rebuilt on load (D60's rule) |
| a **bad step, found later** | `lr:enabled` on the step (or the pack): the machine turns it off as data — the switch slice paying off |
| **growth without end** | the bounded-net discipline (minted names, unbounded facets are the lint's job); the floor is finite |

## 8. What is already built (the honest baseline)

- **the voice**: `asm:says` with `?name` holes and the shared number words; the prompt parser is a
  fixed loop over surfaces with no table in code (`bench_prompt.py` — prompt → description → machine);
- **the router**: vocabulary-first, a context's vocabulary derived on the fly, a shared word is an ask,
  the walk follows the machine's structure (`router.py`, `bench_router.py`, `test_router.py`);
- **the compile pattern**: compose offline, keep the cheapest, verify by a differential test, tie to
  the version, look up first at run time (`compile.py`, D60);
- **the assembler**: a description + landings (the *select* / *bind* / *compute* grades), the **glue**
  (the cheapest **reading**, cost and fidelity ordered, past the **ask threshold** refused), **adapt**,
  **configure**, the **check** (examples), the **diagnostic** machine, all data-only (`assemble.py` and
  the `bench_assemble_*` series);
- **the signature**: `lr:provides` / `lr:requires` / `lr:configures` with `lint_signature` (fit, rent) —
  the static echo of the map;
- **the floor**: the library packs (`state`, `stock-flow`, `list`, `plan`, `time`, `math`, `geometry`,
  `boolean`) with their pure tools, and the tool declaration (`lr:Tool`, `lr:pure`);
- **the ladder and the switch**: specified → default → ask → stop; `lr:enabled` as **state**, so a step
  can be switched off mid-run (`bench_switch.py`);
- **the channels (D25, built)**: `lr:in` / `lr:out`, a message as a resource on a channel, `lr:text` /
  `lr:replyTo` / `lr:Say`, the posting rules (one root; only its own new nodes; no engine terms), the
  helpers (`channels.py`: `parse_post`, `mint_post`, `parts`, `messages`, `Message.text`), the API
  (`POST /api/in`, `get_messages`) and `lr send` — the **ports**, and the reason the user's command
  channel is not privileged;
- **prose → pack**: `authordoc.py` (sections, sentence → shape, the two verifiers) — the authoring half.

## 9. What is missing (the deltas, in order)

1. **a statement as a first-class thing** — identity + surface + kind (offer/ask) — **and the
   controlled form**: a small closed **kind registry** (keyword + aliases → role, ports, firing rule,
   verifier), as data, matching the forms in §3a;
2. **surfaces on asks** — a requirement says what it wants, in words (today `lr:requires` is a bare
   term);
3. **the map** — the preprocessing (compose, weigh, verify, tie to the version) and its refusals;
4. **the run-time loop** — a worklist over text tokens at ports, with a trace, and the clock's **pick**
   and **call**;
5. **the floor's corpus** — the library packs' offers written in words (a count, a sum, a value, a
   period), each declaring its **leaf** (§6: a **shape** the engine derives, or the pack's own **code**),
   so an expansion can actually bottom out *in words*;
6. **the call** — the `call` keyword (§3b): the tool's declared slots as its **ports**, the **purity
   flag** choosing the phase (a pure tool runs while the machine is built; a tool that is not pure is a
   **run-time call**, journalled), the **refusal** when the arguments do not line up or the tool is not
   declared, and the **floor's preference** (a library offer beats a declared tool when both can answer);
7. **the weights** — on the map's edges, and on a statement's alternatives.

## 10. The probe, in a dedicated folder (recommended first slice)

**Yes to a dedicated folder**, and here is why: this is a *different run-time form* (text tokens at
ports, a compiled map, no shapes over the payload), and the honest way to test it is to keep it
**outside the engine** until it holds. The house pattern is an example folder plus a `--check` bench, so:

- **`examples/nl-machine/`** — the prototype: two packs written as statements (a small *domain* pack and
  a *library* one), one **tool**, their structure vocabulary (statements, ports, tools, weights) as a
  small Turtle file, and a README. It touches no engine code;
- **`engine/benchmarks/bench_nl_machine.py --check`** — the probe. The machine it builds is the smallest
  one that shows every part: a prompt whose expansion takes **two hops** (the domain pack's offer
  answers it and emits a statement in the library pack's words, whose offer reaches the floor), and a
  second statement that needs the **tool**.

The falsifiers, each the design's own claim:

- **F1 the expansion happens**: the prompt → the domain step → a statement in the library's words → the
  floor, and the built machine **behaves identically** to a hand-wired one (behaviour, not bytes).
- **F2 no declared lowering**: the domain pack names the library pack **nowhere** — delete every mention
  and the expansion is unchanged. (This is the user's requirement, made testable.)
- **F3 the map is the run-time decision**: the loop **looks the path up** (no search), and the walk
  finds the same machine (the differential test); an ask with no path **asks**, naming the words.
- **F4 the call is a form, and it is verified** (§3b): a `call` statement's arguments are the declared
  tool's slots (**its ports**), a call whose arguments do not line up, or that names a tool nobody
  declared, is **refused with the reason** (never guessed); and nothing downstream that reads the
  result fires before the call returns (it is a **synchronization point**).
- **F4b the purity flag picks the phase**: the *same* `call` statement, with a **pure** tool, computes
  while the machine is **built** and commits nothing; with a tool that is **not pure**, it is placed as a
  **run-time** call and the run **commits and journals** it — one kind, two phases, no new flag.
- **F4c the floor wins where it can**: a statement the **library** can answer ("count the open items")
  is served by the library's offer, **not** by a declared tool that could also do it — the machine
  bottoms out at library packs, and the tools are the escape hatch (the map's costs decide).
- **F4d a leaf is a shape or a code** (§6): a statement the declarative part can express bottoms out on
  a **shape** (a rule/primitive), and one it cannot reaches a **code** leaf — a pack's own algorithm
  judge, or a declared tool's **call** — with the **trace naming which**; a computation that a rule could
  have derived is **not** wired to code, and a code leaf is never reached undeclared.
- **F5 the payload is not *shaped***: the content is a text literal on a message (D25's envelope), so
  adding a *shape* over the content changes nothing — the test that the content was not smuggled into the
  graph as structure. (The envelope *is* shaped: a shape on a message's class validates a command.)
- **F6 ambiguity and cycles**: two offers with equal words **ask**; a cycle is **refused at the compile** —
  and, with §5a, the refusal is sharper: *an expansion that does not strictly descend in vocabulary
  height* is refused, so the run-time visited set never has to fire.
- **F7 the weights steer**: flipping one edge's weight changes which answerer the router takes, and the
  machine still runs — the hook the learned part needs.
- **F8 the form is the keyword's** (§3a): a sentence led by `when / then` builds a **rule** with the two
  ports computed from its own words (a judge when its `then` adds facts, a move when it changes them);
  a sentence led by `requires` builds a **requirement**; a sentence led by a keyword the registry does
  **not** know is an **ask** (never a guess); and **a new kind is added as data** to the registry pack —
  the probe adds one kind and uses it without touching code.
- **F9 computed, not built** (§5a): a statement whose terms are **all floor** is **computed** — a value
  comes out (derived, or a call's result), and **no new component appears**: the machine's structure is
  untouched while the derived layer (or the flow) changes.
- **F10 the height descends**: a statement carrying a **higher pack's** term **builds** the machinery the
  map names — its offer as a **component**, its ports as **channels** — and **every step's vocabulary is
  strictly lower**; an expansion that does not descend is **refused at the compile** with the reason.
- **F11 the outside can only ask**: a **posted** message can *cause* a build, but the build is the
  **engine's** journaled write (undoable, and subject to approval for code bytes) — a poster never writes
  components itself (D25's posting rules hold at the build too).
- **F12 a binding is found, not declared** (§4a): with two *lower* packs that speak the same vocabulary,
  the **same higher pack** binds to both — in two projects — with **neither changed** and no mention of
  one in the other; delete every cross-mention and the binding is unchanged.
- **F13 pluralism**: the same statement (the same vocabulary) **binds to different lower packs in
  different projects**, and the built machine differs accordingly — with the *higher* pack untouched.
  (The tower's control: *no consumer changed*.)
- **F14 a binding is costed and bounded** (§4a): the trace names the **reading** and its cost; a binding
  past the **ask threshold** **asks** instead of being applied silently; and a vocabulary with no binding
  reaches the **build** (or the ask), never a guess.
- **F15 the channel is the spawn's input** (§2a): a shape that no machine takes **spawns** one, and the
  machine that appears **reads that channel** — the write is a **journalled state write**, undoable, and
  the run then **delivers** the shape to it.
- **F16 a spawn wires *several* inputs by asking**: a description with **two inputs** spawns a machine
  whose second channel is obtained by **posting a request on it** (a post may only add), answered by
  whatever machine sits there, with `lr:replyTo` linking the answer to the request — the spawn binds both
  channels and then delivers.
- **F17 the two routing levels are distinct** (§2a): the **sending** router chooses the *channel* (a shared
  word **asks**, at that level), and the **receiving** router at that channel **delivers or spawns** (an
  unmatched vocabulary spawns, or asks when no description matches). Moving a shape to the right channel
  never builds anything; arriving at a channel with no machine is what builds.

If the probe holds, the second slice is the **games**: the four-in-a-row statement **bound** to
`grid` / `turn` / `game` by the **vocabulary alone** — no `game-assembly` landings, no pack naming another
— with the assembled machine playing the shipping app exactly, and one of the three lower packs **swapped**
for another that speaks the same words (F12/F13). The third is lifting the map into `compile.py`'s family
and the loop beside `assemble.py`.

## 11. Open questions (to settle before the probe is worth writing)

1. **the identity of a statement** — an IRI term (my recommendation: shareable, the map can be keyed
   and reviewed) versus the surface string itself (simpler, but the map then keys on words and a
   rephrasing breaks every edge);
2. **how much structure a slot carries** — typed slots (a number, a term, a cell; my recommendation) or
   free text (simpler, but "a type mismatch" becomes invisible);
3. **where the map lives** — in memory only, or written out as a file: my recommendation is both, the
   file being the cache *and* the **review artifact** (a person can read why the router chose);
4. **the payload in the journal** — text spans recorded in the activity log (my recommendation: yes, as
   text) so a run is replayable and explainable;
5. **the floor's first corpus** — which library offers get words first (my recommendation: the ones a
   prompt plausibly says — a count, a sum, a value, a period);
6. **the first weights** — all 1, with a per-pack override, fitted later (my recommendation).
7. **how closed the keyword set is, and who may add a kind** — my recommendation: the *core* kinds (§3a)
   are fixed and shared (a machine's structure, not a domain's), and a pack may add a kind **by data**
   to the registry, with its own verifier; the words a kind matches are never domain words (the router's
   rule), so a domain cannot turn a sentence into a command by naming something.
