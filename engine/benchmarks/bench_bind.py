"""bench_bind -- a landing that BINDS a value: one piece, a value from the description (doc/notes/assemble.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_bind.py --check

The three grades of a landing (doc/notes/assemble.md §10): **select** (a canned piece, `bench_assemble`),
**compute** (a tool, `bench_derive`), and -- this slice -- **bind**: a rule copies a **value** the
description carries into the machine as a **fact**, and **one generic piece** reads it. The payoff is the
one that matters: N canned pieces collapse into **one piece plus a value**.

The worked case is the whole m,n,k family. The two shipping apps (*tic-tac-toe*, *four-in-a-row*) each
ship their **own** `playable` judge, because "which cells may a player take" differs -- in one a piece
stays where it is put, in the other it **falls**. That difference is a single **value**. So:

    one landing, one query, no branch in either -- the description says `game:falls false` or
    `game:falls true`, the landing copies it onto the board, and the *same* judge reads it.

Claim, written before the numbers: the same landing serves both games; the landed query is **one** (not
two); each assembled game plays its shipping app's game **exactly**; and the value is **load-bearing**
(flipping it changes what is playable), never decoration.

Falsifiers, in `--check`:
  F1  the piece is not one: the landed query differs between the two assemblies (or the shipping apps do
      not in fact ship two different ones -- then nothing is collapsed).
  F2  the value is decoration: flipping `game:falls` on tic-tac-toe must change the playable cells.
  F3  an assembled game does not run, or plays differently from its shipping app.
  F4  the value is not required: a description that omits `game:falls` must land nothing (an ask, not a
      silent default that guesses the wrong game).
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Namespace, RDF

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules import rules as R  # noqa: E402
from loopingrules import search as search_mod  # noqa: E402
from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402
from loopingrules.store import Union, prologue  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
TTT = EXAMPLES / "tic-tac-toe"
C4 = EXAMPLES / "four-in-a-row"

LR = Namespace("https://loopingrules.org/ns#")
GM = Namespace("https://loopingrules.org/game#")
GD = Namespace("https://loopingrules.org/grid#")
TN = Namespace("https://loopingrules.org/turn#")
TT = Namespace("https://example.org/ttt#")
C4NS = Namespace("https://example.org/c4#")
GAME = Namespace("https://example.org/game#")

PFX = (
    "@prefix lr:   <https://loopingrules.org/ns#> . "
    "@prefix rl:   <https://loopingrules.org/rl#> . "
    "@prefix gm:   <https://loopingrules.org/game#> . "
    "@prefix gd:   <https://loopingrules.org/grid#> . "
    "@prefix tn:   <https://loopingrules.org/turn#> . "
    "@prefix ttt:  <https://example.org/ttt#> . "
    "@prefix c4:   <https://example.org/c4#> . "
    "@prefix game: <https://example.org/game#> . "
    "@prefix rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . "
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

# --- the intermediate: two descriptions, identical except for ONE value --------------------------

DESCRIPTION_TTT = PFX + '''
game:ttt a game:GameDescription ; rdfs:label "tic-tac-toe" ;
  game:board ttt:board ;
  game:move  game:placeFlat .
game:placeFlat a game:Place ; game:falls false .
'''

DESCRIPTION_C4 = PFX + '''
game:c4 a game:GameDescription ; rdfs:label "four in a row" ;
  game:board c4:board ;
  game:move  game:placeFalling .
game:placeFalling a game:Place ; game:falls true .
'''

# F2's control: tic-tac-toe's board, told that pieces fall.
DESCRIPTION_TTT_FLIP = DESCRIPTION_TTT.replace("game:falls false", "game:falls true")

# --- the assembler: ONE landing, ONE query, no branch --------------------------------------------

LANDINGS = PFX + '''
game:landsPlayable a rl:Rule ; rl:law rl:Judge ;
  rl:label "land: a place move -> the playable judge (the value says whether pieces fall)" ;
  rl:when ( [ rl:s rl:v:d ; rl:p game:board ; rl:o rl:v:b ]
            [ rl:s rl:v:d ; rl:p game:move  ; rl:o rl:v:m ]
            [ rl:s rl:v:m ; rl:p game:falls ; rl:o rl:v:f ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:b ; rl:p game:falls ; rl:o rl:v:f ] ]
            [ rl:add [ rl:s rl:v:d ; rl:p game:lands ; rl:o game:playable ] ]
            [ rl:add [ rl:s game:playable ; rl:p rdf:type ; rl:o lr:Judge ] ]
            [ rl:add [ rl:s game:playable ; rl:p rdfs:label ;
                       rl:o "cells you may play" ] ]
            [ rl:add [ rl:s game:playable ; rl:p lr:query ; rl:o """PREFIX gm: <https://loopingrules.org/game#>
