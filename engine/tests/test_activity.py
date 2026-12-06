"""Design D49/D50: the activity log — one durable decision record per manual choice
(`doc/agent_net.md` §7), the training data a learned rescorer is fit from."""

from fastapi.testclient import TestClient

from loopingrules import activity
from loopingrules.api import create_app
from loopingrules.engine import Engine
from loopingrules.project import Project

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

MODEL = PFX + '''
ex:auto a lr:Operation ; rdfs:label "auto" ;
  lr:where "?x a ex:Item . FILTER NOT EXISTS { ?x ex:done true }" ;
  lr:insert "?x ex:done true" .
ex:look a lr:Operation ; rdfs:label "look" ; lr:manualOnly true ;
  lr:where "?x a ex:Item ." ;
  lr:insert "?x ex:seen true" .
'''
SHEET = PFX + "ex:a a ex:Item ."


def make(tmp_path, persist=True):
    (tmp_path / "model.ttl").write_text(MODEL)
    (tmp_path / "sheet.ttl").write_text(SHEET)
    return Engine(Project.load(tmp_path, persist=persist), activity_path=tmp_path / "activity.jsonl")


def test_a_manual_decision_is_recorded(tmp_path):
    eng = make(tmp_path)
    apps = eng.applications()
    auto = next(a for a in apps if a.operation.name == "auto")
    rec = eng.record_decision(auto, apps, source="manual")
    assert rec["source"] == "manual"
    assert rec["choice"]["operation"].endswith("/auto")
    # the full support, manual-only operations included (so the data isn't biased by the net)
    assert {c["operation"].rsplit("/", 1)[1] for c in rec["support"]} == {"auto", "look"}
    assert rec["model"] and len(rec["state"]) == 64 and rec["journal_tx"] == 0
    assert (tmp_path / "activity.jsonl").exists()
    [back] = eng.activity_log()
    assert back["choice"]["operation"] == rec["choice"]["operation"]


def test_nothing_is_written_without_persistence(tmp_path):
    eng = make(tmp_path, persist=False)  # `lr check` loads this way (D29)
    apps = eng.applications()
    assert eng.record_decision(apps[0], apps) is None
    assert not (tmp_path / "activity.jsonl").exists()


def test_the_model_version_follows_the_files(tmp_path):
    eng = make(tmp_path)
    before = activity.model_version(eng.project)
    (tmp_path / "model.ttl").write_text(MODEL.replace('"auto"', '"auto!"'))
    assert activity.model_version(eng.project) != before


def test_the_api_records_a_manual_apply(tmp_path):
    (tmp_path / "model.ttl").write_text(MODEL)
    (tmp_path / "sheet.ttl").write_text(SHEET)
    with TestClient(create_app(tmp_path, trust_path=tmp_path / "trust.ttl")) as c:
        apps = c.get("/api/applications").json()["applications"]
        auto = next(a for a in apps if a["operation"] == "auto")
        assert c.post(f"/api/apply/{auto['id']}").status_code == 200
        records = c.get("/api/activity").json()["records"]
    assert len(records) == 1
    assert records[0]["source"] == "manual" and records[0]["choice"]["name"] == "auto"
    assert {c["name"] for c in records[0]["support"]} == {"auto", "look"}
