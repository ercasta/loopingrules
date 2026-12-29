#!/usr/bin/env python3
"""Generate the geometry of a rectangular m by n board with a win length k, as Turtle knowledge.

A board is cells at whole-number coordinates, and LINES: every straight run of k cells in one of
the four directions (east, north, north-east, south-east). Lines are what "k in a row" means, so a
game's win and threat judges read them and never count k themselves.

This is a one-time bridge, not a dependency: nothing here runs while the engine runs, and the
output is blank-node-free facts that sit beside the sheet (design D28). The geometry is angle-heavy
and boring to author by hand, so it is generated once per board; the *game* on top carries only the
numbers (m, n, k) and how a piece may be placed.

    python gen_board.py --base https://example.org/ttt# --prefix ttt --cols 3 --rows 3 --win 3
    python gen_board.py --base https://example.org/c4#  --prefix c4  --cols 7 --rows 6 --win 4 --out board.ttl
"""

from __future__ import annotations

import argparse

# The four straight directions a line can run in, as (dx, dy, name).
DIRECTIONS = [(1, 0, "E"), (0, 1, "N"), (1, 1, "NE"), (1, -1, "SE")]


def board_turtle(base: str, prefix: str, cols: int, rows: int, win: int) -> str:
    m, n, k = cols, rows, win
    cell = lambda x, y: f"{prefix}:c_{x}_{y}"  # noqa: E731
    out = [
        f"@prefix {prefix}: <{base}> .",
        "@prefix gd: <https://loopingrules.org/grid#> .",
        "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .",
        "",
        f"{prefix}:board a gd:Board ; rdfs:label \"{m} by {n}, {k} in a row\" .",
        "",
    ]
    for x in range(m):
        for y in range(n):
            out.append(f"{cell(x, y)} a gd:Cell ; gd:x {x} ; gd:y {y} .")
            out.append(f"{prefix}:board gd:cell {cell(x, y)} .")
    out.append("")
    for dx, dy, name in DIRECTIONS:
        for x in range(m):
            for y in range(n):
                pts = [(x + i * dx, y + i * dy) for i in range(k)]
                if all(0 <= px < m and 0 <= py < n for px, py in pts):
                    cells = " , ".join(cell(px, py) for px, py in pts)
                    out.append(f"{prefix}:line_{name}_{x}_{y} a gd:Line ; "
                               f"gd:onBoard {prefix}:board ; gd:hasCell {cells} .")
    out.append("")
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True, help="the board's namespace, e.g. https://example.org/ttt#")
    ap.add_argument("--prefix", required=True, help="the Turtle prefix for that namespace")
    ap.add_argument("--cols", type=int, required=True)
    ap.add_argument("--rows", type=int, required=True)
    ap.add_argument("--win", type=int, required=True)
    ap.add_argument("--out", default=None, help="a file to write (default: standard output)")
    args = ap.parse_args()
    text = board_turtle(args.base, args.prefix, args.cols, args.rows, args.win)
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    else:
        print(text)


if __name__ == "__main__":
    main()
