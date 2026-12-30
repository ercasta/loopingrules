# The tower: machines assembled from waists

> **Design note** — discussion, not a decision. **Not built.** The companion to
> [`rule_triples.md`](rule_triples.md) (the rule *language*): that note settles how a rule is written;
> this one says what a **pack** is and how the whole thing **stacks**.

*Started 2026-12-30, out of "what is a prompt, really?", "what would a pack look like?", and "does the
tower bottom out?". Read it with [`pack_authoring.md`](pack_authoring.md) §1 (a sentence is admissible
iff it parses to a shape; the packs are the grammar), [`waists.md`](waists.md) §3–§4 (facet = port =
signature; the meet and the sum) and §14 (a pack's signature), [`interpretations.md`](interpretations.md)
§2–§3 (a pack names only what it *requires*; a reading projects), [`translations.md`](translations.md) §9
(composition), [`matching.md`](matching.md) §4 (a lift, not a bridge), [`reuse.md`](reuse.md) (support, not
bridges; the closure rule), [`policy_engine.md`](policy_engine.md) §1.7/§1.13 (the soft algebra; the
effects), [`games.md`](games.md) §5 and [`mnk.md`](mnk.md) (the family), [`domino.md`](domino.md) (the
miner), and [`algorithm_tools.md`](algorithm_tools.md) §9 (a tool). The seeds that exist are `rules.py`
(the `when / then` language and its direct matcher) and the packs `game` / `grid` / `turn`.*

## 1. The claim

A **prompt** is not a pile of facts and not a program. It is:

> **instructions to *assemble* a machine out of waists, *configure* it, and *point it* at a goal — after
> which the machine runs *autonomously*.**

The engine's **tick** is the running; the prompt is the assembly. "Once set in motion it just runs" is
the whole behaviour: the tick drives to rest (nothing above the floor, or the goal holds), and nothing
has to keep prompting it.

This is not a property of *our* engine — it is what a prompt does to an LLM too (§8). What we would add
is that the assembly be **explicit** (data), so it is checkable, durable, shareable, and small.

And the missing piece is one thing: today the **composition law** lives in code (`taxonomy.py`,
`boolean.py`, `compile.py`). For a prompt to *assemble*, the law must live in the **vocabulary**.

## 2. A pack has three faces and four verbs

A pack is not "concepts here, rules there". It has three faces:

| face | what it is | example (`game`) |
|---|---|---|
| **the machine** | the rules that *run* the concept | whose turn; apply a move; win / draw / over |
| **the assembler** | the rules that *build* a machine of that kind from a description | the landings (§3) |
| **the assembly language** | the **shapes**: what an admissible description looks like, and how a requirement lands into a piece | the description schema |

and it exposes a small set of **verbs** over the same substrate:

| verb | over | how |
|---|---|---|
| **run** | the machine | the tick |
| **assemble** | a description → the machine | the landing rules (a rewrite) |
| **analyze** | the machine + a *question* | the **search** (running is the search with an *action* goal; analysis with a *question* goal) |
| **query** | the description | a **read** (a count is a **tool**) |

The verbs are **not separate languages**. The *vocabulary* is one (the waists); the verbs are a few
**laws over machines-as-data** — which is M+N again, one level up: add a waist, and every verb can talk
about it.

## 3. Worked: the `game` pack and `tic-tac-toe`

**The `game` pack** provides the game *machine* (the rules that run a turn-based game) and the game
*assembler* (the language for describing one). Its **description schema** is a shape — what any game
must supply:

```turtle
game:A_GameDescription  a rl:Shape ;
  rl:requires ( game:Board game:Pieces game:Players game:MoveRule game:WinCondition ) .
```

and its **landings** turn each stated requirement into a concrete piece of the machine, joined on a
**shared coordinate** (a "line of marks" reads the `grid` line coordinate; a mismatch is a lint, not a
shrug):

```turtle
# "the win condition is a line of marks"  ->  land a WinJudge wired to the line coordinate
game:landsWinCondition  a rl:Rule ; rl:law rl:Judge ;
  rl:when ( [ rl:s rl:v:d ; rl:p game:win ; rl:o rl:v:w ]
            [ rl:s rl:v:w ; rl:p game:readsCoordinate ; rl:o game:LineOfMarks ] ) ;
  rl:then ( add [ rl:s rl:v:d ; rl:p game:hasPiece ; rl:o [ a game:WinJudge ] ] ) .
```

**`tic-tac-toe`** is then a **description, not rules** — the machine is assembled for it:

```turtle
ttt:game  a game:GameDescription ;
  game:board   [ a game:Grid ; game:rows 3 ; game:cols 3 ] ;
  game:pieces  ( ttt:mark ) ;
  game:players ( ttt:X ttt:O ) ;
  game:move    [ a game:PlaceOnCell ; game:on game:Empty ] ;
  game:win     [ a game:LineOfMarks ; game:length 3 ] .
```

Each field is a requirement; the assembler lands each into a piece: `game:board` → the grid's cells (and,
if the length-3 lines are a computation, a **tool** derives them); `game:move` → the *place* proposer
wired to `Empty`; `game:win` → the *line-of-marks* judge; `game:players` → the turn cycle bound to the
player list. **No hand-written machine rules in tic-tac-toe** — it *describes*, and the `game` pack
*assembles*.

