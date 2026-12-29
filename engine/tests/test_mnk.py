"""The m,n,k family: tic-tac-toe and four-in-a-row, lowered onto inner packs.

The packs `turn` (alternation), `grid` (the geometry), `game` (win, draw, threats, the moves) and
`requests` (the request/answer waist) carry everything; an app adds only its board (m, n, k) and
which cells are playable. Both apps reuse the same four packs byte for byte.

The questions are `req:Request`s — goals. A domain's resolver is a **winning action proposer** that
MATERIALISES the answer on the sheet (durable); the requests pack closes the request and says the
answer. The moves wait until no request is open: the game's reader (doc/notes/ask.md).
"""

from __future__ import annotations

import importlib.util
import shutil
from collections import Counter
from pathlib import Path

from rdflib import Literal, Namespace, RDF, URIRef

from loopingrules.engine import Engine
from loopingrules.project import Project

EX = Path(__file__).resolve().parents[2] / "examples"
TTT = EX / "tic-tac-toe"
C4 = EX / "four-in-a-row"
PACKS = ("turn", "grid", "game", "requests", "boolean")
RESOLVERS = {"answer: how many turns", "answer: who is winning most", "answer: no wins yet"}
MOVES = {"win now", "block", "develop"}

LR = Namespace("https://loopingrules.org/ns#")
TN = Namespace("https://loopingrules.org/turn#")
GM = Namespace("https://loopingrules.org/game#")
GD = Namespace("https://loopingrules.org/grid#")
REQ = Namespace("https://loopingrules.org/request#")

