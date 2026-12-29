# game — playing games

A library pack: a game is a **board** ([`grid`](../grid)) plus **players taking turns**
([`turn`](../turn)), and its questions are **requests** ([`requests`](../requests)). It supplies the
outcome (win, draw), the threats, and three **competing moves**. Everything here is generic to any
game where making a line wins, so tic-tac-toe and four-in-a-row share it unchanged.

## What it provides

- the words `gm:Game`, `gm:board`, `gm:cell` (the cell a move took), `gm:over`, `gm:winner`,
  `gm:draw`, `gm:playable`, `gm:winningCell`, `gm:blockingCell`, `gm:wins`;
- the judges:
  - **`gm:winner`** / **`gm:draw`** / **`gm:over`** — a line all one player's; a full board with no
    winner; either of those;
  - **`gm:wins`** — games won, per player, across every game in the sheet;
  - **`gm:winningCell`** / **`gm:blockingCell`** — the cells where the mover, or the rival, is one
    move from a line;
- the moves **`win now`** (an override — a winning move cannot be outbid), **`block`**, and
  **`develop`** (the residual move, scored by the cell's centrality);
- the **resolvers** that answer the question `gm:mostWins` (below).

## What it requires

- the packs `turn`, `grid` and `requests`;
- **`gm:playable`** — which cells a player may take next. A game must define this and no pack can
  guess it (an empty cell for one game; the lowest empty cell in a column when pieces fall, for
  another).

The two "waist" predicates an app writes as data:
- **`gm:likes`** (a player, some cells) — favourite cells the `develop` move prefers;
- **`gm:caution`** (a player, a number) — how much the player defends: it is the whole score of the
  `block` move, so `1` defends and `0` never does.

## Questions are requests, answered by a winning action proposer

A question is a `req:Request` — a goal in the sheet. A **resolver** is a winning action proposer that
reacts to the open request, reads its live measure, and **materialises the answer on the sheet**:

```turtle
gm:answerMostWins a lr:ActionProposer ; rdfs:label "answer: who is winning most" ;
  lr:listensTo req:judgePending ;
  lr:where """?r a req:Request ; req:wants gm:mostWins ; req:pending true .
              ?p gm:wins ?n . FILTER NOT EXISTS { ?p2 gm:wins ?n2 . FILTER(?n2 > ?n) }""" ;
  lr:params "r" ;
  lr:insert "?r req:answer ?p ." .
```

The answer is **stated** (durable), not derived — a judge is transient and would vanish when the
request closes. The measure (`gm:wins`) stays a judge, so the answer is a **snapshot** and the view
keeps moving. Then `requests` closes the request and says the answer.

The game's moves **wait** until no request is open — the game's *reader*:

```sparql
FILTER NOT EXISTS { ?r req:pending true }
```

Ask at any moment:

```sparql
SELECT ?p ?n WHERE { ?p gm:wins ?n } ORDER BY DESC(?n)          # the live tally
```

## Open points

- The strategy is one policy shared by both players, differing only by `gm:likes` and `gm:caution`.
  Tic-tac-toe has one real decision — a **fork** — and `develop` is centrality, not a fork, so two
  players who both defend always draw.
- A consideration is evaluated with only `lr:params` bound, so any variable it reads (here the mover
  `?p`) must be a param; otherwise it silently reads *some* binding (a nondeterminism the first pass
  hit — see [`mnk.md`](../../doc/notes/mnk.md)). A lint would catch it.
