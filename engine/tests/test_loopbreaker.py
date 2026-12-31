"""Rung 0 of the repair ladder: the loop breaker (doc/notes/assemble.md §8).

Two moves that undo each other **loop**; the **memory** (D58) records the recurrence; a **diagnostic
judge** reads the ring and derives that the subject is looping; an **override move** damps it by
*withdrawing* the contested value, so neither ping-pong move applies and the run rests. It stays quiet
when there is no loop.
"""

from __future__ import annotations

from pathlib import Path

from rdflib import Namespace

from loopingrules.engine import Engine
from loopingrules.project import Project

EX = Namespace("urn:ex:")
MN = Namespace("urn:mn:")

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix ex: <urn:ex:> . @prefix mn: <urn:mn:> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n')

MEMORY = "lr:memory a lr:Memory ; lr:size 24 .\n"

LOOP = '''
mn:toOne a lr:ActionProposer ; rdfs:label "set val 1" ; rl:law rl:Action ;
  rl:when ( [ rl:s rl:v:x ; rl:p mn:val ; rl:o 0 ] ) ;
  rl:consideration [ rl:when ( [ rl:s rl:v:x ; rl:p mn:val ; rl:o 0 ] ) ; rl:weight 1 ] ;
  rl:combine rl:Sum ; rl:priority rl:Normal ; rl:params "x" ;
  rl:then ( [ rl:remove [ rl:s rl:v:x ; rl:p mn:val ; rl:o 0 ] ]
            [ rl:add    [ rl:s rl:v:x ; rl:p mn:val ; rl:o 1 ] ] ) .
mn:toZero a lr:ActionProposer ; rdfs:label "set val 0" ; rl:law rl:Action ;
  rl:when ( [ rl:s rl:v:x ; rl:p mn:val ; rl:o 1 ] ) ;
  rl:consideration [ rl:when ( [ rl:s rl:v:x ; rl:p mn:val ; rl:o 1 ] ) ; rl:weight 1 ] ;
  rl:combine rl:Sum ; rl:priority rl:Normal ; rl:params "x" ;
  rl:then ( [ rl:remove [ rl:s rl:v:x ; rl:p mn:val ; rl:o 1 ] ]
            [ rl:add    [ rl:s rl:v:x ; rl:p mn:val ; rl:o 0 ] ] ) .
'''

BREAKER = '''
mn:looping a lr:Judge ; rdfs:label "the subject is looping" ;
  lr:query """CONSTRUCT { ?x mn:looping true }
             WHERE { { SELECT ?x (COUNT(?slot) AS ?n)
                       WHERE { ?slot lr:about ?x } GROUP BY ?x }
                     FILTER (?n >= 4)
                     ?x mn:val ?v }""" .
mn:damp a lr:ActionProposer ; rdfs:label "damp the loop" ; rl:law rl:Action ;
  rl:when ( [ rl:s rl:v:x ; rl:p mn:looping ; rl:o true ]
            [ rl:s rl:v:x ; rl:p mn:val     ; rl:o rl:v:v ] ) ;
  rl:consideration [ rl:when ( [ rl:s rl:v:x ; rl:p mn:looping ; rl:o true ] ) ; rl:weight 1 ] ;
  rl:combine rl:Sum ; rl:priority rl:Override ; rl:params "x" ;
  rl:then ( [ rl:remove [ rl:s rl:v:x ; rl:p mn:val ; rl:o rl:v:v ] ]
            [ rl:add    [ rl:s rl:v:x ; rl:p mn:damped ; rl:o true ] ] ) .
'''

QUIET = '''
mn:quiet a lr:ActionProposer ; rdfs:label "leave it" ; rl:law rl:Action ;
  rl:when ( [ rl:s rl:v:x ; rl:p mn:val ; rl:o 0 ] ) ;
  rl:consideration [ rl:when ( [ rl:s rl:v:x ; rl:p mn:val ; rl:o 0 ] ) ; rl:weight 1 ] ;
  rl:combine rl:Sum ; rl:priority rl:Normal ; rl:params "x" ;
  rl:then ( [ rl:add [ rl:s rl:v:x ; rl:p mn:seen ; rl:o true ] ] ) .
'''

SHEET = PFX + "ex:x mn:val 0 ."


def _engine(root: Path, model: str) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    (root / "model.ttl").write_text(PFX + MEMORY + model, encoding="utf-8")
    (root / "sheet.ttl").write_text(SHEET, encoding="utf-8")
    return Engine(Project.load(root, persist=False))


def _drive(eng: Engine, cap: int) -> str:
    """Step to rest (or the cap); return the resting status ('done', or 'limit')."""
    status = "limit"
    for _ in range(cap):
        result = eng.step()
        if result.status != "applied":
            status = result.status
            break
    return status


def test_the_loop_does_not_rest_without_a_breaker(tmp_path):
    assert _drive(_engine(tmp_path, LOOP), cap=20) == "limit"


def test_the_breaker_damps_the_recurrence_and_the_run_rests(tmp_path):
    eng = _engine(tmp_path, LOOP + BREAKER)
    assert _drive(eng, cap=40) == "done"
    assert (EX.x, MN.damped, None) in eng.sheet          # damped
    assert (EX.x, MN.val, None) not in eng.sheet         # the contested value is withdrawn
    assert (EX.x, MN.looping, None) not in eng.view      # the recurrence cleared


def test_the_breaker_stays_quiet_without_a_loop(tmp_path):
    eng = _engine(tmp_path, QUIET + BREAKER)
    assert _drive(eng, cap=10) == "done"
    assert (EX.x, MN.damped, None) not in eng.sheet      # no loop, no damp
