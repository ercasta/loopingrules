# four-in-a-row

The **second consumer** of the packs [`turn`](../turn), [`grid`](../grid), [`game`](../game) and
[`requests`](../requests) — and the point of lowering: this app reuses them **byte for byte** (its
`layers/` are copies of the same files) and adds only two things.

```
four-in-a-row/
  knowledge.ttl   the board: 7 by 6 cells, and the lines of four in a row   (generated)
  model.ttl       c4:playable — a piece falls, so a cell is playable only when all cells below it are taken
  sheet.ttl       Alice and Bob, three games, two requests
  layers/         turn/ , grid/ , game/ , requests/  — the same packs as tic-tac-toe, unchanged
```

The only difference from tic-tac-toe is the board (7 by 6, four in a row) and the **falling-piece
rule**. Nothing about winning, turns, threats or the questions is re-written. That is the test that
the inner packs are real and not a single game in disguise.

## Run it

```bash
lr serve examples/four-in-a-row      # press ▶ Autopilot; three games play out
```

```sparql
SELECT ?p ?n WHERE { ?p <https://loopingrules.org/game#wins> ?n } ORDER BY DESC(?n)
```

Here Alice wins 2–1, and a `req:Request` for `gm:mostWins` posted after the games answers `c4:alice`.
