"""Boolean algebra over predicates (doc/notes/boolean.md, `engine/loopingrules/boolean.py`).

A declared `bool:And` / `bool:Or` / `bool:Not` expression becomes a judge writing `?s <expr> true`
when it holds. The probes cover the real tic-tac-toe example; these are the unit properties.
"""

from __future__ import annotations

from pathlib import Path

from rdflib import Literal, Namespace, RDF

from loopingrules.engine import Engine
from loopingrules.project import Project

EX = Namespace("https://example.org/")
TT = Namespace("https://example.org/ttt#")
C4 = Namespace("https://example.org/c4#")
GM = Namespace("https://loopingrules.org/game#")
APPS = Path(__file__).resolve().parents[2] / "examples"

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/> . "
       "@prefix bool: <https://loopingrules.org/bool#> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

INLINE = '''
ex:T a rdfs:Class .
ex:both a bool:And ; bool:operand ex:f1 , ex:f2 .
ex:either a bool:Or ; bool:operand ex:f1 , ex:f2 .
ex:neither a bool:Not ; bool:subject ex:T ; bool:operand ex:f1 .
'''
INLINE_SHEET = PFX + '''
ex:x a ex:T ; ex:f1 true ; ex:f2 true .
ex:y a ex:T ; ex:f1 true .
ex:z a ex:T .
'''


def make(tmp_path, model: str, sheet: str) -> Engine:
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "model.ttl").write_text(PFX + model)
    (tmp_path / "sheet.ttl").write_text(sheet)
    return Engine(Project.load(tmp_path, persist=False))


def flags(eng: Engine, predicate) -> set:
    return set(eng.derived.graph.subjects(predicate, Literal(True)))


def test_and_or_not_match_their_truth_table(tmp_path):
    eng = make(tmp_path, INLINE, INLINE_SHEET)
    assert flags(eng, EX.both) == {EX.x}            # f1 and f2
    assert flags(eng, EX.either) == {EX.x, EX.y}    # f1 or f2
    assert flags(eng, EX.neither) == {EX.z}         # not f1 (bounded by ex:T)


def test_a_model_with_no_expression_adds_no_judge(tmp_path):
    eng = make(tmp_path, "ex:T a rdfs:Class .", INLINE_SHEET)
    assert not [d for d in eng.judges if str(d.iri).startswith("urn:lr:boolean")]


def test_a_not_without_a_subject_is_ignored(tmp_path):
    """A `Not` over every subject is unbounded, so it is not compiled (no judge, nothing derived)."""
    eng = make(tmp_path, "ex:none a bool:Not ; bool:operand ex:f1 .", INLINE_SHEET)
    assert not [d for d in eng.judges if str(d.iri).startswith("urn:lr:boolean")]
    assert flags(eng, EX.none) == set()


def test_tic_tac_toe_derives_live_and_open(tmp_path):
    """The real example declares `live = not over` and `open = live and playable`; a finished game
    is no longer live."""
    eng = Engine(Project.load(APPS / "tic-tac-toe", persist=False))
    games = set(eng.sheet.subjects(RDF.type, GM.Game))
    assert games and flags(eng, TT.live) == games and flags(eng, TT.open) == games

    eng.run(max_ticks=300)
    over = flags(eng, GM.over)
    assert over == games                                        # every game finished
    assert flags(eng, TT.live) == games - over == set()         # and so none is live
    assert flags(eng, TT.open) <= flags(eng, TT.live)           # open requires live


def test_four_in_a_row_reuses_the_pack(tmp_path):
    """The second consumer: the *same* `boolean` pack, with the app's own `c4:` words."""
    eng = Engine(Project.load(APPS / "four-in-a-row", persist=False))
    games = set(eng.sheet.subjects(RDF.type, GM.Game))
    assert games and flags(eng, C4.live) == games and flags(eng, C4.open) == games

    eng.run(max_ticks=400)
    over = flags(eng, GM.over)
    assert flags(eng, C4.live) == games - over
    assert flags(eng, C4.open) <= flags(eng, C4.live)
