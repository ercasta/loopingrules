"""The action proposer in the tick (doc/notes/domino.md).

A judge writes a fact; an action proposer that listens to it proposes a small,
scored change; the tick takes the highest bucket above its threshold, the best score within. The
SHACL shapes do not gate an action, because reaching a valid state may mean passing through an
invalid one. A model with no action proposers never enters this path, so it is unchanged.
"""

import pytest
from rdflib import Literal, URIRef

from loopingrules.engine import Engine
from loopingrules.project import Project

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
       "@prefix sh: <http://www.w3.org/ns/shacl#> .\n")

ITEM = URIRef("https://example.org/item")
STATE = URIRef("https://example.org/state")
FLAG = URIRef("https://example.org/flag")
JUDGE_OPEN = URIRef("https://example.org/judgeOpen")

# A plain model: one operation, no action proposers. It must take the old path (pick).
PLAIN = PFX + '''
ex:pick a lr:Operation ; rdfs:label "pick" ; lr:params "x" ;
  lr:where '?x a ex:Item . FILTER NOT EXISTS { ?x ex:state "done" }' ;
  lr:insert '?x ex:state "done"' .
'''
PLAIN_SHEET = PFX + "ex:item a ex:Item ."

# A judge writes a fact while an item is still to do; an action proposer listens to it.
JUDGE = '''
ex:judgeOpen a lr:Judge ; rdfs:label "open items" ;
  lr:query """CONSTRUCT { ex:goal ex:open ?x } WHERE { ?x a ex:Item ; ex:state "todo" }""" .
'''
DO_IT = '''
ex:doIt a lr:ActionProposer ; rdfs:label "do it" ;
  lr:listensTo ex:judgeOpen ;
  lr:consideration [ lr:pattern """ex:goal ex:open ?x""" ; lr:weight 1 ; lr:hard true ] ;
  lr:combine lr:Sum ;
  lr:params "x" ;
  lr:where """ex:goal ex:open ?x .
?x ex:state "todo" .""" ;
  lr:delete """?x ex:state "todo" """ ;
  lr:insert """?x ex:state "done" """ .
'''
# An override: a low score, so only the bucket can make it win.
LOOP_BREAK = '''
ex:loopBreak a lr:ActionProposer ; rdfs:label "loop breaker" ;
  lr:listensTo ex:judgeOpen ;
  lr:priority lr:Override ;
  lr:consideration [ lr:pattern """ex:goal ex:open ?x""" ; lr:weight 0.1 ; lr:hard true ] ;
  lr:combine lr:Sum ;
  lr:params "x" ;
  lr:where """ex:goal ex:open ?x .""" ;
  lr:insert """?x ex:flag "yes" """ .
'''
# A shape the action's change deliberately breaks: "todo" only.
SHAPE = '''
ex:ItemShape a sh:NodeShape ; sh:targetClass ex:Item ;
  sh:property [ sh:path ex:state ; sh:in ( "todo" ) ] .
'''
TODO_SHEET = PFX + 'ex:item a ex:Item ; ex:state "todo" .'
DONE_SHEET = PFX + 'ex:item a ex:Item ; ex:state "done" .'

READY = URIRef("https://example.org/ready")
FINISHED = URIRef("https://example.org/done")

# A model with *both* an ordinary operation and an action proposer: the operation builds the fact
# the judge reads, so it must run while no action is awake (they coexist; the action is first).
BUILD = '''
ex:mark a lr:Operation ; rdfs:label "mark" ; lr:params "x" ;
  lr:where """?x a ex:Item .
FILTER NOT EXISTS { ?x ex:ready true }
FILTER NOT EXISTS { ?x ex:done true }""" ;
  lr:insert """?x ex:ready true""" .
'''
READY_JUDGE = '''
ex:judgeReady a lr:Judge ; rdfs:label "ready items" ;
  lr:query """CONSTRUCT { ex:goal ex:open ?x } WHERE { ?x a ex:Item ; ex:ready true }""" .
'''
FINISH = '''
ex:finish a lr:ActionProposer ; rdfs:label "finish" ;
  lr:listensTo ex:judgeReady ;
  lr:consideration [ lr:pattern """ex:goal ex:open ?x""" ; lr:weight 1 ; lr:hard true ] ;
  lr:combine lr:Sum ;
  lr:params "x" ;
  lr:where """ex:goal ex:open ?x .
?x ex:ready true .""" ;
  lr:delete """?x ex:ready true""" ;
  lr:insert """?x ex:done true""" .
'''


