# grid — the geometry of a board

A library pack: a rectangular board, as **cells** at whole-number coordinates and **lines** — every
straight run of *k* cells in one of the four directions (east, north, north-east, south-east). A
line is what "k in a row" means, so a game's win and threat judges read lines and never count *k*
themselves.

It is *angles, not a game*: cells, directions and lines are the same whatever is played on them.

## What it provides

- the words `gd:Board`, `gd:Cell` (`gd:x`, `gd:y`), `gd:Dir` (`gd:dx`, `gd:dy`), `gd:Line`
  (`gd:hasCell`, `gd:onBoard`);
- the **position** vocabulary: the axes `gd:column` / `gd:row` (each an `lr:Axis` naming the coordinate a
  cell carries, a word for its kind, and a word for each end) — how a person names *where* on the board,
  "the upper left corner", which the local parse composes into a cell (`loopingrules/geometry.py`);
- the judge **`gd:degree`** — how many lines pass through a cell (its centrality);
- the **tool** **`gd:genBoard`** — `gen_board.py` declared as a `lr:Tool` (`lr:pure true`): numbers in,
  the cells and lines out, nothing else touched, so a search may run it speculatively and roll it back
  (`loopingrules/tools/decl.py`, `doc/notes/algorithm_tools.md` §10).

## The board is generated, once

`gen_board.py` writes the cells and the lines for a given `m`, `n`, `k` as blank-node-free
knowledge:

```bash
python gen_board.py --base https://example.org/ttt# --prefix ttt --cols 3 --rows 3 --win 3 \
    --out examples/tic-tac-toe/knowledge.ttl
```

It is a **bridge, not a dependency**: nothing in it runs while the engine runs, and a board is
written once and then read. A pack carries no code (`lr:export` never ships a `.py`).

## Open point — generate, or derive?

The lines are a *view* of the geometry (they follow from the coordinates and the four directions), so
a judge could derive them instead of a generator materialising them. Deriving keeps the shape pure
but costs a per-tick evaluation and needs a query that knows *k*; generating keeps *k* out of every
query and pays once. This is the D54 question — a cheap view versus something materialised — and it
is left open here on purpose. See [`judges.md`](../../doc/notes/judges.md).
