"""The router: a prompt reaches the right machine (doc/notes/router.md).

The **first** thing a prompt meets is not the assembler -- it is the router. It returns a **(context,
verb)**: which machine the message is for (a machine on the sheet, the ask waist, or the assembler) and
what it wants. The routing is **vocabulary-first**: a small fixed **routing vocabulary** decides the verb,
and each context's **surface vocabulary** (derived on the fly, re-exposing the packs it uses) decides the
context. A shared word is the honest **ask**.
"""

from __future__ import annotations

from rdflib import Namespace, RDF

from loopingrules.engine import Engine
from loopingrules.nl import create
from loopingrules.project import Project
from loopingrules.router import contexts, route, score, verb

A = Namespace("https://example.org/alpha#")
B = Namespace("https://example.org/beta#")
D = Namespace("https://example.org/d#")

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . "
       "@prefix a: <https://example.org/alpha#> . @prefix b: <https://example.org/beta#> . "
       "@prefix d: <https://example.org/d#> . @prefix gm: <https://loopingrules.org/game#> . "
       "@prefix gd: <https://loopingrules.org/grid#> . @prefix tn: <https://loopingrules.org/turn#> . "
       "@prefix req: <https://loopingrules.org/request#> . "
       "@prefix sh: <http://www.w3.org/ns/shacl#> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

KNOWLEDGE = PFX + (
    'a:boardA a gd:Board ; rdfs:label "alpha arena" .\n'
    'a:c_0_0 a gd:Cell ; gd:x 0 ; gd:y 0 . a:boardA gd:cell a:c_0_0 .\n'
    'a:c_0_1 a gd:Cell ; gd:x 0 ; gd:y 1 . a:boardA gd:cell a:c_0_1 .\n'
    'b:boardB a gd:Board ; rdfs:label "beta arena" .\n'
    'b:c_0_0 a gd:Cell ; gd:x 0 ; gd:y 0 . b:boardB gd:cell b:c_0_0 .\n'
    'b:c_0_1 a gd:Cell ; gd:x 0 ; gd:y 1 . b:boardB gd:cell b:c_0_1 .\n'
    # the geometry's axes, as data (the grid pack): a position composes into a cell
    'gd:column a lr:Axis ; lr:coordinate gd:x ; lr:lowWord "left" ; lr:highWord "right" .\n'
    'gd:row a lr:Axis ; lr:coordinate gd:y ; lr:lowWord "bottom" , "lower" ; lr:highWord "top" , "upper" .\n'
    # the machine's **input surface**: a command instantiates `d:Move` and fills `d:cell`
    "d:MoveShape a sh:NodeShape ; sh:targetClass d:Move ;\n"
    "  sh:property [ sh:path d:cell ; lr:input true ; sh:class gd:Cell ] .\n")

SHEET = PFX + (
    'a:gA a gm:Game ; gm:board a:boardA ; rdfs:label "alpha game" ; tn:player d:p .\n'
    'b:gB a gm:Game ; gm:board b:boardB ; rdfs:label "beta game" ; tn:player d:p .\n'
    # a **shared** player, linking cells of *both* boards -- the walk must not cross it
    "d:p a tn:Player ; gm:likes a:c_0_0 , b:c_0_0 .\n"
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


# --- the walk follows the machine's structure, not every edge -------------------------------------

def test_a_shared_player_does_not_bleed_the_contexts(tmp_path):
    # the shared player `d:p` likes a cell of *each* board; the walk stops at a non-machine node, so
    # alpha's context never picks up beta's words (router.md Finding 1)
    vocab_a = next(c.vocab for c in contexts(_engine(tmp_path)) if c.name == "alpha")
    assert "alpha arena" in vocab_a and "beta arena" not in vocab_a


# --- the input surface: a routed message lands ----------------------------------------------------

def test_create_instantiates_and_fills_the_input_surface(tmp_path):
    got = create(_engine(tmp_path), "put a mark on c 0 0", D.Move, scope={A.c_0_0})
    assert any(p == RDF.type and o == D.Move for _s, p, o in got["triples"])
    assert any(p == D.cell and o == A.c_0_0 for _s, p, o in got["triples"])


def test_create_is_scoped_to_the_context(tmp_path):
    # the same words name a cell of *each* board; the scope is the chosen context's own material
    engine = _engine(tmp_path)
    assert any(o == A.c_0_0 for _s, p, o in create(engine, "on c 0 0", D.Move, scope={A.c_0_0})["triples"]
               if p == D.cell)
    assert any(o == B.c_0_0 for _s, p, o in create(engine, "on c 0 0", D.Move, scope={B.c_0_0})["triples"]
               if p == D.cell)


def test_a_routed_position_lands_the_contexts_own_corner(tmp_path):
    # a **position** ("the upper left corner") is composed by the grid's geometry, per scope: the same
    # words land each board's own cell (`doc/notes/router.md` §7)
    engine = _engine(tmp_path)

    def cell(scope):
        return [o for _s, p, o in create(engine, "put a mark on the upper left corner", D.Move,
                                         scope=scope)["triples"] if p == D.cell]

    assert cell({A.boardA, A.c_0_0, A.c_0_1}) == [A.c_0_1]
    assert cell({B.boardB, B.c_0_0, B.c_0_1}) == [B.c_0_1]
