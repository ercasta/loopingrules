"""The action form: a `when / then` **move**, with its score (doc/notes/rule_triples.md §6).

An action proposer is the other half of a machine: judges *derive* facts (add-only, never compete); a
**move** *changes* the state (add and remove), *competes* on a score, and, if it wins, is **committed**.
Written as `when / then`, the same shape as a judge -- the condition matches directly, the score is read
off the same bindings -- the body is `rl:` (`when` / `then` / `consideration` / `introduces`), and the
engine's judge machine runs it: the same winner as the SPARQL proposer it replaces.
"""

from __future__ import annotations

import pytest
from rdflib import Literal, Namespace

from loopingrules.engine import Engine
from loopingrules.project import GEN, Project
from loopingrules.vocab import RL

EX = Namespace("urn:ex:")
PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix ex: <urn:ex:> .\n')

# A move: mark an open thing, scored by its weight; it **mints** the mark (a fresh node, D8).
MARK = PFX + """
ex:mark a lr:ActionProposer ; rdfs:label "mark" ; rl:law rl:Action ;
  rl:when ( [ rl:s rl:v:t ; rl:p ex:open ; rl:o true ] ) ;
  rl:consideration [ rdfs:label "its weight" ;
                     rl:when ( [ rl:s rl:v:t ; rl:p ex:weight ; rl:o rl:v:w ] ) ;
                     rl:weight 1 ; rl:value rl:v:w ] ;
  rl:combine rl:Sum ; rl:priority rl:Normal ; rl:params "t" ;
  rl:introduces ( rl:v:m ) ;
  rl:then ( [ rl:add [ rl:s rl:v:m ; rl:p rdf:type ; rl:o ex:Mark ] ]
            [ rl:add [ rl:s rl:v:t ; rl:p ex:done ; rl:o true ] ] ) .
"""
SHEET = PFX + "ex:t1 ex:open true ; ex:weight 2 . ex:t2 ex:open true ; ex:weight 5 ."

# The SPARQL proposer it replaces: the same decision (the higher weight wins).
MARK_SPARQL = PFX + """
ex:mark a lr:ActionProposer ; rdfs:label "mark" ;
  lr:where "?t ex:open true" ;
  lr:consideration [ rdfs:label "its weight" ; lr:pattern "?t ex:weight ?w" ;
                     lr:value "?w" ; lr:weight 1 ] ;
  lr:combine lr:Sum ; lr:priority lr:Normal ; lr:params "t" ;
  lr:insert "?t ex:done true . [] a ex:Mark ." .
"""

# A move that only adds a fact (no minting) -- to test the "changes nothing" drop.
FINISH = PFX + """
ex:finish a lr:ActionProposer ; rdfs:label "finish" ; rl:law rl:Action ;
  rl:when ( [ rl:s rl:v:t ; rl:p ex:open ; rl:o true ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:t ; rl:p ex:done ; rl:o true ] ] ) .
"""


def _engine(root, model: str = MARK, sheet: str = SHEET) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    (root / "model.ttl").write_text(model, encoding="utf-8")
    (root / "sheet.ttl").write_text(sheet, encoding="utf-8")
    return Engine(Project.load(root, persist=False))


# --- the reader -----------------------------------------------------------------------------------

def test_a_when_then_action_reads_into_data(tmp_path):
    p = _engine(tmp_path).action_proposers[0]
    assert p.is_rule and p.rule.when.triples
    assert [e.op for e in p.rule.then] == ["add", "add"]
    assert len(p.rule.considerations) == 1
    assert p.rule.considerations[0].weight == 1.0
    assert p.rule.priority == "normal" and p.rule.combine == "sum"
    assert [str(v).rsplit("#", 1)[-1] for v in p.rule.introduces] == ["v:m"]


# --- the engine runs it: the same decision as the SPARQL it replaces -------------------------------

def test_the_higher_weight_wins(tmp_path):
    app, _report = _engine(tmp_path).decide_actions()
    assert app is not None and app.bindings["t"] == EX.t2       # weight 5 beats weight 2


def test_it_mints_the_introduced_node(tmp_path):
    app, _ = _engine(tmp_path).decide_actions()
    minted = [s for s, _p, o in app.inserts if o == EX.Mark]
    assert len(minted) == 1 and str(minted[0]).startswith(str(GEN))


def test_the_rule_action_takes_the_same_decision_as_its_sparql_twin(tmp_path):
    as_rule, _ = _engine(tmp_path / "rule").decide_actions()
    as_sparql, _ = _engine(tmp_path / "sparql", MARK_SPARQL).decide_actions()
    assert as_rule.bindings["t"] == as_sparql.bindings["t"] == EX.t2
    assert (EX.t2, EX.done, Literal(True)) in as_rule.inserts
    assert (EX.t2, EX.done, Literal(True)) in as_sparql.inserts


def test_the_value_is_evaluated_by_the_small_evaluator(tmp_path):
    # the value comes off the binding (`rl:v:w` -> 5), not a query: 5/(1+5) = 0.833 ...
    eng = _engine(tmp_path)
    p = eng.action_proposers[0]
    assert p.rule_score(eng.view, {RL["v:t"]: EX.t2}, eng.model) == pytest.approx(5 / 6)


# --- the refusals and the controls -----------------------------------------------------------------

def test_a_var_neither_bound_nor_introduced_is_refused(tmp_path):
    bad = PFX + """
ex:bad a lr:ActionProposer ; rl:law rl:Action ;
  rl:when ( [ rl:s rl:v:t ; rl:p ex:open ; rl:o true ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:nowhere ; rl:p ex:done ; rl:o true ] ] ) .
"""
    with pytest.raises(ValueError, match="never binds and rl:introduces"):
        _engine(tmp_path, bad)


def test_a_move_that_changes_nothing_is_dropped(tmp_path):
    # t1 is open *and* already done, so `finish` over t1 changes nothing -> no candidate
    eng = _engine(tmp_path, FINISH, PFX + "ex:t1 ex:open true ; ex:done true .")
    assert eng.action_proposers[0].rule_candidates(eng.view, lambda: EX.gen) == []
