"""bench_geometry -- the geometry vocabulary: a position word -> a cell (doc/notes/router.md §7).

    engine/.venv/Scripts/python engine/benchmarks/bench_geometry.py --check

A person rarely names a cell by its coordinate ("c 0 3"): they name a **position** -- "the upper left
corner". The words are the **grid pack's** data: each **axis** (`lr:Axis`) names the coordinate a cell
carries (`lr:coordinate`), a word for its **kind** ("row"/"column") and a word for each **end**
(`lr:lowWord` / `lr:highWord`). The **local parse** (`loopingrules/geometry.py`) reads that data and
composes the words into **a cell**: it constrains each named axis to the end (or the ordinal) and keeps
the cells that satisfy every constraint. One cell is a **land**; none or several is an **ask** -- so
"the top row" leaves a row and lands nothing.

Falsifiers, in `--check`:
  F1 the axis vocabulary is not data (a table in code would not read the pack).
  F2 a position does not compose into the right cell.
  F3 an ambiguous position (a whole row or column) picks instead of asking.
  F4 a name stops landing, or a position overrides a name.
  F5 the composition is not per board (the same words land each board's own corner).
"""

from __future__ import annotations

import sys
from pathlib import Path

from rdflib import Namespace, RDF

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules import geometry, mapping  # noqa: E402
from loopingrules.engine import Engine  # noqa: E402
from loopingrules.nl import create  # noqa: E402
from loopingrules.project import Project  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
TN = Namespace("https://loopingrules.org/turn#")
GM = Namespace("https://loopingrules.org/game#")
GD = Namespace("https://loopingrules.org/grid#")
TT = Namespace("https://example.org/ttt#")
C4 = Namespace("https://example.org/c4#")


def _engine(app: str) -> Engine:
    return Engine(Project.load(EXAMPLES / app, persist=False))


def _anchors(engine: Engine) -> set:
    board = next(iter(engine.knowledge.subjects(RDF.type, GD.Board)))
    return ({board}
            | set(engine.knowledge.objects(board, GD.cell))
            | set(engine.knowledge.objects(board, GD.line)))


def _cell(engine: Engine, sentence: str, anchors: set) -> list:
    return [o for _s, p, o in create(engine, sentence, TN.Move, scope=anchors)["triples"]
            if p == GM.cell]


def run() -> bool:
    ok = True
    engine = _engine("tic-tac-toe")
    anchors = _anchors(engine)

    print("Part 1 -- the geometry vocabulary is data (the pack reads into the parse)\n")
    axes = geometry.axes([engine.model, engine.shapes, engine.knowledge, engine.sheet])
    for a in axes:
        print(f"    {mapping.local(a.predicate):>3}  kind {a.words}  low {a.low}  high {a.high}")
    fields = {mapping.local(a.predicate) for a in axes}
    data_ok = (fields == {"x", "y"}
               and any("left" in a.low and "right" in a.high for a in axes)
               and any({"top", "upper"} & set(a.high) and {"bottom", "lower"} & set(a.low)
                       for a in axes))
    print(f"\n    -> the axes and their end words come from the pack [F1]: {data_ok}\n")
    ok = ok and data_ok

    print("Part 2 -- compose a position into a cell\n")
    cases = [
        ("place a token on the upper left corner", TT.c_0_2),
        ("place a token on the lower right corner", TT.c_2_0),
        ("place a token on the second column and third row", TT.c_1_2),
        ("place a token on the first row and first column", TT.c_0_0),
    ]
    for sentence, want in cases:
        got = _cell(engine, sentence, anchors)
        hit = got == [want]
        print(f"    {sentence:<48} -> {[mapping.local(c) for c in got] or '-'}"
              f"{'  ok' if hit else f'  WANT {mapping.local(want)}'}")
        ok = ok and hit

    print("\nPart 3 -- an ambiguous position asks (never a guess) [F3]\n")
    ambiguous = [
        "place a token on the top row",            # a whole row
        "place a token in the middle column",      # a whole column
        "place a token on the corner",             # 'corner' names no cell by itself
        "place a token on the left right edge",    # a contradiction
    ]
    for sentence in ambiguous:
        got = _cell(engine, sentence, anchors)
        print(f"    {sentence:<48} -> {[mapping.local(c) for c in got] or 'nothing (an ask)'}")
        ok = ok and not got

    print("\nPart 4 -- a name still lands, and a name beats a position [F4]\n")
    by_name = _cell(engine, "place a piece at c 0 2", anchors)
    name_ok = by_name == [TT.c_0_2]
    print(f"    'place a piece at c 0 2'                      -> "
          f"{[mapping.local(c) for c in by_name]}")
    both = _cell(engine, "place a piece at c 0 0 in the upper left corner", anchors)
    both_ok = both == [TT.c_0_0]
    print(f"    'c 0 0' named, 'upper left' also said            -> "
          f"{[mapping.local(c) for c in both]} (the name wins)")
    ok = ok and name_ok and both_ok

    print("\nPart 5 -- the composition is per board [F5]\n")
    c4 = _engine("four-in-a-row")
    corner = _cell(c4, "place a token on the upper left corner", _anchors(c4))
    per_board = corner == [C4.c_0_5] and _cell(engine, "place a token on the upper left corner",
                                               anchors) == [TT.c_0_2]
    print(f"    ttt (3 by 3) 'upper left corner' -> c_0_2 ; "
          f"c4 (7 by 6) -> {[mapping.local(c) for c in corner]} (each board's own cell)")
    print(f"    -> the same words land each board's own corner [F5]: {per_board}\n")
    ok = ok and per_board

    print("PASS: a position composes into a cell -- the words are the pack's, the parse composes them"
          if ok else "FAIL: the geometry vocabulary did not hold.")
    if ok:
        print("  'the upper left corner' is the top end of the row axis and the left end of the column")
        print("  axis, so it lands on one cell; 'the top row' leaves a row and asks.")
    return ok


def check() -> int:
    print("bench_geometry -- a position word -> a cell (doc/notes/router.md §7)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
