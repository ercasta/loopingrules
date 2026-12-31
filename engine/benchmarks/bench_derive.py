"""bench_derive -- a landing that DERIVES its piece: the board is computed, then four-in-a-row plays
(doc/notes/assemble.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_derive.py --check

The first slice (`bench_assemble.py`) *selected* a canned piece: the description's shape chose a fixed
judge. This slice **derives** one. A description carries **values**, and a piece's body is built from
them -- and the two kinds of landing sit side by side:

    the board   a **TOOL**  -- rows / cols / length -> the cells and every line of k
                (a computation: it enumerates; the rule language is Datalog-shaped -- no arithmetic,
                no counting, no enumeration -- so it *cannot* be a `when / then` rule, assembly.md §5)
    the move    a **RULE**  -- `game:move [ a game:PlaceWithGravity ]` -> the playable judge

The worked case is the **m,n,k family**: the tic-tac-toe packs (turn / grid / game) reused byte for
byte, and a description that says only *the numbers* builds **four-in-a-row** -- a different game --
whose move sequence is **identical** to the shipping app's.

Claim, written before the numbers: the derived board equals the shipped one; the landing rules alone
produce no board (so the board is a tool's job, not a rule's); the assembled four-in-a-row plays
identically to the shipping app; the derived lines actually *function* (a crafted position wins); and
the derivation is driven by the numbers (a board too small for the win length derives **no** lines).

Falsifiers, in `--check`:
  F1  the derived board is wrong (it must equal the shipped knowledge, cell for cell, line for line).
  F2  a rule could have produced the board (the rule landings alone must yield no cells and no lines).
  F3  the assembled machine does not run.
  F4  it plays differently from the shipping app (the move sequences must be equal).
  F5  the derivation ignores the numbers (a 3x3 board with win length 4 must derive no lines).
"""

from __future__ import annotations

import importlib.util
import shutil
import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Namespace, RDF, RDFS

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules import rules as R  # noqa: E402
from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
C4 = EXAMPLES / "four-in-a-row"

LR = Namespace("https://loopingrules.org/ns#")
GM = Namespace("https://loopingrules.org/game#")
GD = Namespace("https://loopingrules.org/grid#")
TN = Namespace("https://loopingrules.org/turn#")
C4NS = Namespace("https://example.org/c4#")
GAME = Namespace("https://example.org/game#")

