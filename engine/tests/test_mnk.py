"""The m,n,k family: tic-tac-toe and four-in-a-row, lowered onto three inner packs.

This is the exercise for the lowering: the packs `turn` (alternation), `grid` (the geometry) and
`game` (win, draw, threats, the moves, the questions) carry everything; an *app* adds only its board
(m, n, k) and which cells are playable. Both apps reuse the same three packs byte for byte, which is
what makes the inner packs real. And the questions ("how many turns", "who is winning most") are
goals answered by judges before a turn is played.
"""

from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path

import pytest
from rdflib import Literal, Namespace, RDF, URIRef

from loopingrules.engine import Engine
from loopingrules.project import Project

EX = Path(__file__).resolve().parents[2] / "examples"
TTT = EX / "tic-tac-toe"
C4 = EX / "four-in-a-row"
PACKS = ("turn", "grid", "game")

LR = Namespace("https://loopingrules.org/ns#")
TN = Namespace("https://loopingrules.org/turn#")
GM = Namespace("https://loopingrules.org/game#")
GD = Namespace("https://loopingrules.org/grid#")

# The two rules an app supplies, copied here so the inline boards can use them.
PLAYABLE_TTT = """
@prefix lr: <https://loopingrules.org/ns#> .
@prefix gm: <https://loopingrules.org/game#> .
@prefix tn: <https://loopingrules.org/turn#> .
@prefix gd: <https://loopingrules.org/grid#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix ex: <https://example.org/def#> .
ex:playable a lr:Judge ; rdfs:label "cells you may play" ;
  lr:query \"\"\"CONSTRUCT { ?g gm:playable ?cell }
             WHERE { ?g a gm:Game ; gm:board ?b . ?b gd:cell ?cell .
                     FILTER NOT EXISTS { ?g gm:over true }
                     FILTER NOT EXISTS { ?m tn:game ?g ; gm:cell ?cell } }\"\"\" .
"""


def load(path: Path) -> Engine:
    return Engine(Project.load(path, persist=False))


