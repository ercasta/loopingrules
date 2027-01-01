# Handoff for development

*Current tasks and open points only. The system as built is in [`guide/system.md`](guide/system.md);
settled decisions in [`adr/`](adr/README.md); ideas still in discussion in [`notes/`](notes/);
the docs map in [`README.md`](README.md).*

## Where things stand (2027-01-01 — start here)

**Suite 418 passed; every
`--check` bench green; `lr check` clean on `tic-tac-toe` and `four-in-a-row`.** The threads, in
order: the **assembler** finished (`c0543e7` — the six steps, the pack split, data-only
landings; [`assemble.md`](notes/assemble.md), the audited recap
[`machine building machines.md`](notes/machine%20building%20machines.md)); the **router** started
(`d306209`, `bdd6c17` — [`router.md`](notes/router.md)) **and its geometry vocabulary** (a position word
→ a cell); **the declared tool and its side-effect-free flag** (`lr:Tool` / `lr:pure`,
`Engine.run_tool` — [`algorithm_tools.md`](notes/algorithm_tools.md) §10); **the rule surface** (a
`when / then` **judge**, a **comparison**, and the `when / then` **move** — [`rule_triples.md`](notes/rule_triples.md)
§2); **the `math` pack** (the `math:` vocabulary + a **pure tool**, the first pack a domain *stacks on*
— `examples/math`, `bench_math_pack.py`); **the code machine** — the **`py` pack** (`examples/py`: the
code vocabulary and `pyast` / `sympy_eq` as **pure tools**) and a machine that **lowers, computes**
(values in → value out through the **unchanged** `math` machine) **and catches a lie**, with a **loop as
a `math:Fold`** (one idiom, several algebras — `add` / `mul` / `max` / `min`; a loop is *not* a refusal)
— [`code_machine.md`](notes/code_machine.md), `bench_py_pack.py`, `bench_code_mn.py`, `bench_printer.py` (the round-trip, checked by meaning); **the coordinate's semantics** (`bench_coordinate.py` — meaning is per-machine, normal *pluralism*; one *conflict* is MARKED: our evaluator floats and our comparer is exact on the same `math:div`, a tool misalignment to fix; composition needs a declared *reading* + a *sample*); **the repair ladder** — a judge diagnoses, a move decides, a journaled state write commits: rung 0 (`bench_loopbreaker.py`, damp a recurrence), rung 1 (`bench_configure.py`, change a value), rung 2 (`bench_midrun.py`, re-assemble mid-run); the **book / README front door** (`e131c8d`..`d506d39`). **Then the performance pass (2027-01-01):** three
measured wins landed — the score is computed **once** (it was computed twice), a consideration's little
question is answered by the tick's **mirror** instead of a fresh rdflib query, and `lr:input` no
longer pushes a shape out of incremental validation — so tic-tac-toe runs **0.46 → 0.28 s** and
four-in-a-row **2.59 → 2.00 s** and the suite **40.6 → 37.8 s**; and `bench_profile.py` was rewritten to
measure **by phase**, correcting the earlier reading: the wall is the **native judge queries**
(72% of four-in-a-row), and rdflib is down to 14%. Read the PERF FIRST task. **And the next direction is
composability** — everything machine-driven, including the judges and the action proposers, whose spine,
the named gap (recap #12/#14), and the (negative) parallel measurement are in the composability task
bullet and
[`circuit.md`](notes/circuit.md) §7; **two slices of it have landed** — a component's **switch**
(`lr:enabled` as state) and a **mover landed attached to a judge by place** (`bench_switch.py`,
`bench_assemble_mover.py`). **And the end goal is now written down** — NL machines: statements, a compiled
map with weights, and ports, with the payload *not* RDF ([`nl_machines.md`](notes/nl_machines.md)); the
composability work above is its substrate, and its first probe is the first task. **And the tower closed:** `time`, the fifth and last core machine, is **built** — it makes a **period** first-class, the facet `waists.md` §13 refused ([`time.md`](notes/time.md)).

## Current tasks (pick one)

- **FOR DISCUSSION (2027-01-01) — the channel-and-router architecture: read [`channel_routers.md`](notes/channel_routers.md)
  first, and settle it before building.** The note is **tentative** and states the architecture as the user
  put it: **machines communicating over channels, with shapes flowing in them, and a router at the receiving
  end of every channel that either delivers the shape to the machine there or interprets it to spawn a new
  machine** — usually spawned *at that channel*, so the channel becomes its input, though **some machines
  need several inputs** (and then the other inputs are obtained by **asking** on them). **The descriptions of
  the machines to build are in packs.** The note maps each piece to what exists (D25's channels are **built**;
  the **receiving router** is new; the **spawn** is half — the assembler is a tool today, with the mid-run
  write built), lists **what is missing** (a description *as a machine*; the receiving router as a component;
  the spawn's wiring; `lr:channel` generalised beyond D25's `in`/`out` pair), and ends with **six open
  questions that need the user's agreement** (§5: is the router a kind or a channel property; how much a
  description says; who does the sending routing; a missing input — not enabled, or a call-like wait; whether
  a shape ever needs to *move* between channels; the spawn's authority). **Nothing is built from it yet**, and
  the first probe it proposes (§6) is three tiny machines: a spawn at a channel, a second input obtained by
  asking, the floor case, and a swapped pack. The **fuller design** (statements, the compiled map, the
  controlled form, the call, the floor) is the next task down; this note is the *architecture* to settle
  first.

- **NEXT (2027-01-01) — the end goal: NL machines, a compiled map, and ports.** [`nl_machines.md`](notes/nl_machines.md)
  fixes the form we settled on, and **its point is the *binding*** (§4a): a pack's terms are bound to
  **lower packs' terms by the vocabulary itself**, at run time, when a statement arrives on a channel —
  nothing declares which pack lowers to which (D61's `vocab:refines`; the readings' cost and fidelity;
  D60's compiled lookup; the ask threshold). So packs compose without knowing each other, a lower pack is
  swappable with no consumer changed, and "the floor" is what *this* project's packs decide. **A first
  version can carry triples** (D25's messages: a *request*, never a fact), because **the design point is
  the channel, not the payload**; the form is: **everything is natural language**; a pack is a set of **statements** (an
  **identity** so the machine can key on it, a **surface** so a sentence can reach it; an **offer** or an
  **ask**); a project is **preprocessed** into a **map of the vocabulary's dependencies**, and the map
  carries **weights** — which is where the **learned** part lives (numbers over the vocabulary, not two
  learned god packs: the loops stay generic, the numbers live with the packs); the router and the
  assembler are **driven by the map** at run time; a statement that needs a computation **calls** it —
  ***call* the tool T *with* its arguments** is a **form** of its own (§3b: the one action that had no
  form), its **ports** are the tool's declared slots, and the tool's **purity flag** picks the phase (a
  pure tool computes while the machine is built; a tool that is not pure is a **run-time call**, a
  synchronization point, journalled); and it works at run time too — a machine takes a **message** in at a
  **port** and gives new messages. **The design point is the *channel*, not the payload** (a first version
  carries **triples**: D25's messages are *requests*, never facts) — and the envelope: a *statement is a
  message* (D25, already built), so the ports are **channels**
  (`lr:in` / `lr:out`, `lr:text`, `lr:replyTo`; a post may only add, so it can ask but never edit), and
  the user's command channel is **one seed among many**, not a privileged path.** **The picture (§2a):** a
  **shape** flows in a channel; a **router at the receiving end of every channel** either **delivers** it
  to the machine there or **interprets it to spawn** one (usually at that channel — the channel becomes its
  input; several inputs, by **asking** on the others), and **the descriptions of the machines to build are
  in packs**; the two routing levels are the *sending* one (which channel?) and the *receiving* one
  (deliver or spawn). A message a machine can take is **delivered**; one it cannot **spawns** the machine
  the map names (or the pack describes); when no description matches, the outcome is the **ask** — the
  tick's own *match → translate → search*, one level up. And the **floor** stops the expansion in two leaf kinds: a **shape** (a rule or
  a library primitive — *derived*) or **code** (a pack's own algorithm judge, or a declared tool's
  **call** — one kind, two phases by `lr:pure`), with the declarative leaf preferred where it can express
  the computation. **And the flow *causes* the build**: a statement whose terms are all floor is
  **computed** (a value comes out, no component appears), while one carrying a higher pack's term
  **builds** machinery (its offer becomes a component, its ports channels) — with the **vocabulary's
  height strictly decreasing** (the termination argument, and the compile's refusal of a non-descending
  expansion), and **only the engine builds**: a posted message can ask for a build but never perform one.
  And the
  language is a **controlled form** (§3a): a small, closed set of **keywords** gives each sentence its
  **form** — `when / then` builds a **rule** (a judge when its `then` adds facts, a move when it changes
  them, and its two **ports are computed** from its own words, as `readsets.py` already does), `requires`
  builds a **requirement**, `call … with …` a **tool call** (§3b), `first / next / if / else` a
  **sequence** —
  while the words *between* the keywords are the pack's and are expanded recursively. **The registry of
  kinds is itself a pack** (data, a verifier per kind — the authoring sections and the recipe's control
  words, one level up and down), so a new kind is a data change, not code. The
  shape of the invention is already in the code: `compile.py` / D60 (compose the paths offline, keep the
  cheapest, **verify by a differential test**, tie the table to the model version, **look the path up**
  at run time, then walk, then search). **The first slice is the probe** (§10): `examples/nl-machine/`
  (two packs written as statements, one tool, its small structure vocabulary) with
  `engine/benchmarks/bench_nl_machine.py --check` — the smallest machine that shows a **two-hop
  expansion** and a **tool reached from words**. Its falsifiers are the design's claims: **F2 the domain
  pack names the library pack nowhere** (no declared lowering — the user's requirement, made testable);
  **F3 the map is enough** (the run looks the path up, no search — and an ask with no path asks, naming
  the words); **F4 the call is a form and is verified** (its ports are the tool's declared slots; a bad
  call is refused; it is a synchronization point), **F4b the purity flag picks the phase**, **F4c the
  floor wins where it can** (a declared tool is the escape hatch, not the first resort); **F5 the payload
  is not RDF** (a shape over the payload must change nothing); **F6 ambiguity and cycles** (an ask; a
  refusal at the compile); **F7 a weight flip changes the answerer** (the learned part's hook); **F8 the
  form is the keyword's** (§3a: `when / then` builds a rule with its ports computed, an unknown keyword
  asks, a new kind is data).
  **Settle §11's open questions first** (a statement's identity; typed slots; where the map lives — in
  memory and as a review artifact; the payload in the journal as text). Read the note before starting.

- **NEXT (2027-01-01) — composability: everything machine-driven, including the judges and the action
  proposers.** This is the direction, and the clock is one consequence of it, not the point (the
  parallel half *does not pay* at a tick's grain — see the note at the end). The **spine**, what it must
  not lose: **no goals in the engine** (a goal is *lowered* to judges, and those judges must be **in the
  assembled machine** — they ship in a pack or compile from declared data; a landing writes *data*, never
  a judge); **a rule is a shape transducer, and a machine a dataflow of shapes** (one driver per place, or
  a declared lattice merge — the author's rule; the engine only **detects** the visible cases); and
  **competition is not the default** (the clock fires every enabled component; a **pick** holds a
  decision; a **call** — a tool — is a synchronization point). **The named gap is recap #12/#14** in
  [`machine building machines.md`](notes/machine%20building%20machines.md), and the user's design
  statement fixes its target: **a judge and an action proposer become *regular machines*, assemblable by
  the assembler — a judge *materialises an output* (it reads places and writes its output place), and an
  action proposer is *physically attached* to a judge (a wire from that judge's output place into the
  proposer).** That is what makes a machine *fully composable*: its components are machines too, so the
  assembler can **place** them and **lay the wire**, and a preference or a switch on one is data like any
  other (which is the prompt's *activate / deactivate a judge at runtime*). What is missing today: the two
  are **engine-dispatched kinds** — a judge's interface is *derived* from its query text, never
  *declared*; the attachment is by *name* (`lr:listensTo`); there is no switch (only a translation has
  `lr:enabled`); and the assembler lands a judge only as **fixed pack model** plus values. So the first
  slice is a **component vocabulary** — a **declared interface** (`lr:reads` / `lr:derives`, which the
  algorithm judge form already carries), a **declared attachment** (the place, not the name), and a
  **declared switch** — with the tower's verification: when nothing is declared, the shipping apps play
  **identically**, tick for tick. **Landed (2027-01-01): the switch.** `lr:enabled` on a judge and on an
  action proposer is **state**: read from the view each tick (`false` keeps it out — a judge withdraws
  what it derived, a proposer leaves the competition), a change to `lr:enabled` makes a judge current,
  and with none anywhere the lookup is **skipped** (`Engine._switches`), so every existing model is
  unchanged. Because it is a place, a `when / then` **move** can flip it **mid-run** (the machine
  switching off its own component, `assemble.md` §8), and the **assembler lands** it from a description
  like any other value: `bench_switch.py --check` (5 falsifiers), `tests/test_switch.py` (5). **Landed
  (2027-01-01): the mover, and its attachment by *place*.** Using the assembler's own mechanism
  (a description + landings), `bench_assemble_mover.py --check` lands **two** pieces with **two**
  landings and no new class: the judge (it materialises `gm:playable`) and an ordinary
  `lr:ActionProposer` whose anchor **reads that place** and which names **no judge** (`lr:listensTo`
  absent) — so it can only act where the judge materialised. The assembled machine plays its
  hand-written twin's game **identically** (7 moves, tested tick by tick), and **switching the judge
  off takes the mover with it** (the wire is the place, tying the two slices). The control: a
  description naming another mover lands **no** proposer (the ask) — the pack's own movers then play,
  which is what that machine is. `tests/test_assemble_mover.py` (4). **Next:** the *declared* interface
  (`lr:reads` / `lr:derives` on any component, not only an algorithm judge) so the assembler can read a
  component's places **without** parsing its text; then the **call** component (a tool as a
  synchronization point); the **loop-breaker** for a cyclic circuit; and — a migration — declaring the
  shipping games' proposers as **picks** (`lr:pick true`), so the clocked mode can become the default
  (today the marker is **inert**).
  **The parallel half is measured and is *not* the lever** (`bench_parallel.py --check`): a tick is 8
  judge queries, very unevenly sized (4–12 ms, then a tenth of one), so a batch's floor is the *longest*
  query, not the sum over threads; a 4-thread pool wins **1.38x** on the whole tick and **loses** on one
  dependency level (**0.73x**) — `bench_gil.py`'s x3.5 is seconds-a-query, and a tick's queries are
  milliseconds. Read [`circuit.md`](notes/circuit.md) §6–§7.

- **PERF FIRST: the pass, landed — measured by phase, and the reading corrected (2027-01-01).** The goal
  is *development* speed: the suite is ~40 s, a bench seconds-to-minutes. **Three wins landed**, each
  measured; with them warm runs (best of five) are tic-tac-toe **0.46 → 0.28 s**, four-in-a-row
  **2.59 → 2.00 s**, the suite **40.6 → 37.8 s** (418 tests), and all 56 `--check` benches stay green:

  1. **The score was computed twice.** `Engine._compete` asked a proposer for its score and then for its
     **breakdown** — the same considerations again — so every consideration's little question was asked
     twice per candidate. The breakdown is computed **once** now and `ActionProposer.score_of(breakdown)`
     turns it into the score (`actions.py`, `engine.py`).
  2. **A consideration's question ran on rdflib.** `_number` (`lr:value`) ran a SPARQL `SELECT` on the
     rdflib view, ~0.21 ms a call, ~1600 calls a run; the tick's **matcher** — its synced mirror — now
     answers it natively (`Mirror.number`, and `matcher.holds` for the boolean consideration), ~0.03 ms.
     The matcher **falls back to rdflib** when it cannot answer (an unsupported expression, or before the
     first sync). The two matchers were checked **tick for tick**: both apps play identically, the same
     chosen proposer, bindings, scores and reasons, under the mirror and under `LR_MATCHER=rdflib`.
  3. **`lr:input` pushed a shape out of incremental validation.** `validation.split_shapes` sorts a shape
     into `local` (validated at the nodes a change touches) or `other` (validated **in full on every
     tick**). `lr:input` — the router's mark of which value a person may state — is ignored by the
     validator, but it sent every marked shape to `other`, so the `game` / `requests` input shapes were
     re-validated in full each tick (~5 ms, ~8% of the four-in-a-row run). It is in the local set now
     (`validation.py`, pinned by `test_validation.py`).

  **And the meter was wrong about where the time goes — which is why the earlier reading below is
  corrected.** `cProfile` charges a **whole native query** to the engine's `mirror.construct` frame: it
  cannot see the iteration of a C-level result, so oxigraph's evaluation lands in the engine's self time.
  Measured directly, on one judge: iterating the native result **12.07 ms**, `construct` — evaluation
  plus term conversion — **12.17 ms**. So `bench_profile.py` now measures **by phase** (an explicit timer
  around the judge queries, the scoring, the validation, matching and effects — none nests, so the sum is
  the run), and keeps the by-module split as a **secondary** reading with the caveat written down. Its old
  F3 — "the substrate is small" — **fired** on this pass, honestly: rdflib's share of four-in-a-row fell
  from ~46% to **14%**.

  **The first pass, earlier the same day (2026-12-31), and its two kept wins.** **`store.prologue` is
  memoized per graph** (the same `PREFIX` block was built ~500×/run, walking rdflib's namespace trie each
  time) and **`mirror._from` memoizes the rdflib term it builds from a query result**. A real **bug** fell
  out: `code.load`'s cache was keyed on `(path, digest)` **without the function name**, so two judges
  sharing one file got the *first* function — keyed on `(path, digest, name)` now. Its warm-run numbers
  (tic-tac-toe 0.61 s, four-in-a-row 3.3 s on that machine) and its `cProfile` split (rdflib ~46%, the
  engine ~17%, `pyoxigraph` ~0%) are **superseded** by the pass above — the split especially, because
  cProfile charges a native query to the engine's frame.

  **Step 2 (incremental derive) is already built.** `_derive` skips every judge whose `reads`/`writes` the
  change does not touch (`readsets.affected`); measured on four-in-a-row, **8 of 13 judges run per move tick**
  (the rest skipped), and on a move the ones that run genuinely read what changed (win / draw / over / wins /
  threat). There is no further skip to find at the judge grain.

  **Step 1 (convert the judges off `lr:query`) is a large regression, not a win — falsified by measurement.**
  The shipping judges re-expressed as `when / then` patterns matched **directly** (`rules.match` over the
  view) make four-in-a-row **3.4 → 13.5 s** (4×) and tic-tac-toe **0.61 → 1.36 s**; the aggregates-as-code half
  is *neutral* (~3.58 s c4). **Why:** the judges already run **natively** — `Engine._construct` sends the
  CONSTRUCT to the `pyoxigraph` mirror, so there is **no `pyparsing` and no `graph.query` in the judge hot
  loop today**; the `pyparsing` share is one-time template/consideration parses. The direct matcher instead
  does a nested-loop join over rdflib's `Union`/`Overlay`, far slower than the native query for the 7×6 threat
  judges (two-level negation). So removing SPARQL from the judges is not a performance win at this substrate;
  do it only with a **native** pattern matcher (a `Mirror.match(pattern)`, no string — the "mirror is the
  incremental matcher it anticipates", [`rule_triples.md`](notes/rule_triples.md) §9) or after step 3.

  **Where the cost actually is now (four-in-a-row, by phase):** the **judge queries** 1.48 s of 2.05 s —
  **72%**; then the scoring 0.18 s (8.5%), the SHACL validation 0.12 s (6.0%), matching 0.05 s, the
  effects 0.10 s, everything else 0.13 s. Tic-tac-toe is spread over the same phases (queries 22%,
  scoring 24%, validation 15%): a 3×3 board makes the queries cheap and the per-tick overheads visible.
  The judge queries are **four judges** (~13, ~10, ~4.5, ~4.3 ms a tick — *a line all one player's*,
  *cells you may drop into*, *cells where the rival wins*, *cells where the mover wins*), and *inside*
  one the time is the native **evaluation**, not term conversion. **Why they cost that:** pyoxigraph pays
  for a `FILTER NOT EXISTS` whose body **joins through a variable it introduces** — `?b gd:cell ?below .
  ?below gd:x ?x` enumerates every cell per outer row — where a body that constrains only variables bound
  outside is nearly free (measured on one mid-game mirror: 12 ms with that body, 0.7 ms with the
  two-pattern body reduced to one). A pyoxigraph upgrade (0.5.0 → 0.5.14) changed nothing.

  **The levers, by size, after the pass: (a) fewer / cheaper native judge queries per tick** — a native
  **incremental** match over the derived layer (the mirror as the matcher
  [`rule_triples.md`](notes/rule_triples.md) §9 anticipates), or a model whose negation operand stays
  small (the gravity game's `gm:playable` asks "is any cell below me empty", which enumerates the whole
  board); **(b) the `pyshacl` overhead**; **(c) the store** (step 3, below) — now **small**: rdflib is 14%.

  **Built but *not* kept:** a `when / then` judge conversion was written and reverted (it regressed), and with
  it a `rl:not` negation item (a correlated `FILTER NOT EXISTS`, tier F2, matched against SPARQL twins) — the
  enabling piece for the conversion, left out until the conversion is worth doing.

  **The original plan, for the record:** (1) re-express the shipping `lr:query` judges as `when / then` and the
  aggregates (`tn:turns`, `gm:wins`, `gd:degree`) as code — *now known to regress unless the matcher is
  native*; (2) make the derive incremental — *already built*; (3) the `rdflib` term/store layer and
  `pyshacl`: a small indexed fact store, keeping `rdflib` at the **boundary** (Turtle I/O + SHACL); it must
  *shrink* the engine (drop the SPARQL rendering and the graph churn) or the meter
  ([`assembly.md`](notes/assembly.md) §5) fails. **Measured after the pass, (3) is the *smallest* of the
  three** — rdflib is 14% — so (1) with a native matcher, or (3) as a tidy-up, both come after (a).

  Dev-loop speed, separately (already partly done): a probe should not **spawn** a subprocess for a machine's
  aggregate — use the in-process tool call, or the **algorithm-judge** form (`state` is converted;
  `stock-flow` / `plan` still ship `lr:Tool`s and their probes drive them in process). Keep
  `bench_profile.py` as the meter as the work proceeds (it now reports the **phase** split, so a change to
  the judge queries, the scoring or the validation shows up where it belongs); `bench_state.py` is the
  per-tick cost probe.

- **the tower: `state`, the first core machine — done (2026-12-31).** The first of the core machines,
  and the one that subsumes `turn`. A **state** is a place that holds one value over a run: the pack
  owns the vocabulary (`st:State` / `st:of` / `st:event` / `st:cycle`), an **in-process algorithm judge**
  (`st:tallies`, `examples/state/state_tally.py`) for the **aggregate** the rules cannot express (how many
  events applied, and where in the cycle), and a `when / then` **rule** (`st:current`) for the
  **reasoning** (which value, from which cycle) — the rule/code boundary declared, so the aggregate does
  the arithmetic and the rule the selection ([`state.md`](notes/state.md); `bench_state.py --check`,
  `test_state.py` 10). **The bar met:** `turn` re-expressed on it -- the *same* `tn:turns` / `tn:turnOf`
  places -- and **both shipping games play identically**, the same move and the same turn at every tick
  (tic-tac-toe 22 steps, four-in-a-row 51). **The design point, recorded:** *there are only places* — a
  rule, a table and a tool are three ways to fill one, and the declaration (signature + vocabulary) is
  what the other packs, the assembler and the router see; so the implementation is a practical choice and
  **swappable** (see the substrate bullet below: the swap was *done*, and no consumer changed). **Next:**
  `list` / `plan` / `time`, each vocabulary + `when / then` + code for the aggregate, with its own
  subsumption bar.

- **the tower: `stock-flow`, the second core machine — done (2026-12-31).** The sibling of `state`: a
  state holds one *value* and **counts** its events; a stock holds a *quantity* and **sums** its flows
  — a `COUNT` and a `SUM` of the same shape. `examples/stock-flow` owns the vocabulary (`sf:Stock` /
  `sf:initial` / `sf:Flow` / `sf:into` / `sf:from` / `sf:rate` / `sf:gate`), a **pure tool**
  (`sf:settle`, `tools/stock_settle.py`) for the sum, and a `when / then` **rule** (`sf:opens`) for the
  gate — the rule/tool boundary again, plus **conservation** (a flow `sf:from` one stock drains it)
  ([`stock_flow.md`](notes/stock_flow.md); `bench_stock_flow.py --check`, `test_stock_flow.py` 12).
  **The bar:** the **same sum** as a `math:Fold` (add) over the same terms, the `math` machine
  **unchanged** — so the family is *one shape, several algebras* (`COUNT` : `state`, `SUM` :
  `stock-flow`). **Next:** `plan` (a `max`/closure) / `time`.

- **the tower: `list`, the third core machine — done (2026-12-31), and it is a *composition*.** A list
  is a collection whose items have a status; its aggregate, *how many are still open*, is the `state`
  pack's **count** — so `examples/list` ships the vocabulary and **one `when / then` rule**
  (`ls:marksPending`: an open item is *pending on* its list, the place the count reads) and **no tool**:
  it **requires** `st:count` from `state` ([`list.md`](notes/list.md); `bench_list.py --check`,
  `test_list.py` 4). **The finding:** the family is **not orthogonal** — `list` is a *domain on* `state`,
  and the count is shared by place (one counter in the system). This is the **second consumer of the
  count** the `state` note deferred; and the tool now emits `st:count` for a state with **no cycle** (the
  count is decoupled from the value selection). **Next:** `plan` / `time`.

- **the tower: `plan`, the fourth core machine — done (2026-12-31).** A dependency DAG of tasks; its
  aggregate is the **critical path** — a **longest path**, a **new kind** (not a `COUNT`/`SUM`, and no
  place already here) — so `plan` **ships its own tool** (`pl:schedule`). That is the test `list` set up:
  **compose** when the aggregate is a place, **ship a tool** when it is new. `examples/plan` owns the
  vocabulary (`pl:Plan` / `pl:task` / `pl:needs` / `pl:duration` / `pl:status`), the **pure tool** (each
  task's `pl:start` / `pl:finish` and the plan's `pl:makespan`), and a **`when / then` rule**
  (`pl:blocks`) whose reasoning is **positive** (a task *needs* an *open* task; no absence to express) —
  where `list`'s `next` would need negation ([`plan.md`](notes/plan.md); `bench_plan.py --check`,
  `test_plan.py` 11). **The bar:** the makespan equals an **independent longest path** over the same DAG,
  and a **cycle** is left unscheduled (the honest partial answer). **Next:** `time`.

- **the tower: `time`, the fifth and last core machine — done (2026-12-31), and it closes a refusal.** It
  builds the facet [`waists.md`](notes/waists.md) §13 **refused**: a **period** (an interval, "from 3 to
  6") as against a plain **duration** (a number). A *machine* is the second consumer the refusal was
  waiting for, so the facet is built rather than guessed. `examples/time` owns the vocabulary (`tm:Period`
  / `tm:Instant` / `tm:Timeline`, `tm:from` / `tm:to` / `tm:at` / `tm:period`), **two `when / then` rules**
  whose reasoning is **positive** — `tm:overlaps` (two periods share time; a *strict* overlap, so a mere
  touch does not count) and `tm:covers` (a period contains an instant) — and the **pure tool**
  `tm:span` (each period's `tm:length` and a timeline's `tm:covered`) — the aggregate is a **union of
  periods** (overlaps counted once), a **new kind**, so it ships its own tool
  ([`time.md`](notes/time.md); `bench_time.py --check`, `test_time.py` 13). **The bar:** `tm:covered`
  equals an **independent union sweep**, and the **refusal closes** — for *disjoint* periods it is exactly
  their **summed lengths**, the *duration* the old vocabulary could already express, so time **contains**
  the representable case and extends it. **Next:** the tower's core machine set is **complete** — `state`
  (a `COUNT`), `stock-flow` (a `SUM`), `list` (a composition), `plan` (a longest path), `time` (a union).

- **the tool substrate, and where a run's time goes — measured (2026-12-31).** From the *"should we build
  a custom engine?"* question. **The swap, demonstrated:** the `state` aggregate moved from an external
  `lr:Tool` (a subprocess, ~0.9 s a call) to an **in-process algorithm judge** (`lr:algorithm`, D59) —
  the *same places*, and turn re-expressed on it still plays both games identically, so **no consumer
  changed** (*places, not mechanism*, now proven; the cost is the user's approval of the code,
  `lr run --trust-code`). It also drops the per-tick sheet write an external tool needs (the driver).
  **The measurement** (`bench_profile.py --check`): a shipping app's run is dominated by the
  **substrate** — `rdflib`'s term/namespace layer (~40%) and the engine's Python — **not the store**
  (`pyoxigraph` ~0%), with SPARQL *parsing* ~3–13%. So the next win is **finishing the SPARQL removal**
  (match rules directly — no render, no `graph.query`) and growing the mirror; a **custom engine** is the
  case for the `rdflib` term/store layer — real, but second.

- **the code machine: rungs 1–3 and the M+N test done (2026-12-31); next, agency.** **Built:** the **`py` pack**
  (`examples/py`: the code vocabulary, `pyast` / `sympy_eq` as **pure tools**); a code machine that
  lowers, computes (values in → value out through the **unchanged** `math` machine) and **catches a
  lie** (`bench_py_pack.py --check`; `test_py_pack.py`); and a loop lowered to a **`math:Fold`** (one
  idiom, algebras `add` / `mul` / `max` / `min` — a loop is *analysable to the extent it lowers to an
  idiom*, not a refusal), evaluated numerically or compared symbolically. **And the printer**
  (rung 3) is **done** (`bench_printer.py`: a machine back to code that **runs the same**; a normal form);
  the **M+N test (rung 4)** is **done** (`bench_code_mn.py`). **Next:** composing with architecture (rung 5); the **mid-run activation** (agency, rung 2) is **done** (`bench_midrun.py`). **The original brief:** before
  continuing the tower, the investigation the user set: is a piece of Python a **value-producing
  machine** — statements as steps, `math:` expressions as values, a def-use DAG? The pieces largely
  exist: `pyast` lowers code to `py:` + `math:` (statements, expressions, calls; name-resolution *is* the
  **symbolic execution** the note names), `sympy_eq` compares the values, and the assembler's
  **examples** (`asm:Example`) check a machine's meaning. The gaps: a **`py` pack** (the code vocabulary
  + `pyast` as a **pure tool**, the `math` pack's pattern), the **printer** (machine → code, the
  round-trip's missing half — today only change requests like `py:ReplaceConstant` / `py:UnwrapCall`),
  and a **contextual landing** (a pack maps *its* material onto the shared `math:` coordinate). The
  headline test: **assemble one accrual rule in a board game and in Python** with the `math` machine
  reused **unchanged** plus a thin **landing** per domain — **M+N, no fork** — with the *value* shared,
  the *control* and the *semantics* the domain's, and the assembler generic because **not omniscient**.
  Read [`code_machine.md`](notes/code_machine.md),
  [`code_manipulation.md`](notes/code_manipulation.md), [`assemble.md`](notes/assemble.md).

- **NEXT — the tower: core machines built from `when / then` code (2026-12-31).** The direction set this
  session: stop framing in waists/algebras — **work with machines**. A **machine** is a set of rules +
  data over the triple sheet; it reads and writes triples **at named places** (predicates), and that set
  of places *is* its interface. **Composition is place-sharing** (one machine writes where another
  reads), so the **assembly is transparent at runtime**: the landings run once, emit ordinary rules/data,
  and after that the composite is just the union of rules over the shared triples — the triple *is* the
  context. We **build the designed set proactively**, foundations outward: `refines` / `boolean` →
  `math` / `geometry` / `time` → `state` / `stock-flow` / `list` / `plan` → `requests` / `game`, then the
  two towers (tic-tac-toe as a **description**; software architecture over the **same** core). A
  **vocabulary for the assembly** (parts, places, landings) is needed, and the **router shares it**.
  **Done (2026-12-31): the rule surface — the judge form, the comparison, and the move.** A rule is
  `when / then` **code** written as triples, and the **judge machine** evaluates it in the sheet:
  a `when / then` `lr:Judge` (no `lr:query`) is matched **directly** and its facts join the **derived
  layer** (`Engine._rule_judge`, `rules.derive`), kept current by the read set; a **comparison**
  (`rl:op`) filters the condition like a `FILTER`; a judge is **add-only**. The **move** form is the
  same shape with the law flipped: an `lr:ActionProposer` with `rl:when` is a scored change
  (`rl:consideration [ rl:when … ; rl:weight ; rl:value ]`, a small `math:` expression for the value,
  `rl:combine`,
  `rl:priority`, `rl:params`) that **competes** and **commits**, and its `rl:introduces` names the head
  variables the engine **mints** (a move creates its move, D8). `rules.py` / `judges.py` / `actions.py` /
  `search.py`; `test_rules.py` (17), `test_rule_judge.py` (6), `test_rule_action.py` (7),
  `bench_rule_triples.py --check`, `bench_rule_action.py --check`. **Done (2026-12-31): the `math`
  pack** — the **first stacking test** (`examples/math`). It owns the `math:` vocabulary (an
  expression: `math:op` over `math:const` / `math:value`) and the **machine** that evaluates one — a
  `lr:Tool ; lr:pure true` running the bundled `loopingrules.tools.math_eval`. A domain writes a
  formula as data and a `when/then` judge that reads `math:value` **stacks** on it; the run is
  **speculative** (nothing committed), so a search may keep or drop it. `test_math_pack.py` (7),
  `bench_math_pack.py --check`. **Next, in order:** the **shape edits** (`swap` / `collapse` /
  `interpose`); then the first core machine (`state`, which subsumes `turn`), written as `when / then`
  with its aggregates as **pure tools**; and the `math` pack's **assembly** (a landing that turns a
  description into a `math:` expression + its machine). Read [`rule_triples.md`](notes/rule_triples.md) §2,
  [`assembly.md`](notes/assembly.md) §5/§7, [`algorithm_tools.md`](notes/algorithm_tools.md) §10.

- **NEXT — the router, and the machine's geometry (2026-12-31).** The **first** thing a prompt
  meets is not the assembler but the **router**: which machine is the message for, and what does it
  want? **Built** (`loopingrules/router.py`: `contexts` / `route` / `verb`; `bench_router.py --check`,
  green; `test_router.py`, 17): **vocabulary-first** — a small fixed routing vocabulary decides
  the verb, each context's **surface vocabulary** (derived on the fly from the **machines on the
  sheet**, re-exposing the packs) decides the context, and the walk **physically follows the machine's
  structure** (it expands only to machine-typed nodes, so a shared player cannot bleed two contexts
  together). On a sheet with two machines it routes at **precision@1 5/5**. The machine's **input
  surface is declared** (`requests` flags `req:wants`; `game`'s `tn:Move` shape flags `gm:cell`), so a
  routed message **lands** (`nl.create(engine, sentence, cls, scope=ctx.anchors)` instantiates the input
  class, scoped to the context).
  **The grid's geometry vocabulary ✔** (`loopingrules/geometry.py`; `bench_geometry.py --check`, green;
  `test_geometry.py`, 13): a person names a **position** ("the upper left corner"), not only a name
  ("c 0 3"). The `grid` pack exposes its **axes** as data (`lr:Axis`: the coordinate a cell carries
  `lr:coordinate`, a kind word `row`/`column`, an end word `left`/`right`/`bottom`/`top`), and the
  **local parse composes** them into **a cell** — one cell lands, a whole row or column (or "the
  corner" alone, or a contradiction) **asks**; the structure is the engine's own (`lr:Axis`), the words
  are the pack's. A name beats a position; end to end "place a token on the upper left corner of the
  four in a row board" routes `(run, c4)` and lands `gm:cell c_0_5`. **Next:** the **assembler's mid-run
  activation** (`assemble.md` §8) — its prerequisites (the context work above, and the pure, declared
  tool) are built: another pack reaches the assembler *during a run* (a judge diagnoses, an override
  proposer fires, the data write commits); it is **data-only** (a journaled state write, no version
  change). The **router as a pack** is **deferred**: the router is a **boundary** component and its
  vocabulary is *generic* (the same for every project), so a pack would be **copied** into every app and
  shared by none — the trigger to revisit is a **second** routing strategy
  ([`router.md`](notes/router.md) §5). Read [`router.md`](notes/router.md) and
  [`assemble.md`](notes/assemble.md) §3.4 / §8.

- **the declared tool and its side-effect-free flag — done (2026-12-31).** In preparation for the
  **core packs** (and the assembler's mid-run search), the escape hatch a **search** needs: a tool is now
  **declared as data** (`lr:Tool`) with a
  **side-effect-free** flag (`lr:pure`, default false), so a pure tool may run **speculatively** and be
  rolled back. `engine/loopingrules/tools/decl.py` (`Tool` / `load_tools` / `render`), `Engine.tools` and
  `Engine.run_tool(tool, args, state)`; `lr:command` is a **template** (`'{}'`, the command allowlist's
  quoting rule); the engine **trusts the flag, it does not verify it** (a tool is an external process).
  A pure tool is *searchable*, not read-only: committed (an ordinary `lr:ShellCall`, the tool phase) it
  still writes back and journals. **The first tool is the `grid` pack's own `gen_board.py`**, declared
  `lr:pure true` — run speculatively it reproduces the shipped tic-tac-toe board (78 triples) and commits
  nothing. `bench_tool_purity.py --check` (green); `test_tool_purity.py` (11). This is the
  **prerequisite** for the assembler's mid-run activation (`assemble.md` §8), whose search will call pure
  tools without a commit. Read [`algorithm_tools.md`](notes/algorithm_tools.md) §10.

- **the assembler: the mid-run activation — DONE (2026-12-31).** `bench_midrun.py` + `test_midrun.py`: a judge diagnoses → an override move fires → a **journaled state write** commits; the diagnosis clears (terminates), and nothing assembles without its material (the ask). The original detail: `assemble.md` §3's six steps are all
  built — **inventory ✔ / land ✔ / glue ✔ / adapt ✔ / check ✔ / configure ✔** — plus the **debug** (a
  diagnostic judge machine, one judge pair per declared coordinate) and the **generic/domain split**. What
  motivates it: the assembler reachable by another pack *during a run* — a
  judge diagnoses → an override proposer fires → the data write commits. Because assembly is now
  **data-only** (§8 corrected), that commit is an ordinary **journaled state write**, not a model edit: no
  version change. (The one residual here — the glue returned the *first* complete reading, not the
  *cheapest* — is **closed**: see the cheapest-reading bullet below.) Read [`assemble.md`](notes/assemble.md) §3.4,
  §8, and the audited recap [`machine building machines.md`](notes/machine%20building%20machines.md) (what
  is built, half, or planned).

- **the assembler's glue: the cheapest reading, and the ask threshold — done (2026-12-31).** The one named
  residual in `assemble.md` §3.3/§6: `glue` was a greedy closure in **declaration order**, so it returned
  the *first* complete path, not the cheapest (a *lossy* collapse declared before an *exact* swap won —
  demonstrated: `costly first: collapse:...`), and it never **asked**: even a lossy/invented reading was
  applied silently. Now (`assemble.glue`) a **bounded shortest-path search** (Dijkstra over reachable
  name-sets — monotone, an edit only adds names) returns the **cheapest** reading, ordered by
  `(cost, fidelity)` so an exact swap beats a lossy collapse whatever the order, and a reading **past the
  ask threshold** is the **ask** — `assemble.threshold` reads `asm:askThreshold` as **data**
  (`examples/assembly` declares the default 1; `Assembly.glue_ask` carries the refused reading). `Reading`
  gains a `fidelity` (its **worst** step); `lr assemble` now prints the **glue**, its cost, and the
  **asks** (the configure ask was computed but never reported). Green: `bench_assemble_glue.py --check`
  (+F6 the cheapest-not-first, +F7 the ask), `test_glue.py` 11 → **18**. Reads §3.3 / §6;
  [`matching.md`](notes/matching.md) §5 (the cost sets the ask threshold). **Remaining:** the *prior* —
  recall instead of always searching (§7).

- **the recipe: an authored sequence with ifs, run by the engine — done (2026-12-31).** The answer to
  *"if a skill or a prompt hands over the sequence of operations, with some 'ifs', can the engine run
  it?"* — **yes**, and the interpreter is a **machine**, not code. The `recipe` pack
  ([`examples/recipe`](../examples/recipe), [`recipe.md`](notes/recipe.md)) owns the vocabulary
  (`rc:Recipe` / `rc:Step` / `rc:Role` / `rc:Use`; `rc:first` / `rc:next` / `rc:asks` / `rc:when` /
  `rc:then` / `rc:else` / `rc:at` / `rc:done`) and **six ordinary operations** — start / ask / advance /
  branchThen / branchElse / finish — over the **request/frame protocol**
  ([`orchestration.md`](notes/orchestration.md)): an ask **posts a `req:Request`**, a handler answers, the
  shipped `req:close` closes it, the cursor advances. So a **workflow is an assembly**: a recipe (the
  program, data) + the **role bindings** (a use) + the skills it calls. **The order is found, not
  written** (each precondition gates), and **an "if" is a fact** — a branch reads a predicate on the
  subject, so a fuzzy condition is a classifier **tool** that leaves a fact. **The role binding is the
  seam**: the same recipe bound `rc:flag ex:isBig` vs `rc:flag ex:isSmall` is two workflows on the same
  skills (M+N), and a role binding is a **cost-0 reading**, so the **assembler lands the use** from a
  description. `bench_recipe.py --check` (five parts: the interpreter is data; the sequence runs; the
  role binding flips the branch; the assembler lands the use; interruption resumes), `test_recipe.py`
  (10). **Deferred:** `repeat`/`until` (waits on the loop-breaker), a **subgoal** (`cr:Call`), the lints,
  driver fairness. Reads [`patterns.md`](notes/patterns.md) §4.

- **the circuit rule and its detection — done (2026-12-31).** Out of the recipe / trigger / judge thread:
  the engine's default (settle, then **select one**) could become a **clocked circuit** — every enabled
  component fires on one edge, **shapes flow**, and **selection / effect are *special* components** (a
  **pick**; a **call** — a tool as a synchronization point). [`circuit.md`](notes/circuit.md) writes the
  design and, load-bearing, the **rule**: *a place is written by **one** component per clock, or the
  writers agree on a determinate merge — a lattice (idempotent + absorbing)* — [`waists.md`](notes/waists.md)
  §4 made operational; the engine **never resolves** a merge (its fallback is set semantics,
  `state' = (state ∪ adds) \ deletes`). What survives: **world vs signal** (asserted/journalled vs
  recomputed/transient — redstone's blocks vs powered), **quiescence** as rest + damped cycles, and
  **seeds** at the input channel. **The engine detects, never decides:** `lint.lint_write_conflicts`
  reports a **polarity clash** (one component adds a place, another removes it) and a **mixed-kind place**
  (derived *and* stated) — and leaves a same-kind multi-writer alone, because the merge is declared
  (judges union; competing proposers merge by the competition); `rdf:type` is not a place (shapes check
  it). `test_lint.py` (7); the shipping apps stay lint-clean. **Next:** the two-machine probe
  (`stock-flow` parallel; `four-in-a-row` a pick), then the clocked engine.

- **the clocked edge, and the two-machine probe — done (2026-12-31).** `Engine.clock() -> ClockEdge`: one
  **edge** of the circuit — settle the derived layer, then fire **every enabled component at once** (a
  **flow**, the default), except a **pick** (`lr:pick true`) where only the winner fires; it **reports**
  the places a merge happened on (`ClockEdge.merged`), never resolving one; applied in a deterministic
  order from **one snapshot**, with no re-derive between. `bench_circuit.py --check` runs **two machines**
  on it: **the flows** (a small stock — three flows and an algorithm judge summing their rates: one edge
  sets the level to the same number the sequential engine reaches over three steps, `6`, and the merged
  place `ex:rate` is reported) and **four-in-a-row** (the moves **are picks**: the game plays
  **identically** to the sequential engine, 45 moves the same sequence; **without** the pick the moves all
  fire at once and the game breaks, 21 moves). `test_circuit.py` (8). **The marker is inert today** — the
  sequential engine competes anyway, so a model that omits `lr:pick` is unchanged. **Remaining:** the
  **call** component (a tool as a synchronization point); the loop-breaker for a cyclic circuit; and
  declaring the shipping games' proposers as **picks** so the clocked mode can become the default. Reads
  [`circuit.md`](notes/circuit.md).

- **the assembler: the glue, adapt, configure, and data-only landings — done (2026-12-31).** The last
  four of `assemble.md` §3's steps, and the correction that makes assembly a *state* write:
  - **The glue** (`assemble.glue` / `edits_of`; `bench_assemble_glue.py`, green; `test_glue.py`, 11).
    Where a requirement and its provider are stated in different shapes, insert a **reading** — a path in
    the fixed **edit alphabet**, declared as **data** (`asm:swap` / `asm:collapse` / `asm:interpose` with
    `asm:cost` / `asm:fidelity`; a `vocab:refines` edge is a swap, an `lr:Translation` tagged `asm:edit` a
    collapse/interpose). A **bounded, monotone closure** finds the path and the cost (the edit distance
    *we found*), and the **sample check** confirms it — the closure *orders* (cheap, coarse: it keys on
    names, not on which node carries a value), the sample *decides* (the arrangement trap is refused). The
    reading is **data**: `lr assemble` turns on the translation fallback (`lr:translations lr:depth N`) and
    **defines nothing**.
  - **Adapt** (`assemble.adapt` / `consumers` / `readings_pack`; `bench_assemble_adapt.py`, green;
    `test_adapt.py`, 9). A reading's **home**: **local** by default (the requiring pack names the pack
    holding the material), **lifted** only by the two triggers — **siblings** (neither side requires the
    other, so neither may name the other) or a **second consumer** (the rent rule). An installed
    **readings pack** (a `lr:library true` pack that *provides* the coordinate) is the home; failing one,
    the **ask** — never a guessed pack (a reading pack nobody requires is the description-length trap).
    The decision reads the signature and writes nothing.
  - **Configure** (`assemble.config_of`; `bench_assemble_configure.py`, green; `test_configure.py`, 3).
    The machine's **configuration surface**: the values the installed packs introduce (`lr:configures`)
    with their **defaults** (`lr:default`), emitted as **data** — so the run stays mostly silent. A
    configured value with no default is the **ask** (never a guessed default); the `game` pack now carries
    `gm:caution lr:default 1` (and `gm:likes` is the ask).
  - **The landings are data-only.** The one thing that made an assembled machine a *model* change was the
    landed **judge** (`asm:landsPlace` wrote a `gm:playable` definition). That rule is now a **fixed piece
    in the pack** (`examples/game-assembly/machine.ttl`), and the landings write only **values**
    (`asm:falls true`) and markers. So an assembled machine adds **no definition**: the model is unchanged,
    and assembly is a **journaled state write** — no version change, no tick change (`assemble.md` §8
    corrected; the version pin belongs to *editing model files*, not to assembly). The assembled
    four-in-a-row still plays the shipping app **exactly** (51 steps; `bench_assembly_pack`, green).
  Suite **228 passed**; the `--check` benches green; `lr check` both apps.

- **the generic/domain split — done (2026-12-31).** The assembler **tool** (`engine/loopingrules/assemble.py`)
  was already **generic** (it keys on conventions, not a domain), but the shipped pack `examples/assembly`
  mixed the assembler's own words with the game's. Now they are two packs, the same boundary as `gen_board`
  (the generic *points*, the domain *provides*):
  - **`examples/assembly`** — the assembler, **generic** (it names no domain, carries no landing, no tool):
    the example check (`asm:Example` / `given` / `expects`), the debug (`asm:Coordinate` /
    `asm:Expectation` / `missing` / `unfilled` / `reached`) and the voice mechanism (`asm:says` / `value` /
    `word` / `number` and the number words, shared because they are generic). `lr:provides asm:Example ,
    asm:Coordinate , asm:says`.
  - **`examples/game-assembly`** — the **domain** pack: the game's description vocabulary
    (`asm:GameDescription`, `asm:board` / `move` / `cols` / `rows` / `length` / `falls`, `asm:Place` /
    `PlaceOnEmpty`), the game's voice, the **fixed rule** the data drives (`machine.ttl`: the landed
    `gm:playable`, so a landing writes a *value*, never a rule), and the **landings** (`landings.ttl`,
    moved, now writing data only). It `lr:provides asm:GameDescription , gm:playable` and
    `lr:requires gd:Board , gd:Cell , gd:Line , gm:Game` plus the assembler's mechanism
    (`asm:Example , asm:Coordinate , asm:says`), so the two packs' signatures **fit and earn their rent**.
  The steps were done as stated: the files moved; `bench_assembly_pack` / `bench_assemble_{inventory,
  examples}` / `test_assemble` now install **both** packs and read the landings from the domain one;
  the split left `assemble.py` / `lr assemble` **unchanged** (`diagnostics` and the `asm:` expectations
  are the assembler's own, so they stay). Green: the four `--check` benches (`bench_assembly_pack` proves the
  split — the assembler names no domain, the domain carries the words and the two landings), suite
  **213 passed**, `lr check` both apps.

- **NEXT (2026-12-30) — the search + shape story: the two decisions, and the three wires it left.**
  The stated goal — *fully wire search and translations* — **landed**: a stalled tick **searches** the
  enabled readings and applies **one** winning action, recording the chain (`bab8a57`), and **judges
  run on the read state**, so a reading wakes a judge (the fix in `dabcdee`). Everything after is
  **probes and notes**, `--check` green: the shape language on **one vocabulary**
  (`bench_shape_language.py`), its **stress** (`bench_shape_stress.py`), and the **multiround** compile
  (`bench_search_rounds.py`). Two decisions are now recorded — **D60** (discover translations
  *offline*, apply at runtime: **look up** a compiled macro, else a **bounded walk**, **never promote**)
  and **D61** (one vocabulary: a single node kind, one relation `vocab:refines`, by position;
  *proposed*). **The three wires, in order:** (1) **lift `vocab:refines` into `taxonomy.py`** —
  **done**: the engine compiles it (one constant-predicate judge per side per edge, the ordered derive
  chaining the edges, a cycle and a self-loop refused at load, a model with none unchanged), both shape
  probes repointed to rely on the compile, `test_refines.py` added; (2) the **`L = 7` derive horizon** —
  **done**: the search's own derive now adds each ordered judge's output at once, so one pass reaches a
  chain of any length (the load-time behaviour; no horizon); (3) the **compiled lookup** for D60 —
  **done**: `engine/loopingrules/compile.py` composes the authored translations (BGP-only subsets) into
  verified direct **macros** (`Engine.macros`, off unless `lr:translations lr:macros true`), and a
  stalled tick **looks one up** before the walk and the search. Still deferred:
  `lr:cost` / `lr:fidelity` + the ask threshold, and the **pack signature**. Read
  [`interpretations.md`](notes/interpretations.md), [`shape_surface.md`](notes/shape_surface.md),
  [`translations.md`](notes/translations.md) §6/§9, and D60/D61.

- **NEXT — the pack series; then "rules as triples" + a search pack.** The runtime bridge is
  **built and wired** (`engine/loopingrules/mapping.py`, `nl.py`), so the live thread is the **packs**
  (the series: **`boolean`** done, below; **lists/todos** and **planning** next) and the direction
  the games probes opened: make the **rule** first-class data — a graph pattern as **triples**, not a
  SPARQL string — so a variation is a **graph edit** and a generator can **search** the space. **It is
  not a general programming language: a rule is a *composition of waists*, each a *very limited
  algebra*** (turn = alternation; boolean = and/or/not; a move = an offset; a win = a line), per
  [`waists.md`](notes/waists.md). **The fixed part is *composition*; the growing part is the *waists*
  (data): a programming language must grow until it can express *any* algebra, but here the language
  never grows — you add a waist with its own tiny algebra, and it composes.** **And the *control flow*
  is the fixed part: the engine's tick (derive → compete → check → apply) is one universal loop it
  *interprets*; an algebra plugs in as data it discovers, never as code the loop must be written to
  call.** A language's classes can encapsulate an algebra, but they must then be **integrated into the
  control flow** — the framework consults them, so the framework grows *per algebra*; here it does not
  (one loop, N algebras: **M + N, not M × N**). SPARQL becomes an
  internal notation, and the F0–F2 fragment
  (`fragments.py`) is the *check*, not the definition. Then a
  **search pack**: an external tool (D59; randomness journaled, D52) proposes **typed mutations** (an offset, a
  predicate, a clause), the engine **runs** each variant (the derived layer composes — `bench_slide` /
  `bench_corners`), an **evaluator** (`lr check` / a probe) scores it, a **selector** promotes one.
  Caveats: the **objective is authored** (the system reports *form*, not *fun* — the corners variant is
  a forced draw); and the engine **does not self-modify or search** (the loop is a tool). Bounded **by
  construction** — each waist's algebra is small — not by discipline. **The target shape (2026-12-30):
  keep the graph-edit language as the *rule* surface, and push what it cannot express — a `COUNT`, a
  fold, an aggregate — out to a *tool / assembled operation* (the step-by-step kind), which may lean on
  an in-engine general language.** So the graph-edit language stays small and composable, and the
  general language lives where the engine already runs code (a D59 tool), not in the rule surface.
  **Done (2026-12-30): [`rule_triples.md`](notes/rule_triples.md) is written** — a rule is a
  **`when / then` pair**: a declarative **condition** (a triple pattern) and an imperative **action**
  (a bounded graph-edit program: `add` / `remove` / `swap` / `collapse` / `interpose`, each costed);
  **SPARQL is dropped entirely** and the pattern matched directly; the fixed part is *composition* and
  the *match language*, the growing part the *waists* and the *edit vocabulary*; one loop, N algebras
  (M + N); a comparison stays in the match, a computed value (a `COUNT`) is a **tool**, no loops. **First
  slice done (2026-12-30, [`rule_triples.md`](notes/rule_triples.md)):** a rule is `when / then` data
  (notation A: the variables are `rl:v:*` IRIs), read by `engine/loopingrules/rules.py` and matched
  **directly** (a nested-loop join -- no CONSTRUCT rendered), with the `add` / `remove` edits;
  `engine/tests/test_rules.py` (9) and `engine/benchmarks/bench_rule_triples.py --check` (the reader, the
  direct match, the D57 read set, F0 by construction, and the **behavioural control** against the SPARQL
  judge it replaces). **Next: the second slice** -- wire a `when / then` judge into `Engine._derive` (a
  `Judge` with a `Pattern` instead of a `lr:query`), add a **comparison** to the condition (the hub's
  `?s > ?b`), and apply the **shape edits** (`swap` / `collapse` / `interpose`).
  Read it with
  [`waists.md`](notes/waists.md), [`rule_ir.md`](notes/rule_ir.md),
  [`pack_authoring.md`](notes/pack_authoring.md) §1/§4, [`games.md`](notes/games.md) §5,
  [`policy_engine.md`](notes/policy_engine.md) §1.3 and [`domino.md`](notes/domino.md) (the miner).

- **NEXT — the tower / assembly — design note + probes (2026-12-30).**
  [`assembly.md`](notes/assembly.md): a **prompt assembles a machine out of waists and points it at a
  goal**, then it runs autonomously (the tick; and the same is true of an LLM prompt). A **pack has three
  faces** — the *machine* (run), the *assembler* (build from a description), and the *assembly language*
  (the shapes, and how a requirement *lands* into a piece) — and four **verbs** (run / assemble / analyze
  / query) over the same substrate. Worked case: **`game` (machine + assembler) and `tic-tac-toe` as a
  description** (assembled for it; the description can arrive at runtime). **Assembly recurses** (machines
  → submachines → …). **The bottom is the *machinery*, not a taxonomy of algebras** — the triple
  substrate, the control, and the **tool seam** (match · join · closure · tool); there is **no algebra in
  the engine**, and a machine is *simpler than its concept* (a lattice is a `below` relation + a closure,
  not a theory). The machine spectrum is **table → rules → tool** (a hardcoded table *is* a machine). **A
  theory is a machine** (the axioms are data): "group − associativity = ?" and the **circle of fifths** are
  the same one machine — so reasoning *over* the algebras needs no new capability. **§7 — why very
  different machines compose: the substrate is *uniform* (any two are connectable) *and open* (the meeting
  is a coordinate you add as data — a reading — not an adapter in code; a fixed type system would need
  code). Connectable is not meaningful, so it also takes the control and the check.** **The machines are
  Petri nets** (places = predicates, tokens = triples, transitions = rules; composition = *place-sharing* =
  the shared coordinate; "the state space closes" = the net is **bounded**). **The language is bounded /
  Datalog-shaped (not Turing complete); the *system* is Turing complete by delegation — a tool is a
  black-box transition** (D59); the escapes to watch are minted names, unbounded facets, unstratified
  negation. **Probes:** `bench_machine_flow.py --check` (a prompt assembles a flow/mix machine — water +
  dirt = mud), `bench_machine_energy.py --check` (the flow **gated** on a *tool* — 2 kW → no mud, 4 kW →
  mud), `bench_rule_triples.py --check`, and `rules.py` (`apply` / `step` / `run`). **Next: the first
  slice** — lift **one** composition out of code into the language (re-express `boolean` or `taxonomy` as
  `when / then` rules, or as a table), the premise of assembly-as-data.

- **prefer engineering to tuning — probe green, note written (2026-12-31, uncommitted).**
  [`conflict.md`](notes/conflict.md) (the choice's home) and
  `engine/benchmarks/bench_conflict.py --check`: on the real m,n,k machine, every tick is classified
  **single / rank / compete-tied / compete-scored** — on the measured position **8 of 9** ticks are
  decided *without comparing proposers*, and the one real preference (block vs develop) is named. The
  probe separates the two widths (proposers competing vs one proposer's candidates) and shows a
  priority made into a **gate** (`FILTER NOT EXISTS { ?g gm:winningCell ?wc }`) leaves the run
  byte-identical and silences the competition. **Next:** the **meter as a lint** (§9 Open 1) — the
  tuning surface as a model report, the sibling of the read-set and bounded-net lints; then the
  **tie lint** (§9 Open 2). Read it with [`assembly.md`](notes/assembly.md) §5/§7,
  [`domino.md`](notes/domino.md), [`policy_engine.md`](notes/policy_engine.md) §1.19.

- **the assembler (spine note) — [`assemble.md`](notes/assemble.md), written (2026-12-31, uncommitted).**
  The frame: **one noun** (a machine = parts + judges + moves, run by the tick) and **one dial** (assemble ·
  configure · score · ask) — every other word (goal, plan, contingency, repair) is a **name over judges**
  (a view, or an acquisition when it must persist; `domino.md`: *nothing declares a goal*). The assembler is
  a **role** (a machine about machines; a pack like any other, swappable/repairable), the pipeline is
  **prompt → description → machine** (the *description* is the intermediate, and a description has **no
  consumer** today — the gap), and a class is added **only where the engine dispatches** (no class for
  "machine"; the signature is properties on the package; a description is a shape). **Where to start:** the
  **description** shape + one concrete description, then **one landing** that composes something today in
  code (`assembly.md` Open 7), then assemble/run/compare; alongside, the **parts table** over `examples/`
  (§7; the corpus exists, [`waists.md`](notes/waists.md) §14). Probes pending.
  **First slice built (2026-12-31):** `engine/benchmarks/bench_assemble.py --check` (green) — a description
  is **not** a machine (nothing runs from it); one landing (`game:landsPlaceOnEmpty`, a `when / then` rule)
  lands `gm:playable` as an **ordinary `lr:Judge`** (no new class); the assembled tic-tac-toe plays
  **identically** to the authored app (packs reused byte for byte); and a description naming another move
  lands nothing (the rule is *selected by the description*). Finding: a description on the model side must
  use **IRIs** (the loader refuses blank nodes in knowledge).
  **Second slice built (2026-12-31):** `engine/benchmarks/bench_derive.py --check` (green) — a landing that
  **derives** its piece: a description carrying only the numbers (cols 7, rows 6, length 4) lands the
  **board** as a **tool** (the shipped `gen_board`) and the move as a **rule**, side by side; the derived
  board equals the shipping knowledge **triple for triple** (584); the assembled **four-in-a-row** plays the
  shipping app's game **exactly** (15 moves) and **wins on its derived line**; a board too small for the win
  length derives **nothing**. The rule: a landing that must enumerate or calculate is a **tool** (the rule
  language has no arithmetic/count).
  **Third slice built (2026-12-31):** `engine/benchmarks/bench_bind.py --check` (green) — a landing that
  **binds a value**: the *same* landing and the *same query* serve **both** tic-tac-toe and four-in-a-row
  (the description says `game:falls false/true`, copied onto the board); the two shipping apps' **2**
  playable judges collapse to **1 piece plus a value**; the value is load-bearing (3×3: 9 cells flat vs the
  bottom 3 falling); each assembled game plays its shipping app **exactly**; a missing value lands nothing.
  So all three grades (**select / bind / compute**) are built. **Next:** the **parts table** (§7).
  **End-to-end built (2026-12-31):** `engine/benchmarks/bench_prompt.py --check` (green) — **prompt →
  description → machine**: *"a board seven by six, four in a row, and the pieces fall"* lowers onto the
  description (surfaces are **data**: `game:says`), the assembler derives the board (tool) and lands the
  judge (rule), and the machine plays the shipping four-in-a-row **exactly** (15 moves); the parser's
  `game:falls` is the term the landed judge **reads** (one vocabulary, two directions); a prompt silent on
  the value yields an **ask**, no machine. The **parser is the assembler run the other way**; lexicon-first
  (no embeddings) is the claim under test. **Deferred:** a prompt that **edits** a machine (repair side).
  **Folded (2026-12-31):** the assembler as a **tool** — `engine/loopingrules/assemble.py`
  (`assemble` / `landings_of` / `assemble_project`) — and a **CLI verb**, `lr assemble <project>`: a project
  ships `assemble.ttl` (description + landings), the verb writes `assembled.ttl`, and a **silent** landing
  (no requirement found) is the **ask** (reported, nothing written). `tests/test_assemble.py` (6). No new
  class, no load-time pass — the tick is unchanged; suite **180 passed**.
  **Signature built (2026-12-31):** the pack signature is real — `lr:provides` / `lr:requires` /
  `lr:configures` on `lr:Package` (`vocab.py`) — with `lint_signature` (`lint.py`, wired into
  `Engine.lint`): a **requires** nobody provides = an unanswerable request, a **provides** nobody requires
  = **no rent**. `tests/test_signature.py` (5); suite **185 passed**.
  **The pack series, in order - landed (2026-12-31).** (1) **The signature, adopted on the shipping
  packs.** `lr:provides` / `lr:requires` / `lr:configures` are on `turn` / `grid` / `game` /
  `requests` / `boolean` and on the two apps, at the **cross-boundary** grain (class-level — "one line,
  the shape class", `assemble.md` §9): `game` *requires* `gm:playable` and the app *provides* it, and
  so on, so `lint_signature`'s **fit and rent** check is **clean** on both apps. The installed layer
  copies are synced, and a test pins each `layers/<pack>/package.ttl` to its source — the copy-paste
  now has a home. `test_signature.py` (+3). (2) **The assembly pack, shipped.** `examples/assembly` is
  a library pack carrying the **description vocabulary** and the **landings**, and **transparent to
  tools** — a piece that computes is a *tool*, and a tool belongs to its **domain pack** (the board's
  `gen_board` stays in `grid`). `lr assemble` now reads landings from the project **and its installed
  packs** (`assemble.landings_in`), so an app **references** the pack and ships only a *description*.
  Making it
  load as a layer needed `rl:Rule` to be a **definition** (a pack carrying landings is not blank-node
  knowledge); a landing that does not apply stays `silent`, and the **ask** is when nothing lands
  (`Assembly.ok`). `bench_assembly_pack.py --check` (green): four-in-a-row's hand-written judge is
  dropped, the pack's landing lands it, and the assembled machine plays the shipping game **exactly**
  (51 steps). `test_assemble.py` (+3). (3) **Authoring a pack from prose — the first slice (one
  section, not the parse).** `engine/loopingrules/authordoc.py` + the registry meta-pack
  `examples/authoring` (the section kinds as **data**). A markdown document parses into `au:Section` /
  `au:Sentence`; the **same driver** routes a **fact** (→ the sheet, verified by the shapes, `nl.py`)
  and a **definition** (→ a pack, shapes + author-lints); the **Terms** section compiles by an
  explicit table (reuse a known term, propose a new one; a forward reference is a lint); the emit is
  plain Turtle that loads; the **meaning verifier** catches a deliberately wrong definition (the
  `accrual-check` pattern, D44); an unknown heading or an unresolved line is an **`lr:Clarify`**;
  determinism (same document → same bytes) and non-interference (a run is unchanged) hold.
  `bench_authoring_pack.py --check` (green). (4) **The semantic parse — authoring *from prose*.** The
  same driver now takes a **bridge** (`mapping.py`, the packs are the grammar): a sentence under a
  section parses to a **shape** (`authordoc.interpret`), with its **evidence** (the shape, the cues,
  the terms, a shape's unfilled ports), and **lowers** to the packs' own terms (§4; `a request wants
  who is winning the most` → `req:Request req:wants gm:mostWins`). One shape, or a conjunction's set,
  is a proposal; a **gap** or a genuine **ambiguity** is an ask. `bench_authoring_parse.py --check`
  (green): precision@1 **1.00**, no confident misparse, the gaps ask, the parse deterministic.
  `test_authordoc.py` (13). Suite **204 passed**; the `--check` benches green; `lr check` both apps.
  **Deferred:** a committed runnable assembly demo app (one more full layer copy is exactly what the
  signature means to retire); the richer **compose** (templates, roles bound) and the remaining
  sections (*Judges*, *Operations*, *Values*); the `lr:extends`
  version pin and **lock** (`pack_authoring.md` §3).

- **the assembler's check — examples (2026-12-31, uncommitted).** `assemble.md` §3's six steps
  (inventory / land / glue / adapt / check / configure) were half-built — *land* and *ask*; this lands
  the **check**. A description carries **examples** (`asm:Example`; `asm:given` = facts for the sheet,
  `asm:expects` = triples that must hold after the machine runs to rest), and `lr assemble` runs each on
  the assembled machine in a **scratch copy** (never the project) and reports — a failed expectation is
  a finding, the verb exits 1. It is the `accrual-check` pattern (D44) carried by the description: an
  **instance** is where a connection that *connects* but lies becomes visible (`assemble.md` §6), and it
  is the **objective** a variation search would be scored against. `bench_assemble_examples.py --check`
  (green): a good example passes, a wrong expectation is caught (the confident-wrong), the check never
  touches the project. `test_assemble.py` (+2). **And the inventory** (`assemble.py`,
  `bench_assemble_inventory.py --check`, green): the packs' signatures (`lr:provides` / `lr:requires`) read
  as a **greedy, monotone fit** — an unmet requirement (an unanswerable request) and a dead name (no rent)
  — reported by `lr assemble` before it lands. `test_assemble.py` (+2; suite **208 passed**). **Next:**
  the **glue** (adapters — the three primitives as templates, a bounded search, the sample check) and
  **configure**. **Design (raised 2026-12-31):** the assembler's **debug / analysis** — what should
  *guide* the variation search instead of mutating blindly — is to be **judges and actions**, not code
  (`assemble.md` §2: the assembler is built from the same parts). It hits a known wall: the engine's
  judges read the **view**, while the machine's parts (operations, judges, and the signatures on
  `lr:Package`) are the **model** — the long-standing open point, *a judge cannot read the model's own
  triples about an operation*. So the first question is how the analysis **sees** the parts: expose the
  model to a judge (a read-set change, D57), or a **tool** projects the parts into knowledge the judges
  read.
- **the assembler's debug — a diagnostic judge machine (2026-12-31, uncommitted).** The engine is a
  **blackboard** (the sheet is the state, the tick the only control flow), so an assembled machine's
  *work* is already **data**, and a second machine made of **judges** can read it and diagnose — with no
  Python analysis and no read of the first machine's definitions (`assemble.md` §2: the assembler is
  built from the same parts; §6: apply it to a sample). The probe `bench_assemble_diagnose.py --check`
  (green): a one-hop machine reaches `ex:b` toward a goal `ex:c`; the diagnostic judges derive
  `?ex asm:missing true` (the expectation not reached), `?s asm:unfilled ex:reaches` (the **residual**
  coordinate — what the miner wants), and `?ex asm:reached ex:b` (what it *did* reach, the backwards
  reading); a passing goal is left quiet. **Finding (a wall, and it's the useful one):** a diagnostic
  judge over a **dynamic** coordinate reads ALL and is **refused** (D38, "reads the triples it makes"),
  so the diagnosis must **name** its coordinate — which is exactly what lets the assembler **land one
  judge per declared coordinate** (the diagnostic machine is itself assembled). `test_diagnose.py` (3).
  **Landed (2026-12-31):** `assemble.diagnostics(description)` — for each declared coordinate
  (`?c a asm:Coordinate`) the assembler writes **two judges** (the residual, and what was reached),
  through the **compute** grade (`assemble.md` §10: a `when / then` cannot negate an *absence*, nor mint
  one judge per coordinate), each **naming** its coordinate; `lr assemble` writes them with the machine,
  and the landed judges derive the diagnosis (`bench_assemble_diagnose.py` Part 5, green; `test_diagnose.py`
  +2; suite **213 passed**). **Next:** the **glue** (adapters: the three primitives as templates, a
  bounded search, the sample check) and **configure** (name the run-time values).

- **the search over readings — design + probe, done (2026-12-30, uncommitted).** Three things the
  tic-tac-toe / cow-game conversation settled, in a new note [`interpretations.md`](notes/interpretations.md):
  (1) **there are only packs** — a "domain" is a pack; (2) a pack's rules are stated over the concepts it
  **requires**, and a pack supplies the **translations** that read its material onto them (a role binding
  is the degenerate case, cost 0); (3) the engine **searches** the readings — fork, explore, back out —
  instead of relying on a binding: a **delta stack** over an overlay, a **per-node cursor** (each
  alternative tried once), a **visited set** (no state walked twice), a **one-step surrender** (the pop
  that makes it a tree walk), bounded by forks × N, with a **consolidation cache** for reach. The probe
  **`engine/benchmarks/bench_search.py --check`** is green: a `geometry` + `games` framework and two
  instance packs (tic-tac-toe, cow-game) that share the concepts, readings only and **no bindings** — the
  engine *finds* the reading by search alone (alice wins tic-tac-toe, bob the cow game); the cursor +
  visited set walk the tree once (37 states vs 60 without); every reading is F0 and mints no names (the
  check that keeps the space finite); and a *lossy* shortcut past the ask threshold fires a bogus winner,
  so a winning reading must be cost-bounded. **Built in the engine (2026-12-30):** `store.DeltaStack`
  (the delta stack) and `Engine.search(goal, depth, ...)` (`engine/loopingrules/search.py`) — a DFS
  over the engine's readings **and its moves** (action proposers, `include_moves=True`), with
  `engine/benchmarks/bench_search_engine.py --check` and `engine/tests/test_search.py`. **Wired into
  the tick (2026-12-30):** a stalled `decide_actions` now **searches** the readings
  (`Engine._search_unstall`) for a state where a proposer applies — the greedy depth-1 `_translate` is
  its fast path — and commits only the **one** winning action, never merging the reading. The winning
  **chain** reaches the tick report (`TickReport.translated`, `explored`/`pruned`) and the activity
  record (`choice.readings`, pinned with the flat depth, D52); the speculative tree is not kept.
  `bench_search_engine.py --check` covers the tick (suite **145 passed**). **Remaining:** add `lr:cost`
  / `lr:fidelity` to a translation (today every reading is exact, so the ask threshold has nothing to
  bite on); and the **pack signature** — provides/requires, so "does this pack fit?" is a lint (a pack
  can already declare `lr:Translation`; only the *signature* is missing). **And the cache is
  iterative** (`engine/benchmarks/bench_search_rounds.py --check`, green): promote a found chain to an
  *atomic* translation and search again — the **multiround** search — so a per-round budget R becomes a
  *step size* (reach grows `R**k`, O(log_R L) rounds), **but** only if each round promotes the macros
  for *every anchor* (the full pair set); promoting just the longest chain from the origin grows only
  *linearly*. The library (O(L²) macros) is the cost, so it stays demand-driven.

- **the rest of the tidy — the README / guide / book pass, and a code pass.** Sweep batches 1–3 are done
  (map complete, dead links de-linked, note banners + the dead notes, ADR statuses, note bodies), and
  the runtime + pack work below is all uncommitted. What remains: the root `README.md` (still the
  retired controller/proposer/net/tutorial world, eight dead links), `doc/guide/` and `book/`; the
  layer-README link depth (a byte-identity artifact of the copy rule); and a short code pass (dead
  modules, retired `lr:` terms, CLI test coverage).

- **the authoring prototype — pack authoring from prose; the runtime bridge is built (below).** The two
  authoring problems are one move done twice: a **sentence is lowered onto a shape** drawn from the packs that
  already exist, and only then does anything happen. That matcher now exists **once**, in the engine
  (`engine/loopingrules/semantic.py`), and the probe is green (`bench_authoring.py --check`), so the
  work left is to point it at two targets. Read [`pack_authoring.md`](notes/pack_authoring.md),
  [`ask.md`](notes/ask.md) §4, [`slm.md`](notes/slm.md), [`hubs.md`](notes/hubs.md) §1,
  [`grounding.md`](notes/grounding.md) §4–5, [`vocabulary_learning.md`](notes/vocabulary_learning.md),
  [`matching.md`](notes/matching.md), [`nl_mapping.md`](notes/nl_mapping.md),
  [`translations.md`](notes/translations.md), [`rule_ir.md`](notes/rule_ir.md).
  **The principles to start from:**
  1. **Two grammars, one pipeline.** sentence → **shape** (the semantic grammar: the rules are
     *shapes* = arrangements of roles, so a sentence is admissible iff it parses to a shape), then
     shape → **triples** (the RDF/SHACL grammar, D23). The same two steps for a *definition* and a
     *fact*.
  2. **The packs are the grammar.** Match against the packs that exist, never a bespoke authoring
     grammar.
  3. **Resolve to a role, not a word.** A surface form → a **role** a domain binds (the hub move);
     that is what lets one sentence work in every domain, and the same resolution serves a *rule* and
     a *sentence* (`hubs.md` §1, "one move, two duals").
  4. **Route first.** A target is a **fact** (→ the sheet), a **definition** (→ a pack), or an **ask**
     (→ a request, then answered — [`ask.md`](notes/ask.md)). The target decides the verifier and the
     commit path; the trust boundary is **not** merged (`pack_authoring.md` §1).
  5. **Extract, don't invent; ask, don't guess.** The parse is a **reuse engine, not an invention
     engine**; the outcomes are one / several (→ an ask) / none (→ define, or an ask). Ambiguity and
     gaps become asks, never a silent pick (`grounding.md` §4–5, `patterns.md` §4).
  6. **Two verifiers.** Form (shapes + author-lints) **and meaning** (a validation corpus — the
     `accrual-check` pattern); "loads and lints clean" is not a guarantee of meaning
     (`pack_authoring.md` §5, §7).
  7. **Ratify, don't auto-commit.** Nothing reaches a sheet or a pack without confirmation, under
     live preview.
  8. **The evidence contract.** Every parse carries its evidence — the shape, the cues, the unfilled
     ports — so a weak parse cannot look strong. This is now partly in the engine: the per-tick
     **explanation** (`reports.py`: gloss, woken-by, per-consideration contributions) is the same
     structured shape (`pack_authoring.md` open 3, `domino.md`).
  **Order — NL mapping first (needed at runtime), then pack authoring, then the sweep.**
  *The NL prototype, in small slices:* the **bridge** ([`nl_mapping.md`](notes/nl_mapping.md)) — the
  **lexicon**, the **shapes** (SHACL **and** the rules' read patterns, split per predicate), the **cues**
  and the **hub half** — is **done** and **wired into `nl.py`** (a property shape flagged `lr:input true`
  is what a person may state; `lr:InputGoal` is **retired**); only the **names** map is deferred. Then
  (2) **ambiguity → ask** — a span that resolves to two terms is an `lr:Clarify`, never a pick; (3) **the
  router** — fact → sheet, definition → pack, ask → a request; (4) **the kind menu** — count / leader /
  list / boolean / value for questions ([`ask.md`](notes/ask.md) §4). Worked case: "who's winning" over
  the **m,n,k family** (below); `semantic.py` is the shared matcher and `mapping.py` the bridge.
  *Then the authoring prototype:* the **section parser** + the **registry** + one section compiled
  (**Terms**) + the **emit** (reuse `authoring.py`'s `ModelEditor.edit`) + both verifiers
  ([`pack_authoring.md`](notes/pack_authoring.md) §6–7).
  *Then the sweep:* reconcile every note with the built system and prune — a **drift audit first**
  (dead cross-refs: `examples/train-recipes`, `layers/core`, `bench_nl_input.py`,
  `learn_vocabulary.py`, `info.md`, the removed controllers/experts), then the task list and dead code.

- **subsumption, the safe translation — done (2026-12-29, uncommitted).** `rdfs:subClassOf` /
  `rdfs:subPropertyOf` are the **lossless** translation — an OOP subclass: always on, no invented
  facts, unlike the lossy `lr:Translation` lens ([`subsumption.md`](notes/subsumption.md)). Built
  `taxonomy.py`: the transitive closure of the two relations, compiled into one ordinary `lr:Judge`
  per `(sub, super)` pair, so the **derived layer** carries `?x a Super` / `?s SuperP ?o` and
  everything that reads the view (operations, action proposers, the mirror, read sets) subsumes with
  **no change to matching**. A model with no hierarchy compiles no judge, so every existing model is
  unchanged. Green: `test_subsumption.py` (6), `bench_subsumption.py --check`, suite **134 passed**;
  the five `--check` benches; `lr check` both apps. **Next:** verify the read-set soundness as a test,
  wire the hierarchy into the matcher ([`matching.md`](notes/matching.md) §3), then build the first
  **packs** on the operand ladder (roles → property subsumption → reified propositions).

- **the boolean pack — and/or/not over predicates — done (2026-12-29, uncommitted).** The first pack of
  the series ([`boolean.md`](notes/boolean.md)). A domain declares a `bool:And` / `Or` / `Not`
  expression over **predicates** (`bool:operand`); the engine compiles one ordinary `lr:Judge` per
  expression writing `?s <expr> true` when it holds — constant predicates, so read sets stay bounded,
  and the result joins the derived layer with **no change to matching** (like subsumption). An operand
  is any predicate ("works with everything"); **absence is false**; a `Not` needs `bool:subject` to
  bound the closed world. The pack is `examples/boolean`, installed **byte for byte** in **both**
  `examples/tic-tac-toe` and `examples/four-in-a-row`; each app declares `live` / `open` and its
  playable rule **uses** `live` (load-bearing). The two packs **compose**: a predicate reached by
  `rdfs:subPropertyOf` satisfies a general operand. Green: `test_boolean.py` (5),
  `bench_boolean.py --check` (the truth table; both games; the ladder), suite **139 passed**; the six
  `--check` benches; `lr check` both apps. **Next:** the rest of the packs (lists/todos, planning) and reified
  propositions as the general operand.

- **games: the place-or-move probe, and what the system adds — done (2026-12-29, uncommitted).**
  `bench_slide.py --check` plays a **slide** (move one of your tokens into the cell that completes a
  line) on the real m,n,k packs, with the ordinary *place* as a control: the **same `gm:judgeWin`**
  fires both times, `gm:winningCell` is reused unmodified, and the move is **one `lr:ActionProposer`
  node** — the derived layer composes over a move-semantics change. The **finding**: "place or slide"
  is *degenerate* (placing dominates), and a *restricted* variant **forks the `game` pack**, because it
  bundles its judges with its moves — the lever is to **factor the pack** (`game-judges` / `game-moves`).
  **And the cost of a rule change, measured:** `bench_corners.py --check` builds "place on a corner,
  then slide" in **four data edits** (mark the corners; restrict `playable`; a `slide`; and the
  `ttt:legalMove` judge that answers *"where can I put my next token?"* by reusing `playable`), packs
  reused byte for byte — and surfaces the *design* consequences (four corners ÷ two players = a
  guaranteed draw; a slide always applies, so it never rests). Design: [`games.md`](notes/games.md)
  (the system-vs-library split, the "taking turns" waist, the corners count). Green: `bench_slide.py`,
  `bench_corners.py`; suite **139 passed**; the eight `--check` benches; `lr check` both apps.
  **Next if the axis matters:** split the `game` pack.

- **the bridge — a loaded model → the matcher's inputs, wired into `nl.py` — done (2026-12-29,
  uncommitted).** The shared matcher (`semantic.py`) is pure: it turns a sentence into shapes and knows
  nothing about where they come from. The **bridge** ([`nl_mapping.md`](notes/nl_mapping.md)) reads a
  **loaded model** and supplies the four inputs; every element's *read* side is a **shape** and its
  *write* side a **name** (a translation is a shape read as another shape), so the packs stay the
  grammar. Built: `mapping.py` — the **lexicon** (words + types), the **hub half** (a slot's surfaces
  include the labels of the roles bound to it, [`hubs.md`](notes/hubs.md) §6), the **shapes** (SHACL
  **and** the read patterns of judges / proposers / operations / translations, *split* one shape per
  predicate) and the **cues** (seeded from those predicates). **Wired into the runtime:** `nl.py` reads
  its words through the bridge and its **input surface** from the packs — a property shape flagged
  `lr:input true` is what a person may *state*, so `lr:InputGoal` is **retired** (and a question is the
  ask waist, not an `lr:about` node); the hub's word surfaces the slot. `test_mapping.py` (11),
  `test_nl.py` (4), and `bench_mapping.py --check` (the `requests` app as a loaded model: "who's
  winning" lands on the `wants` shape — precision@1 1.00, control 0.00). Green: suite **128 passed**;
  the four `--check` benches; `lr check` both apps. **Deferred:** the **names** map (a term that names a
  shape needs a declared definition edge, whose form is open, [`matching.md`](notes/matching.md) §7).
  **Next:** the **sweep** (drift audit first), per the Order; the remaining NL slices — ambiguity → ask,
  the router, the kind menu — come after.

- **matching, translations, the rule ladder, and the shared matcher — done (2026-12-29,
  uncommitted).** Three notes (added to the docs map) and their slices:
  [`matching.md`](notes/matching.md) — a **cost, not a distance**: the closed vocabulary, a type as a
  **coordinate**, the two collapses; and the probe extended (`bench_authoring.py`: the unknown-word
  rate, the **scored alignment** — a name lowers to a shape at cost 1 — the mixed-waist and rotated
  controls; repointed at two **shipping** packs, and an `is_domain` filter fix).
  [`translations.md`](notes/translations.md) — a `lr:Translation` is **judge-shaped** and read only in
  a **fallback overlay** when the tick stalls: a flat `lr:translations lr:depth` N, **recency** order,
  `lr:enabled`/`set_translations` to disable, never merged; the chain is the decision's explanation.
  Built: `translations.py`, `test_translations.py` (7), and the AOT probe
  `bench_translation_compile.py` (compile the composition → verify against the **seeded** chain →
  a mangled control caught). [`rule_ir.md`](notes/rule_ir.md) — SPARQL as a **notation for a rule**,
  tiered **F0–F4**; built `fragments.py`, `Engine.fragments()`, `lint_fragments`, and
  `bench_fragments.py --check` (the classifier plus the assessment: **20 of 23 shipped rules compose**;
  the 3 others are the aggregate **leaves** `tn:turns`, `gm:wins`, `gd:degree`). Finally, the matcher
  was **lifted out of the probe** into `engine/loopingrules/semantic.py` (+ `test_semantic.py`), shared
  by the runtime NL target and the authoring target. Green: suite **113 passed**, the three `--check`
  benches pass, `lr check` both apps. Design: the three notes above.

- **the m,n,k family + the ask waist — done (2026-12-29).** A real example **lowered onto inner
  packs** (the exercise for the lowering): **`turn`** (alternation, derived — no stored toggle),
  **`grid`** (cells and lines of *k* in a row), **`game`** (win/draw/threats; three competing moves:
  `win now` in the override bucket, `block` scored by the player's caution, `develop` a valued
  consideration on centrality) and **`requests`** (the request/answer waist). Two apps —
  `tic-tac-toe` and `four-in-a-row` — reuse all four packs **byte for byte** and add only their board
  and which cells are playable (`gm:playable`). Questions are `req:Request`s answered by a **winning
  action proposer** that **materialises the answer on the sheet** (durable — a judge is transient),
  then closed and announced by `requests`; the game's *wait* is a reader, not baked into the pack.
  Two things fell out: the example **exposed a real bug** (a consideration is scored with only
  `lr:params` bound, so a mover-caution consideration read some player's caution → nondeterminism;
  now a **lint**, `lint_consideration_params`), and the per-tick **explanation**
  (`lr run --explain`: the proposer's gloss, the judges that woke it, each consideration's
  contribution), recorded in the activity log so a decision is self-explaining. Green: `test_mnk.py`
  (12), `test_actions.py` (the lint + the explanation), suite **99 passed**; `lr check` passes both
  apps; deterministic over runs. Design: [`mnk.md`](notes/mnk.md), [`ask.md`](notes/ask.md).
  Commits: 2a4118c, 1a9d7e0, 9f6c787, 1c228b0.

- **algorithm judges — done (D59), the first slice of the second piece.** A judge may be **code**
  instead of a query: `lr:algorithm "file.py#name"` (in the `.ttl`'s folder) + `lr:reads` (the
  slice it may see) + `lr:derives` (the predicates it writes). The engine gives it the slice as a
  **set of triples** and takes back a **set of triples**; the facts join the **derived** layer and
  are kept current like a CONSTRUCT judge's (D33 read sets; declared `lr:derives` gives the order).
  **Not shape-checked** (the user's call: an algorithm may build through facts a shape would
  refuse) — the *effect* is bounded, not the content. Output must be well-formed: no blank nodes,
  and only declared predicates. **Approved per project, hash-pinned** (`trust.py`; exports carry no
  `.py`); `lr run`/`lr check --trust-code`, `Engine.trust_algorithms`. Green: `test_algorithms.py`
  (10), `bench_algorithms.py --check` (a 60-node chain's full closure in one evaluation; inert
  until approved; not shape-checked; deterministic); suite **84 passed**. The substrate stays
  deferred (Python reference now; our own safe DSL later — better than WASM for D9; see
  [`algorithm_tools.md`](notes/algorithm_tools.md) §9). **Next:** the **loop-breaker** (over the
  memory, D58) and algorithm **controllers** (a code-computed score — facts first).
- **memory — done (D58), first of the two pieces.** A ring of recent changes, materialized as
  triples in the view (off unless the model declares `lr:memory a lr:Memory ; lr:size 64`), so a
  judge, an action proposer or an operation can read *what just happened*. It is a projection of
  the journal tail — never in the sheet, never journaled, correct under undo and replay — with
  fixed reused slots, a cursor (`lr:memory lr:head`), `lr:seq`/`lr:index`/`lr:kind`
  (Added/Removed/Modified/Changed) and the changed triples restated by RDF reification (so a
  removed triple survives — the backup). `Engine._sync_memory` updates it incrementally and syncs
  the mirror; `store.Union` was flattened to any number of graphs. Green: `test_memory.py` (8),
  `bench_memory.py --check` (run identical off→on; ~3 ms/tick, flat in size); suite **74 passed**.
  Next: the **loop-breaker** (a recurrence of *state*) is its first reader — see the second piece.
- **the old path is gone — the action-proposer engine is the only engine (2026-12-29).** Removed:
  `controllers.py` (D34), `experts.py` (the router), the two-level `pick`/`choose` path, D33 controller
  reuse, `lr:steps`, `lr:requires`, and the UI/API/CLI controller surfaces. `Engine.step` now *is*
  `decide_actions` + the tool phase; a model with no action proposer does nothing. The **examples
  were retired**, not migrated — kept as a **high-level trace** in
  [`notes/example_traces.md`](notes/example_traces.md) to recreate after the circles/waists review;
  only `call-protocol` still ships (the new form). The **suite was rebuilt down** (66 tests, green);
  the tests that used the old path or a retired example (`test_api`, `test_d25/28/29/38/42`,
  `test_layers`, `test_nl`, `test_package`, `test_pyast`, …) are gone and want re-adding. **Next:**
  rebuild the tests against small inline models, and recreate the first examples on the new
  mechanism (in the traces' order).
- **action proposers & the miner — the [`domino.md`](notes/domino.md) direction; built and green,
  the engine's mechanism.** The settled model: **operations** are coarse **waypoints** (authored;
  assembled, then executed like a tool call); **judges** are the always-on facts (renamed from
  "derivation"); **action proposers** are small, self-scored moves that *compete* — highest
  **bucket** above its own **threshold**, best score within, `lr:Normal` / `lr:Override`. They are
  **mined** (an author approves), then the weights **tune**; the ground is the **vocabulary** alone,
  so the moves are discovered — **no LLM**, a composed **template library** (condition + change
  fragments). Learning is **hop-by-hop**: the episode is *state at a waypoint → the operation*.

  **Built (all `--check` green):** `actions.py` (load + score an `lr:ActionProposer`); the tick
  (`Engine.step` → `decide_actions`: activation by judge, buckets/thresholds; the shapes do not gate
  an action); `bench_actions`, `bench_miner` (mine a rule per operation from `train-trip`; held-out
  **1.00**, shuffled control 0.25), `bench_changes` (anti-unify real edit traces), `bench_fit` (the
  weights as `lr:value`/`lr:weight`; engine tick **0.95** vs 0.68/0.11), `bench_record` (one captured
  decision feeds the miner *and* the replay), `bench_assembly` (an operation is assembled, then run
  in the tool phase; **no operation-level fit**). The mechanism is first-class in the engine:
  `lr:ActionProposerVocab`, an authoring preview, a UI starter template, and a load-time template
  check. Suite green (**458 passed, 15 skipped**).

  **The migrations (order-of-work step 3), done:** (1) **call-protocol shipped** the migrated form —
  its soft driver was redundant (applicability decided), so it is gone; `bench_migrate` freezes the
  old form so the gate still compares old and new. (2) **folder-scan + big-folders** migrated in a
  bench — there the controller is *load-bearing*: a **judge** for the aggregate (a consideration
  can't `COUNT`), a **floor below zero** (D34 is a pure ranking), one **sum**. (3) **two-jobs**
  migrated in a bench (Phase 2): the soft score *returns* (a real tie between competing frames) and
  is made **data** — a per-requester priority a consideration reads; the explicit stop op is dropped.
  (4–6) the remaining *kinds*, one bench each: **architect**'s within-operation candidate rank
  (`lr:Controller`, D36) → a **valued consideration** (two levels collapse to one sum;
  `bench_migrate_rank`); **hello-channels**'s **`lr:steps`** → a **shared collect** reading the reply
  fact (no new atom; `bench_migrate_steps`); the tutorial's **guard** (`lr:requires`) → a **hard
  consideration** (its label the residue; `bench_migrate_guard`).
  **The rename derivation → judge** is done everywhere (the *output* word `derived` stays), and the
  **proposer net (D35–D37) is retired**: `proposers.py`, `proposer_code.py`, `Engine.decide`,
  `lr:Proposer`, the `rubik-show`/`rubik-solver` examples and `test_d35/36/37` are gone — an operation's
  moves are action proposers, and the engine's only tool is a `lr:ShellCall`. ([`adr/README.md`](adr/README.md).)
  Rule throughout: a migration removes only what it *proves* redundant; the rest is example by example.

  **Next moves (pick one):** (1) the **ask** — elicit the atom the machine must not invent
  (`grounding.md` §2); (2) **marker invention** — mine the residual, classify its shape, emit a
  bundle; (3) the rest of the old path — the *kinds* are migrated (4–6 above, so we need not port every
  example); the remaining **controller**, **`lr:steps`** and **guard** uses wait, example by example.
  Falsifiers live in the benches and in `domino.md`; the full per-slice results
  are in [`domino.md`](notes/domino.md).
- **the map, the judges, and the reuse ledger — steps 1–3 built, green** ([`reuse.md`](notes/reuse.md)).
  The design that maximizes reuse: the sheet's state space is a **map** (states + rules); a request is a
  **goal-condition**; the system **navigates** by **judges** (structured deltas on waists) and
  **controllers** (policies over deltas — *separate*: `m + n`, not `m × n`); the **closure rule** keeps
  it additive (a recurring cross-waist interaction becomes a **coordinate**); **patterns are macros**
  (cached paths). Contrast: **support, not bridges** — CYC imported microtheories (pairwise); we match
  rules against the sheet (local, bounded by read sets). **To measure:** the **reuse ledger** (the six
  joints) and **fork height** on the corpus — and whether today's controllers **embed** their judges
  (they do: the scoring reads operations, not deltas). **Built, in order:** (1) a **judge** as a
  *separate* judge — a structured **delta** on a waist; (2) a **controller over deltas** — score
  operation applications by the delta frames; (3) a **goal as a bundle of judges** — all three, green
  (see the result below); (4) the **closure rule** as a lint (a recurring cross-waist dependency ⇒ a new
  coordinate) — **next**. Falsifier: a definition that depends on the *context*, not the waist, or the
  closure rule not firing — the bet decays to `m × n`.

  **Result (2026-12-28) — steps 1–3, green.** `engine/benchmarks/bench_judge.py --check`, on the **real**
  substrate (`bench_effects_accrual`: real `loans.py` via `pyast`, the real definition). Reading:
  - **a judge is a `lr:Judge`** (not an operation — a controller can't confuse a judgement with a
    move), writing a **structured delta**: `?f effx:delta ?d . ?d effx:on effx:basis ; effx:target 360 ;
    effx:got 365`;
  - **a reader reads the delta with no comparison in it** — today's fix (`bench_frame_growth`'s ACTBACK)
    still carries `FILTER(?e != ?e2)`; the delta reader does not;
  - **the delta *is* the action's parameters** (365 → 360; the rounding delta → an unwrap);
  - **the ledger, on the reader:** grow the judge set (a 3rd coordinate) — a **bundle** reader
    (`?d effx:on ?coord`) is **byte-identical**; an **enumerating** reader is **+1 per coordinate** — the
    `m+n` vs `m×n` mechanism, measured;
  - **a goal is a bundle of judges**: conforms iff the delta bundle is empty;
  - **a controller over the deltas** (`effx:preferAddressingTheDelta`, an `lr:OperationController`) reads
    the bundle and scores a fix that *addresses* an open delta 1, a report 0 — and **composes with a new
    judge untouched** (+1 judge + a join; the enumerating controller is edited);
  - **judges over judges are already the DAG case of D38** (a *stack*, or "hidden layers"): a
    summary over the delta layer runs in order; a *cycle* is refused (no fixpoint). The *projection* could
    be a judge too — then the stack is facts → coordinate → delta.

  **Open (out of this slice):** a controller — and a judge — **cannot read the model's own triples
  about an operation**: a fact whose subject is `a lr:Operation` is folded into the *model*, not the view.
  So the pack's **thin join** (`waists.md` §14: the operation↔coordinate mapping) has no home a controller
  can read, unless it is keyed on the *coordinate* (`effx:basis effx:addressedBy effx:fixBasis`, which
  stays knowledge) or the engine exposes the model to controllers. Also: the **meter** (the six joints on
  the corpus); the real `accrual-check` split (make `chk:compare` a judge/delta, its reporter a controller).
- **purchase's bridge** — a judge placing the chosen quote's `buy:total` on the request, so
  `hub:budget` gets a second real binder and the hub pays rent (the "road must have the same shape"
  wall).
- **D57 — done.** `readsets.py` resolves the **bounded universe** at load (`reads(query, universe)`,
  knowledge as the universe): bounds by class membership, binding, **chaining** (a role through a
  use) and **finite paths**; `ar:select`/`hub:overBudget` and the recipe interpreter read their small
  sets, the lint names an unbounded dynamic name, `test_reuse` and the suite are green.
  ([`readsets.md`](notes/readsets.md) §10, D57 **implemented**). Residual: a judge-written
  binding is out of scope (the universe is knowledge). Next: the **shape surface** (below) is now
  unblocked — but keep scaling it in **shape** terms first
  ([`shape_surface.md`](notes/shape_surface.md)): **the shape-transfer probe** (done) showed the
  shape is the unit; the library bundle is the next thing to price.
- **patterns as bundles** — a few architecture patterns (event-driven, hexagonal, …) as a
  `rev:Lens` + a `cr:RecipeUse`-like role binding, so a review both *reports* and can *apply* one.
- **the rule-aware lexicon** — `nl.py` follows the hub binding, so a hub word surfaces a slot in
  every domain; plus a double-binding lint.
- **the marker MVP, next step** — the ladder is **built and green**
  (`bench_flat_coding.py` → `bench_scoped_coding.py` → `bench_staged_coding.py` →
  `bench_learned_markers.py`, each with `--check`). Next: run **rung 4 against the real engine's
  candidates** (rungs 1–3 drive the engine; rung 4's episodes are synthetic), then build the
  **inventing-new-markers** experiment. ([`mvp_code_markers.md`](notes/mvp_code_markers.md) §11–14)
- **the effects map, after the probe** — the wide-deep probe is **built and green**
  (`bench_effects_wide.py --check`, six axes). Result: composition is linear (A); the state space
  closes under interference but not under free composition (B/E); the flow's read set is bounded —
  *but a role-binding rule reads `ALL`* (C → the **engine** track, D57/RETE); and axis D (the
  preliminary vocabulary delta) came back **k·m** — the hub's *rule* does not cross shapes. The
  probe picked the track: **the vocabulary delta** (below), then the engine.
  ([`effects_scaling.md`](notes/effects_scaling.md) §7, [`algorithm_tools.md`](notes/algorithm_tools.md))
- **the roles → a scope primitive (§1.15, Open 17)** — a marker's gate is duplicated into every
  operation it activates (rung 3 gates all four). Declare a **scope** once (the marker, its operand
  class, the operations it activates) and let the support gate *and* the scorer **reference** it. The
  lint: *the same gate repeated in N operations ⇒ declare a scope*.
- **the vocabulary delta** — the instrument is **built and green**
  (`bench_vocabulary_delta.py --check`). Reading: a **second goal** over the same code is **k+m** (the
  `py:`/`math:` vocabulary is reused); a **second domain** is its own vocabulary (the delta). Combined
  with the effect probe's axis D (the *rule* does not cross shapes), the next questions are the
  **shape** as the shared unit
  (a hub role *and* its join shape, [`hubs.md`](notes/hubs.md) §7) and the **engine** (C's `ALL`).
  ([`vocabulary_delta.md`](notes/vocabulary_delta.md) §10)
- **the shape-transfer probe — done, and it holds.** `bench_effects_wide.py` axis **D2** (green):
  a **shape-bound** rule (a `link` role) is **`k + m`** — it fires in domains of *differing topology*
  with a binding alone, and needs an **adapter** only where the graph's shape differs; the *word-bound*
  hub is `k · m`. So the **shape surface's** hypothesis holds
  ([`shape_surface.md`](notes/shape_surface.md) §7) — but it stays **deferred** until **D57 in the
  loop** (the shape-bound rule reads `ALL` today) and the library scaling confirm. Next: **D57's
  slice** (below).
- **a goal at scale (the paired-twin next slice)** — the funnel's AST-kind coverage is **closed**
  and generic checks **transfer** (`bench_paired_twin.py`); the open question is a **goal**
  (architecture / layering) over a real repository set, whose residual needs **per-repo knowledge**.
  Build it on a `pyfacts` tool (not yet written, [`code_manipulation.md`](notes/code_manipulation.md)
  step 1) and see whether the **shape** — how a repo names its layers — is shareable: the `k+m` vs
  `k·m` wall, on real repos. ([`expert_cooperation.md`](notes/expert_cooperation.md) §8)
- **define/discover the waists — done.** `bench_waists.py --check` (green) runs §8's two steps: the
  **inventory** (the `math:` ops, the `effx:` dimensions, the hub/recipe roles — each with
  *denotation / universe (D57) / algebra* and the goal that selects it) and the **business-shape
  corpus** (accrual / bracket / tiered / pro-rata / table) over the same two funnels (conformance +
  effects). Reading: the **scalar facets are additive**; the corpus's two **forks** — the **fold**
  (`math:sum`) and the **piecewise** (`math:Cond`) — were **funnel** extensions, not facet families,
  and both are **built** (`pyast` → model → `sympy_eq`, with tests); and **time** is **refused**
  (`chk:refuseInterval`: a definition reading a *period* gets `chk:Unchecked`) — the honest read, one
  consumer. So the corpus is additive over every shape; **table** (a lookup leaf) awaits a second
  consumer. ([`waists.md`](notes/waists.md) §10–13)
- **the knowledge-cost / frame-growth experiment — steps 1–3 built, green.** `engine/benchmarks/bench_frame_growth.py
  --check` measures the objective of [`policy_engine.md`](notes/policy_engine.md) §1.17. Findings: the
  **fixed ledger** (coordinates *and* the value-language writers + funnel stages + act-back ops) shows
  the corpus grew the **funnel / value-language**, not the coordinates; the **growth curve** is
  **steep over the base *kinds*, then flat** — every *composition* reuses, *including* a **nested
  fold** once `pyast` emits a fold as a **statement** (`total = Σ term`, so the model's name-resolution
  composes it; a tool fix, no new kind); and a **semantic contrast** (two frames disagreeing) forces a
  *relational* coordinate (`effx:differs`), *derived* — chosen for the backward direction. The
  **act-back (highering)** is measured: an op turns a finding into a change-request (node + line), and
  applying it closes the loop. **Step 2** (a second, structurally different finding — a stray `round`):
  the basis op does **not** carry the rounding finding, so the act-back is **one op per *coordinate***
  (the lens's way back), but keyed on the *coordinate*, not the shape — the one rounding op covers
  plain / nested / scaled shapes, so the highering grows with the coordinates (`k`), not the shapes
  (`k·m`). **Step 3** — the **goal matrix + the corpus** (`engine/benchmarks/bench_knowledge_cost.py
  --check`): a goal *is* a model, so the cost is read off the real files. 6 goals in 3 families;
  extending a base reuses its operations **unchanged** and adds **+1** op (M+N); a new base costs
  **+8 / +6 / +27**; the three bases share **0** operations. The **whole corpus** (`examples/`): 177 op
  instances, 155 distinct — **18 duplicated** across 11 byte-identical copy groups (the shared layers),
  with only **5** `lr:extends` — so cross-app reuse is **copy-paste, M×N**. **And it is *contingent*:**
  a linked layer loads identically, so the copy comes from `add_layer` (install writes bytes) and
  authoring, not the core. The move is to **reference/pin the shared pack** (with the front-sharing
  lens step) and re-measure. ([`waists.md`](notes/waists.md) §14–15)
- **the circles, the bootstrap, and the shortcuts** — design discussion recorded, first probes green
  ([`waists.md`](notes/waists.md) §16). `bench_bootstrap.py --check` (needs `nltk` + WordNet data, the
  new `bootstrap` extra): an existing library bootstraps the **circles** (the is-a hierarchy — 82 115
  nouns; **categories peak at depth 7** = the *basic level*, sweet band 6–9) and the **axes** (1 834
  antonym pairs) — but **not placements** (`truck`→`big` needs embeddings/ConceptNet). Correction the
  probe makes: the **sweet spot is where *categories* proliferate, not where reach is highest** (reach is
  monotone — the root reaches everything). `bench_rule_shapes.py --check`: the real rules form a **chain
  with a populated middle** (paths, not shortcuts; conformance depth 9). Next: the **placement** half
  (embeddings/ConceptNet), the **structure** of a bootstrapped waist (values + merge law), and the
  **expandable ratio** (which shortcuts expand into paths).
- **the bootstrap seed + the first domain pack** — `bootstrap/circles.ttl` is the base (`make.py` is a
  one-time bridge from the UK national curriculum, OGL; `--keep` picks the seed): **29 nodes** —
  Computing, Mathematics, and the two Design and technology *doing* strands (problem framing;
  evaluative and critiquing). The **first domain pack is bugfixing** (`bench_bugfix.py --check`, green),
  not code smells (which linters already do): the pack **localizes against a specification, decides a
  fix by *meaning*, applies it, and verifies** — **+2 ops** on the shared base, hung on the circles
  ([`waists.md`](notes/waists.md) §16). Next: make it a real **layer** (`examples/…/layers/bugfix/`,
  the packaging step), and author the next domain pack.

## Open points

**Policy engine / markers ([`policy_engine.md`](notes/policy_engine.md), [`mvp_code_markers.md`](notes/mvp_code_markers.md))**
- **The design hub is [`policy_engine.md`](notes/policy_engine.md)** (§1.1–1.19, P1–P14, Open 1–22):
  **§1.19** records the one discipline the tournament/projection discussion needs — **a judge (a
  projection) never competes; only a *move* does** — and that we deliberately build **no** freshness
  machinery (no fresh/stale/deferred, no scheduler). The observer rule is a **test**: a run with and
  without a UI is **byte-identical** (the engine reads; it must not cause). The hub also covers
  leaves & combiners, growth by lift-to-name, *time as a pack*, the Utility AI companion (§1.7), the
  marker sections (§1.9–1.11), HRL lesson (§1.10), sensing (§1.12), the **effects** layer (§1.13), a
  marker as a partial *decision* (§1.14), the **roles of a decision** (§1.15), the **language
  boundary** (§1.16), the **knowledge-cost objective** (§1.17: volume vs difficulty, the waist graph,
  fork height) and **where the policy lives** (§1.18: on the *lossy* steps, either direction — agency
  is *not* backward-only; a forward classification is a choice too). Open 19–22: the
  diagnostic-completeness lint, the knowledge-cost experiment, the round-trip lint and the
  **subshape-fit** feature (graded matching = *scoring, not gating*). The **marker MVP**
  ([`mvp_code_markers.md`](notes/mvp_code_markers.md)) is **built through all four rungs** (§11–14):
  *scoping* buys **calibration**, *staging* buys **tractability**, *mining contrasts* learns the operand
  from ~2 decisions; conclusion + caveats in §14. `P1`–`P14` are still *provisional*.
- **the marker MVP, next:** rung 4 against the **real** candidates; then **marker invention**.
- **inventing new markers** (growth, `policy_engine.md` §1.3) — designed, not built: **mine the
  residual** (the contrasts the current scopes can't explain), **classify its shape** (a *step* ⇒ a
  marker/gate; a *smooth* ⇒ a consideration/curve), emit the **bundle** (predicate + readers +
  termination), price the **rent**, grow or retire. Heuristics: residual-compression (MDL),
  bottleneck/betweenness (subgoals). Keep the falsifier: no spurious invention.
- **outcome-driven discovery** — deferred: the HRL "unsolved core" (`policy_engine.md` §1.10).
- **the engine's open points:** soft-algebra operators (Open 4), canonical form (Open 1), the marker
  vocabulary/arity (Open 15), the objective with calibration (Open 13), the search (Open 5), mapping to
  today's mechanisms (Open 6).
- **why imitation is cheap** — the amortization argument, [`imitation_sample_efficiency.md`](notes/imitation_sample_efficiency.md).

**Language / orchestration**
- **repeat/until + the loop-breaker** (a state recurrence, not op-repeat;
  [`orchestration.md`](notes/orchestration.md) §5) — the last piece of the recipe program.
- **vocabulary review, still open:** item 1 — a `cr:Occasion` kind and the lint for an operation
  with **no prerequisite**; item 3 — re-search invalidation, generalized out of the project; plus
  the smaller **rest**/**withdraw** generalization.
- **negotiation (Phase 2)** — probed once (`examples/two-jobs`), not solved: a per-requester/per-agent
  weight and cross-operation arbitration. `intent.md` (below) is the answer in progress.
- **a recipe tie-break** for a select that ties (the engine merges tied solutions; `train:chosen maxCount 1`
  then fails at Adopt).
- **the shape surface** — designed, **deferred** ([`shape_surface.md`](notes/shape_surface.md)): a
  shapes-first authoring surface (shape + rule + binding) that unifies the **hub roles**, the
  `cr:RecipeUse`, and the **NL slot** layer (`nl.py`) into one *resolve-late, bound-the-universe*
  move, and makes **D57 intrinsic**. Build only if **the shape-transfer probe** (above) holds. Paths
  are sugar over roles; finite paths must enter D57's read set. **A second probe is now built
  (`engine/benchmarks/bench_shape_language.py --check`, green):** on **one vocabulary** (a single
  node kind, `a vocab:Vocabulary`, so no "class vocabulary" beside a "token vocabulary"; one
  relation, `vocab:refines`, compiled to **position-determined** entailment judges that stay
  *constant-predicate* → D57-bounded), a small fixed **edit alphabet** (`swap` cost 0/exact,
  `collapse` cost 1/lossy, `interpose` cost 1/invented) — the "translation language" — decides the
  `hub:overBudget` wall: a **closure over the declarations** finds the adaptation and its cost (the
  edit distance — *what we found*, not a proven minimum), and the **engine** confirms it on a sample
  graph (a *path*, never a synthesized composite). Controls: an unreachable domain refuses; an
  **arrangement trap** fools the coarse closure but not the sample. A **stress probe**
  (`engine/benchmarks/bench_shape_stress.py --check`, green) follows: the closure and the engine
  **agree 2/3** (the divergence is *exactly* the off-axis class), the compile is **2N judges** and
  roughly linear (D57-bounded), the **ordered** derive reaches *any* chain (at load **and** in the
  search, now that the search's derive is incremental), and a `refines` **cycle** is refused at load
  (D38).

**Intent as data ([`intent.md`](notes/intent.md) §8, freshest direction)**
- First slice: `lp:Want` + one per-source scorer + the floor controller; re-express
  `req:pendingFirst` as a rule writing a want per pending frame; keep the *choices* unchanged;
  assert the **base stays domain-blind**. Then a derived-want rule (two jobs, one machine).

**Falsification (longest-standing)**
- **the human falsification** — the user drives manual sessions on `train-trip`; the analysis
  reconstructs each decision's context from the journal and looks for a context-keyed signal. Run it
  **natural**, record the ask/answer as well as the choice, classify each skip (ranking label /
  coverage gap / direct edit). The synthetic recovery (D51) and the `--replay` dry run (D52) are
  done. ([`agent_net.md`](notes/agent_net.md) §13, [`grounding.md`](notes/grounding.md))

**Vocabulary instrument / acquisition**
- **the vocabulary map** — one model graph (terms × definitions) yielding coverage, liveness, loops,
  counterparts, synonyms; the acceptance criteria for rule acquisition (`slm.md` §2–3). First slice:
  the **coverage check** on `architect`/`review`. ([`vocabulary.md`](notes/vocabulary.md))
- **the model's control flow** — writes enabling reads = a guarded Petri net; SCCs / dead rules /
  sinks, then bounded reachability from a seed. ([`vocabulary.md`](notes/vocabulary.md) §6)
- **the lexicon flywheel, step 2** — a learner aligning spans to terms, emitting candidate
  `skos:altLabel` lines + a check report, **unapplied**; per-pack `lexicon.ttl`.
  ([`vocabulary_learning.md`](notes/vocabulary_learning.md))
- **the paired twin** — a **first slice is built** (`bench_paired_twin.py`, `--check`). Over the
  venv's `site-packages` (**3979 modules, 64 packages**) the twin is **fair** (T1 == T2 on every
  check), generic checks **transfer** (~24 of 64 packages -- not bespoke), and the funnel's AST-kind
  coverage is **closed and dense** (101 kinds, residual → 0, a **2-kind** tail). Next: a **goal** at
  scale (architecture/layering) — expected **bespoke per repo** unless the *shape* is shared.
  ([`expert_cooperation.md`](notes/expert_cooperation.md) §8)

**Experts ([`experts.md`](notes/experts.md) §7)**
- the coverage lint (via `readsets.py`); the manifest vocabulary (capability/cost/risk/scope); a
  reflex-floor member per pool; learning the trust; cross-pool coupling; the UI showing the route;
  **the router memory is session-only** (reconstruct momentum from the journal).

**UI / apps**
- blank cells with grey hints; readable names (the trip is a `gen:` name); authoring checks (refuse
  unknown `lr:`/`sh:` terms and malformed shapes; warn about unbound variables).
- a **genuinely differently-shaped** app (a message deliverable; a non-ordinal choice; an iteration)
  or a two-agent competition — `purchase` confirms transfer but is the same shape as train's.
- filtering applications in the backend (~1.8 ms each, ~1 s at 600); a "start empty" page; tutorial
  lessons that write a model; export chosen definitions as a pack; `.lr.zip` doesn't carry scripts
  and trust should pin a project tool's hash before it does; `lr serve .` shows a blank project name;
  retake `guide/assets/ui.png` and the README screenshots.
- the **book** (`book/`) — the guided tour (mkdocs Material): the matrix, F1–F3, and a *how a decision
  is made* chapter; **publish** with a push + Pages (`.github/workflows/book.yml`); regenerate the
  audit with `python book/generate.py`.

**Engine / misc**
- **a toolchain bug (marked 2026-12-31) — do not swap a machine mid-datum.** Our `math:` tools are two machines over **one place** with **different behaviour**: `math_eval` (the runner) computes `math:add` / `math:div` as float, `sympy_eq` (the prover) as exact — so `0.1 + 0.2 = 0.3` is false to one and true to the other, and `bench_printer` swaps them mid-chain (it proves exact, runs float). The engine provides **no** meaning — a shape means what a *beholder* makes of it (a diamond to a geologist and a jeweller) — so this is **not** a semantics to canonicalise: the fix is a **composer's rule** at the **pack / probe** level — name the elements distinctly (`math:floatDiv`) and make the printer prove with the machine it runs. `bench_coordinate.py` shows the crack; `test_coordinate.py` pins it.
- the **MCP server** (D25): tools post to `lr:in`, read `lr:out`, run; direct edits per project still
  to build.
- **SHACL's cost** — a native checker for the local subset `split_shapes` already identifies; pySHACL
  stays the reference. A candidate, not the focus.
- query time limits for shared models (D18); `lr:extends` **version pinning** (D28 lets packs extend
  packs; installing/disabling a layer is the real gap); loop detection as a warning (D8);
  forbidding variable predicates in
  `lr:where`/guards; a non-cube example; **rubik**: re-map the cube onto a **3d-geometry waist** (a
  geometric coordinate) rather than the facelet encoding (noted 2026-12-28); named graphs (full SPOG)
  and learned controllers — later.
- the CLI isn't covered by tests.

## Working agreements with the user

- **Commits and PRs list only the user as author: no Claude co-author or attribution lines.**
  Overrides any default.
- **Discuss before building big things** — short design discussions with a recommendation, then
  build.
- **Prefer conventions over engine features**: if something can live in the model, it should (D16).
- **Models and controllers are pure data**: no user code; sharing stays safe (D9).
- **Light theme by default** (dark is a toggle); keep screenshots current.
