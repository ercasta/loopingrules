"""The assembler reached during a run (doc/notes/assemble.md §8).

A run does not only assemble at the beginning: a **judge diagnoses** an unmet requirement, an
**override move** repairs it -- and the act is **agency** (a scored, declinable move), committed as a
**journaled state write** (data only: no definition, so no version change). The diagnosis then clears,
so the repair terminates.
"""

from __future__ import annotations

from pathlib import Path

from rdflib import Literal, Namespace

from loopingrules.engine import Engine
from loopingrules.project import Project

SC = Namespace("urn:sc:")
MN = Namespace("urn:mn:")

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix sc: <urn:sc:> . @prefix mn: <urn:mn:> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n')

MODEL = PFX + '''
mn:diagnose a lr:Judge ; rdfs:label "the requirement is unmet" ;
  lr:query """CONSTRUCT { ?m mn:missing true } WHERE {
      ?m a sc:Scoring . FILTER NOT EXISTS { ?m mn:built true } }""" .
mn:assemble a lr:ActionProposer ; rdfs:label "assemble" ; rl:law rl:Action ;
  rl:when ( [ rl:s rl:v:m ; rl:p mn:missing   ; rl:o true ]
            [ rl:s rl:v:m ; rl:p sc:material   ; rl:o rl:v:x ] ) ;
  rl:consideration [ rl:when ( [ rl:s rl:v:m ; rl:p mn:missing ; rl:o true ] ) ; rl:weight 1 ] ;
  rl:combine rl:Sum ; rl:priority rl:Override ; rl:params "m" ;
  rl:then ( [ rl:add [ rl:s rl:v:m ; rl:p mn:built ; rl:o true ] ] ) .
'''
SHEET = PFX + "sc:score a sc:Scoring ; sc:material sc:x ."
ASK = PFX + "sc:score a sc:Scoring ."          # no material: nothing to assemble with


def _engine(root: Path, sheet: str) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    (root / "model.ttl").write_text(MODEL, encoding="utf-8")
    (root / "sheet.ttl").write_text(sheet, encoding="utf-8")
    return Engine(Project.load(root, persist=False))


def test_a_judge_diagnoses_the_unmet_requirement(tmp_path):
    eng = _engine(tmp_path, SHEET)
    eng.refresh()
    assert (SC.score, MN.missing, None) in eng.view          # diagnosed
    assert (SC.score, MN.built, None) not in eng.view


def test_the_repair_is_an_override_move(tmp_path):
    eng = _engine(tmp_path, SHEET)
    move = eng.action_proposers[0]
    assert move.is_rule and move.priority == "override"
    app, _report = eng.decide_actions()
    assert app is not None and app.bindings["m"] == SC.score


def test_the_commit_is_a_journaled_state_write_that_clears_the_diagnosis(tmp_path):
    eng = _engine(tmp_path, SHEET)
    eng.refresh()
    app, _report = eng.decide_actions()
    model_before, journal_before = set(eng.model), len(eng.project.journal)
    eng.apply(app)
    eng.refresh()
    assert set(eng.model) == model_before                    # no definition: a state write
    assert len(eng.project.journal) > journal_before         # journaled
    assert (SC.score, MN.built, Literal(True)) in eng.sheet
    assert (SC.score, MN.missing, None) not in eng.view      # the diagnosis clears (terminates)


def test_no_material_means_nothing_assembles(tmp_path):
    eng = _engine(tmp_path, ASK)
    eng.refresh()
    app, _report = eng.decide_actions()
    assert app is None                                       # no candidate: the ask
    assert (SC.score, MN.missing, None) in eng.view          # the diagnosis stands