Two consequences:

- **The description can arrive at runtime.** The landings rewrite a description into the machine *while
  the engine runs* — so the rules can be *given* at runtime, and then it plays.
- **"Cow tic-tac-toe" is the same description** with its *material* changed (eaten grass for a mark) and
  one **reading** ("eaten grass reads as a mark on a cell"). Same assembled machine, a different reading —
  which is why reuse survives a *semantic* change ([`interpretations.md`](interpretations.md) §3).

And the *verbs* pay off: **"is the position won?"** is the **search** with a *question* as the goal (the
present-winner question is just the machine's own judge); **"how many players?"** is a **read** of the
description (a count → a **tool**). Assembly, analysis and querying are three verbs of the same language.

## 4. Assembly recurses; the tower bottoms out

The `game` machine is not itself the bottom: it is assembled from **submachines** — `grid` (a space),
`turn` (whose), its *precedence* (a line is an order), *ownership* (a mark on a cell), *outcome*
(settled). Each of those is in turn assembled from smaller ones, and a submachine is **shared** (`grid` is
in tic-tac-toe *and* four-in-a-row), so the tower is a **DAG of assemblies**, not a tree.

For the whole claim to be *finite and checkable* — "express anything as data" — the recursion must
**bottom out**. It does, at a **basis** (§5). Any machine is then a *finite* assembly down to the leaves;
nothing is circular.

## 5. The basis: the meet, the sum, and the tool

The basis has **two kinds of leaf**, and they are different in kind:

- **Primitive algebras** — concepts that do **not** decompose. *"Preferring"* is the exemplar: a
  preference is **not a fact** (not true/false); it is a **readout** — a curve over a coordinate — so it
  cannot be derived from hard facts, and trying to is the confident-wrong. It *is* a brick.
- **Tools** — computations the language **cannot look inside**: a math expression, an aggregate, a count.
  They are **opaque leaves**: the language matches and composes, it does not *compute*, so it **delegates**
  and reads the result as a fact (a coordinate it writes). [`algorithm_tools.md`](algorithm_tools.md) §9.

The project already half-names the handful. [`waists.md`](waists.md) §3: the system is **one channel with
two readouts** — the **hard algebra is a *meet*** (conjunction, absorbing: composition, the thing that
makes the state *close*), and the **soft algebra is a *sum*** (a curve: preference, the thing that
*orders* candidates). So the candidate basis is small:

1. **the meet** — the hard algebra ("and", "must", composition);
2. **the sum** — the soft algebra ("preferring", a curve);
3. **the tool boundary** — computation (math, aggregates, counts), opaque.

Order ("before / after", "more / less") reduces to the meet's lattice or to a tool; **change** is not a
brick concept at all — it is the *language's* primitive (the edit, [`rule_triples.md`](rule_triples.md)
§4).

**How the tower grows, and the meter.** New concepts are usually **assemblies** at the top (cheap: no new
basis, no engine change — M+N), and only rarely a new **brick** at the bottom (real work, kept rare by
**rent**, [`patterns.md`](patterns.md) §6). That gives the thesis its **falsifiable meter**: over a corpus
of concepts the **assembly-to-brick ratio** should be **high**. If we keep needing new primitives, the
"handful" is a fiction and the basis is secretly growing — *count the bricks against the machines*.

