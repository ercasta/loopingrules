# The assembler: a machine about machines

> **Design note** — discussion, not a decision. **Built**: the probe slices
> (`bench_assemble` / `bench_derive` / `bench_bind` / `bench_prompt`, all green) **and the fold** — the
> assembler as a tool and a CLI verb (`engine/loopingrules/assemble.py`, `lr assemble`; `test_assemble.py`)
> — **and shipped as a pack** (`examples/assembly`: the **generic** assembler — the example check, the
> debug, the voice mechanism; **transparent to tools**, so the board's `gen_board` stays in `grid` — with
> the game's words and landings split out into the **domain** pack `examples/game-assembly`, the same
> boundary as `gen_board`; `lr assemble` reads the landings from the project *and its installed packs*;
> `bench_assembly_pack.py`, green), so an app **references** both packs and ships only a description —
> **and the check**: a description carries **examples** (`asm:given` / `asm:expects`), the assembler
> runs the assembled machine on them (a scratch copy, never the project) and reports;
> `bench_assemble_examples.py`, green — which is also the **objective** a variation search scores
> against (§6) — **and its inventory**: the packs' signatures read as a greedy, monotone **fit**
> (`bench_assemble_inventory.py`, green) — **and a diagnostic judge machine**: judges that observe the
> assembled machine's work on the sheet and derive, *backwards*, what went wrong (`bench_assemble_diagnose.py`,
> green; the diagnosis must **name** its coordinate — a dynamic predicate reads ALL and is refused,
> D38 — which is what lets the assembler **land** one judge pair per declared coordinate, as a tool,
> §10) — **and the glue**: a **reading** over the fixed **edit alphabet** (`asm:swap` / `asm:collapse` /
> `asm:interpose`), found by a bounded closure and confirmed by a **sample** (`assemble.glue` /
> `edits_of`; `bench_assemble_glue.py`, green) — **and adapt**: a reading's **home** — **local**, or **lifted**
> to a shared **readings pack** (the **ask** when none is installed) (`assemble.adapt` / `consumers` /
> `readings_pack`; `bench_assemble_adapt.py`, green) — **and configure**: the machine's **configuration
> surface**, the `lr:configures` values with their `lr:default`s, the ask when none is supplied
> (`assemble.config_of`; `bench_assemble_configure.py`, green).
> **And the landings are data-only**: the rule a landing needs is a **fixed piece in the pack**
> (`examples/game-assembly/machine.ttl`), and the landings write only **values** (`asm:falls`), so an
> assembled machine adds **no definition** — the model is unchanged, and assembly is a journaled *state*
> write (§8).
> **The mid-run activation is built** (`bench_midrun.py`: a judge diagnoses → an override move fires →
> a **journaled state write** commits). Written
> 2026-12-31, out of
> the conversation on assembling and configuring machines. It is the **spine** that connects
> [`assembly.md`](assembly.md) (the tower; the builder, §8), [`conflict.md`](conflict.md) (the choice's
> home: engineer or tune), [`ask.md`](ask.md) / [`orchestration.md`](orchestration.md) (a goal as a
> request), [`nl_mapping.md`](nl_mapping.md) / [`pack_authoring.md`](pack_authoring.md) (sentence → shape →
> triples), [`domino.md`](domino.md) (judges, action proposers, operations, the override bucket),
> [`interpretations.md`](interpretations.md) (readings; the commit point) and
> [`judges.md`](judges.md) (views vs acquisitions).

## 1. The frame: one noun and one dial

We kept adding nouns — goal, plan, contingency, strategy, prior — and they are not nouns. The picture is
small:

- **a machine** — parts (packs) plus judges plus moves, run by the tick;
- **the four homes** — *assemble · configure · score · ask* ([`conflict.md`](conflict.md) §7).

**Everything else is a name over judges.** A name is a **view** (a judge) when it can be recomputed, or an
**acquisition** (facts) when it must persist or be answered, and it is nothing new either way. A *goal* is
the clearest case: [`domino.md`](domino.md) already says *nothing declares a goal* — "the goal" is a
structure we lay over the trace afterwards, and **stopping is a threshold, not a condition met**. When a
goal must survive or be answered it is a **request** ([`ask.md`](ask.md)) — data, still not a primitive.

And a name is **free as a view, paid as an acquisition**: the moment it must be persisted, shared or
answered it becomes facts, and facts earn their place only by a **second consumer** (the rent rule,
[`waists.md`](waists.md) §14, [`patterns.md`](patterns.md) §6).

