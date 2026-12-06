"""Design D49: manual-only operations — never a candidate for an agent, still offered in the UI."""

from pathlib import Path

import pytest

from loopingrules.engine import Engine
from loopingrules.project import Project

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/> . "
       "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

MODEL = PFX + '''
ex:auto a lr:Operation ; rdfs:label "auto" ;
  lr:where "?x a ex:Item . FILTER NOT EXISTS { ?x ex:done true }" ;
  lr:insert "?x ex:done true" .
ex:look a lr:Operation ; rdfs:label "look" ; lr:manualOnly true ;
  lr:where "?x a ex:Item ." ;
  lr:insert "?x ex:seen true" .
'''
SHEET = PFX + "ex:a a ex:Item ."

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "train-trip"


def make(tmp_path, model=MODEL):
    (tmp_path / "model.ttl").write_text(model)
    (tmp_path / "sheet.ttl").write_text(SHEET)
    return Engine(Project.load(tmp_path, persist=False))


def test_manual_only_is_not_an_agent_candidate_but_is_shown(tmp_path):
    eng = make(tmp_path)
    assert [op.name for op in eng.builtin_operations] == ["auto"]
    assert [op.name for op in eng.manual_operations] == ["look"]
    assert eng.pick().operation.name == "auto"  # autopilot never picks "look"
    assert {a.operation.name for a in eng.applications()} == {"auto", "look"}  # the UI still shows it


def test_manual_only_must_be_a_boolean(tmp_path):
    with pytest.raises(ValueError, match="lr:manualOnly"):
        make(tmp_path, PFX + 'ex:x a lr:Operation ; lr:manualOnly "yes" ; lr:where "?s ?p ?o" .')


def test_a_proposer_may_not_propose_a_manual_only_operation(tmp_path):
    model = MODEL + '''
ex:pace a lr:Proposer ; rdfs:label "pace" ;
  lr:proposes ex:look ;
  lr:trigger [ lr:predicate rdf:type ; lr:on lr:state ] ;
  lr:query """CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }""" .
'''
    assert make(tmp_path, model).lint == [
        "operation 'look' is manual-only (D49), so 'pace' can't propose it"]


def test_train_trip_human_operations_are_manual_only():
    eng = Engine(Project.load(EXAMPLE, persist=False))
    assert {op.name for op in eng.manual_operations} == {"list trains", "show train", "help"}
    assert "list trains" not in {op.name for op in eng.builtin_operations}
    assert eng.lint == []
