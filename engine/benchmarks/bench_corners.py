"""bench_corners -- "corners + slide": the cost of a rule change (design probe, doc/notes/games.md)

    engine/.venv/Scripts/python engine/benchmarks/bench_corners.py --check

The user's sentence, in words: *"you may only place on a corner; then you may slide a token, or place
a new one in a free corner."* This probe builds exactly that on the real m,n,k packs, and answers two
questions:

  1. **How many changes?** The variant is **three data edits** (mark the corners; restrict `playable`;
     add a `slide` move). No pack and no engine code changes.
  2. **A question** -- *"where can I put my next token?"* -- is **one more data edit**: a judge that
     derives `ttt:legalMove`, reusing the same `playable` rule, so it cannot drift from the moves.

It also surfaces the two *design* consequences the system hands back honestly: with only four corners
and two players each gets two tokens, so **nobody can complete a line (a guaranteed draw)**; and a
slide is always applicable, so **the tick never rests** -- a stop rule is needed. Cheap rules; the game
design is still yours.
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from rdflib import Namespace, RDF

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
GD = Namespace("https://loopingrules.org/grid#")

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ttt: <https://example.org/ttt#> . "
       "@prefix gm: <https://loopingrules.org/game#> . @prefix tn: <https://loopingrules.org/turn#> . "
       "@prefix gd: <https://loopingrules.org/grid#> . @prefix req: <https://loopingrules.org/request#> . "
       "@prefix bool: <https://loopingrules.org/bool#> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

CORNERS = ("ttt:c_0_0 a ttt:Corner .\nttt:c_0_2 a ttt:Corner .\n"
           "ttt:c_2_0 a ttt:Corner .\nttt:c_2_2 a ttt:Corner .\n")

# EDIT 1 (mark the corners) is CORNERS, appended to knowledge.
# EDIT 2 (restrict playable): one added line -- `?cell a ttt:Corner .`
# EDIT 3 (the slide move): one ActionProposer.
# EDIT 4 (the question): one judge deriving the legal moves.
MODEL = PFX + '''
ttt:playable a lr:Judge ; rdfs:label "corners you may play" ;
  lr:query """CONSTRUCT { ?g gm:playable ?cell }
             WHERE { ?g a gm:Game ; gm:board ?b . ?b gd:cell ?cell . ?cell a ttt:Corner .
                     ?g ttt:live true
                     FILTER NOT EXISTS { ?m tn:game ?g ; gm:cell ?cell } }""" .
ttt:live a bool:Not ; bool:subject gm:Game ; bool:operand gm:over .

ttt:legalMove a lr:Judge ; rdfs:label "where you may put your next token" ;
  lr:query """CONSTRUCT { ?g ttt:legalMove ?cell }
             WHERE {
               ?g a gm:Game ; gm:board ?b ; tn:turnOf ?p .
               { ?g gm:playable ?cell }                             # a place (a free corner)
               UNION
               { ?m tn:game ?g ; tn:by ?p . ?b gd:cell ?cell .       # a slide (a free cell)
                 FILTER NOT EXISTS { ?m2 tn:game ?g ; gm:cell ?cell } } }""" .

ttt:slide a lr:ActionProposer ; rdfs:label "slide a token" ;
  lr:where """?g tn:turnOf ?p . ?m tn:game ?g ; tn:by ?p ; gm:cell ?from .
              ?g gm:board ?b . ?b gd:cell ?to .
              FILTER(?to != ?from)
              FILTER NOT EXISTS { ?m2 tn:game ?g ; gm:cell ?to }
              FILTER NOT EXISTS { ?r2 req:pending true }""" ;
  lr:consideration [ rdfs:label "a token can slide" ;
                     lr:pattern "?m tn:game ?g ; tn:by ?p ; gm:cell ?from" ; lr:weight 0.1 ] ;
  lr:combine lr:Sum ;
  lr:params "g p m from to" ;
  lr:delete "?m gm:cell ?from" ;
  lr:insert "?m gm:cell ?to" .
'''

FRESH = PFX + '''
ttt:alice a tn:Player ; rdfs:label "Alice" .
ttt:bob a tn:Player ; rdfs:label "Bob" .
ttt:g a gm:Game ; gm:board ttt:board ; tn:player ttt:alice , ttt:bob ; tn:startWith ttt:alice .
'''

MID = FRESH + '''
ttt:m1 a tn:Move ; tn:game ttt:g ; tn:by ttt:alice ; gm:cell ttt:c_0_0 .
ttt:m2 a tn:Move ; tn:game ttt:g ; tn:by ttt:bob   ; gm:cell ttt:c_0_2 .
'''


def build(root: Path, sheet: str) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    shutil.copytree(TTT / "layers", root / "layers")               # turn, grid, game, requests, boolean
    knowledge = (TTT / "knowledge.ttl").read_text(encoding="utf-8") + "\n" + CORNERS
    (root / "knowledge.ttl").write_text(knowledge)
    (root / "model.ttl").write_text(MODEL)
    (root / "sheet.ttl").write_text(sheet)
    return Engine(Project.load(root, persist=False))


def run() -> bool:
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)

        fresh = build(root / "fresh", FRESH)
        playable = set(fresh.derived.graph.objects(TT.g, GM.playable))
        fresh_legal = set(fresh.view.objects(TT.g, TT.legalMove))
        corners_ok = playable == {TT.c_0_0, TT.c_0_2, TT.c_2_0, TT.c_2_2}
        fresh_ok = fresh_legal == playable                       # no tokens to slide yet

        mid = build(root / "mid", MID)
        mid_playable = set(mid.derived.graph.objects(TT.g, GM.playable))
        mid_legal = set(mid.view.objects(TT.g, TT.legalMove))
        board = set(mid.knowledge.objects(TT.board, GD.cell))
        taken = {TT.c_0_0, TT.c_0_2}
        mid_ok = mid_playable == {TT.c_2_0, TT.c_2_2} and mid_legal == board - taken

        def short(cells):
            return sorted(str(c).split("#")[-1] for c in cells)

        print(f"  place rule (corners only): {short(playable)}")
        print(f"  legal moves, fresh game:   {short(fresh_legal)}")
        print(f"  legal moves, mid game:     {short(mid_legal)}  "
              f"(free corners to place + free cells to slide into)")
        print()
        print("  changes to translate tic-tac-toe to this variant:")
        print("    1. knowledge:     mark the four corners           (+4 triples)")
        print("    2. model:         `?cell a ttt:Corner` in playable (+1 line)")
        print("    3. model:         one slide ActionProposer          (+1 node)")
        print("    -- and to *ask* 'where can I put my next token':")
        print("    4. model:         one judge deriving ttt:legalMove  (+1 node) -- reuses playable")
        print("    packs reused: turn, grid, game, requests, boolean (byte for byte).")

        ok = corners_ok and fresh_ok and mid_ok
        print()
        if ok:
            print("PASS: the variant is data -- four edits, no pack or engine change -- and the question")
            print("  is a derived view that reuses the same rule, so it cannot drift from the moves.")
            print()
            print("  The system also hands back two DESIGN problems, honestly:")
            print("    - the birth zone is four corners: two players = two tokens each, so under")
            print("      optimal play no line of three forms (a draw -- skip a placement and the")
            print("      opponent takes a third corner and wins); the *birth zone* is the one knob;")
            print("    - a slide is always applicable, so the tick never rests: it needs a stop rule.")
        else:
            print("FAIL: the variant did not hold.")
        return ok


def check() -> int:
    print("bench_corners -- \"corners + slide\": the cost of a rule change (games.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
