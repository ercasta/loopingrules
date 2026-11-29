"""Design D35: proposers. A proposal phase between ticks: proposers whose trigger fires
propose, the engine mixes their softmaxed outputs by weight, checks the proposals like any
application, and the first valid one (or a seeded draw) wins."""

import random
import shutil
import sys
import time
from pathlib import Path

import pytest
from rdflib import URIRef

from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.proposers import Proposal, softmax

EX = "https://example.org/"
PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/> . "
       "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

# "pick" is for the built-in proposer; "take" only proposers propose.
MODEL = PFX + '''
ex:pick a lr:Operation ; rdfs:label "pick" ; lr:params "x" ;
  lr:where "?x a ex:Item . FILTER NOT EXISTS { ?x ex:done true }" ; lr:insert "?x ex:done true" .
ex:take a lr:Operation ; rdfs:label "take" ; lr:params "x" ;
  lr:where "?x a ex:Item . FILTER NOT EXISTS { ?x ex:done true }" ;
  lr:requires [ rdfs:label "not ex:c" ; lr:ask "FILTER (?x != ex:c)" ] ;
  lr:insert "?x ex:done true . ?x ex:by ex:taker" .
'''
SHEET = PFX + "ex:a a ex:Item . ex:b a ex:Item . ex:c a ex:Item ."


def proposer(iri="ex:taker", trigger="lr:predicate rdf:type ; lr:object ex:Item ; lr:on lr:state",
             proposes="ex:take", extra=""):
    return f'{iri} a lr:Proposer ; rdfs:label "{iri[3:]}" ; lr:proposes {proposes} ; lr:trigger [ {trigger} ] {extra} .\n'


def make(tmp_path, proposers_ttl, impls, sheet=SHEET) -> Engine:
    (tmp_path / "model.ttl").write_text(MODEL + PFX + proposers_ttl)
    (tmp_path / "sheet.ttl").write_text(sheet)
    return Engine(Project.load(tmp_path, persist=False), proposers={EX + k: v for k, v in impls.items()})


def take(x, score=1.0):
    return Proposal(URIRef(EX + "take"), {"x": URIRef(EX + x)}, score)


def done_by(eng):
    return sorted(str(s)[len(EX):] for s in eng.sheet.subjects(URIRef(EX + "by"), URIRef(EX + "taker")))


def test_a_proposal_wins_and_is_applied(tmp_path):
    eng = make(tmp_path, proposer(), {"taker": lambda view: [take("b")]})
    r = eng.step()
    assert r.status == "applied" and r.application.operation.name == "take"
    assert done_by(eng) == ["b"]
    assert r.report.consulted == ["built-in", "taker"]
    chosen = [x for x in r.report.records if x.status == "chosen"]
    assert [(x.proposer, x.bindings["x"]) for x in chosen] == [("taker", URIRef(EX + "b"))]


def test_operations_a_proposer_proposes_are_not_matched_by_the_engine(tmp_path):
    eng = make(tmp_path, proposer(), {"taker": lambda view: []})
    assert [op.name for op in eng.builtin_operations] == ["pick"]
    assert {a.operation.name for a in eng.applications()} == {"pick"}
    assert eng.step().application.operation.name == "pick"  # the proposer had nothing


def test_every_proposal_is_checked(tmp_path):
    # not an item, a guard that fails, and a valid one: the first valid one wins
    eng = make(tmp_path, proposer(extra="; lr:temperature 1"),
               {"taker": lambda view: [take("zzz", 3), take("c", 2), take("a", 1)]})
    eng.builtin_weight = 0  # only the proposer
    r = eng.step()
    assert done_by(eng) == ["a"]
    status = {str(x.bindings["x"])[len(EX):]: x.status for x in r.report.records}
    assert status == {"zzz": "invalid: lr:where doesn't hold with these bindings",
                      "c": "invalid: lr:requires: not ex:c", "a": "chosen"}


def test_wrong_bindings_are_invalid(tmp_path):
    eng = make(tmp_path, proposer(), {"taker": lambda view: [Proposal(URIRef(EX + "take"), {"y": URIRef(EX + "a")})]})
    eng.builtin_weight = 0
    r = eng.step()
    assert r.status == "done" and "aren't the operation's parameters" in r.report.records[0].status


