"""The router: a prompt reaches the right machine (doc/notes/router.md).

The **first** thing a prompt meets is not the assembler -- it is the router. It returns a **(context,
verb)**: which machine the message is for (a machine on the sheet, the ask waist, or the assembler) and
what it wants. The routing is **vocabulary-first**: a small fixed **routing vocabulary** decides the verb,
and each context's **surface vocabulary** (derived on the fly, re-exposing the packs it uses) decides the
context. A shared word is the honest **ask**.
"""

from __future__ import annotations

from rdflib import Graph

from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.router import contexts, route, score, verb

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . "
       "@prefix a: <https://example.org/alpha#> . @prefix b: <https://example.org/beta#> . "
       "@prefix d: <https://example.org/d#> . @prefix gm: <https://loopingrules.org/game#> . "
       "@prefix gd: <https://loopingrules.org/grid#> . @prefix tn: <https://loopingrules.org/turn#> . "
       "@prefix req: <https://loopingrules.org/request#> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

KNOWLEDGE = PFX + (
    'a:boardA a gd:Board ; rdfs:label "alpha arena" .\n'
    'b:boardB a gd:Board ; rdfs:label "beta arena" .\n')

SHEET = PFX + (
    'a:gA a gm:Game ; gm:board a:boardA ; rdfs:label "alpha game" ; tn:player d:p .\n'
    'b:gB a gm:Game ; gm:board b:boardB ; rdfs:label "beta game" ; tn:player d:p .\n'
    "d:q a req:Request ; req:wants d:mostWins .\n"
    'd:mostWins rdfs:label "who is winning" .\n')


def _engine(tmp_path) -> Engine:
    (tmp_path / "knowledge.ttl").write_text(KNOWLEDGE, encoding="utf-8")
    (tmp_path / "sheet.ttl").write_text(SHEET, encoding="utf-8")
    (tmp_path / "model.ttl").write_text(PFX, encoding="utf-8")
    return Engine(Project.load(tmp_path, persist=False))


# --- the fixed routing vocabulary: the verb -------------------------------------------------------

def test_a_command_cue_decides_the_verb():
    assert verb("place a piece on the board") == "run"
    assert verb("put a mark there") == "run"


def test_a_question_cue_decides_the_verb():
    assert verb("who is winning") == "question"
    assert verb("how many cells") == "question"


def test_a_domain_word_is_not_a_kind_cue():
    # "in a row" belongs to the game, not to the router -- it must not cue a description
    assert verb("four in a row") is None
    assert verb("a board with four in a row") is None


def test_a_description_cue_decides_the_verb():
    assert verb("a game where the pieces fall") == "assemble"


# --- the per-context vocabulary, and the route ----------------------------------------------------

def test_contexts_are_the_two_machines_and_the_ask(tmp_path):
    ctxs = contexts(_engine(tmp_path))
    kinds = sorted((c.name, c.kind) for c in ctxs)
    assert kinds == [("alpha", "run"), ("ask", "question"), ("beta", "run")]


def test_two_machines_are_separated_by_their_own_words(tmp_path):
    engine = _engine(tmp_path)
    got = route(engine, "place a piece in the alpha game")
    assert got["verb"] == "run" and got["context"] == "alpha"


def test_a_shared_word_is_an_ask(tmp_path):
    # "board" is in both machines' vocabulary (its type's word), so the pick is ambiguous
    got = route(_engine(tmp_path), "place a piece on the board")
    assert got["verb"] == "run" and got["context"] is None and "ambiguous" in got["why"]


def test_a_question_routes_to_the_ask(tmp_path):
    got = route(_engine(tmp_path), "who is winning")
    assert got["verb"] == "question" and got["context"] == "ask"


def test_a_gap_is_an_ask(tmp_path):
    got = route(_engine(tmp_path), "hmm")
    assert got["verb"] == "ask" and got["context"] is None


def test_a_word_no_context_has_is_an_ask(tmp_path):
    got = route(_engine(tmp_path), "place a piece on the zzz")
    assert got["verb"] == "run" and got["context"] is None and "no words match" in got["why"]


def test_a_context_that_does_not_serve_the_verb_is_not_eligible(tmp_path):
    # the assembler serves *assemble*; with no assembler loaded, a description has no context
    got = route(_engine(tmp_path), "a game where the pieces fall")
    assert got["verb"] == "assemble" and got["context"] is None


def test_the_score_is_the_matched_words(tmp_path):
    vocab = {"alpha arena", "board"}
    assert score("place on the alpha arena", vocab)[2] == ["alpha arena"]
    assert score("place on the board", vocab)[2] == ["board"]


def test_routing_is_a_read(tmp_path):
    engine = _engine(tmp_path)
    before = set(engine.sheet)
    for s in ("place a piece in the alpha game", "who is winning", "a game where the pieces fall"):
        route(engine, s)
    assert set(engine.sheet) == before
