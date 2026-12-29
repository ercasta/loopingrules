# The m,n,k family: lowering tic-tac-toe onto inner packs

> **Record** — built 2026-12-29. The first exercise of the lowering: writing a real example not as a
> script but as *inner packs an app reuses*. Read it with [`pack_authoring.md`](pack_authoring.md)
> (the lowering path — a concept expressed in inner terms), [`grounding.md`](grounding.md) §4–5
> (why lowering is bounded, and *extract, don't invent*), [`waists.md`](waists.md) §14–16 (a pack's
> signature) and [`domino.md`](domino.md) (judges, action proposers, operations).

## Why this example

Tic-tac-toe on its own is thin on decisions: one choice (which empty cell), a forced turn, and a
solved optimum. It was chosen anyway, for the *other* thing it does well: it **forces a lowering**.
"Taking turns", "the geometry of the board" and "playing a game" are abstract, and to run they must
be said in inner terms — and the packs only have to be written once, because a **second game proves
them**. So the example is the family: **tic-tac-toe** (3×3, 3 in a row) and **four-in-a-row**
(7×6, 4 in a row), which differ only in their board and in *how a piece is placed*.

## The three inner packs, and their signatures

Following [`waists.md`](waists.md) §14, a pack declares what it **provides** and what it **requires**:

| pack | provides | requires | innermost because |
|---|---|---|---|
| **turn** | `tn:Move` (a turn), `tn:by`, `tn:game`, `tn:player`, `tn:startWith`; judges `tn:turns`, `tn:turnOf` | — | a round robin; no board, no game, no win |
| **grid** | `gd:Board`, `gd:Cell` (`gd:x`,`gd:y`), `gd:Line` (`gd:hasCell`,`gd:onBoard`), `gd:Dir`; judge `gd:degree` | — | a rectangle's angles: cells and lines |
| **game** | `gm:Game`, `gm:board`, `gm:cell`, `gm:over`/`gm:winner`/`gm:draw`, `gm:winningCell`/`gm:blockingCell`, `gm:wins`; the moves; the questions | `turn`, `grid`, and **`gm:playable`** | "a line all one player's wins", and the strategy |

The one thing `game` requires an app to supply is **`gm:playable`** — which cells a player may take
next. No pack can guess it (an empty cell? the lowest empty cell in a column?), so it is the app's.
That is the whole delta of an app, plus its board:

- **tic-tac-toe**: a 3×3 board, and `gm:playable` = a cell that is empty.
- **four-in-a-row**: a 7×6 board, and `gm:playable` = a cell empty **and** with every cell below it
  in its column taken (a piece falls).

So the two apps are the same three packs, byte for byte, and one line of rule. `engine/tests/test_mnk.py`
asserts exactly that: the layer files are identical across the two apps (the reuse is real, not a
copy that will drift), and no pack names a particular game.

**The board is generated**, not authored: `grid/gen_board.py` writes the cells and the lines for a
given *m*, *n*, *k* (a bridge, not a dependency — nothing in it runs at run time). Whether the lines
should be *derived* by a judge instead is left open (it is the D54 view-versus-materialise
question; see [`judges.md`](judges.md)).

## The decisions

The engine's only chooser is the competition between **action proposers**. So the placement decision
is made by three moves that compete, one per heuristic:

- **`win now`** — plays the cell that completes a line for the mover. It is in the **override**
  bucket, so nothing can outbid it (a winning move must not be blocked by a preference).
- **`block`** — plays the cell where the rival is one move from a line. Its score is the mover's
  **`gm:caution`** (a number the sheet carries): `1` defends, `0` never does.
- **`develop`** — the residual, scored by a **valued consideration**: `gd:degree` (the cell's
  centrality), plus the mover's **`gm:likes`** (favourite cells). So a feature's *magnitude* reaches
  the score, not just a yes/no.

