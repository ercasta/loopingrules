"""A judge written as `when / then` triples, run by the engine (doc/notes/rule_triples.md).

A `when / then` pair whose law is `Judge` is an ordinary `lr:Judge` with no `lr:query`: the engine
matches its condition **directly** (no query is rendered) and takes its `add` edits into the **derived**
layer, kept current like any other judge's. A judge is **add-only** (section 6); a comparison
(`rl:op`) filters the match, exactly like a `FILTER` in the string it replaces.
"""

from __future__ import annotations

import pytest
from rdflib import Literal, Namespace

from loopingrules.engine import Engine
from loopingrules.project import Project

EX = Namespace("urn:ex:")
PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix ex: <urn:ex:> .\n')

# a judge: "a thing that spends more than its budget is over"
OVER = PFX + """
ex:over a lr:Judge ; rdfs:label "over budget" ;
  rl:when ( [ rl:s rl:v:t ; rl:p ex:spend ; rl:o rl:v:s ]
            [ rl:s rl:v:t ; rl:p ex:budget ; rl:o rl:v:b ]
            [ rl:s rl:v:s ; rl:op rl:gt ; rl:o rl:v:b ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:t ; rl:p ex:over ; rl:o true ] ] ) .
"""
SHEET = PFX + "ex:t1 ex:spend 20 ; ex:budget 10 . ex:t2 ex:spend 20 ; ex:budget 30 ."


def _engine(tmp_path, model: str = OVER, sheet: str = SHEET) -> Engine:
    (tmp_path / "model.ttl").write_text(model, encoding="utf-8")
    (tmp_path / "sheet.ttl").write_text(sheet, encoding="utf-8")
    return Engine(Project.load(tmp_path, persist=False))


def _judge(eng, local: str):
    return next(j for j in eng.judges if str(j.iri).endswith(local))


# --- the judge loads with a pattern, not a query --------------------------------------------------

def test_a_when_then_judge_loads_with_a_pattern_and_no_query(tmp_path):
    j = _judge(_engine(tmp_path), "over")
    assert j.pattern is not None and j.query == "" and not j.algorithm
    assert j.reads == frozenset({EX.spend, EX.budget})
    assert j.writes == frozenset({EX.over})
    assert j.predicates == frozenset({EX.over})


def test_the_engine_derives_the_judges_facts(tmp_path):
    eng = _engine(tmp_path)
    assert (EX.t1, EX.over, Literal(True)) in eng.view        # 20 > 10
    assert (EX.t2, EX.over, Literal(True)) not in eng.view    # 20 < 30


def test_the_judge_is_kept_current_when_its_inputs_change(tmp_path):
    eng = _engine(tmp_path)
    eng.edit(add=[(EX.t2, EX.budget, Literal(5))], remove=[(EX.t2, EX.budget, Literal(30))])
    eng.refresh()
    assert (EX.t2, EX.over, Literal(True)) in eng.view        # 20 > 5 now


# --- the refusals ---------------------------------------------------------------------------------

def test_a_judge_is_add_only(tmp_path):
    bad = PFX + """
ex:bad a lr:Judge ;
  rl:when ( [ rl:s rl:v:t ; rl:p ex:spend ; rl:o rl:v:s ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:t ; rl:p ex:over ; rl:o true ] ]
            [ rl:remove [ rl:s rl:v:t ; rl:p ex:spend ; rl:o rl:v:s ] ] ) .
"""
    with pytest.raises(ValueError, match="add-only"):
        _engine(tmp_path, bad)


def test_a_judge_with_a_query_and_a_when_is_refused(tmp_path):
    bad = PFX + """
ex:both a lr:Judge ;
  lr:query "CONSTRUCT { ex:x ex:y ex:z } WHERE { }" ;
  rl:when ( [ rl:s rl:v:t ; rl:p ex:spend ; rl:o rl:v:s ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:t ; rl:p ex:over ; rl:o true ] ] ) .
"""
    with pytest.raises(ValueError, match="more than one of lr:query, rl:when"):
        _engine(tmp_path, bad)


# --- the read set orders the judges (a chain) -----------------------------------------------------

CHAIN = PFX + """
ex:seen a lr:Judge ;
  rl:when ( [ rl:s rl:v:t ; rl:p ex:spend ; rl:o rl:v:s ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:t ; rl:p ex:seen ; rl:o true ] ] ) .
ex:over a lr:Judge ;
  rl:when ( [ rl:s rl:v:t ; rl:p ex:seen ; rl:o true ]
            [ rl:s rl:v:t ; rl:p ex:spend ; rl:o rl:v:s ]
            [ rl:s rl:v:t ; rl:p ex:budget ; rl:o rl:v:b ]
            [ rl:s rl:v:s ; rl:op rl:gt ; rl:o rl:v:b ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:t ; rl:p ex:over ; rl:o true ] ] ) .
"""


def test_a_rule_judge_that_reads_another_runs_after_it(tmp_path):
    eng = _engine(tmp_path, CHAIN)
    assert [str(j.iri).rsplit(":", 1)[-1] for j in eng.judges] == ["seen", "over"]
    assert (EX.t1, EX.over, Literal(True)) in eng.view
