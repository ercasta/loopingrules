# The router: a prompt reaches the right machine

> **Design note** — discussion, not a decision. Raised 2026-12-31. **First slice built**:
> `loopingrules/router.py` (`contexts` / `route` / `verb`), `bench_router.py --check` (green) and
> `test_router.py` (17). The **geometry vocabulary** -- a position word ("the upper left corner")
> composed into a cell -- is built too (`loopingrules/geometry.py`; `bench_geometry.py --check`).
> The findings are in §7.

*The correction that started this: the **assembler** was called "the first pack" to process a prompt, and
that is not true — the **router** is first. A prompt is a message to a **running machine** far more often
than it is a description to assemble. "Place a token on the upper left corner" is a command to the
tic-tac-toe **we just built**, not an assembly request; "who is winning the most?" is a question; only "a
board seven by six, four in a row, and the pieces fall" is a description. So the pipeline is*

> **prompt → route → (context + verb) → the context's own NL→structure**

*and the assembler is only one of the destinations, not the first thing.*

## 1. The gap today

- `nl.py` lowers a sentence onto a **focus that is already given** (`convert(engine, sentence, focus)`);
  nothing chooses the focus.
- `mapping.py` builds **one flat lexicon** from the whole model — every pack's words in one bag, with no
  per-machine split, so there is nothing to route *to*.
- The only router is the **authoring** one (`authordoc.py`, [`pack_authoring.md`](pack_authoring.md) §4):
  it routes a *document's* lines to **fact / definition / ask** by **section heading** — a *target*
  router, not a *context* router. ([`slm.md`](slm.md) §2 sketches "route the intent"; the old **experts
  router** over operation owners was retired with the old path.)

So the missing first step is: given an utterance, **which machine is it for, and what does it want?**

## 2. The router: one dial, a fixed part and a growing part

A **context router**. Input: an utterance, in a system that has packs loaded and **machines on the
sheet**. Output: a **context** (which machine) and a **verb** (what to do with it); then the context's
**local vocabulary** does the lowering.

| | the **fixed** part | the **growing** part |
|---|---|---|
| routing | a small **routing vocabulary** — the *kinds*: **command · question · description · definition · ask** — plus a few deictics | each **context's surface vocabulary**, derived **on the fly** |
| lowering | the matcher ([`nl_mapping.md`](nl_mapping.md), `nl.py` / `semantic.py`) | the context's **local** words (`lr:input`) |

The **verb** is the four verbs of [`assembly.md`](assembly.md) §2 plus the ask: **run** (a command or an
observation about a running machine), **analyze / query** (a question), **assemble** (a description),
**author** (a definition), **ask** (a gap or a genuine ambiguity). The kinds are the same fact /
definition / ask spine [`pack_authoring.md`](pack_authoring.md) §4 already names, extended with **run**.

## 3. The re-exposure: a context's vocabulary, computed on the fly

**An assembly re-exposes at top level the vocabulary of its constituents** — and because the contexts are
the **machines on the sheet**, that re-exposure is **derived**, not declared: it changes as machines are
assembled.

    a context's surface vocabulary =
        the words (labels, altLabels, local names) of the concepts the context *touches*
        — its nodes' types and predicates, followed transitively through the packs it uses (the
        **re-exposure** of the constituent packs)
      + the words of the context's **own instances** (its board, its cells, its games, its lines).

For an assembled game that is: {`game`, `grid`, `turn`, `requests`, `boolean`} — the packs it uses,
re-exposed at top level — plus {its board's label, its cells, its games}. (`mapping.surfaces` already
reads a term's words; `mapping.slot_surfaces` already folds in the hub roles bound to a slot, so the
per-slot half of this exists.)