## 2. The assembler is a role, not a primitive

"Judge", "action proposer", "operation" and "translation" are **roles**; there are many of each, and the
engine dispatches on the class that names the role. **"Assembler" is a role too, and a specific assembler
is a pack that implements it.** It is special in exactly one way: it is the role that **reads other packs'
signatures and lands their pieces** — a **machine about machines** ([`assembly.md`](assembly.md) §6, §8).

Three things follow, and they are the whole of "no magic":

- **It is built from the same parts.** The assembler's own judges say *"this requirement is unmet"*,
  *"this provider matches"*; its own proposers say *"land this piece"*, *"glue here"*. So it is a machine,
  and it is subject to the machine rules — it can be versioned, pinned, trusted, checked, **replaced** and
  **repaired** like any pack. A different assembly strategy (a table, a lookup, a search) is a **different
  pack with the same role**; a machine can be a table, rules, or a tool (§5 of the parent note).
- **There is no assembly "mode".** Whether assembly happens at the start or mid-run is only *whether some
  judge, proposer or operation reaches for the pack*. So there is no switch to design; the **frequency** of
  runtime assembly is the empirical falsifier (§11), not a setting.
- **Its signature is reflexive.** What it **requires** is the vocabulary of the *parts*; what it **provides**
  is the vocabulary of the *assembled machine*. So the assembler's requires-side **is** the parts index.

**Folded (2026-12-31).** The assembler ships as a **tool** — `engine/loopingrules/assemble.py`
(`assemble`, `landings_of`, `assemble_project`) — and a **CLI verb**, `lr assemble <project>`: a project
ships `assemble.ttl` (the description *and* its landings), the verb runs them and writes `assembled.ttl`,
and a **silent** landing (one that found no requirement) is the **ask** — reported, and nothing written.
No class and no load-time pass: the engine's run is unchanged; the assembler produces rules, and the tick
runs them. (`landings_of` needs no marker, because the assembly file *is* the landing set.) The
**signature** is real too — `lr:provides` / `lr:requires` / `lr:configures` on `lr:Package`, with a
**fit/rent** lint (`lint_signature`): a *requires* nobody provides is an unanswerable request, a
*provides* nobody requires has **no rent**.

## 3. The six steps

The assembler's job, once, is a small pipeline (it is [`assembly.md`](assembly.md) §3 and §8 made
explicit):

1. **Inventory** — read the pack signatures (what each part provides and requires) and find the **unmet
   requirements**. Resolution is **monotone** (a newer provider only adds names, never redefines one), so
   this is a greedy pick, not a backtracking solve ([`pack_authoring.md`](pack_authoring.md) §3).
2. **Land** — for each requirement, **land a piece**: match the requirement (a shape) against the
   providers, and emit the machinery for it. This is where the composition law must become **data**
   (today it is code in `taxonomy.py` / `boolean.py` / `compile.py` — [`assembly.md`](assembly.md) §8).
3. **Glue** — where the provider and the requirement are stated in **different shapes**, insert a
   **reading** whose cost is the **edit distance** in the fixed edit alphabet — *swap* (exact),
   *collapse* (lossy), *interpose* (invented), over one vocabulary
   ([`bench_shape_language.py`](../../engine/benchmarks/bench_shape_language.py), D61). A cost-0 glue is a
   **role binding** — the degenerate case ([`interpretations.md`](interpretations.md) §2). **Done**
   (`assemble.glue` / `edits_of`; `bench_assemble_glue.py`, green): the alphabet is **data**
   (`asm:swap` / `asm:collapse` / `asm:interpose` with `asm:cost` / `asm:fidelity`; a `vocab:refines` edge
   is a swap, an `lr:Translation` tagged `asm:edit` a collapse/interpose), a **bounded shortest-path
   search** finds the **cheapest** reading — ordered by `(cost, fidelity)`, so an exact swap beats a lossy
   collapse **whatever the declaration order** — and the **sample check** confirms it: the search *orders*,
   the sample *decides* (the arrangement trap is refused). A reading **past the ask threshold**
   (`asm:askThreshold`, data) is the **ask**, never a silent lossy glue (§6). The reading is **data**: it
   names declared pieces (`lr assemble` turns on the fallback, `lr:translations lr:depth N`, and defines
   nothing).