PREFIXES = (
    "@prefix lr: <https://loopingrules.org/ns#> . @prefix gm: <https://loopingrules.org/game#> . "
    "@prefix tn: <https://loopingrules.org/turn#> . @prefix gd: <https://loopingrules.org/grid#> . "
    "@prefix req: <https://loopingrules.org/request#> . "
    "@prefix sh: <http://www.w3.org/ns/shacl#> . "
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

PLAYABLE = {
    "empty": """
ex:playable a lr:Judge ; rdfs:label "cells you may play" ;
  lr:query \"\"\"CONSTRUCT { ?g gm:playable ?cell }
             WHERE { ?g a gm:Game ; gm:board ?b . ?b gd:cell ?cell .
                     FILTER NOT EXISTS { ?g gm:over true }
                     FILTER NOT EXISTS { ?m tn:game ?g ; gm:cell ?cell } }\"\"\" .
""",
    "gravity": """
ex:playable a lr:Judge ; rdfs:label "cells you may drop into" ;
  lr:query \"\"\"CONSTRUCT { ?g gm:playable ?cell }
             WHERE { ?g a gm:Game ; gm:board ?b . ?b gd:cell ?cell . ?cell gd:x ?x ; gd:y ?y .
                     FILTER NOT EXISTS { ?g gm:over true }
                     FILTER NOT EXISTS { ?m tn:game ?g ; gm:cell ?cell }
                     FILTER NOT EXISTS { ?b gd:cell ?below . ?below gd:x ?x ; gd:y ?y2 . FILTER(?y2 < ?y)
                                         FILTER NOT EXISTS { ?m2 tn:game ?g ; gm:cell ?below } } }\"\"\" .
""",
}
MODEL = "@prefix ex: <https://example.org/def#> .\n" + PREFIXES


def load(path: Path) -> Engine:
    return Engine(Project.load(path, persist=False))


def _board(prefix: str, base: str, cols: int, rows: int, win: int) -> str:
    spec = importlib.util.spec_from_file_location("gen_board", EX / "grid" / "gen_board.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.board_turtle(base, prefix, cols, rows, win)


def _inline(tmp_path: Path, sheet_body: str, m: int = 3, n: int = 3, k: int = 3,
            playable: str = "empty") -> Engine:
    """A project of the four packs, a generated board and the given sheet (no requests unless asked)."""
    for name in PACKS:
        shutil.copytree(EX / name, tmp_path / "layers" / name)
    (tmp_path / "knowledge.ttl").write_text(_board("b", "https://example.org/b#", m, n, k))
    (tmp_path / "model.ttl").write_text(MODEL + PLAYABLE[playable])
    (tmp_path / "sheet.ttl").write_text(PREFIXES + "@prefix b: <https://example.org/b#> .\n" + sheet_body)
    return load(tmp_path)


# --- the apps load clean ---------------------------------------------------

def test_both_apps_load_with_no_warnings():
    for path in (TTT, C4):
        eng = load(path)
        assert eng.lint == [], f"{path.name}: {eng.lint}"
        assert eng.algorithm_notes() == {}
        names = {p.name for p in eng.action_proposers}
        assert MOVES | RESOLVERS | {"close the request", "say the answer"} <= names


# --- the request/answer waist ----------------------------------------------

def test_a_request_is_answered_by_a_winning_resolver():
    eng = load(TTT)
    app, report = eng.decide_actions()
    assert app is not None and app.operation.name in RESOLVERS   # not a move: a request is open
    assert not (MOVES & {r.proposer for r in report.records})    # the moves are held back


def test_an_answer_is_materialised_on_the_sheet_and_the_request_closes():
    eng = load(TTT)
    T = Namespace("https://example.org/ttt#")
    eng.run(max_ticks=12)
    # the answer is STATED on the sheet (durable), not merely derived (doc/notes/ask.md)
    assert (T.q1, REQ.answer, Literal(0)) in eng.sheet
    assert (T.q1, REQ.answer, Literal(0)) not in eng.derived.graph
    assert eng.sheet.value(T.q1, LR.status) == LR.Done
    assert eng.sheet.value(T.q2, LR.status) == LR.Done
    # and it was said on lr:out
    said = [str(t) for _s, p, t in eng.sheet.triples((None, LR.text, None))]
    assert any("how many turns have been played: 0" == s for s in said)
    assert any("no wins yet" in s for s in said)


def test_an_unanswerable_request_holds_the_moves_back(tmp_path):
    # a request whose want no resolver matches stays open, so no turn is played.
    body = ("b:a a tn:Player . b:c a tn:Player . b:a gm:caution 1 . "
            "b:g a gm:Game ; gm:board b:board ; tn:player b:a , b:c ; tn:startWith b:a . "
            "b:q a req:Request ; req:wants b:nobodyAnswersThis ; lr:status lr:Pending .")
    eng = _inline(tmp_path, body)
    assert eng.step().status == "done"
    assert list(eng.view.subjects(RDF.type, TN.Move)) == []
    assert eng.sheet.value(URIRef("https://example.org/b#q"), LR.status) == LR.Pending


def test_the_answer_is_a_snapshot_while_the_view_moves():
    eng = load(TTT)
    T = Namespace("https://example.org/ttt#")
    eng.run(max_ticks=200)                                       # asks at t0, answers, then plays
    assert (T.q1, REQ.answer, Literal(0)) in eng.sheet           # the answer is frozen at ask time
    assert int(eng.view.value(T.g1, TN.turns)) > 0               # the live view has moved on
    assert (T.g1, GM.over, Literal(True)) in eng.view            # and the game is over


def test_a_request_asked_after_play_gets_the_leader():
    eng = load(C4)
    C = Namespace("https://example.org/c4#")
    eng.run(max_ticks=300)
    q = URIRef("https://example.org/c4#later")
    eng.edit(add=[(q, RDF.type, REQ.Request), (q, REQ.wants, GM.mostWins), (q, LR.status, LR.Pending)])
    eng.run(max_ticks=20)
    wins = {p: int(n) for p, n in eng.view.subject_objects(GM.wins)}
    leader = eng.sheet.value(q, REQ.answer)
    assert leader is not None and wins[leader] == max(wins.values())


# --- the turns alternate ---------------------------------------------------

def test_turns_alternate_from_the_who_started(tmp_path):
    eng = _inline(tmp_path,
                  "b:a a tn:Player . b:c a tn:Player . "
                  "b:g a gm:Game ; gm:board b:board ; tn:player b:a , b:c ; tn:startWith b:a .")
    B = Namespace("https://example.org/b#")
    assert (B.g, TN.turnOf, B.a) in eng.view
    app, _ = eng.decide_actions()
    eng.apply(app, run_tools=False)
    eng.refresh()
    assert eng.view.value(B.g, TN.turns) == Literal(1)
    assert (B.g, TN.turnOf, B.c) in eng.view                       # passed to the other player


# --- the override: a winning move cannot be outbid -------------------------

def test_the_override_plays_the_win_not_the_block(tmp_path):
    body = (
        "b:a a tn:Player . b:c a tn:Player . b:a gm:caution 1 . b:c gm:caution 1 . "
        "b:g a gm:Game ; gm:board b:board ; tn:player b:a , b:c ; tn:startWith b:a . "
        "b:m1 a tn:Move ; tn:game b:g ; tn:by b:a ; gm:cell b:c_0_0 . "
        "b:m2 a tn:Move ; tn:game b:g ; tn:by b:c ; gm:cell b:c_0_1 . "
        "b:m3 a tn:Move ; tn:game b:g ; tn:by b:a ; gm:cell b:c_1_0 . "
        "b:m4 a tn:Move ; tn:game b:g ; tn:by b:c ; gm:cell b:c_1_1 .")
    eng = _inline(tmp_path, body)
    B = Namespace("https://example.org/b#")
    assert (B.g, GM.winningCell, B.c_2_0) in eng.view
    assert (B.g, GM.blockingCell, B.c_2_1) in eng.view
    app, report = eng.decide_actions()
    assert app.operation.name == "win now"
    assert {o for _s, p, o in app.inserts if p == GM.cell} == {B.c_2_0}
    assert ("block", B.c_2_1) in {(r.proposer, r.bindings.get("cell")) for r in report.records}


# --- four in a row: the pieces fall ----------------------------------------

def test_pieces_fall_to_the_lowest_empty_cell(tmp_path):
    eng = _inline(tmp_path,
                  "b:a a tn:Player . b:c a tn:Player . "
                  "b:g a gm:Game ; gm:board b:board ; tn:player b:a , b:c ; tn:startWith b:a .",
                  m=7, n=6, k=4, playable="gravity")
    B = Namespace("https://example.org/b#")
    height = Counter()
    for _ in range(60):
        app, _ = eng.decide_actions()
        if app is None:
            break
        cells = [o for _s, p, o in app.inserts if p == GM.cell]
        if cells:                                                  # a move, not a resolver
            cell = cells[0]
            x = next(eng.view.objects(cell, GD.x))
            y = next(eng.view.objects(cell, GD.y))
            assert y == Literal(height[x]), f"{cell} is not the lowest empty in its column"
            height[x] += 1
        eng.apply(app, run_tools=False)
        eng.refresh()
    assert (B.g, GM.over, Literal(True)) in eng.view


# --- several games, tallied ------------------------------------------------

def test_several_games_are_won_and_tallied():
    eng = load(C4)
    assert eng.run(max_ticks=300).status == "done"
    wins = {p: int(n) for p, n in eng.view.subject_objects(GM.wins)}
    assert sum(wins.values()) == 3                                 # every game has a winner


# --- the lowering: the same packs, byte for byte ---------------------------

def test_the_two_apps_share_the_packs_byte_for_byte():
    def files(root: Path):
        return sorted(f for f in root.rglob("*") if f.is_file() and "__pycache__" not in f.parts)

    for name in PACKS:
        lib = files(EX / name)
        assert lib, f"{name} has no files"
        for app in (TTT, C4):
            mine = files(app / "layers" / name)
            assert [f.relative_to(app / "layers" / name) for f in mine] == \
                   [f.relative_to(EX / name) for f in lib], f"{app.name}/{name}: different file set"
            for a, b in zip(mine, lib):
                assert a.read_bytes() == b.read_bytes(), f"{a} differs from the shared pack"


def test_the_packs_name_no_particular_game():
    forbidden = ("tic-tac-toe", "tictactoe", "four-in-a-row", "four in a row", "gravity",
                 "example.org/ttt", "example.org/c4", "connect four", "connect4")
    for name in PACKS:
        for f in (EX / name).rglob("*.ttl"):
            text = f.read_text(encoding="utf-8").lower()
            hits = [w for w in forbidden if w in text]
            assert not hits, f"{f.name} names a particular game: {hits}"