PREFIX gd: <https://loopingrules.org/grid#>
PREFIX tn: <https://loopingrules.org/turn#>
PREFIX game: <https://example.org/game#>
CONSTRUCT { ?g gm:playable ?cell } WHERE {
    ?g a gm:Game ; gm:board ?b . ?b gd:cell ?cell . ?cell gd:x ?x ; gd:y ?y .
    FILTER NOT EXISTS { ?g gm:over true }
    FILTER NOT EXISTS { ?m tn:game ?g ; gm:cell ?cell }
    FILTER NOT EXISTS {
      ?b game:falls true .
      ?b gd:cell ?below . ?below gd:x ?x ; gd:y ?y2 . FILTER(?y2 < ?y)
      FILTER NOT EXISTS { ?m2 tn:game ?g ; gm:cell ?below }
    }
  }""" ] ] ) .
'''

# --- sheets: one game each, the empty board, the two players ------------------------------------

TTT_SHEET = PFX + '''
ttt:alice a tn:Player ; rdfs:label "Alice" ; gm:caution 1 ; gm:likes ttt:c_0_0 , ttt:c_2_2 .
ttt:bob   a tn:Player ; rdfs:label "Bob"   ; gm:caution 0 ; gm:likes ttt:c_1_1 .
ttt:g a gm:Game ; gm:board ttt:board ; tn:player ttt:alice , ttt:bob ; tn:startWith ttt:alice .
'''

C4_SHEET = PFX + '''
c4:alice a tn:Player ; rdfs:label "Alice" ; gm:caution 1 ;
  gm:likes c4:c_3_0 , c4:c_3_1 , c4:c_3_2 , c4:c_3_3 .
c4:bob   a tn:Player ; rdfs:label "Bob" ; gm:caution 1 ;
  gm:likes c4:c_3_0 , c4:c_3_1 , c4:c_3_2 , c4:c_3_3 .
c4:g a gm:Game ; gm:board c4:board ; tn:player c4:alice , c4:bob ; tn:startWith c4:alice .
'''


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


def _land(description: str) -> set:
    """The assembly: match the (one) landing over the description and apply its edits. The copied
    value (`game:falls ?f`) is bound by the description and written onto the board."""
    return R.run(R.load_rules(_graph(LANDINGS)), set(_graph(description)))


def _model_ttl(triples: set) -> str:
    g = Graph()
    for t in triples:
        g.add(t)
    for prefix, ns in (("lr", LR), ("gm", GM), ("gd", GD), ("tn", TN),
                       ("ttt", TT), ("c4", C4NS), ("rdf", RDF)):
        g.bind(prefix, ns)
    return g.serialize(format="turtle")


def _constructed(app: Path, root: Path, sheet: str, model: str | None = None) -> Engine:
    """A copy of a shipping app (its `layers/` and `knowledge.ttl`, reused byte for byte), with this
    sheet -- and, when given, this assembled model replacing the app's hand-written playable judge."""
    shutil.copytree(app, root)
    shutil.rmtree(root / ".pytest_cache", ignore_errors=True)
    (root / "sheet.ttl").write_text(sheet, encoding="utf-8")
    if model is not None:
        (root / "model.ttl").write_text(model, encoding="utf-8")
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


def _playable(eng: Engine) -> set:
    """The cells the engine currently says are playable (the derived layer, computed from the state)."""
    prefixes = prologue(eng.model, eng.sheet)
    judges = [d for d in eng.judges if not getattr(d, "algorithm", False)]
    graphs = [eng.sheet]
    if len(eng.knowledge):
        graphs.append(eng.knowledge)
    if len(eng.memory):
        graphs.append(eng.memory)
    base = graphs[0] if len(graphs) == 1 else Union(*graphs)
    derived, _fired = search_mod.derive(base, judges, prefixes)
    view = Union(base, _graph_set(derived)) if derived else base
    return set(view.objects(None, GM.playable))


def _graph_set(triples) -> Graph:
    g = Graph()
    for t in triples:
        g.add(t)
    return g


def _query(triples: set, judge) -> str:
    return next((str(o) for s, p, o in triples if s == judge and p == LR.query), "")


