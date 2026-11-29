"""Design D41: validation can be switched off; the shapes are then checked only on request."""

import pytest
from fastapi.testclient import TestClient
from rdflib import Literal, URIRef

from loopingrules.api import create_app
from loopingrules.channels import PostError
from loopingrules.check import check
from loopingrules.engine import Engine
from loopingrules.package import Manifest, read_manifest
from loopingrules.project import Project

EX = "https://example.org/"
PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix dcterms: <http://purl.org/dc/terms/> . "
       "@prefix sh: <http://www.w3.org/ns/shacl#> .\n")

# A counter that would go past its maximum: the shape is what stops it.
MODEL = PFX + '''
ex:inc a lr:Operation ; rdfs:label "inc" ;
  lr:where "ex:c ex:n ?n . FILTER(?n < 5) BIND(?n + 1 AS ?m)" ; lr:delete "ex:c ex:n ?n" ; lr:insert "ex:c ex:n ?m" .
ex:cShape a sh:NodeShape ; sh:targetNode ex:c ;
  sh:property [ sh:path ex:n ; sh:maxInclusive 3 ; sh:message "at most 3" ] .
'''
SHEET = PFX + "ex:c ex:n 0 ."
N = (URIRef(EX + "c"), URIRef(EX + "n"))


def write(tmp_path, extra=""):
    (tmp_path / "model.ttl").write_text(MODEL + PFX + extra)
    (tmp_path / "sheet.ttl").write_text(SHEET)
    return tmp_path


def make(tmp_path, extra=""):
    return Engine(Project.load(write(tmp_path, extra), persist=False))


def value(eng):
    return [int(o) for o in eng.sheet.objects(*N)]


def test_bind_works_in_this_model(tmp_path):
    eng = make(tmp_path)
    eng.run()
    assert value(eng) == [3]  # the shape stops the counter at 3


def test_off_the_shapes_don_t_guard_and_ticks_say_so(tmp_path):
    eng = make(tmp_path)
    eng.set_validation(False)
    eng.run()
    assert value(eng) == [5]  # only the operation's own pattern stops it
    assert [v["message"] for v in eng.sheet_violations()] == ["at most 3"]  # checked on request
    assert all(tx.headers.get("validated") == "false" for tx in eng.project.journal)


def test_back_on_existing_violations_don_t_freeze_the_sheet(tmp_path):
    eng = make(tmp_path, '''ex:reset a lr:Operation ; rdfs:label "reset" ;
      lr:where "ex:c ex:n 5" ; lr:delete "ex:c ex:n 5" ; lr:insert "ex:c ex:n 1" .''')
    eng.set_validation(False)
    eng.run(max_ticks=5)
    assert value(eng) == [5]
    eng.set_validation(True)
    # only new violations block (D13): resetting removes one, so it's allowed
    assert eng.step().application.operation.name == "reset"
    eng.run()
    assert value(eng) == [3]


def test_the_model_s_default_and_a_session_override(tmp_path):
    eng = make(tmp_path, 'ex:pkg a lr:Package ; dcterms:title "t" ; lr:validate false .')
    assert eng.model_validation is False and eng.validation is False
    eng.set_validation(True)
    assert eng.validation is True
    eng.reload_model()  # the override survives a model reload (D39)
    assert eng.validation is True
    eng.set_validation(None)
    assert eng.validation is False
    m = read_manifest(tmp_path)
    assert m.validate is False
    assert Manifest.from_graph(m.to_graph(), "x").validate is False


def test_posts_aren_t_checked_when_off(tmp_path):
    eng = make(tmp_path, 'ex:msgShape a sh:NodeShape ; sh:targetClass ex:Msg ; sh:property [ sh:path ex:text ; sh:minCount 1 ] .')
    with pytest.raises(PostError):
        eng.post("[] a ex:Msg .")
    eng.set_validation(False)
    eng.post("[] a ex:Msg .")


DERIVED = '''ex:twice a lr:Derivation ;
  lr:query """CONSTRUCT { ex:d ex:twice ?t } WHERE { ex:c ex:n ?n BIND(?n * 2 AS ?t) }""" .
ex:dShape a sh:NodeShape ; sh:targetNode ex:d ; sh:property [ sh:path ex:twice ; sh:maxInclusive 4 ] .'''
TWICE = (URIRef(EX + "d"), URIRef(EX + "twice"))


def test_derived_triples_are_kept_while_off_and_rechecked_when_on(tmp_path):
    eng = make(tmp_path, DERIVED)
    eng.set_validation(False)
    eng.run()
    eng._begin()
    assert list(eng.view.objects(*TWICE)) == [Literal(10)]  # kept: nothing checks it
    assert eng.dropped_derivations() == []
    eng.set_validation(True)
    assert list(eng.view.objects(*TWICE)) == []  # turning it on drops the invalid one
    assert len(eng.dropped_derivations()) == 1


def test_lr_check_validates_at_the_end_either_way(tmp_path):
    write(tmp_path)
    r = check(tmp_path, validate=False)
    assert [v["message"] for v in r.violations] == ["at most 3"]
    assert check(tmp_path).violations == []


def test_api_toggle_and_check_now(tmp_path):
    write(tmp_path)
    with TestClient(create_app(tmp_path, trust_path=tmp_path / "trust.ttl", watch_files=None)) as c:
        assert c.get("/api/state").json()["validation"] is True
        assert c.post("/api/validation", json={"on": False}).json() == {"validation": False, "modelValidation": True}
        apps = c.get("/api/applications").json()["applications"]
        assert all(a["valid"] for a in apps)
        for _ in range(5):
            c.post("/api/autopilot/step")
        sheet = c.get("/api/sheet").json()
        assert sheet["validation"] is False and sheet["checked"] is False and sheet["violations"] == []
        found = c.post("/api/check").json()["violations"]
        assert [v["message"] for v in found] == ["at most 3"]
        sheet = c.get("/api/sheet").json()
        assert sheet["checked"] is True and len(sheet["violations"]) == 1
        c.post("/api/validation", json={"on": None})
        assert c.get("/api/sheet").json()["validation"] is True