4. **Adapt** — when a reading is not enough, lift the glue into an **adapter machine**: a shared readings
   pack both sides name. The trigger is a rule, not a feeling — a reading is **directional** (the requiring
   pack names the coordinate it requires), so an adapter is needed only when **neither side may name the
   other**, or when a **second consumer** needs the same projection (the rent rule again). **Done**
   (`assemble.adapt` / `consumers` / `readings_pack`; `bench_assemble_adapt.py`, green): the reading is
   **local** by default (the requiring pack names the pack holding the material), and is **lifted** only
   by the two triggers — **siblings** (neither side requires the other) or a **second consumer** (rent).
   An installed **readings pack** (a `lr:library true` pack that *provides* the coordinate) is the home;
   failing one, the honest outcome is the **ask** — never a guessed pack. The decision reads the
   signature and writes nothing (a reading pack nobody requires is the description-length trap).
   **Done (2026-12-31):** the closure returns the **cheapest** reading (a bounded shortest-path search,
   §3.3), and a reading **past the ask threshold** is the **ask** — so "first complete path, not the
   cheapest" is closed. **Remaining:** the *prior* (§7) — recall instead of always searching.
5. **Check** — the **connections** (§6).
6. **Configure** — emit the machine **and its configuration surface**: the values the assembled machines
   introduced (`gm:caution`, `gm:likes`, `gd:degree`, thresholds), with defaults. This is how assembly
   delivers "prefer engineering to tuning": it **names** the few run-time preferences as values, so the
   run stays mostly silent ([`conflict.md`](conflict.md)). **Done** (`assemble.config_of`;
   `bench_assemble_configure.py`, green): the packs declare the values they introduce (`lr:configures`)
   and their defaults (`lr:default`), `lr assemble` writes the surface as **data**, and a configured value
   with **no** default is the **ask** — never a guessed default.

## 4. The intermediate: a description

The pipeline is **prompt → description → machine**, and the middle is the thing to build first.

A **description** is a machine's **requirements, filled in** — a graph that conforms to the machine's
description **shape**. It is *not* yet a machine: it names the board, the players, the move rule and the
win condition, but nothing runs from it until the assembler lands the pieces. The shape is the schema —
[`assembly.md`](assembly.md) §3 sketches the `game:GameDescription`:

```turtle
game:A_GameDescription a sh:NodeShape ;
  sh:property [ sh:path game:board ; sh:minCount 1 ] ;
  sh:property [ sh:path game:move  ; sh:minCount 1 ] ;   # ... one per requirement
```

and a concrete description is a node conforming to it (`ttt:game a game:GameDescription ; game:board […]`).

**Both halves already exist, and nothing joins them.** On the input side, the NL bridge marks what a person
may *state* — a property shape flagged `lr:input true` ([`nl_mapping.md`](nl_mapping.md)) — so a sentence
lands as triples conforming to a shape, i.e. **as a description**. On the run side, the engine loads and
runs a machine. The gap is that **a description has no consumer**: nothing lands it into a machine. That
seam is where the implementation starts (§10).

## 5. The glue and the adapter

Two sentences, because [`assembly.md`](assembly.md) §7 and [`interpretations.md`](interpretations.md) hold
the detail. **Connectable is not meaningful**: two machines that share a predicate and *mean* different
things by it connect and run and produce nonsense. So the glue is a **lift** (a coordinate added as data),
never a **bridge** (an adapter in code); and the substrate is **uniform** (any two are connectable) **and
open** (a very different one is *meetable*, by adding a coordinate) — which is what buys flexibility
without a giant model, at the price of **authoring the parts**.

## 6. The check: do the connections work?

"Checking the connections" is **two tiers**, and the cheap one is not enough:

- **form** — the glue exists, sits in the safe composable fragment (F0–F2, [`rule_ir.md`](rule_ir.md)),
  keeps the read sets bounded (D57) and the net bounded (finite reachability, [`assembly.md`](assembly.md)
  Open 6);
- **meaning** — the connection **preserves the coordinate**, checked the way the shape probe checks it:
  **apply the glue to a sample** (the coarse search fools you, the sample does not), and hold the cost
  under the ask threshold ([`matching.md`](matching.md) §5). **Built:** the glue is the **cheapest**
  reading and a reading past `asm:askThreshold` is the **ask** (`assemble.glue` / `threshold`), and the
  sample is the description's **examples** (`assemble.check_examples`).