PFX = (
    "@prefix lr:   <https://loopingrules.org/ns#> . "
    "@prefix rl:   <https://loopingrules.org/rl#> . "
    "@prefix gm:   <https://loopingrules.org/game#> . "
    "@prefix gd:   <https://loopingrules.org/grid#> . "
    "@prefix tn:   <https://loopingrules.org/turn#> . "
    "@prefix c4:   <https://example.org/c4#> . "
    "@prefix game: <https://example.org/game#> . "
    "@prefix rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . "
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

# --- the intermediate: a description that carries only the numbers -------------------------------

DESCRIPTION = PFX + '''
game:c4 a game:GameDescription ; rdfs:label "four in a row" ;
  game:board game:geometry ;
  game:move  game:placeWithGravity .
game:geometry game:cols 7 ; game:rows 6 ; game:length 4 .
game:placeWithGravity a game:PlaceWithGravity .
'''

# --- the assembler: a tool (the board) and a rule (the move) -------------------------------------

LANDINGS = PFX + '''
game:landsPlaceWithGravity a rl:Rule ; rl:law rl:Judge ;
  rl:label "land: a piece falls -> the playable judge" ;
  rl:when ( [ rl:s rl:v:d ; rl:p game:move ; rl:o rl:v:m ]
            [ rl:s rl:v:m ; rl:p rdf:type ; rl:o game:PlaceWithGravity ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:d ; rl:p game:lands ; rl:o c4:playable ] ]
            [ rl:add [ rl:s c4:playable ; rl:p rdf:type ; rl:o lr:Judge ] ]
            [ rl:add [ rl:s c4:playable ; rl:p rdfs:label ;
                       rl:o "cells you may drop into" ] ]
            [ rl:add [ rl:s c4:playable ; rl:p lr:query ; rl:o """PREFIX gm: <https://loopingrules.org/game#>
PREFIX gd: <https://loopingrules.org/grid#>
PREFIX tn: <https://loopingrules.org/turn#>
CONSTRUCT { ?g gm:playable ?cell } WHERE {
    ?g a gm:Game ; gm:board ?b . ?b gd:cell ?cell . ?cell gd:x ?x ; gd:y ?y .
    FILTER NOT EXISTS { ?g gm:over true }
    FILTER NOT EXISTS { ?m tn:game ?g ; gm:cell ?cell }
    FILTER NOT EXISTS {
      ?b gd:cell ?below . ?below gd:x ?x ; gd:y ?y2 . FILTER(?y2 < ?y)
      FILTER NOT EXISTS { ?m2 tn:game ?g ; gm:cell ?below }
    }
  }""" ] ] ) .
'''

# --- the sheet: one game, empty board; and a crafted position where a line of 4 is one move away -

PLAYERS = '''
c4:alice a tn:Player ; rdfs:label "Alice" ; gm:caution 1 ;
  gm:likes c4:c_3_0 , c4:c_3_1 , c4:c_3_2 , c4:c_3_3 .
c4:bob   a tn:Player ; rdfs:label "Bob" ; gm:caution 1 ;
  gm:likes c4:c_3_0 , c4:c_3_1 , c4:c_3_2 , c4:c_3_3 .
c4:g a gm:Game ; gm:board c4:board ; tn:player c4:alice , c4:bob ; tn:startWith c4:alice .
'''

SHEET = PFX + PLAYERS

# 6 moves, so it is Alice's turn; Alice has the bottom three of column 3 (c_3_0..c_3_2), Bob the bottom
# three of column 0 -- both one move from four in a column, and Alice moves first.
WIN_SHEET = PFX + PLAYERS + '''
c4:m1 a tn:Move ; tn:game c4:g ; tn:by c4:alice ; gm:cell c4:c_3_0 .
c4:m2 a tn:Move ; tn:game c4:g ; tn:by c4:bob   ; gm:cell c4:c_0_0 .
c4:m3 a tn:Move ; tn:game c4:g ; tn:by c4:alice ; gm:cell c4:c_3_1 .
c4:m4 a tn:Move ; tn:game c4:g ; tn:by c4:bob   ; gm:cell c4:c_0_1 .
c4:m5 a tn:Move ; tn:game c4:g ; tn:by c4:alice ; gm:cell c4:c_3_2 .
c4:m6 a tn:Move ; tn:game c4:g ; tn:by c4:bob   ; gm:cell c4:c_0_2 .
'''


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


def _tool():
    """The shipped board generator -- a **tool**, reused as it is (a one-time bridge, out of run)."""
    path = C4 / "layers" / "grid" / "gen_board.py"
    spec = importlib.util.spec_from_file_location("gen_board", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _assemble(description: str) -> tuple:
    """The assembler: **inventory** the description, then **land** each requirement --
    the board with a **tool** (a computation), the move with a **rule** (data). Returns
    (the derived board's turtle, the landed model's triples)."""
    g = _graph(description)
    geom = g.value(GAME.c4, GAME.board)
    cols = int(g.value(geom, GAME.cols))
    rows = int(g.value(geom, GAME.rows))
    length = int(g.value(geom, GAME.length))
    board = _tool().board_turtle(base=str(C4NS), prefix="c4", cols=cols, rows=rows, win=length)
    landed = R.run(R.load_rules(_graph(LANDINGS)), set(g))
    return board, landed


def _model_ttl(triples: set) -> str:
    g = Graph()
    for t in triples:
        g.add(t)
    for prefix, ns in (("lr", LR), ("gm", GM), ("gd", GD), ("tn", TN),
                       ("rdf", RDF), ("rdfs", RDFS), ("c4", C4NS)):
        g.bind(prefix, ns)
    return g.serialize(format="turtle")


def _assembled(root: Path, sheet: str, board_ttl: str, model_ttl: str) -> Engine:
    """A copy of the four-in-a-row packs (its `layers/`, reused byte for byte), with a **derived**
    board, a **landed** model, and this sheet."""
    shutil.copytree(C4 / "layers", root / "layers")
    (root / "knowledge.ttl").write_text(board_ttl, encoding="utf-8")
    (root / "model.ttl").write_text(model_ttl, encoding="utf-8")
    (root / "sheet.ttl").write_text(sheet, encoding="utf-8")
    return Engine(Project.load(root, persist=False))


def _shipped(root: Path, sheet: str) -> Engine:
    """The shipping app as it is, with this sheet (its board and its playable judge are authored)."""
    shutil.copytree(C4, root)
    shutil.rmtree(root / ".pytest_cache", ignore_errors=True)
    (root / "sheet.ttl").write_text(sheet, encoding="utf-8")
    return Engine(Project.load(root, persist=False))


def _play(eng: Engine, limit: int = 80) -> tuple:
    seq = []
    for _ in range(limit):
        result = eng.step()
        if result.status != "applied":
            return seq, result.status
        record = next((r for r in result.report.records if r.status == "chosen"), None)
        if record is None:
            return seq, result.status
        b = record.bindings
        seq.append((record.proposer, str(b.get("cell")).rsplit("#", 1)[-1],
                    str(b.get("p")).rsplit("#", 1)[-1]))
    return seq, "limit"


def _lines(ttl: str) -> int:
    return len(list(_graph(ttl).subjects(RDF.type, GD.Line)))


def run() -> bool:
    ok = True
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)

        print("Part 1 -- the assembler inventories the description, then lands each requirement\n")
        board, landed = _assemble(DESCRIPTION)
        judge = any(s == C4NS.playable and p == LR.query for s, p, o in landed)  # the rule landed it
        chained = (GAME.c4, GAME.lands, C4NS.playable) in landed
        print("    the description says only:  cols 7, rows 6, length 4, a piece falls")
        print(f"    the board  -> a **tool**  (gen_board): {len(set(_graph(board)))} triples, "
              f"{_lines(board)} lines of 4")
        print(f"    the move   -> a **rule**  (landsPlaceWithGravity): {len(landed)} triples, "
              f"the judge `c4:playable` {'landed' if judge and chained else 'NOT landed'}")
        print(f"    -> a computation cannot be a `when / then` rule (no arithmetic / count); it is a tool:"
              f" {judge and chained}\n")
        ok = ok and judge and chained

        print("Part 2 -- the derived board equals the shipped knowledge (cell for cell, line for line)\n")
        shipped_knowledge = (C4 / "knowledge.ttl").read_text(encoding="utf-8")
        derived, shipped = set(_graph(board)), set(_graph(shipped_knowledge))
        same_board = derived == shipped
        print(f"    derived {len(derived)} triples vs shipped {len(shipped)}; "
              f"only in derived: {len(derived - shipped)}; only in shipped: {len(shipped - derived)}")
        print(f"    -> the tool reproduces the app's board exactly: {same_board}\n")
        ok = ok and same_board

        print("Part 3 -- the assembled game plays, and plays the same game\n")
        model = _model_ttl(landed)
        asm = _assembled(root / "asm", SHEET, board, model)
        seq, status = _play(asm)
        auth = _shipped(root / "auth", SHEET)
        seq_a, _ = _play(auth)
        print(f"    assembled: {len(seq)} moves -> {status};  shipped: {len(seq_a)} moves;  "
              f"identical: {seq == seq_a}")
        for name, cell, player in seq[:6]:
            print(f"      {name:9} {cell:7} by {player}")
        played = len(seq) >= 8 and seq == seq_a
        print(f"    -> the assembled four-in-a-row plays the shipping app's game: {played}\n")
        ok = ok and played

        print("Part 4 -- the derived lines *function*: a crafted position wins with four in a column\n")
        asm_w = _assembled(root / "asmw", WIN_SHEET, board, model)
        seq_w, _status_w = _play(asm_w)
        auth_w = _shipped(root / "authw", WIN_SHEET)
        seq_aw, _ = _play(auth_w)
        winner = (C4NS.g, GM.winner, C4NS.alice) in set(asm_w.view)
        first = seq_w[0] if seq_w else None
        print(f"    first move: {first}   (the derived line of 4 lets `win now` fire)")
        print(f"    Alice wins: {winner}   assembled == shipped: {seq_w == seq_aw}")
        print(f"    -> the computed board is not decoration; the win judge reads its lines: "
              f"{winner and first == ('win now', 'c_3_3', 'alice') and seq_w == seq_aw}\n")
        ok = ok and winner and first == ("win now", "c_3_3", "alice") and seq_w == seq_aw

        print("Part 5 -- the controls\n")
        rule_cells = len([s for s, p, o in landed if p == RDF.type and o == GD.Cell])
        rule_lines = len([s for s, p, o in landed if p == RDF.type and o == GD.Line])
        tiny = _tool().board_turtle(base=str(C4NS), prefix="c4", cols=3, rows=3, win=4)
        print(f"    the rule landings alone produce no board: cells {rule_cells}, lines {rule_lines} "
              f"(the board is only ever a tool's output) [F2]")
        print(f"    a 3x3 board with win length 4 derives {_lines(tiny)} lines (impossible), while "
              f"7x6 with length 4 derives {_lines(board)} [F5]")
        ctl = rule_cells == 0 and rule_lines == 0 and _lines(board) > 0 and _lines(tiny) == 0
        print(f"    -> the derivation is driven by the numbers, not a fixed table: {ctl}\n")
        ok = ok and ctl

        print("PASS: a description's numbers land a **tool** (the board) and a rule (the move); the"
              if ok else "FAIL: the derived landing did not assemble a working machine.")
        if ok:
            print("  computed board equals the shipped one; the assembled four-in-a-row plays the")
            print("  shipping app's game exactly, wins on its derived line, and a board too small for")
            print("  the win length derives nothing -- the derivation is a computation, named a tool.")
        return ok


def check() -> int:
    print("bench_derive -- a landing that derives its piece (doc/notes/assemble.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