def make(tmp_path, model: str, sheet: str) -> Engine:
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "model.ttl").write_text(model)
    (tmp_path / "sheet.ttl").write_text(sheet)
    return Engine(Project.load(tmp_path, persist=False))


def test_a_model_without_action_proposers_does_nothing(tmp_path):
    # the old selection path (controllers + pick) is gone: a model with no action proposer
    # has no moves, so a tick is "done" (doc/notes/domino.md).
    eng = make(tmp_path, PLAIN, PLAIN_SHEET)
    assert eng.action_proposers == []
    result = eng.step()
    assert result.status == "done"
    assert result.application is None


def test_a_judge_wakes_the_proposer_and_its_change_is_applied(tmp_path):
    eng = make(tmp_path, PFX + JUDGE + DO_IT, TODO_SHEET)
    result = eng.step()
    assert result.status == "applied"
    assert result.application.operation.name == "do it"
    assert eng.sheet.value(ITEM, STATE) == Literal("done")
    assert eng.step().status == "done"  # the judge is satisfied: the drive decays to rest


def test_a_silent_judge_wakes_nobody(tmp_path):
    eng = make(tmp_path, PFX + JUDGE + DO_IT, DONE_SHEET)
    assert eng.action_proposers and not eng.derived.outputs.get(JUDGE_OPEN)
    assert eng.step().status == "done"


def test_the_bucket_threshold_gates_the_normal_bucket(tmp_path):
    gated = PFX + JUDGE + DO_IT.replace("lr:weight 1", "lr:weight 0.4") + "\nlr:Normal lr:threshold 0.5 .\n"
    eng = make(tmp_path / "gated", gated, TODO_SHEET)
    assert eng.step().status == "done"  # 0.4 is not above the 0.5 floor

    eng2 = make(tmp_path / "open", PFX + JUDGE + DO_IT, TODO_SHEET)
    assert eng2.step().status == "applied"


def test_an_override_preempts_a_higher_scoring_normal(tmp_path):
    eng = make(tmp_path, PFX + JUDGE + DO_IT + LOOP_BREAK, TODO_SHEET)
    step = eng.step()
    assert step.application.operation.name == "loop breaker"
    assert eng.sheet.value(ITEM, FLAG) == Literal("yes")
    assert eng.sheet.value(ITEM, STATE) == Literal("todo")  # the higher-scoring normal did not run


def test_the_shapes_do_not_block_an_action(tmp_path):
    eng = make(tmp_path, PFX + JUDGE + DO_IT + SHAPE, TODO_SHEET)
    assert eng.step().status == "applied"  # allowed through the shapes, on the way to valid
    assert eng.sheet.value(ITEM, STATE) == Literal("done")
    assert eng.sheet_violations()  # it did break a shape, and that did not block it


def test_lint_names_a_proposer_with_no_considerations(tmp_path):
    model = PFX + JUDGE + '''
ex:empty a lr:ActionProposer ; rdfs:label "empty" ;
  lr:where """ex:goal ex:open ?x""" ; lr:insert """?x ex:seen "yes" """ .
'''
    eng = make(tmp_path, model, TODO_SHEET)
    assert any("no lr:consideration" in w for w in eng.lint)


def test_lint_names_a_consideration_that_reads_a_non_param(tmp_path):
    # a consideration is scored with only lr:params bound, so ?owner (in the anchor, not a param) is
    # read free -- the m,n,k nondeterminism (doc/notes/mnk.md).
    model = PFX + JUDGE + '''
ex:loose a lr:ActionProposer ; rdfs:label "loose" ;
  lr:listensTo ex:judgeOpen ;
  lr:where """ex:goal ex:open ?x . ?x ex:owner ?owner .""" ;
  lr:consideration [ lr:pattern "?owner ex:weight ?w" ; lr:value "?w" ; lr:weight 1 ] ;
  lr:combine lr:Sum ;
  lr:params "x" ;
  lr:insert """?x ex:state "done" """ .
'''
    eng = make(tmp_path, model, TODO_SHEET)
    assert any("lr:params" in w for w in eng.lint)