def _board(prefix: str, base: str, cols: int, rows: int, win: int) -> str:
    spec = importlib.util.spec_from_file_location("gen_board", EX / "grid" / "gen_board.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.board_turtle(base, prefix, cols, rows, win)


def _inline(tmp_path: Path, sheet_body: str, m: int = 3, n: int = 3, k: int = 3) -> Engine:
    """A project made of the three packs, a generated 3x3 board and the given sheet."""
    for name in PACKS:
        shutil.copytree(EX / name, tmp_path / "layers" / name)
    (tmp_path / "knowledge.ttl").write_text(_board("b", "https://example.org/b#", m, n, k))
    (tmp_path / "model.ttl").write_text(PLAYABLE_TTT)
    (tmp_path / "sheet.ttl").write_text(
        "@prefix b: <https://example.org/b#> . @prefix gm: <https://loopingrules.org/game#> . "
        "@prefix tn: <https://loopingrules.org/turn#> . @prefix gd: <https://loopingrules.org/grid#> . "
        "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n" + sheet_body)
    return load(tmp_path)


# --- the apps load clean ---------------------------------------------------

def test_both_apps_load_with_no_warnings():
    for path in (TTT, C4):
        eng = load(path)
        assert eng.lint == [], f"{path.name}: {eng.lint}"
        assert eng.algorithm_notes() == {}
        assert {p.name for p in eng.action_proposers} == {"win now", "block", "develop"}


def test_a_game_needs_no_declared_goal_to_start(tmp_path):
    # the packs alone decide: with a board and two players, the turns judge gives a first turn.
    eng = _inline(tmp_path,
                  "b:a a tn:Player . b:c a tn:Player . "
                  "b:g a gm:Game ; gm:board b:board ; tn:player b:a , b:c ; tn:startWith b:a .")
    assert (URIRef("https://example.org/b#g"), TN.turnOf, URIRef("https://example.org/b#a")) in eng.view


# --- the questions are goals, answered before a turn -----------------------

def test_the_questions_are_answered_before_the_first_move():
    eng = load(TTT)
    T = Namespace("https://example.org/ttt#")
    assert list(eng.view.objects(T.q1, GM.answer)) == [Literal(0)]           # turns of g1, none yet
    assert list(eng.view.objects(T.q2, GM.answer)) == [Literal("no wins yet")]
    for q in (T.q1, T.q2):
        assert (q, LR.reached, Literal(True)) in eng.view


def test_an_unanswered_question_holds_the_moves_back(tmp_path):
    # a question no judge can answer is a goal still open, so no turn is played.
    body = ("b:a a tn:Player . b:c a tn:Player . b:a gm:caution 1 . "
            "b:g a gm:Game ; gm:board b:board ; tn:player b:a , b:c ; tn:startWith b:a . "
            "b:q a gm:Question ; gm:asks gm:SomethingNobodyAnswers .")
    eng = _inline(tmp_path, body)
    assert eng.step().status == "done"
    assert list(eng.view.subjects(RDF.type, TN.Move)) == []  # nothing was played


def test_a_question_that_can_be_answered_is_reached_and_play_continues(tmp_path):
    body = ("b:a a tn:Player . b:c a tn:Player . b:a gm:caution 1 . "
            "b:g a gm:Game ; gm:board b:board ; tn:player b:a , b:c ; tn:startWith b:a . "
            "b:q a gm:Question ; gm:asks gm:TurnsPlayed ; gm:of b:g .")
    eng = _inline(tmp_path, body)
    assert (URIRef("https://example.org/b#q"), LR.reached, Literal(True)) in eng.view
    assert eng.step().status == "applied"


# --- the turns alternate ---------------------------------------------------

def test_turns_alternate_from_the_who_started():
    eng = load(TTT)
    T = Namespace("https://example.org/ttt#")
    assert (T.g1, TN.turnOf, T.alice) in eng.view            # even moves: the starter
    assert (T.g2, TN.turnOf, T.bob) in eng.view              # g2 starts with bob
    before = {g: p for g, p in eng.view.subject_objects(TN.turnOf)}
    app, _ = eng.decide_actions()
    game = app.bindings["g"]
    eng.apply(app, run_tools=False)
    eng.refresh()
    after = {g: p for g, p in eng.view.subject_objects(TN.turnOf)}
    assert after[game] != before[game]                       # the turn passed to the other player
    assert eng.view.value(game, TN.turns) == Literal(1)


# --- the override: a winning move cannot be outbid -------------------------

def test_the_override_plays_the_win_not_the_block(tmp_path):
    # a (the starter) has two in a row on y=0 and can win at c_2_0; c threatens on y=1.
    body = (
        "b:a a tn:Player . b:c a tn:Player . b:a gm:caution 1 . b:c gm:caution 1 . "
        "b:g a gm:Game ; gm:board b:board ; tn:player b:a , b:c ; tn:startWith b:a . "
        "b:m1 a tn:Move ; tn:game b:g ; tn:by b:a ; gm:cell b:c_0_0 . "
        "b:m2 a tn:Move ; tn:game b:g ; tn:by b:c ; gm:cell b:c_0_1 . "
        "b:m3 a tn:Move ; tn:game b:g ; tn:by b:a ; gm:cell b:c_1_0 . "
        "b:m4 a tn:Move ; tn:game b:g ; tn:by b:c ; gm:cell b:c_1_1 .")
    eng = _inline(tmp_path, body)
    B = Namespace("https://example.org/b#")
    assert (B.g, GM.winningCell, B.c_2_0) in eng.view   # a can win here
    assert (B.g, GM.blockingCell, B.c_2_1) in eng.view  # c threatens here
    app, report = eng.decide_actions()
    assert app.operation.name == "win now"              # the override beat the block
    cells = {o for _s, p, o in app.inserts if p == GM.cell}
    assert cells == {B.c_2_0}
    # and the block was live: it offered the other cell (the not-chosen side of the decision)
    offered = {(r.proposer, r.bindings.get("cell")) for r in report.records}
    assert ("block", B.c_2_1) in offered


# --- four in a row: the pieces fall ----------------------------------------

def test_pieces_fall_to_the_lowest_empty_cell():
    eng = load(C4)
    C = Namespace("https://example.org/c4#")
    # three games share one board, so the height is counted per (game, column). In every column the
    # nth move of that game there sits at height n-1.
    from collections import Counter
    height = Counter()
    for _ in range(200):
        app, _ = eng.decide_actions()
        if app is None:
            break
        game = app.bindings["g"]
        cell = next(o for _s, p, o in app.inserts if p == GM.cell)
        x = next(eng.view.objects(cell, GD.x))
        y = next(eng.view.objects(cell, GD.y))
        assert y == Literal(height[(game, x)]), f"{cell} in {game} is not the lowest empty in its column"
        height[(game, x)] += 1
        eng.apply(app, run_tools=False)
        eng.refresh()
    for g in (C.g1, C.g2, C.g3):
        assert (g, GM.over, Literal(True)) in eng.view


# --- several games, tallied, and asked about -------------------------------

def test_several_games_are_won_and_tallied():
    eng = load(C4)
    C = Namespace("https://example.org/c4#")
    assert eng.run(max_ticks=200).status == "done"
    wins = {p: n for p, n in eng.view.subject_objects(GM.wins)}
    assert sum(int(n) for n in wins.values()) == 3            # every game has a winner
    leader = list(eng.view.objects(C.q2, GM.answer))
    assert leader and max(int(wins[p]) for p in leader) == max(int(n) for n in wins.values())


def test_the_turn_question_counts_a_games_own_turns():
    eng = load(C4)
    C = Namespace("https://example.org/c4#")
    eng.run(max_ticks=3)                                       # a few moves, across the games
    total = sum(int(n) for _g, n in eng.view.subject_objects(TN.turns))
    assert total == 3
    assert list(eng.view.objects(C.q1, GM.answer)) == [Literal(eng.view.value(C.g1, TN.turns))]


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
    # an inner pack that named its game would be a pack in name only; the names live in the apps.
    forbidden = ("tic-tac-toe", "tictactoe", "four-in-a-row", "four in a row", "gravity",
                 "example.org/ttt", "example.org/c4", "connect four", "connect4")
    for name in PACKS:
        for f in (EX / name).rglob("*.ttl"):
            text = f.read_text(encoding="utf-8").lower()
            hits = [w for w in forbidden if w in text]
            assert not hits, f"{f.name} names a particular game: {hits}"