**The trap the split predicts:** *mixing the kinds* — deriving a soft readout from hard facts, or
pretending a computation is a rule. That is a **bridge** where a **lift** was needed
([`matching.md`](matching.md) §4); each leaf must be honestly typed: a meet, a sum, or a tool.

## 6. The composition law as a waist (the missing piece)

If assembly **recurses** — bricks → submachines → machines — then the **composition law is applied at
every level**. A compiler can assemble *one* level; a recursive assembly needs the law to be **data**, so
the *same* law joins bricks into submachines and submachines into machines and **stops at the basis**.

Today we *have* a composition law, in code (`taxonomy.py`, `boolean.py`, `compile.py`). The missing piece
is to lift it into the vocabulary — a **composition waist** whose algebra *is* joining parts. Then:

- an **assembly** is data (parts + wiring + regulation + goal),
- a **builder** is a pack (meta-rules that lower an assembly into the machine's rules),
- and a machine can **assemble machines** — the closure that makes "assemble at runtime" real.

## 7. Not a general language (the disciplines)

- **No control flow in an assembly.** It selects, binds, regulates, points — the autonomy is the engine's.
  Add a loop and it has become code.
- **A new part is a waist; a new control is a tool.** The instruction set (select / bind / regulate /
  point) is fixed; the vocabulary grows.
- **Regulate, don't reach in.** A machine orchestrates its submachines by *deriving the coordinates they
  score and gate on*, or by **preempting with its own move** — never by editing them.

## 8. The LLM parallel

A prompt that states a game's rules and asks an LLM to play is *exactly* this architecture, with two
things left implicit:

| here | the LLM |
|---|---|
| the waists | the concepts in the model's weights |
| the assembly (parts + wiring + regulation + goal) as data | the rules prose |
| the builders (meta-experts) | the model assembling in context |
| the tick | the forward pass |
| the journal | the growing context |

So it is *not black magic* — it is assemble-and-run in a language of shared concepts. The three things we
would do differently are the three the explicitness buys: **assemble once and run** (not re-read the rules
every step), **check it** (form and meaning, not "looks like it's playing"), and **share it** (a pack, not
fragile prose).

## 9. Falsifiers

- **The tower does not bottom out.** If expressing a corpus keeps needing new *primitives* (not
  assemblies), the basis is growing and the "handful" fails — the meter of §5.
- **A lift that is a bridge.** A pack that "assembles" by deriving a soft readout from hard facts, or a
  computation as a rule, is the confident-wrong — the *join* was never met.
- **Assembly that is a program.** An assembly that needs a loop, a branch, or a computation to land is
  code wearing data's clothes; it must be a tool, named as such.
- **A machine that cannot be described.** A game a person can state but whose requirements do not land
  into pieces (a missing shape, an unmet join) is a missing **part** — an honest *ask*, not a silent
  patch.
- **Analysis that lies.** A "won" reported past the search's bound without saying so; the honest outcome
  is *unknown within N*, and a full solve is a **tool** that says so.

## 10. Open

1. **The composition waist's shape.** Is the law one waist, or a family (a meet-composition, a
   sum-composition)? How it carries cost and fidelity ([`shape_surface.md`](shape_surface.md) §5).
2. **The landing vocabulary.** How a *requirement* is written so a landing can match it, and how a piece
   is *emitted* as data (the "assemble at runtime" mechanics).
3. **The regulation in an assembly.** Whether an assembly *declares* the gates / score coordinates /
   priorities of its parts (§7), or leaves them to the parts.
4. **The verbs' homes.** Are `assemble` / `analyze` / `query` *packs*, or faces of one "language" pack —
   and which are libraries (in-engine) rather than engine features (D16).
5. **The basis, tested.** Run the meter (§5) over a real corpus (the [`games.md`](games.md) /
   [`mnk.md`](mnk.md) family first): how many bricks, how many machines.
6. **The first slice.** Lift **one** composition law out of code and into the vocabulary (e.g. re-express
   `boolean` or `taxonomy` as rules *in the language*) — the premise of the whole assembly idea.
