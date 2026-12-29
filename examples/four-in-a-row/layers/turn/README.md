# turn — taking turns

A tiny library pack: **alternation**, with no game in it. A *move* belongs to a round and is made
by a *player*; whose turn it is is **derived** from how many moves have been played, so nothing
stores a toggle the engine must keep flipping.

## What it provides

- the words `tn:Move` (a turn), `tn:by` (who moved), `tn:game` (the round), `tn:player`,
  `tn:startWith`;
- the judge **`tn:turns`** — how many turns a round has had;
- the judge **`tn:turnOf`** — whose turn it is (the players alternate from the one who started);
- the resolver **`tn:answerTurns`** — a winning action proposer that answers a `req:Request` whose
  `req:wants` is `tn:turnsPlayed` (the question *how many turns have been played*), materialising
  the answer on the sheet (see [`requests`](../requests)).

## What it requires

Nothing. It is the innermost pack: no board, no game, no win. (The resolver reads the request
protocol, `req:`, but only when a question is asked.)

## Use

```turtle
ex:alice a tn:Player . ex:bob a tn:Player .
ex:g a gm:Game ; tn:player ex:alice , ex:bob ; tn:startWith ex:alice .
# a move:  [] a tn:Move ; tn:game ex:g ; tn:by ex:alice ; gm:cell ex:c_1_1 .
```

`tn:turnOf` derives `ex:alice`, then `ex:bob`, and so on. Used unchanged by the games under
`examples/tic-tac-toe` and `examples/four-in-a-row`.

## Note

Two players, alternating. A round robin of more than two would need an order on the players (a
`tn:seat`), because "an even number of moves" only singles out a player when there are exactly two.