def run() -> bool:
    ok = True
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        landed_ttt, landed_c4 = _land(DESCRIPTION_TTT), _land(DESCRIPTION_C4)

        print("Part 1 -- one landing, one query; the value is the only difference\n")
        q_ttt, q_c4 = _query(landed_ttt, GAME.playable), _query(landed_c4, GAME.playable)
        ship_ttt = _graph((TTT / "model.ttl").read_text(encoding="utf-8"))
        ship_c4 = _graph((C4 / "model.ttl").read_text(encoding="utf-8"))
        ship_ttt_q = str(ship_ttt.value(TT.playable, LR.query))
        ship_c4_q = str(ship_c4.value(C4NS.playable, LR.query))
        one_piece = bool(q_ttt) and q_ttt == q_c4
        collapsed = len({ship_ttt_q, ship_c4_q}) == 2      # the apps ship two different judges
        copied = {t for t in landed_ttt | landed_c4 if t[1] == GAME.falls}
        print(f"    the shipping apps ship **{len({ship_ttt_q, ship_c4_q})}** different playable judges")
        print(f"    the assembler lands **{len({q_ttt, q_c4})}** -- the same query for both games: {one_piece}")
        print(f"    the value copied onto each board: {sorted((str(s).rsplit('#', 1)[-1], str(o)) for s, _p, o in copied)}")
        print(f"    -> N canned pieces collapse into one piece plus a value: {one_piece and collapsed}\n")
        ok = ok and one_piece and collapsed

        print("Part 2 -- the value is load-bearing: flipping it changes what is playable\n")
        asm_ttt = _constructed(TTT, root / "ttt", TTT_SHEET, _model_ttl(landed_ttt))
        asm_ttt_flip = _constructed(TTT, root / "tttf", TTT_SHEET, _model_ttl(_land(DESCRIPTION_TTT_FLIP)))
        flat = len(_playable(asm_ttt))
        falling = len(_playable(asm_ttt_flip))
        print(f"    tic-tac-toe, `game:falls false`: {flat} playable cells (all of them)")
        print(f"    the same board, `game:falls true`: {falling} playable cells (only the bottom row)")
        load_bearing = flat == 9 and falling == 3
        print(f"    -> the value changes the machine's behaviour, it is not decoration: {load_bearing}\n")
        ok = ok and load_bearing

        print("Part 3 -- each assembled game plays its shipping app's game\n")
        seq_ttt, _s1 = _play(asm_ttt)
        ship_ttt_eng = _constructed(TTT, root / "ttt_ship", TTT_SHEET)
        seq_ttt_ship, _s2 = _play(ship_ttt_eng)
        asm_c4 = _constructed(C4, root / "c4", C4_SHEET, _model_ttl(landed_c4))
        seq_c4, _s3 = _play(asm_c4)
        ship_c4_eng = _constructed(C4, root / "c4_ship", C4_SHEET)
        seq_c4_ship, _s4 = _play(ship_c4_eng)
        same_ttt, same_c4 = seq_ttt == seq_ttt_ship, seq_c4 == seq_c4_ship
        print(f"    tic-tac-toe:    assembled {len(seq_ttt)} moves, shipped {len(seq_ttt_ship)}, "
              f"identical {same_ttt}")
        print(f"    four-in-a-row:  assembled {len(seq_c4)} moves, shipped {len(seq_c4_ship)}, "
              f"identical {same_c4}")
        print(f"    -> one landing reproduces both games exactly: {same_ttt and same_c4}\n")
        ok = ok and bool(seq_ttt) and bool(seq_c4) and same_ttt and same_c4

        print("Part 4 -- the value is required (no silent default)\n")
        no_value = _land(DESCRIPTION_TTT.replace("game:placeFlat a game:Place ; game:falls false .",
                                                 "game:placeFlat a game:Place ."))
        asm_none = _constructed(TTT, root / "none", TTT_SHEET, _model_ttl(no_value))
        seq_none, status_none = _play(asm_none)
        print(f"    a description that omits `game:falls`: {len(no_value)} triples landed, "
              f"first tick {status_none!r}, moves {len(seq_none)}")
        print(f"    -> no value, no landed judge, nothing plays -- an ask, not a guess: "
              f"{not no_value and status_none == 'done' and not seq_none}\n")
        ok = ok and not no_value and status_none == "done" and not seq_none

        print("PASS: one landing and one query serve both games; the description's value is copied in"
              if ok else "FAIL: the bound value did not serve both games.")
        if ok:
            print("  and read by the generic judge; flipping it changes what is playable; each")
            print("  assembled game plays its shipping app exactly; and a missing value lands nothing.")
        return ok


def check() -> int:
    print("bench_bind -- a landing that binds a value: one piece, a value (doc/notes/assemble.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