Two players differ **only by data** — `gm:caution` and `gm:likes` — which is "bias is data" made
concrete: with Bob bold and Alice cautious, Bob wins 2–1; set both cautious and every game draws
(which is the correct result for two players who both defend). Neither number is in the code.

The run stops on its own: when every game is over, `gm:playable` is empty and no move applies, so
nothing scores above the floor — "stopping is a threshold" (`domino.md`).

## The questions are requests, answered before a turn

Not post-hoc queries, but questions that **drive the engine** and gate the moves. A question is a
`req:Request` — a goal in the sheet:

```turtle
ex:q1 a req:Request ; req:wants tn:turnsPlayed ; req:over ex:g1 ; lr:status lr:Pending .
ex:q2 a req:Request ; req:wants gm:mostWins ; lr:status lr:Pending .
```

The first pass answered them with **judges** (a derived `gm:answer`). That was wrong, and the
correction is the point of the second version ([`ask.md`](ask.md)): a judge is **transient** — it is
recomputed, never journaled, and its triples vanish when the request closes. An *answer* must
survive, so a **winning action proposer** materialises it on the sheet:

- a **judge** is the *pull* (`req:judgePending`, and the live measures `tn:turns` / `gm:wins`);
- the domain's **resolver** is a winning action proposer that writes `req:answer` (durable);
- the [`requests`](../../examples/requests) pack closes the request (`lr:status lr:Done`) and says
  the answer on `lr:out`;
- whether play **waits** is the *reader's* choice — the game's moves read `req:pending` and hold
  back. (It is not baked into the question pack.)

The answer is a **snapshot**: `ttt:q1` answers `0` at the start while the live `tn:turns` keeps
counting. So "who is winning most" answered at t0 is *no wins yet*; ask again after the games and it
answers the leader. The live measures stay judges, so nothing is frozen that should move.

Measured (green): both apps play out (tic-tac-toe 3–0 to the player who defends, four-in-a-row 2–1 —
deterministic over runs); each request is answered by a resolver, **materialised on the sheet**,
closed, and said; an unanswerable request holds the moves back; a request posted after play answers
the leader; the override beats the block (a position where the mover can win at one cell and the
rival threatens at another — `win now` plays the win); and the two apps share the four packs byte for
byte.

### The bug the example exposed

The first pass was **nondeterministic** (the tally changed across runs). The cause: a consideration
is evaluated with only `lr:params` bound, and `block`'s `?p gm:caution ?c` had the mover `?p` as an
*anchor* variable, not a param — so it read *some* player's caution (whichever the store returned
first). The fix is one word (`lr:params "g cell p"`). A lint — *a consideration reads no variable in
`lr:params`, so it is scored from the state alone* — now catches it (`lint.py`,
`test_actions.py`).

## Open points

- **A fork is the real decision in tic-tac-toe**, and it is missing. `develop` is centrality, not
  "a cell that makes two threats at once", so two careful players always draw. A `fork` proposer
  (a judge deriving the cells that create two open lines) is the natural next move — and the honest
  fix for "the example is thin on decisions".
- **Lines: generate or derive** (above), the D54 trade.
- **More than two players.** `tn:turnOf` uses parity, which singles out a player only for two. A
  seat order would generalise it.
- **The question ladder.** The first answer to "who is winning most" is a fallback literal; the
  clean form is `specified → default → ask → stop` (`patterns.md` §4).

## The second version

The prose this pack was meant to be authored *from* is the sectioned markdown of
[`pack_authoring.md`](pack_authoring.md): **Terms** (move, board, cell, line, direction, request),
**Judges** (turns, turn-of, winner, draw, wins, winning-cell, blocking-cell, the pending request),
**Action proposers** (win now, block, develop, the resolvers, close, announce), **Values**
(`gm:caution`, `gm:likes`), **Operations** (none — this example has no tool calls). Writing that
document and driving it through the authoring pipeline is the second version's job; it is the same
content the packs now hold by hand.
