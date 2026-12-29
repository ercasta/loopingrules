"""Translations: a shape read as another shape, only when the tick would otherwise stall
(doc/notes/translations.md).

The worked case is the m,n,k family. A resolver answers "which cell is most central?" -- but it
reads `ex:central`, which **no judge** derives; only a **translation** reads the grid's `gd:degree`
as it. So the want is unanswerable by an exact match: the tick stalls, the fallback reads through
the translation into an overlay, the resolver fires, and the sheet is answered -- while the
translated triple never enters the view or the sheet.
"""

from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path

from rdflib import Literal, Namespace, URIRef

from loopingrules import translations as translations_mod
from loopingrules.engine import Engine
from loopingrules.project import Project

EX = Path(__file__).resolve().parents[2] / "examples"
PACKS = ("turn", "grid", "game", "requests")

LR = Namespace("https://loopingrules.org/ns#")
REQ = Namespace("https://loopingrules.org/request#")
EXN = Namespace("https://example.org/def#")
B = Namespace("https://example.org/b#")

PREFIXES = (
    "@prefix lr: <https://loopingrules.org/ns#> . @prefix gm: <https://loopingrules.org/game#> . "
    "@prefix tn: <https://loopingrules.org/turn#> . @prefix gd: <https://loopingrules.org/grid#> . "
    "@prefix req: <https://loopingrules.org/request#> . @prefix ex: <https://example.org/def#> . "
    "@prefix sh: <http://www.w3.org/ns/shacl#> . "
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

# answers "the most central cell" -- reading ex:central, which only a translation derives
RESOLVER = """
ex:answerCentral a lr:ActionProposer ; rdfs:label "answer: the most central cell" ;
  rdfs:comment "the wanted cell is the one the most lines pass through" ;
  lr:listensTo req:judgePending ;
  lr:where \"\"\"?r a req:Request ; req:wants ex:central ; req:pending true .
              ?cell ex:central ?d .
              FILTER NOT EXISTS { ?other ex:central ?d2 . FILTER(?d2 > ?d) }\"\"\" ;
  lr:consideration [ rdfs:label "the most central cell is known" ;
                     lr:pattern "?cell ex:central ?d" ; lr:weight 1 ] ;
  lr:combine lr:Sum ; lr:params "r" ;
  lr:insert "?r req:answer ?cell ." .
"""

TRANSLATION = """
ex:degreeAsCentral a lr:Translation ; rdfs:label "a central cell is a central thing" ;
  rdfs:comment "read the grid's line count as the wanted centrality" ;
  lr:query \"\"\"CONSTRUCT { ?cell ex:central ?d } WHERE { ?cell gd:degree ?d }\"\"\" .
"""

TRANSLATION_OFF = """
ex:degreeAsCentral a lr:Translation ; rdfs:label "a central cell is a central thing" ;
  lr:enabled false ;
  lr:query \"\"\"CONSTRUCT { ?cell ex:central ?d } WHERE { ?cell gd:degree ?d }\"\"\" .
"""

CHAIN = """
ex:trA a lr:Translation ; rdfs:label "the board is instantiated" ;
  lr:query \"\"\"CONSTRUCT { ?g ex:hasBoard ?b } WHERE { ?g gm:board ?b }\"\"\" .
ex:trB a lr:Translation ; rdfs:label "boarded is instantiated" ;
  lr:query \"\"\"CONSTRUCT { ?g ex:boarded true } WHERE { ?g ex:hasBoard ?b }\"\"\" .
"""

SHEET = ("b:a a tn:Player . b:c a tn:Player .\n"
         "b:g a gm:Game ; gm:board b:board ; tn:player b:a , b:c ; tn:startWith b:a .\n"
         "b:q a req:Request ; req:wants ex:central ; lr:status lr:Pending .\n")


def _board() -> str:
    spec = importlib.util.spec_from_file_location("gen_board", EX / "grid" / "gen_board.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.board_turtle("https://example.org/b#", "b", 3, 3, 3)


def _inline(tmp_path: Path, model_body: str, depth: int = 1) -> Engine:
    """The four m,n,k packs, a generated board, a flat depth, and the given definitions."""
    for name in PACKS:
        shutil.copytree(EX / name, tmp_path / "layers" / name)
    (tmp_path / "knowledge.ttl").write_text(
        "@prefix lr: <https://loopingrules.org/ns#> .\n" + _board()
        + f"\nlr:translations lr:depth {depth} .\n")
    (tmp_path / "model.ttl").write_text(PREFIXES + model_body)
    (tmp_path / "sheet.ttl").write_text(PREFIXES + "@prefix b: <https://example.org/b#> .\n" + SHEET)
    return Engine(Project.load(tmp_path, persist=False))


# --- the mechanism ---------------------------------------------------------

def test_the_tick_stalls_without_a_translation(tmp_path):
    eng = _inline(tmp_path, RESOLVER)                         # no translation declared
    assert eng.step().status == "done"                        # nothing matches exactly
    assert eng.sheet.value(B.q, LR.status) == LR.Pending      # the want stays unanswered


def test_a_declared_off_translation_does_not_fire(tmp_path):
    eng = _inline(tmp_path, RESOLVER + TRANSLATION_OFF)
    assert eng.translations[0].enabled is False
    assert eng.step().status == "done"


def test_the_fallback_answers_through_a_translation(tmp_path):
    eng = _inline(tmp_path, RESOLVER + TRANSLATION)
    app, report = eng.decide_actions()
    assert app is not None and app.operation.name == "answer: the most central cell"
    assert (B.q, REQ.answer, B.c_1_1) in app.inserts          # the centre (4 lines) wins
    assert report.translated == ["a central cell is a central thing"]


def test_the_reading_never_becomes_a_fact(tmp_path):
    eng = _inline(tmp_path, RESOLVER + TRANSLATION)
    eng.decide_actions()
    # the translated shape is a *reading*: not in the shared view, not in the sheet
    assert (B.c_1_1, EXN.central, Literal(4)) not in eng.view
    assert not list(eng.sheet.triples((None, EXN.central, None)))
    assert not list(eng.derived.graph.triples((None, EXN.central, None)))


def test_the_flat_depth_bounds_the_chain(tmp_path):
    eng = _inline(tmp_path, RESOLVER + CHAIN, depth=1)
    _read, used = eng._translate()
    assert [t.name for t in used] == ["the board is instantiated"]     # one pass: B has no input
    eng.translation_depth = 2
    read, used = eng._translate()
    assert [t.name for t in used] == ["the board is instantiated", "boarded is instantiated"]
    assert (B.g, EXN.boarded, Literal(True)) in read                   # B read A's triples


def test_the_session_switch_turns_the_system_off(tmp_path):
    eng = _inline(tmp_path, RESOLVER + TRANSLATION)
    eng.set_translations(False)
    assert eng.step().status == "done"
    eng.set_translations(True)
    assert eng.decide_actions()[0] is not None


# --- the order -------------------------------------------------------------

class _Tx:
    def __init__(self, n, added=(), deleted=()):
        self.n, self.added, self.deleted = n, set(added), set(deleted)


def test_the_recency_order_puts_the_newest_reader_first():
    a = translations_mod.Translation(URIRef("ex:a"), "a", "", None, frozenset({EXN.p}))
    b = translations_mod.Translation(URIRef("ex:b"), "b", "", None, frozenset({EXN.q}))
    journal = [_Tx(1, added=[(EXN.x, EXN.p, EXN.y)]), _Tx(2, added=[(EXN.x, EXN.q, EXN.y)])]
    assert [t.name for t in translations_mod.rank([a, b], journal)] == ["b", "a"]  # newest first
    assert [t.name for t in translations_mod.rank([a, b], [])] == ["a", "b"]       # no history: by IRI