A connection that connects but lies is the confident-wrong: it is **refused or asked, never silently
merged**. The check is itself a small machine (or a tool) over the connections — one more verb over the
same substrate.

## 7. The prior: parts that usually stay together

The assembler should be able to **recall** instead of always searching. A **statistical table** of parts
that usually co-occur does that — and its home is precise: it is **not a judge** (a judge is a pure
function of the state) but an **acquisition** ([`judges.md`](judges.md) §4) — a corpus, a sample size, a
date. So it is a **separate statistics pack**, and it is the assembler's **consolidation cache** — the same
move as D60's compiled macro: a lookup that **orders a search without becoming the answer**.

**No pinning, but provenance.** It is **data**, so — like a weather reading or a tool's answer — it needs no
version pinning: what it influences is a *decision*, and decisions are journaled (D49/D52), so the run
**replays without it** (only **code**, D59, is hash-pinned, because its behaviour is not in the record).
Keep **source, date and sample size** — for **explanation** and the evidence contract, not for replay. A
table that changes a *re-run* is a new run; the journaled one is unaffected. (The one place it is a build
input is an assembly done **outside** a run — a build, `lr check`, a probe — and that build's
reproducibility is its own, local concern.)

Three rules keep it honest:

- **Order, never justify.** A frequency is not a reason; if the table *justifies* a connection it is a
  **bridge**, not a lift. The check still decides.
- **The evidence contract.** Every entry carries its sample size and confidence, so a weak statistic cannot
  look strong ([`pack_authoring.md`](pack_authoring.md) §8).
- **No compression, no promotion** (MDL). A bundle that co-occurs by coincidence is refused.

Frequency is also the **rent meter** and a **proposal generator** for the closure rule (a recurring
co-occurrence suggests a new coordinate, [`reuse.md`](reuse.md)). It is the **miner one level up**: the
miner mines *moves* from traces ([`domino.md`](domino.md)); the table mines *parts and their affinities*
from corpora.

## 8. Assembly at run time (and the repair ladder)

Assembly is not confined to the beginning. Because the assembler is a pack, a run can reach for it — and in
the engine's own roles that is three steps, none of them new:

- a **judge diagnoses** — the tick reaches rest with its goal unmet, a **state recurrence** (the memory,
  D58), or a violation;
- an **override action proposer** fires on it — the *repair* move (the override bucket's archetype: the
  loop breaker, [`domino.md`](domino.md));
- an **operation** (or a tool) **performs the assembly** — it must be the coarse seam, not a fine move,
  because "build a machine" is a coarse, **irreversible** effect. This is the **commit**, the point of no
  return ([`interpretations.md`](interpretations.md) §6): **gated by approval, journaled, and checked**
  before it commits.

