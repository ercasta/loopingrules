"""Rung 1 of the repair ladder: *configure* -- a diagnosis changes a **value** (assemble.md §3.6, §8).

No new machine: a judge diagnoses that a configuration value is wrong, an override move changes it, and
because the machine reads the value, its behaviour follows. A state write, journaled, and silent when
nothing is wrong. (The assembler's *build-time* configure is `test_configure.py`.)
"""

from __future__ import annotations

from pathlib import Path

from rdflib import Graph, Namespace

from loopingrules import assemble
from loopingrules.engine import Engine
from loopingrules.project import Project

EX = Namespace("urn:ex:")
MN = Namespace("urn:mn:")

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix ex: <urn:ex:> . @prefix mn: <urn:mn:> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n')

MODEL = PFX + '''
<urn:mn:pack> a lr:Package ; lr:configures mn:pace .
mn:pace lr:default 1 .
mn:effective a lr:Judge ; rdfs:label "the effective pace" ;
  lr:query """CONSTRUCT { ?m ex:effective ?v } WHERE { ?m mn:pace ?v }""" .
mn:diagnose a lr:Judge ; rdfs:label "the pace should rise" ;
  lr:query """CONSTRUCT { ?m mn:adjust true } WHERE { ?m ex:load ex:high }""" .
mn:work a lr:ActionProposer ; rdfs:label "work" ; rl:law rl:Action ;
  rl:when ( [ rl:s rl:v:m ; rl:p mn:pace ; rl:o rl:v:v ] ) ;
  rl:consideration [ rl:when ( [ rl:s rl:v:m ; rl:p mn:pace ; rl:o rl:v:v ] ) ; rl:weight 1 ;
                     rl:value rl:v:v ] ;
  rl:combine rl:Sum ; rl:priority rl:Normal ; rl:params "m" ;
  rl:then ( [ rl:add [ rl:s rl:v:m ; rl:p ex:workDone ; rl:o true ] ] ) .
mn:configure a lr:ActionProposer ; rdfs:label "configure" ; rl:law rl:Action ;
  rl:when ( [ rl:s rl:v:m ; rl:p mn:adjust ; rl:o true ]
            [ rl:s rl:v:m ; rl:p mn:pace   ; rl:o rl:v:old ]
            [ rl:s rl:v:old ; rl:op rl:ne ; rl:o 3 ] ) ;
  rl:consideration [ rl:when ( [ rl:s rl:v:m ; rl:p mn:adjust ; rl:o true ] ) ; rl:weight 1 ] ;
  rl:combine rl:Sum ; rl:priority rl:Override ; rl:params "m" ;
  rl:then ( [ rl:remove [ rl:s rl:v:m ; rl:p mn:pace ; rl:o rl:v:old ] ]
            [ rl:add    [ rl:s rl:v:m ; rl:p mn:pace ; rl:o 3 ] ] ) .
'''

SHEET = PFX + "ex:m mn:pace 0 ; ex:load ex:high ."
QUIET = PFX + "ex:m mn:pace 0 ."


def _engine(root: Path, sheet: str) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    (root / "model.ttl").write_text(MODEL, encoding="utf-8")
    (root / "sheet.ttl").write_text(sheet, encoding="utf-8")
    return Engine(Project.load(root, persist=False))


def _drive(eng: Engine, cap: int = 12) -> list:
    seq = []
    for _ in range(cap):
        app, report = eng.decide_actions()
        if app is None:
            return seq
        chosen = next((r for r in report.records if r.status == "chosen"), None)
        seq.append(chosen.proposer if chosen else "?")
        eng.apply(app)
        eng.refresh()
    return seq


def _pace(eng: Engine) -> str:
    return str(eng.sheet.value(EX.m, MN.pace))


def test_the_value_is_a_declared_configuration(tmp_path):
    _engine(tmp_path, SHEET)
    graph = Graph()
    graph.parse(tmp_path / "model.ttl", format="turtle")
    defaults, _asks = assemble.config_of(graph)
    assert [(str(n).rsplit(":", 1)[-1], str(v)) for n, _p, v in defaults] == [("pace", "1")]


def test_the_diagnosis_changes_the_value_and_the_decision(tmp_path):
    eng = _engine(tmp_path, SHEET)
    eng.refresh()
    assert _pace(eng) == "0"                                  # the machine cannot work yet
    seq = _drive(eng)
    assert seq == ["configure", "work"]                       # agency changes the value; then it works
    assert _pace(eng) == "3"
    assert (EX.m, EX.workDone, None) in eng.sheet
    assert (EX.m, EX.effective, None) in eng.view             # the machine reads the value


def test_the_configure_guard_keeps_it_idempotent(tmp_path):
    """`remove X ; add X` would *delete* X (the engine keeps only the effective change), so the
    configure needs `?old != new` -- without it, re-firing would withdraw the value."""
    eng = _engine(tmp_path, SHEET)
    eng.refresh()
    seq = _drive(eng)
    assert seq.count("configure") == 1                        # fired once, then the guard stops it
    assert _pace(eng) == "3"                                  # the value stayed; it was not withdrawn


def test_no_diagnosis_leaves_the_value_alone(tmp_path):
    eng = _engine(tmp_path, QUIET)
    eng.refresh()
    assert _drive(eng) == [] and _pace(eng) == "0"            # the run is silent
