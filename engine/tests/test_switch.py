"""A component's switch: `lr:enabled` on a judge and on an action proposer (composability).

A judge and a proposer are **data**, so whether they run should be data too -- the same move the
assembler makes, applied to the engine's own components: the switch is a **place** in the state, not a
flag in code. It is read each tick, so a `when / then` rule, a prompt or a landing can flip it
**mid-run** (doc/notes/assemble.md §8), and with no switch anywhere every model behaves as before.

A flip is an ordinary sheet write; `Engine.refresh` brings the derived layer up to it (that is what
`refresh` is for: to make the view current between ticks).
"""

from rdflib import Literal, URIRef

from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.vocab import LR

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

EX = "https://example.org/"
ITEM = URIRef(EX + "item")
JUDGE = URIRef(EX + "judgeOpen")
DO_IT = URIRef(EX + "doIt")
GOAL = URIRef(EX + "goal")
OPEN = URIRef(EX + "open")
STATE = URIRef(EX + "state")

# A judge writes a fact while an item is still to do; a proposer listens to it and finishes the item.
MODEL = PFX + '''
ex:judgeOpen a lr:Judge ; rdfs:label "open items" ;
  lr:query """CONSTRUCT { ex:goal ex:open ?x } WHERE { ?x a ex:Item ; ex:state "todo" }""" .
ex:doIt a lr:ActionProposer ; rdfs:label "do it" ;
  lr:listensTo ex:judgeOpen ;
  lr:consideration [ lr:pattern """ex:goal ex:open ?x""" ; lr:weight 1 ; lr:hard true ] ;
  lr:combine lr:Sum ;
  lr:params "x" ;
  lr:where """ex:goal ex:open ?x .""" ;
  lr:delete """?x ex:state "todo" """ ;
  lr:insert """?x ex:state "done" """ .
'''
SHEET = PFX + 'ex:item a ex:Item ; ex:state "todo" .'
OFF_JUDGE = PFX + f"<{JUDGE}> lr:enabled false .\n"
OFF_PROPOSER = PFX + f"<{DO_IT}> lr:enabled false .\n"


def make(tmp_path, sheet: str) -> Engine:
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "model.ttl").write_text(MODEL)
    (tmp_path / "sheet.ttl").write_text(sheet)
    return Engine(Project.load(tmp_path, persist=False))


def derived(eng: Engine, judge) -> set:
    return set(eng.derived.outputs.get(judge, ()))


def switched(eng: Engine, iri, on: bool) -> None:
    """Flip a component's switch the way a **move** would: remove the old value and add the new one
    (an ordinary journaled sheet write -- a `when / then` judge is add-only, so a flip is a move, as
    in the mid-run activation, doc/notes/assemble.md §8), then bring the view up to it."""
    eng.edit(add={(iri, LR.enabled, Literal(on))}, remove={(iri, LR.enabled, Literal(not on))})
    eng.refresh()


def test_with_no_switch_the_judge_and_the_proposer_run(tmp_path):
    eng = make(tmp_path, SHEET)
    assert eng.view.value(JUDGE, LR.enabled) is None  # absent: on
    assert derived(eng, JUDGE) == {(GOAL, OPEN, ITEM)}
    assert eng.step().status == "applied"
    assert eng.sheet.value(ITEM, STATE) == Literal("done")


def test_a_switched_off_judge_derives_nothing(tmp_path):
    eng = make(tmp_path, SHEET + OFF_JUDGE)
    assert not derived(eng, JUDGE)
    assert (GOAL, OPEN, ITEM) not in eng.view
    assert eng.step().status == "done"  # the proposer never wakes


def test_a_switched_off_proposer_stays_out_of_the_competition(tmp_path):
    eng = make(tmp_path, SHEET + OFF_PROPOSER)
    assert derived(eng, JUDGE) == {(GOAL, OPEN, ITEM)}  # the judge still runs...
    assert eng.step().status == "done"  # ...and no action is proposed


def test_the_switch_is_a_place_a_run_can_flip(tmp_path):
    """Off, then on: a journaled state write turns the judge on -- and off again withdraws its facts."""
    eng = make(tmp_path, SHEET + OFF_JUDGE)
    assert eng.step().status == "done"
    switched(eng, JUDGE, True)
    assert derived(eng, JUDGE) == {(GOAL, OPEN, ITEM)}  # the flip made it current: it derives
    assert eng.step().status == "applied"  # so the proposer fires
    switched(eng, JUDGE, False)
    assert not derived(eng, JUDGE)  # off again: its triples are withdrawn
    assert (GOAL, OPEN, ITEM) not in eng.view


def test_a_switched_off_proposer_can_be_flipped_mid_run(tmp_path):
    eng = make(tmp_path, SHEET + OFF_PROPOSER)
    assert eng.step().status == "done"
    switched(eng, DO_IT, True)
    assert eng.step().status == "applied"
    assert eng.sheet.value(ITEM, STATE) == Literal("done")
