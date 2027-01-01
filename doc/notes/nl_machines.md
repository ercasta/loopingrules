# NL machines: statements, a compiled map, and ports

> **Design note** — the end goal, in the form we settled on: **everything is natural language**;
> each pack carries a set of **statements**; a project is **preprocessed** into a **map of the
> vocabulary's dependencies**, which carries **weights**; the router and the assembler are driven by
> that map at run time, and that is where a **learned** part has its place. A statement that needs a
> computation **says so in words**, and the assembler wires the **tool call**. It works at run time
> too: a machine takes NL in at a **port** and produces new NL. **The payload is not RDF** — RDF is the
> **machine's structure** only. Nothing here is built beyond the pieces named in §8; this note fixes
> the form and the probe (§10). 2027-01-01.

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
- **at run time the router reads a sentence and the map answers two questions**: *which statement is
  this?* (the surface match, with weights) and *what is the path from here to the floor?* (the map's
  edges, with costs). The **assembler** then fires the steps along that path, in order;
- **the floor is the few library packs and the tools**, so the regress is finite. A statement with no
  path to the floor is the **ask** — never a guess;
- **a tool is hinted in words.** An offer whose surface says *compute* something ("the sum of the
  rates", "count the open items", "read the file") carries a tool reference with its slots; the map
  then has an edge **ask → tool call**, and the loop wires the call;
- **a port is a named place a statement reads or writes.** A **step** is a transducer: statements in,
  statements out — or an output onto the floor. So a machine is a dataflow of statements, and a rule is
  a *statement* transducer. This is the spine we already have (a rule is a shape transducer, a machine
  a dataflow of shapes), with **statements in place of triple patterns**.

## 2. Two layers, and the boundary between them

The decision that makes the rest simple: **the structure is RDF; the payload is text.**

| | the structure | the payload |
|---|---|---|
| **what** | packs, statements (their identities), ports, wires, tools, weights | the text that flows between steps |
| **form** | RDF — ordinary model data: loadable, shareable, inspectable | plain text spans, with their slots filled |
| **read by** | the loader, the preprocessing, the loop's dispatcher | the statement transducers |
| **checked by** | the shapes and the signature (fit, rent) | the trace, and the description's **examples** |

Two consequences to accept, both deliberate:

1. **the payload is not shape-checked.** A step's *declaration* says what text it takes and gives
   ("a number", "a cell", "a list of cells"), and that declaration is structure (RDF); but the text in
   flight is not a graph, so its correctness comes from the **trace** (which step did what) and from
   the **check** (the examples that must hold after the machine runs);
2. **the run is explainable by its trace**, not by a graph dump: the trace is the answer to "why did
   it do that", which is what the per-tick explanation and the diagnostic machine already do for
   triples, one level down.

## 3. A statement: identity, surface, kind, slots

Four pieces, and three of them exist today:

- **identity** — a term (an IRI). The map is keyed on it, so routing is decidable and the map is
  shareable between projects. *(Today: a term with `asm:says` is exactly an offer; an ask is a
  `lr:requires` term, which has **no words** — the gap.)*
- **surface** — the words, with `?name` holes whose values are declared slots. *(Today: `asm:says`
  with the shared number words, `asm:word` / `asm:number`; the prompt parser is already a fixed loop
  over surfaces, no table in code.)*
- **kind** — offer or ask. Both are statements: an ask is a statement nobody in *this* pack answers.
  *(Today: offers have surfaces; asks do not.)*
- **slots** — typed arguments (a number, a term, a cell) that the surface's holes fill, and that the
  step passes on. This is what keeps the text from being shapeless: the *transducer* declares its
  input and output slots, in structure.

So a pack is a pair of sets (offers, asks) over one vocabulary, and the **map's edges are ask → offer**,
found by the vocabulary on the shared term — never written by the pack author.

## 4. The preprocessing: the map, and why it is a compile

The preprocessing takes the project's packs and produces a **map**:

- for each **ask**: the offers that answer it, ordered by the weights on the pack's statements, with
  the **cost** of the step that does it;
- for each statement: the **paths** to the floor (a library pack's primitive, or a tool call), with the
  composed cost;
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

## 6. The floor, and the tools

- the **floor** is the library packs' primitives (a value, a count, a sum, a set, a period) plus the
  **tools**. Every path in the map must end there; that is what makes the expansion finite, and it is
  why the library packs are the "few library packs" the whole thing bottoms out at;
- **a tool is reached from words.** An offer's surface carries the hint ("count", "sum", "reread the
  file"), and the pack declares the tool the ordinary way (`lr:Tool`, with `lr:command` and `lr:pure`,
  D59) plus the statement's slots as its arguments. The map gets an edge **ask → tool call**; the loop
  wires the **call**. Nothing new: the declaration exists, and the call is the component the clock owes.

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
- **prose → pack**: `authordoc.py` (sections, sentence → shape, the two verifiers) — the authoring half.

## 9. What is missing (the deltas, in order)

1. **a statement as a first-class thing** — identity + surface + kind (offer/ask);
2. **surfaces on asks** — a requirement says what it wants, in words (today `lr:requires` is a bare
   term);
3. **the map** — the preprocessing (compose, weigh, verify, tie to the version) and its refusals;
4. **the run-time loop** — a worklist over text tokens at ports, with a trace, and the clock's **pick**
   and **call**;
5. **the floor's corpus** — the library packs' offers written in words (a count, a sum, a value, a
   period), so an expansion can actually bottom out *in words*;
6. **the tool hint** — the words that reach a tool, and the call wired from them;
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
- **F4 the tool is reached from words**: a statement whose surface hints a tool yields a **call**, its
  arguments are the statement's slots, and nothing downstream fires before the call returns (it is a
  synchronization point).
- **F5 the payload is not RDF**: the statements in flight are text, and adding a *shape* over the
  payload changes nothing — the test that the payload was not smuggled into the graph.
- **F6 ambiguity and cycles**: two offers with equal words **ask**; a cycle is **refused at the compile**
  (or terminated by the visited set), with the reason reported.
- **F7 the weights steer**: flipping one edge's weight changes which answerer the router takes, and the
  machine still runs — the hook the learned part needs.

If the probe holds, the second slice is the **games**: the four-in-a-row prompt expanded through
`grid` / `turn` / `game` **without** `game-assembly`'s hand-written landings, and the assembled machine
plays the shipping app exactly — and the third is lifting the map into `compile.py`'s family and the
loop beside `assemble.py`.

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
