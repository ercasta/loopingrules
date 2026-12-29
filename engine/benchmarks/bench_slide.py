"""bench_slide -- "place or move": does the derived layer compose? (design probe, doc/notes/games.md)

    engine/.venv/Scripts/python engine/benchmarks/bench_slide.py --check

The claim under test: **the derived facts (win, draw, over, threats) do not care *how* a token got to
a cell** -- they read `?m gm:cell ?c ; tn:by ?p`. So a move-semantics change is local to the move
layer. This probe plays a **slide** (move one of your own tokens to the winning cell, instead of
placing a new one) on the real m,n,k packs, and shows the *same* `gm:judgeWin` fires.

Contrast (the control): the ordinary `gm:winNow` reaches the same position by *placing* -- a seventh
move -- and the same win judge fires. So place and slide are interchangeable to the derived layer.

Finding also printed: "place or slide" is *degenerate* (placing dominates for making lines), and a
*meaningful* variant must *restrict* placing -- which forks the `game` pack, because it bundles its
judges with its moves (see the report).
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from rdflib import Literal, Namespace, RDF, URIRef

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402

EX = HERE.parents[1] / "examples"
TTT = EX / "tic-tac-toe"
TT = Namespace("https://example.org/ttt#")
GM = Namespace("https://loopingrules.org/game#")
TN = Namespace("https://loopingrules.org/turn#")

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ttt: <https://example.org/ttt#> . "
       "@prefix gm: <https://loopingrules.org/game#> . @prefix tn: <https://loopingrules.org/turn#> . "
       "@prefix gd: <https://loopingrules.org/grid#> . @prefix req: <https://loopingrules.org/request#> . "
       "@prefix bool: <https://loopingrules.org/bool#> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

# The app's rules, as tic-tac-toe's (playable in a live game + the booleans).
APP = '''
ttt:playable a lr:Judge ; rdfs:label "cells you may play" ;
  lr:query """CONSTRUCT { ?g gm:playable ?cell }
             WHERE { ?g a gm:Game ; gm:board ?b . ?b gd:cell ?cell .
                     ?g ttt:live true
                     FILTER NOT EXISTS { ?m tn:game ?g ; gm:cell ?cell } }""" .
ttt:live a bool:Not ; bool:subject gm:Game ; bool:operand gm:over .
'''

# The variant: instead of *placing* at the winning cell, *slide* a token there.
SLIDE = '''
ttt:slideWin a lr:ActionProposer ; rdfs:label "slide to win" ;
  lr:comment "move one of your own tokens into the cell that completes a line" ;
  lr:priority lr:Override ;
  lr:listensTo gm:judgeWinningCell ;
  lr:where """?g tn:turnOf ?p ; gm:board ?b ; gm:winningCell ?to .
              ?m tn:game ?g ; tn:by ?p ; gm:cell ?from .
              FILTER(?from != ?to)
              FILTER NOT EXISTS {
                ?wl gd:onBoard ?b ; gd:hasCell ?to ; gd:hasCell ?from .
                FILTER NOT EXISTS {
                  ?wl gd:hasCell ?o . FILTER(?o != ?to)
                  FILTER NOT EXISTS { ?om tn:game ?g ; gm:cell ?o ; tn:by ?p }
                }
              }
              FILTER NOT EXISTS { ?r2 req:pending true }""" ;
  lr:consideration [ rdfs:label "a token can slide into the winning cell" ;
                     lr:pattern """?g gm:winningCell ?to . ?m tn:game ?g ; tn:by ?p ; gm:cell ?from""" ;
                     lr:weight 2 ; lr:hard true ] ;
  lr:combine lr:Sum ;
  lr:params "g p m from to" ;
  lr:delete """?m gm:cell ?from""" ;
  lr:insert """?m gm:cell ?to""" .
'''

# The position: 6 moves, so it is Alice's turn (even). Alice has c_0_0, c_0_1 (two in a row) and a
# spare token at c_2_2; the top row's third cell c_0_2 is empty, so Alice's winningCell is c_0_2.
SHEET = PFX + '''
ttt:alice a tn:Player ; rdfs:label "Alice" .
ttt:bob a tn:Player ; rdfs:label "Bob" .
ttt:g a gm:Game ; gm:board ttt:board ; tn:player ttt:alice , ttt:bob ; tn:startWith ttt:alice .

ttt:m1 a tn:Move ; tn:game ttt:g ; tn:by ttt:alice ; gm:cell ttt:c_0_0 .
ttt:m2 a tn:Move ; tn:game ttt:g ; tn:by ttt:bob   ; gm:cell ttt:c_1_1 .
ttt:m3 a tn:Move ; tn:game ttt:g ; tn:by ttt:alice ; gm:cell ttt:c_0_1 .
ttt:m4 a tn:Move ; tn:game ttt:g ; tn:by ttt:bob   ; gm:cell ttt:c_1_0 .
ttt:m5 a tn:Move ; tn:game ttt:g ; tn:by ttt:alice ; gm:cell ttt:c_2_2 .
ttt:m6 a tn:Move ; tn:game ttt:g ; tn:by ttt:bob   ; gm:cell ttt:c_2_0 .
'''


def build(root: Path, model: str) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    shutil.copytree(TTT / "layers", root / "layers")            # turn, grid, game, requests, boolean
    shutil.copyfile(TTT / "knowledge.ttl", root / "knowledge.ttl")   # the 3x3 board and its lines
    (root / "model.ttl").write_text(model)
    (root / "sheet.ttl").write_text(SHEET)
    return Engine(Project.load(root, persist=False))


def moves(eng: Engine) -> set:
    return set(eng.sheet.subjects(RDF.type, TN.Move))


def run() -> bool:
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)

        # the variant: sliding wins
        eng = build(root / "slide", PFX + APP + SLIDE)
        eng.step()
        w_slide = (TT.g, GM.winner, TT.alice) in eng.derived.graph
        n_slide = len(moves(eng))
        moved = (TT.m5, GM.cell, TT.c_0_2) in eng.sheet and (TT.m5, GM.cell, TT.c_2_2) not in eng.sheet

        # the control: the ordinary game -- placing wins, and the same judge fires
        ctl = build(root / "place", PFX + APP)
        ctl.step()
        w_place = (TT.g, GM.winner, TT.alice) in ctl.derived.graph
        n_place = len(moves(ctl))

        print(f"  slide (the variant): winner Alice={w_slide}  moves={n_slide}  "
              f"a token slid into the line={moved}")
        print(f"  place (the control): winner Alice={w_place}  moves={n_place}  "
              f"(one more move: a new token)")
        print()
        print("  the same `gm:judgeWin` fired both times -- the derived layer is agnostic to")
        print("  *how* a token arrived (place or slide). The move was one ActionProposer node;")
        print("  `gm:winningCell` (the threat judge) was reused, unmodified.")

        ok = w_slide and w_place and moved and n_slide == 6 and n_place == 7
        if ok:
            print("\nPASS: a slide move composes over the shared derived layer -- the win judge, the")
            print("  threat judge and the game pack are reused; only the move node is new.")
            print("\n  Caveat (the finding): \"place or slide\" is degenerate -- placing always works,")
            print("  so the slide changes nothing about who wins. A *meaningful* variant must")
            print("  *restrict* placing, and that forks the `game` pack, because it bundles its")
            print("  judges with its moves. The lever is to factor the pack along the axis you vary.")
        else:
            print("\nFAIL: the slide did not compose as expected.")
        return ok


def check() -> int:
    print("bench_slide -- \"place or move\": does the derived layer compose? (games.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