def test_a_proposer_not_triggered_is_not_consulted(tmp_path):
    calls = []
    eng = make(tmp_path, proposer(trigger="lr:predicate ex:go"),  # a change trigger
               {"taker": lambda view: calls.append(1) or [take("b")]})
    eng.step()  # the first tick: no change known, every change trigger fires
    assert len(calls) == 1
    r = eng.step()  # the change was ex:done / ex:by: no ex:go
    assert len(calls) == 1 and r.report.consulted == ["built-in"]
    assert r.application.operation.name == "pick"
    eng.edit(add=[(URIRef(EX + "x"), URIRef(EX + "go"), URIRef(EX + "y"))])
    eng.step()
    assert len(calls) == 2


def test_a_state_trigger_fires_while_its_pattern_holds(tmp_path):
    calls = []
    eng = make(tmp_path, proposer(trigger="lr:subject ex:job ; lr:on lr:state"),
               {"taker": lambda view: calls.append(1) or []})
    eng.step()
    assert calls == []
    eng.edit(add=[(URIRef(EX + "job"), URIRef(EX + "p"), URIRef(EX + "o"))])
    eng.step()
    eng.step()
    assert len(calls) == 2


def test_weights_mix_the_distributions(tmp_path):
    ttl = proposer("ex:p1") + proposer("ex:p2", extra="; lr:weight 3")
    eng = make(tmp_path, ttl, {"p1": lambda v: [take("a")], "p2": lambda v: [take("b")]})
    r = eng.step()
    assert done_by(eng) == ["b"]
    probs = {x.proposer: round(x.probability, 3) for x in r.report.records}
    # built-in 1, p1 1, p2 3: of 5
    assert probs == {"built-in": 0.2, "p1": 0.2, "p2": 0.6}


def test_the_same_application_from_two_proposers_adds_up(tmp_path):
    ttl = proposer("ex:p1") + proposer("ex:p2") + proposer("ex:p3", extra="; lr:weight 1.5")
    eng = make(tmp_path, ttl, {"p1": lambda v: [take("a")], "p2": lambda v: [take("a")],
                               "p3": lambda v: [take("b")]})
    eng.builtin_weight = 0
    eng.step()
    assert done_by(eng) == ["a"]  # 2/3.5 against 1.5/3.5


def test_softmax_and_abstaining():
    assert softmax([1, 3, 3], 0) == [0, 1, 0]  # argmax, the first of equals
    p = softmax([0, 1], 1)
    assert p[1] > p[0] and abs(sum(p) - 1) < 1e-9
    assert softmax([], 1) == []


def test_a_pass_score_lowers_a_proposer_s_weight(tmp_path):
    # p1 is sure; p2 proposes b but mostly abstains: a wins although p2 weighs more
    ttl = proposer("ex:p1") + proposer("ex:p2", extra="; lr:weight 2 ; lr:temperature 1")
    eng = make(tmp_path, ttl, {"p1": lambda v: [take("a")], "p2": lambda v: ([take("b", 0)], 3.0)})
    eng.builtin_weight = 0
    eng.step()
    assert done_by(eng) == ["a"]


def test_a_missed_deadline_is_an_error(tmp_path):
    def slow(view):
        time.sleep(0.5)
        return [take("a")]
    ttl = proposer("ex:fast") + proposer("ex:slow")
    eng = make(tmp_path, ttl, {"fast": lambda v: [take("b")], "slow": slow})
    eng.deadline = 0.1
    eng.builtin_weight = 0
    r = eng.step()
    assert done_by(eng) == ["b"]
    assert r.report.errors == ["proposer slow missed the deadline (0.1 s)"]


def test_a_failing_proposer_is_an_error(tmp_path):
    def broken(view):
        raise RuntimeError("boom")
    eng = make(tmp_path, proposer(), {"taker": broken})
    r = eng.step()
    assert r.application.operation.name == "pick" and "taker failed" in r.report.errors[0]


