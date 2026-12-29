# game — playing games

A library pack: a game is a **board** ([`grid`](../grid)) plus **players taking turns**
([`turn`](../turn)). It supplies the outcome (win, draw), the threats, the two questions a game can
be asked, and three **competing moves**. Everything here is generic to any game where making a line
wins, so tic-tac-toe and four-in-a-row share it unchanged.

## What it provides

- the words `gm:Game`, `gm:board`, `gm:cell` (the cell a move took), `gm:over`, `gm:winner`,
  `gm:draw`, `gm:playable`, `gm:winningCell`, `gm:blockingCell`, `gm:Question`, `gm:asks`,
  `gm:answer`, `gm:wins`;
- the judges:
  - **`gm:winner`** / **`gm:draw`** / **`gm:over`** — a line all one player's; a full board with no
    winner; either of those;
  - **`gm:wins`** — games won, per player, across every game in the sheet;
  - **`gm:winningCell`** / **`gm:blockingCell`** — the cells where the mover, or the rival, is one
    move from a line;
  - **`gm:answer`** on the questions (below);
- the moves **`win now`** (an override — a winning move cannot be outbid), **`block`**, and
  **`develop`** (the residual move, scored by the cell's centrality).

## What it requires

- the packs `turn` and `grid`;
- **`gm:playable`** — which cells a player may take next. A game must define this and no pack can
  guess it (an empty cell for one game; the lowest empty cell in a column when pieces fall, for
  another).

The two "waist" predicates an app writes as data:
- **`gm:likes`** (a player, some cells) — favourite cells the `develop` move prefers;
- **`gm:caution`** (a player, a number) — how much the player defends: it is the whole score of the
  `block` move, so `1` defends and `0` never does.

## Questions are goals

A **question** is a goal sitting in the sheet, and the judges answer it before a turn is played:

```turtle
ex:q a gm:Question ; gm:asks gm:TurnsPlayed ; gm:of ex:g .   # how many turns has ex:g had?
ex:q2 a gm:Question ; gm:asks gm:MostWins .                  # who is winning the most?
```

`gm:judgeQuestionTurns` and `gm:judgeQuestionWins` write `gm:answer` and `lr:reached true`. Every
move is **gated** on *no question being open*

```sparql
FILTER NOT EXISTS { ?q a gm:Question . FILTER NOT EXISTS { ?q lr:reached true } }
```

so adding a question to the sheet is enough to make it asked, and it is answered before play
continues. "Who is winning the most" has a first answer of *no wins yet*, so it does not block a
fresh board. Ask the sheet directly for the tally:

```sparql
SELECT ?p ?n WHERE { ?p gm:wins ?n } ORDER BY DESC(?n)
```

## Open points

- The first answer to "who is winning the most" is a fallback literal. A cleaner ladder would be
  `specified → default → ask → stop` (see [`patterns.md`](../../doc/notes/patterns.md) §4).
- The strategy is one policy shared by both players, differing only by `gm:likes` and `gm:caution`.
  Two players who both defend perfectly will draw every game of tic-tac-toe, which is the correct
  result — a stronger player needs a *fork* heuristic, not just centrality.
