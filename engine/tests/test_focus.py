"""lr:Focus: an operation asks the UI to move to a thing; the UI, as a tool, reports it done."""

import pytest
from fastapi.testclient import TestClient
from rdflib import RDF, Literal, Namespace, URIRef

from loopingrules.api import create_app
from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.vocab import LR

EX = Namespace("https://example.org/")
PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

MODEL = PFX + '''
ex:askDate a lr:Operation ; rdfs:label "ask for the date" ;
  lr:params "trip" ;
  lr:where  """ ?trip a ex:Trip . FILTER NOT EXISTS { ?trip ex:date ?d } FILTER NOT EXISTS { ?f lr:focus ?trip } """ ;
  lr:insert """ [] a lr:Focus ; lr:focus ?trip ; lr:status lr:Pending ; lr:text "which day?" . """ .
'''


def make(tmp_path) -> Engine:
    (tmp_path / "model.ttl").write_text(MODEL)
    (tmp_path / "controllers.ttl").write_text(PFX)
    (tmp_path / "sheet.ttl").write_text(PFX + "ex:t1 a ex:Trip .")
    return Engine(Project.load(tmp_path))


def requests(eng):
    return sorted(eng.sheet.subjects(RDF.type, LR.Focus))


def test_an_operation_asks_and_the_ui_reports(tmp_path):
    eng = make(tmp_path)
    eng.run(max_ticks=5)
    [f] = requests(eng)
    assert (f, LR.focus, EX.t1) in eng.sheet and (f, LR.status, LR.Pending) in eng.sheet
    eng.focus_done(f)
    assert (f, LR.status, LR.Done) in eng.sheet and (f, LR.status, LR.Pending) not in eng.sheet
    assert eng.project.journal[-1].headers["kind"] == "tool"
    eng.run(max_ticks=5)
    assert requests(eng) == [f]  # one request per question: it stays as the record, and isn't asked again
    with pytest.raises(KeyError):
        eng.focus_done(f)  # not pending any more


def test_the_focus_shape_refuses_a_request_without_a_target(tmp_path):
    eng = make(tmp_path)
    assert eng.new_violations({(EX.f, RDF.type, LR.Focus), (EX.f, LR.status, LR.Pending)})


def test_the_api_reports_it(tmp_path):
    make(tmp_path)
    (tmp_path / "sheet.ttl").write_text(PFX + "ex:t1 a ex:Trip . ex:f1 a lr:Focus ; lr:focus ex:t1 ; lr:status lr:Pending .")
    with TestClient(create_app(tmp_path, trust_path=tmp_path / "trust.ttl")) as c:
        assert c.post("/api/focus", json={"id": "<https://example.org/f1>"}).status_code == 200
        assert c.post("/api/focus", json={"id": "<https://example.org/f1>"}).status_code == 404
        assert c.post("/api/focus", json={"id": "<https://example.org/nope>"}).status_code == 404