def test_sampling_is_seeded(tmp_path):
    def run(seed):
        d = tmp_path / str(seed) / str(random.random())
        d.mkdir(parents=True)
        eng = make(d, proposer(extra="; lr:temperature 1"),
                   {"taker": lambda v: [take("a"), take("b")]})
        eng.builtin_weight, eng.sampling, eng.rng = 0, True, random.Random(seed)
        eng.step()
        return done_by(eng)
    picks = {tuple(run(s)) for s in range(12)}
    assert picks == {("a",), ("b",)}  # both get drawn
    assert run(5) == run(5)


@pytest.mark.parametrize("ttl, problem", [
    ('ex:p a lr:Proposer ; lr:proposes ex:take .', "no lr:trigger"),
    ('ex:p a lr:Proposer ; lr:trigger [ lr:on lr:state ] .', "needs a subject"),
    ('ex:p a lr:Proposer ; lr:trigger [ lr:predicate ex:q ; lr:on ex:sometimes ] .', "lr:on"),
    ('ex:p a lr:Proposer ; lr:proposes ex:nothing ; lr:trigger [ lr:predicate ex:q ] .', "unknown operations"),
    ('ex:p a lr:Proposer ; lr:weight -1 ; lr:trigger [ lr:predicate ex:q ] .', "negative"),
])
def test_bad_declarations_are_refused(tmp_path, ttl, problem):
    with pytest.raises(ValueError, match=problem):
        make(tmp_path, ttl, {})


def test_a_proposer_without_code_is_linted_and_the_engine_runs_as_before(tmp_path):
    eng = make(tmp_path, proposer(), {})
    assert eng.lint == ["proposer 'taker' has no implementation registered, so it's never consulted: "
                        "nothing proposes https://example.org/take"]
    r = eng.step()
    assert r.report is None and r.application.operation.name == "pick"


# --- the Rubik solver as a proposer (examples/rubik-solver) -------------------------

ROOT = Path(__file__).resolve().parents[2] / "examples"


def test_the_rubik_solver_proposer_solves_a_scramble(tmp_path):
    sys.path.insert(0, str(ROOT / "rubik-solver"))
    from proposer import IRI, Solver
    d = tmp_path / "rubik"
    shutil.copytree(ROOT / "rubik", d, ignore=shutil.ignore_patterns(".lr", "*.py", "__pycache__"))
    shutil.copytree(ROOT / "rubik-solver", d / "layers" / "rubik-solver",
                    ignore=shutil.ignore_patterns("*.py", "__pycache__"))
    eng = Engine(Project.load(d, persist=False), proposers={IRI: Solver()})
    assert eng.lint == []
    eng.post("[] a rk:Scramble ; rk:moves ( mv:R mv:U mv:Fi ) .")
    eng.run()
    eng.post("[] a rs:Solve .")
    ops = []
    r = eng.run(on_step=lambda r: r.application and ops.append(r.application.operation.name))
    assert r.status == "done" and not any(x.report and x.report.errors for x in [r])
    assert ops[0] == "start the solver" and ops[-1] == "solver done"
    assert set(ops[1:-1]) == {"solver move"}
    said = {str(o) for o in eng.sheet.objects(None, URIRef("https://loopingrules.org/ns#text"))}
    assert "Solved." in said


def test_the_engine_refuses_a_solver_that_lies(tmp_path):
    d = tmp_path / "rubik"
    shutil.copytree(ROOT / "rubik", d, ignore=shutil.ignore_patterns(".lr", "*.py", "__pycache__"))
    shutil.copytree(ROOT / "rubik-solver", d / "layers" / "rubik-solver",
                    ignore=shutil.ignore_patterns("*.py", "__pycache__"))
    done = Proposal(URIRef("https://example.org/rubik/solver#done"), {})
    eng = Engine(Project.load(d, persist=False), proposers={"https://example.org/rubik/solver#solver": lambda v: [done]})
    eng.post("[] a rk:Scramble ; rk:moves ( mv:R ) .")
    eng.run()
    eng.post("[] a rs:Solve .")
    eng.step()  # start
    r = eng.step()
    assert r.status == "done"
    assert r.report.records[0].status == "invalid: lr:requires: the cube is solved"