Two seams to watch. The **content** stays data: the assembler writes the machine's **data** (which board,
whether pieces fall, the readings, the configuration surface) and **no definition** -- the rules it needs
are fixed pieces in the packs, and a `when / then` landing lands *values*, never a rule (`game-assembly`'s
`gm:playable` is a fixed pack rule; the landings write only `asm:falls`). So the *act* of assembling is a
**journaled state write**, exactly like a move -- and so it **does not change the run's version**: replay
rebuilds it from `seed + journal` (D52), and the model version is untouched. The version pin belongs to
**editing model files** (an authoring act, D60's territory), **not** to assembly. The *form* of the act is
still the tool seam (D59) -- *"the engine reads; it must not cause"* -- but what it causes is **state**, and
it is explicit, approved and journaled.

That gives a **repair ladder** — and its rungs are exactly the **four homes**, because a repair *is* a
choice made about a broken machine:

| rung | the repair | the home | a new machine? |
|---|---|---|---|
| 0 | damp a recurring edge (the loop breaker) | structure, in place | no — **built** (`bench_loopbreaker.py`) |
| 1 | change a value — a gate, a caution, a threshold | configure | no — **built** (`bench_configure.py`) |
| 2 | re-assemble — swap a part, land a submachine, re-glue | assemble | yes — **built** (`bench_midrun.py`) |
| 3 | invent a part | ask, or a **named tool** | an ask |

The loop breaker is the **simplest repair machine** (rung 0, no new machine at all). "Stuck or broken
equipment needs a machine that fixes machines" is rung 2 — and it is not a new capability, because a
**machine over the machines is the same one** ([`assembly.md`](assembly.md) §6). Rung 3 is the one that
must stay honest.

### The plan, and the contingency

Two names, resolved by §1. A **plan** is a *nickname* for a machine whose judges draw a progress line (a
machine **plus a view** of where it is); if the goal must persist, it is a **request** — data. Its **step
order** is never control flow ([`assembly.md`](assembly.md) §9): it is either **found** by the control, or
**declared** as a precedence coordinate. A **contingency** is a name for a judge over the trace plus a
repair — i.e. the ladder above. So **there is no planner module, and no plan object**: planning is the verb
`assemble` pointed at a goal, and replanning is the repair ladder.

## 9. When a class earns its place

A question worth a rule, because the answer decides the ontology: **should "machine" be an RDF class like
`lr:Judge`?**

A class earns its place **only if something must dispatch on it, or a shape or lint must target it**.
Naming a *bundle* is not enough — a bundle is a convention (a view we lay over parts), and a class for it
would be a label that can go stale (a machine can be renamed, split, merged; a class must then be
maintained) and would tempt code to branch on it — exactly the "engine feature" [`D16`](../adr/README.md)
prefers to avoid. Verdicts:

| thing | class? | why |
|---|---|---|
| judge / action proposer / translation / operation | **yes** | the **loader dispatches** on the class to select the role |
| package / pack | **yes** (`lr:Package`) | **resolution** dispatches on it |
| signature (provides / requires / configures) | **no** — **properties on the package** | nothing dispatches; only a **lint** (rent) reads them |
| description | **the shape**, not a bundle class | a concrete description *conforms*; a class is licensed only as a shape **target** (kept thin — `sh:targetSubjectsOf` can often avoid even that) |
| **machine** | **no** | nothing dispatches on "machine"; it is a **convention** over a pack's parts |
| goal / plan / contingency | **no** | a **name**: a judge (view) or a request (acquisition) |

So the ontology grows only where the engine must *branch*, and the assembler's own vocabulary (its
landings, its signature) is written in `when / then` rules and properties — data, no new class.

## 10. Where to start

The seam of §4 is empty, and both neighbouring halves are built, so start there — the smallest thing that
makes the assembler do something real. **Slices 1–3 are built** (`engine/benchmarks/bench_assemble.py
--check`, green):