def test_lint_is_quiet_when_a_consideration_shares_a_param(tmp_path):
    model = PFX + JUDGE + '''
ex:tied a lr:ActionProposer ; rdfs:label "tied" ;
  lr:listensTo ex:judgeOpen ;
  lr:where """ex:goal ex:open ?x . ?x ex:owner ?owner .""" ;
  lr:consideration [ lr:pattern "?x ex:owner ?owner . ?owner ex:weight ?w" ; lr:value "?w" ; lr:weight 1 ] ;
  lr:combine lr:Sum ;
  lr:params "x" ;
  lr:insert """?x ex:state "done" """ .
'''
    eng = make(tmp_path, model, TODO_SHEET)
    assert not any("lr:params" in w for w in eng.lint)


def test_lint_names_a_judge_that_does_not_exist(tmp_path):
    model = PFX + JUDGE + '''
ex:lost a lr:ActionProposer ; rdfs:label "lost" ;
  lr:listensTo ex:judgeMissing ;
  lr:consideration [ lr:pattern """ex:goal ex:open ?x""" ; lr:weight 1 ] ;
  lr:where """ex:goal ex:open ?x""" ; lr:insert """?x ex:seen "yes" """ .
'''
    eng = make(tmp_path, model, TODO_SHEET)
    assert any("not a lr:Judge" in w for w in eng.lint)


def test_the_loader_refuses_a_template_with_a_blank_node():
    from rdflib import Graph

    from loopingrules.actions import load_action_proposers
    g = Graph().parse(data=PFX + '''
        ex:bad a lr:ActionProposer ; rdfs:label "bad" ;
          lr:consideration [ lr:pattern "?x a ex:Item" ] ;
          lr:delete "[] ex:state ?s" .''', format="turtle")
    with pytest.raises(ValueError, match="blank nodes"):
        load_action_proposers(g)


def test_the_loader_refuses_a_template_that_does_not_parse():
    from rdflib import Graph

    from loopingrules.actions import load_action_proposers
    g = Graph().parse(data=PFX + '''
        ex:bad a lr:ActionProposer ; rdfs:label "bad" ;
          lr:consideration [ lr:pattern "?x a ex:Item" ] ;
          lr:insert "not a triple ((" .''', format="turtle")
    with pytest.raises(ValueError):
        load_action_proposers(g)


# The gap: a consideration can carry a *value* (a numeric expression), so a feature's magnitude
# reaches the score -- what the learner's numeric expressions need (doc/notes/domino.md).
def gap_model(value: str) -> str:
    extra = f'lr:value "{value}" ; ' if value else ""
    return PFX + f'''
ex:gapScore a lr:ActionProposer ; rdfs:label "gap-scored" ;
  lr:consideration [ lr:pattern "?x a ex:Item ; ex:price ?p ; ex:budget ?b" ; {extra}lr:weight 0.1 ] ;
  lr:combine lr:Sum ;
  lr:where """?x a ex:Item ; ex:price ?p ; ex:budget ?b . FILTER NOT EXISTS {{ ?x ex:scored true }}""" ;
  lr:params "x" ;
  lr:insert """?x ex:scored true""" .
'''


# aSmall sorts first by parameter order and its gap is smaller (10); bBig's gap is larger (60).
GAP_SHEET = PFX + ('ex:aSmall a ex:Item ; ex:price 90 ; ex:budget 100 . '
                   'ex:bBig a ex:Item ; ex:price 40 ; ex:budget 100 .')


def test_a_consideration_carries_a_value(tmp_path):
    eng = make(tmp_path, gap_model("?b - ?p"), GAP_SHEET)
    win = eng.decide_actions()[0]
    assert win is not None
    assert win.bindings["x"] == URIRef("https://example.org/bBig")  # the bigger gap wins
    assert (URIRef("https://example.org/bBig"), URIRef("https://example.org/scored"),
            Literal(True)) in win.inserts