**The walk is physical.** The derivation expands only to nodes of a **machine type** (the types of the
context's anchors — a board, a cell, a game), so it **physically follows the machine's structure on the
sheet** and never crosses a shared node: a player both games share is not a machine node, so the walk
stops there (it would otherwise reach the *other* board's cells through `gm:likes`). That is what keeps
two machines' contexts apart, and it is why the derivation is a walk over the **state**, not a
declaration.

## 4. Coarse → fine, and the blessing of dimensionality

Routing is a **vocabulary match at a coarse level**, over a handful of contexts, and only then does the
**local** parse run. The bet: a **small fixed** routing vocabulary plus the **dynamic** per-context
vocabulary makes each step easy — with rich words the right context is **separable**, and a shared word
is a genuine **ambiguity → descend a level, or ask** (never a silent wrong pick). Each step narrows, so a
wrong route is not silently committed: the *local* parse fails on the wrong context.

This is the same shape as the rest of the NL work ([`matching.md`](matching.md)'s cost,
[`grounding.md`](grounding.md) §4–§5's *extract, don't invent; ask, don't guess*): route, at a cost, and
**ask** on a gap or an ambiguity.

## 5. The router is a pack? — deferred (2026-12-31)

By [`assemble.md`](assemble.md) §2 the router *could* be a **role**, and a specific router a **pack** that
implements it: the small fixed **routing vocabulary** as data (the kinds and their cue words), the
**contexts** derived from the sheet, and a different strategy (a table, a lookup, a small classifier) as a
*different pack with the same role*. The routing itself is a **read** — it picks a destination and writes
nothing — so it needs no new engine class.

**But the router need not be a pack yet, and probably should not.** Three reasons:

1. **The vocabulary is generic.** The kind words ("place", "who", "assemble") are the *same* for every
   project; nothing about them is domain content a pack would **share**. A router pack would be
   **copied** into every app and required by no other pack — exactly the "no rent" the signature lint
   flags ([`waists.md`](waists.md) §14).
2. **The router is a *boundary* component.** It runs **once**, when a prompt enters — not inside the
   tick, and never composed with a machine the way a pack's parts are. The pack machinery (a package, a
   layer, an install, a signature) buys nothing at that seam.
3. **The note's own falsifier wants the vocabulary to stay *small*** (§6). A code constant keeps that
   visible; a pack would tempt it to grow with the domains — the failure the falsifier names.

So it stays **engine-side code** — `router.py`'s `KINDS`, already overridable (`verb(sentence, kinds)`),
so the vocabulary is data-ready without a pack. **The trigger to revisit** is a **second** strategy that
would give the role two implementations and make the pack **earn its rent** (D16; `patterns.md`:
*extract, don't invent*): a table, a lookup, a small classifier, or another language's cue set.

## 6. Falsifiers

- **precision@1** of the (context, verb) on held-out utterances.
- the **shared-vocabulary** case — tic-tac-toe and four-in-a-row share *every* game word — must **ask**
  (or descend by the instance labels: the board's own name), never pick.
- the **fixed routing vocabulary stays small**; if it grows with the domains, the bet has failed and the
  router is a table, not a language.
- a **wrong route is caught** by the local parse → an ask, never a silent wrong edit.
- **the re-exposure is real**: without it (a flat lexicon) the router cannot separate the contexts; the
  probe shows the difference.

## 7. The first slice (built)

`engine/benchmarks/bench_router.py --check`, on a real app (`four-in-a-row`) with the assembler installed:
**three destinations** whose vocabularies are derived **on the fly** — the **machine** (the game on the
sheet), the **ask** (a question → the request waist), and the **assembler** (a description, from the
`assembly` packs). A handful of utterances route to the right **(context, verb)** —

    "place a piece in the middle column"                  -> the machine, command
    "who is winning the most?"                            -> the ask, question
    "a board seven by six, four in a row, and the pieces fall" -> the assembler, description

— a shared-word utterance **asks**, and the chosen context's **local** vocabulary (`nl.py`) then
lowers the command. Writes nothing (a read).

**Built** (`loopingrules/router.py`: `contexts` / `route` / `verb`; `bench_router.py --check`, green;
`test_router.py`, 16). On a sheet with **two machines** — four-in-a-row beside a tic-tac-toe board, the
same packs, both assembled from data — the router derives four contexts and routes five utterances at
**precision@1 5/5**; the two machines are separated by their **own** words (the board's label, the game's
name), and a **shared** word ("place a piece on the board") is the honest **ask** — a tie, or a gap. Three
findings the cut forced, all recorded in the bench — all three now **fixed**:

- **the walk physically follows the machine's structure** (fixed): `vocabulary` expands only to nodes
  of a **machine type** (a board, a cell, a game), so it never crosses a shared node — a player
  both games share, whose `gm:likes` points at *both* boards' cells;
- **the fixed kind cues are the router's own** (fixed): "in a row" is the game's word, and as a
  description cue it misrouted a command. The cues carry no domain word now;
- **the input surface is declared** (fixed): `requests` flags `req:wants` `lr:input true` (class
  `req:Want`) and `game`'s `tn:Move` shape flags `gm:cell` — so a routed message **lands**:
  `nl.create(engine, sentence, cls, scope=ctx.anchors)` instantiates the machine's **input class** and
  fills the person's slot, **scoped to the chosen context** (the same cell words in the other machine's
  scope land nothing). `nl.py` reads the declaration; the shapes live in the packs.

**The geometry vocabulary** (`loopingrules/geometry.py`, `bench_geometry.py --check`, green): a person
names a cell by a **position** ("the upper left corner"), not only by its name ("c 0 3"). The words are
the **grid pack's** data -- an **axis** (`lr:Axis`) names the coordinate a cell carries
(`lr:coordinate`), a word for its **kind** ("row"/"column") and a word for each **end** (`lr:lowWord` /
`lr:highWord`):

```turtle
gd:column a lr:Axis ; lr:coordinate gd:x ; lr:lowWord "left" ; lr:highWord "right" .
gd:row    a lr:Axis ; lr:coordinate gd:y ; lr:lowWord "bottom" , "lower" ; lr:highWord "top" , "upper" .
```

The **local parse** (`nl.py`, the `nl:input` slot's class) **composes** them into a cell: it constrains
each named axis to the end (or the ordinal, "the second column") the words give and keeps the cells
that satisfy every constraint. One cell is a **land** ("the upper left corner" is the top end of the
row axis and the left end of the column axis, so it lands on one cell); none or several is an **ask**
("the top row", "the corner" alone, "left right" -- never a pick). The structure is the engine's own
(`lr:Axis`), the words are the pack's, so the reader names no **domain**; and a name beats a position
(a cell named "c 0 0" with "upper left" also said stays "c 0 0"). End to end: "place a token on the
upper left corner of the four in a row board" routes to `(run, c4)` and lands `gm:cell c_0_5`.

**Deferred:** the router **as a pack** (the fixed routing vocabulary as data) — the router is a
boundary component and its vocabulary is generic, so it stays engine-side code until a **second** routing
strategy earns a role (§5).

Read it with [`assembly.md`](assembly.md) §2 (the three faces and four verbs),
[`nl_mapping.md`](nl_mapping.md) (the bridge), [`hubs.md`](hubs.md) §6 (a slot's surfaces),
[`matching.md`](matching.md) (the cost), [`slm.md`](slm.md) §2 (route the intent),
[`ask.md`](ask.md) (the question waist), [`pack_authoring.md`](pack_authoring.md) §4 (the target router),
and [`assemble.md`](assemble.md) §2 (a role, not a primitive).