1. **The description. Done.** A machine's requirements, filled in: `game:ttt a game:GameDescription ;
   game:board ttt:board ; game:move game:placeOnEmpty`. (One constraint found by building it: a
   description that lives on the **model** side must use **IRIs**, not blank nodes — the loader refuses a
   blank node in knowledge, because it is not journaled and its name must be the same on every load.) The
   probe shows it is **not a machine**: a model that is only the description proposes no action (F1).
2. **One landing. Done.** `game:landsPlaceOnEmpty` — a `when / then` rule that matches
   `?d game:move ?m . ?m a game:PlaceOnEmpty` and lands the `gm:playable` **judge** (the one thing the
   `game` pack requires and cannot guess). The piece is an ordinary `lr:Judge`; the rule is **selected by
   the description** (a description naming `game:PlaceOnTop` lands nothing) — assembly, not file merging.
3. **Assemble, run, compare. Done.** The landed triples *are* the model (the app's hand-written judge is
   replaced); the packs (turn / grid / game) are reused byte for byte; the assembled machine plays a game,
   and its move sequence is **identical** to the shipping app's (F3, F4).

### The three grades of a landing (all built)

A landing does not have to be a canned piece. There are three grades — the boundary between the last two is
the shape of the rule language — and all three are now built:

| grade | the piece's body comes from | the mechanism | built |
|---|---|---|---|
| **select** | nothing — it is canned | a rule's `then` adds fixed triples | `bench_assemble`: `gm:playable` from `game:PlaceOnEmpty` |
| **bind** | a **value** the description carries, copied in as a **fact** | a rule's `then` adds triples from its `when` bindings; **one generic piece** reads them | `bench_bind`: `game:falls` → one playable judge for both games |
| **compute** | a **computation** over the description's values | a **tool** (D59) — *never* a rule | `bench_derive`: the board from `cols / rows / length` |

**Bind** is the grade that pays. The two shipping apps (*tic-tac-toe* and *four-in-a-row*) each ship their
**own** `playable` judge, because one thing differs: whether a piece **falls**. `bench_bind` lands **one**
query for both — the description says `game:falls false` or `game:falls true`, the landing **copies** the
value onto the board, and the *same* judge reads it. So **2 canned pieces collapse into 1 piece plus a
value**. The value is **load-bearing** (on a 3×3 board, `false` makes **9** cells playable, `true` only the
bottom **3**), each assembled game plays its shipping app **exactly** (7 and 15 moves), and a description
that omits the value lands **nothing** — an ask, not a guessed default. That is the whole case for "prefer
engineering": the machine's *differences* become **data a rule copies**, not a **branch** or a second
canned piece.

**Compute** is the grade for anything that must *enumerate or calculate*. The probe assembles
**four-in-a-row** — a *different game* — from a description that carries **only the numbers**: the board is
derived by the **shipped tool** (`gen_board.py`, a one-time bridge) and the move by a rule, side by side in
one description. The derived board equals the shipping knowledge **triple for triple** (584); the assembled
game plays the shipping app's game **exactly** (15 moves); it **wins on its derived line** (a crafted
position fires `win now` at `c_3_3`); and a board too small for the win length derives **no** lines.

The rule to keep: a landing that must **enumerate or calculate** is a **tool**, because the rule language is
Datalog-shaped — no arithmetic, no counting, no enumeration ([`assembly.md`](assembly.md) §5). So *select*
and *bind* are rules and *compute* is a **tool landing**, named as such; the antipattern to refuse is
*string-splicing* a query from a template hole (that is code in data's clothes).

### The complete end-to-end (built — `engine/benchmarks/bench_prompt.py --check`, green)

The pipeline is **prompt → description → machine**, and the description is the **pivot**: the NL lowering
and the assembler are the **same quasi-algorithm, run the other way**, over **one vocabulary**.

| | the parser (NL → structure) | the assembler (structure → machine) |
|---|---|---|
| the input | a span | a requirement |
| matched against | the pack's **surfaces** (`game:says`) | the pack's **signature** (provides / requires) |
| the output | a **requirement** | a **piece** |
| the cost | [`matching.md`](matching.md)'s cost | the **edit distance** (swap / collapse / interpose) |
| on a gap | an **ask** | an **ask** |
| fixed / grows | the loop / the **vocabulary** | the loop / the **parts** |

`bench_prompt` lowers *"a board seven by six, four in a row, and the pieces fall"* onto a description, then
assembles it — the board by the **tool**, the move by the **rule**. The assembled machine plays the shipping
four-in-a-row **exactly** (15 moves). And the two lowerings share the vocabulary: the predicate the parser
*writes* (`game:falls`) is the one the landed judge *reads* — one term, used up and down. The honest end of
the pipeline is the **ask**: a prompt that does not say whether pieces fall names a requirement the
vocabulary is silent on, so the assembler reports the missing value and **no machine runs** — never a
guessed default.

The slice is deliberately **lexicon-first** (surfaces as data, a small fixed resolver, no embeddings), and
that is the claim to test: *if the lowering needs a learned model rather than declared surfaces plus a cost
plus an ask, the bet fails.* **Deferred, and the same move aimed differently:** a prompt that **edits** a
machine — change a value, add a gate, swap a part — rather than creates one. It is the same "lower a phrase
onto a coordinate" carried out on the **repair** side (§8) instead of the creation side.

4. **Alongside (cheap): the parts table** over `examples/` (§7). The corpus already exists — the reuse probe
   measured **177 operation instances, 155 distinct, 18 duplicated in 11 byte-identical copy groups, with
   only 5 `lr:extends`** ([`waists.md`](waists.md) §14). The table's first job is to rediscover the packs
   (the shared layers are the strongest "usually together") and flag the copy-paste as *"these want to be
   one part"*. **Next slice.**

## 11. Falsifiers

- **The machinery grows.** If expressing a corpus keeps needing new **engine** features rather than new
  **parts**, the bet has failed ([`assembly.md`](assembly.md) §11).
- **The glue is a bridge.** The check passes a projection that connects but lies — meaning was never tested,
  only form.
- **An adapter everywhere.** The second-consumer trigger fires constantly, so a shape-bound pack costs many
  adapters — the shape-as-the-unit bet decays ([`effects_scaling.md`](effects_scaling.md), D2).
- **Runtime re-assembly is common.** If the assembler must be invoked mid-run *often*, the static part is
  weak ([`assembly.md`](assembly.md) §8) — the static/dynamic split is wrong.
- **The repair invents.** A repair that mints a part instead of **asking** has crossed into the escapes
  that cost the finite, checkable state space ([`assembly.md`](assembly.md) §5).