def test_a_boolean_consideration_ignores_the_magnitude(tmp_path):
    eng = make(tmp_path, gap_model(""), GAP_SHEET)  # no lr:value: both candidates score the same
    win = eng.decide_actions()[0]
    assert win is not None
    assert win.bindings["x"] == URIRef("https://example.org/aSmall")  # the tie goes to the first


def test_the_squeeze_is_monotone_and_rests_at_zero(tmp_path):
    from loopingrules.actions import _squeeze
    assert _squeeze(0.0) == 0.0
    assert _squeeze(-3.0) < 0.0 < _squeeze(0.5) < _squeeze(3.0) < 1.0


def test_a_value_consideration_scores_the_same_on_either_matcher(tmp_path):
    """The tick scores a consideration on its **mirror** (one native query): the same numbers must
    come out of rdflib (the public `score`, which passes no matcher)."""
    from loopingrules.store import prologue
    eng = make(tmp_path, gap_model("?b - ?p"), GAP_SHEET)
    eng.decide_actions()  # one tick's begin: the mirror is synced to the sheet
    p = eng.action_proposers[0]
    prefixes = prologue(eng.model, eng.sheet)
    bindings = {"x": URIRef("https://example.org/bBig")}
    assert eng.mirror is not None and eng.mirror.synced
    native = p.breakdown(eng.view, bindings, prefixes, eng.mirror)
    pure = p.breakdown(eng.view, bindings, prefixes)
    assert native == pure and [round(v, 9) for _r, v in native] == [6.0]  # 0.1 * (100 - 40)
    assert p.score_of(native) == p.score(eng.view, bindings, prefixes)


def test_the_tick_writes_an_acquisition_record(tmp_path):
    import json
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "model.ttl").write_text(PFX + JUDGE + DO_IT)
    (tmp_path / "sheet.ttl").write_text(TODO_SHEET)
    log = tmp_path / "activity.jsonl"  # a persistent project: the tick records its decision
    eng = Engine(Project.load(tmp_path), activity_path=log)
    eng.step()
    records = [json.loads(line) for line in log.read_text().splitlines() if line.strip()]
    assert len(records) == 1
    rec = records[0]
    assert rec["source"] == "autopilot"
    assert rec["choice"]["proposer"] == "do it"  # the choice carries who proposed it
    assert rec["choice"]["operation"].endswith("doIt")
    assert rec["support"]  # the full support: the competing actions (here its one)
    assert rec["choice"]["reasons"]  # and the explanation is recorded with the choice


def test_the_report_explains_the_winner(tmp_path):
    # the report carries the proposer's gloss, the judges that woke it, and the score per
    # consideration (doc/notes/domino.md) -- structured, so it reaches the UI, the log and a parse.
    model = PFX + '''
ex:judgeOpen a lr:Judge ; rdfs:label "open items" ; rdfs:comment "an item still to do" ;
  lr:query """CONSTRUCT { ex:goal ex:open ?x } WHERE { ?x a ex:Item ; ex:state "todo" }""" .
ex:doIt a lr:ActionProposer ; rdfs:label "do it" ; rdfs:comment "an open item is finished" ;
  lr:listensTo ex:judgeOpen ;
  lr:consideration [ rdfs:label "there is something to do" ;
                     lr:pattern """ex:goal ex:open ?x""" ; lr:weight 1 ; lr:hard true ] ;
  lr:combine lr:Sum ;
  lr:params "x" ;
  lr:where """ex:goal ex:open ?x . ?x ex:state "todo" .""" ;
  lr:delete """?x ex:state "todo" """ ;
  lr:insert """?x ex:state "done" """ .
'''
    eng = make(tmp_path, model, TODO_SHEET)
    app, report = eng.decide_actions()
    rec = next(r for r in report.records if r.status == "chosen")
    assert rec.comment == "an open item is finished"
    assert ("open items", "an item still to do") in [tuple(j) for j in rec.woken_by]
    assert ("there is something to do", 1.0) in [(reason, round(float(v), 6)) for reason, v in rec.reasons]
