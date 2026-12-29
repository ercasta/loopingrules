"""The assembly: an operation declares its inputs, the engine compiles judges from them, action
proposers build the call, and the operation runs when it is complete (doc/notes/domino.md).

There is no operation-level fit here: the operation is *built*, not ranked. The declaration is the
seed's "compile the judges from the operation declaration"."""

import pytest
from rdflib import Literal, URIRef

from loopingrules.engine import Engine
from loopingrules.project import Project

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/> . "
       "@prefix train: <https://example.org/train#> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

B1, BOOKED = URIRef("https://example.org/b1"), URIRef("https://example.org/booked")

BOOK = PFX + '''
ex:book a lr:Operation ; rdfs:label "book the trip" ;
  lr:subject [ lr:param "b" ; lr:class ex:Booking ] ;
  lr:input   [ lr:param "train" ; lr:class train:Train ; lr:via train:train ] ;
  lr:input   [ lr:param "seat"  ; lr:class train:Seat  ; lr:via train:seat  ] ;
  lr:params "b" ;
  lr:where """ ?b a ex:Booking ; train:train ?train ; train:seat ?seat .
               ?train a train:Train . ?seat a train:Seat .
               FILTER NOT EXISTS { ?b ex:booked true } """ ;
  lr:insert """ ?b ex:booked true """ .
'''
FILLERS = PFX + '''
ex:fillTrain a lr:ActionProposer ; rdfs:label "fill: a train" ;
  lr:consideration [ lr:pattern "?b lr:openInput train:train" ; lr:hard true ] ;
  lr:combine lr:Sum ; lr:params "b train" ;
  lr:where """ ?b lr:openInput train:train . ?train a train:Train ; train:forTrip ?b . """ ;
  lr:insert """ ?b train:train ?train """ .
ex:fillSeat a lr:ActionProposer ; rdfs:label "fill: a seat" ;
  lr:consideration [ lr:pattern "?b lr:openInput train:seat" ; lr:hard true ] ;
  lr:combine lr:Sum ; lr:params "b seat" ;
  lr:where """ ?b lr:openInput train:seat . ?seat a train:Seat ; train:forTrip ?b . """ ;
  lr:insert """ ?b train:seat ?seat """ .
'''
SHEET = PFX + '''
ex:b1 a ex:Booking .
ex:t1 a train:Train ; train:forTrip ex:b1 .
ex:s1 a train:Seat ; train:forTrip ex:b1 .
'''


def make(tmp_path, model) -> Engine:
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "model.ttl").write_text(model)
    (tmp_path / "sheet.ttl").write_text(SHEET)
    return Engine(Project.load(tmp_path, persist=False))


def test_the_declaration_compiles_a_judge_per_input(tmp_path):
    eng = make(tmp_path, BOOK + FILLERS)
    compiled = [d for d in eng.judges if "-input-" in str(d.iri)]
    assert len(compiled) == 2
    assert eng.operations[0].inputs and eng.operations[0].subject.param == "b"


def test_an_operation_without_declared_inputs_compiles_nothing(tmp_path):
    model = PFX + "ex:mark a lr:Operation ; lr:where '?x a ex:Thing' ; lr:insert '?x ex:done true' ."
    assert not [d for d in make(tmp_path, model).judges if "-input-" in str(d.iri)]


def test_the_tick_builds_the_call_then_runs_it(tmp_path):
    eng = make(tmp_path, BOOK + FILLERS)
    names = []
    for _ in range(5):
        result = eng.step()
        names.append(result.application.operation.name if result.application else result.status)
        if result.status != "applied":
            break
    assert names[:3] == ["fill: a seat", "fill: a train", "book the trip"]
    assert (B1, BOOKED, Literal(True)) in eng.sheet


def test_an_input_without_a_via_is_refused(tmp_path):
    model = PFX + '''
ex:book a lr:Operation ; rdfs:label "book" ;
  lr:subject [ lr:param "b" ; lr:class ex:Booking ] ;
  lr:input [ lr:param "train" ; lr:class train:Train ] ;
  lr:params "b" ; lr:where "?b a ex:Booking ; train:train ?train" ; lr:insert "?b ex:ok true" .
'''
    with pytest.raises(ValueError, match="lr:via"):
        make(tmp_path, model)


def test_an_assembled_operation_is_run_as_a_call_not_selected(tmp_path):
    eng = make(tmp_path, BOOK + FILLERS)
    eng.step()  # fill: a seat
    eng.step()  # fill: a train
    assert eng.assemble_operations and not eng.builtin_operations  # a call, not a candidate
    assert eng.decide_actions()[0] is None  # nothing selects it as an action
    eng.tool_phase()  # the call phase runs it -- where a tool call runs, no approver needed
    assert (B1, BOOKED, Literal(True)) in eng.sheet
