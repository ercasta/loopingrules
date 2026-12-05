import shutil
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from loopingrules.api import create_app
from loopingrules.engine import Engine

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "folder-scan"


@pytest.fixture
def client(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    (data / "a.txt").write_text("1\n2\n")
    proj = tmp_path / "proj"
    shutil.copytree(EXAMPLE, proj, ignore=shutil.ignore_patterns(".lr"))
    sheet = (proj / "sheet.ttl").read_text().replace('ex:path "."', f'ex:path "{data.as_posix()}"')
    (proj / "sheet.ttl").write_text(sheet)
    with TestClient(create_app(proj, trust_path=tmp_path / "trust.ttl")) as c:
        yield c


def test_sheet_and_edit(client):
    s = client.get("/api/sheet").json()
    assert any(t["p"]["short"] == "ex:path" for t in s["triples"])
    assert s["violations"] == []
    r = client.post("/api/sheet/triples", json={"s": "ex:orphan", "p": "a", "o": "ex:File"})
    assert r.status_code == 200
    s = client.get("/api/sheet").json()
    added = next(t for t in s["triples"] if t["s"]["short"] == "ex:orphan")
    assert added["changed"]
    assert any(v["focus"] == "ex:orphan" for v in s["violations"])
    r = client.post("/api/sheet/delete", json={k: added[k]["n3"] for k in "spo"})
    assert r.status_code == 200
    assert client.get("/api/sheet").json()["violations"] == []


def test_bad_term(client):
    r = client.post("/api/sheet/triples", json={"s": "nope:x", "p": "a", "o": "1"})
    assert r.status_code == 400


def test_manual_apply_and_approval(client):
    apps = client.get("/api/applications").json()["applications"]
    assert [a["operation"] for a in apps] == ["scan folder"]
    assert client.post(f"/api/apply/{apps[0]['id']}").status_code == 200
    [call] = client.get("/api/state").json()["pending"]
    assert call["command"].startswith("ls -1p")
    assert client.post("/api/approvals", json={"id": call["id"], "approve": True}).status_code == 200
    assert client.get("/api/state").json()["pending"] == []
    ops = {a["operation"] for a in client.get("/api/applications").json()["applications"]}
    assert ops == {"register file"}


def test_contains_filter(client):
    r = client.get("/api/applications", params={"contains": "?f ex:scanned true"}).json()
    assert len(r["applications"]) == 1
    r = client.get("/api/applications", params={"contains": "?f ex:lineCount ?n"}).json()
    assert r["applications"] == []


def test_autopilot_with_approvals(client):
    client.post("/api/autopilot/start", json={"delay_ms": 0})
    deadline = time.time() + 30
    while time.time() < deadline:
        st = client.get("/api/state").json()
        for call in st["pending"]:
            client.post("/api/approvals", json={"id": call["id"], "approve": True})
        if st["autopilot"] == "done":
            break
        time.sleep(0.05)
    assert st["autopilot"] == "done"
    triples = client.get("/api/sheet").json()["triples"]
    assert any(t["p"]["short"] == "ex:lineCount" and t["o"]["value"] == "2" for t in triples)


def test_suggest_predicates_for_new_file(client):
    client.post("/api/sheet/triples", json={"s": "ex:f1", "p": "a", "o": "ex:File"})
    r = client.get("/api/suggest", params={"field": "p", "s": "ex:f1"}).json()
    missing = {m["value"] for m in r["missing"]}
    assert missing == {"ex:name", "ex:inFolder"}
    values = [i["value"] for i in r["items"]]
    assert values.index("ex:name") < values.index("ex:extension")  # missing first


def test_suggest_objects(client):
    client.post("/api/sheet/triples", json={"s": "ex:f1", "p": "a", "o": "ex:File"})
    # sh:class -> existing instances
    r = client.get("/api/suggest", params={"field": "o", "s": "ex:f1", "p": "ex:inFolder"}).json()
    assert [i["value"] for i in r["items"]] == ["ex:target"]
    assert r["constraint"]["class"] == "ex:Folder"
    # sh:datatype
    r = client.get("/api/suggest", params={"field": "o", "s": "ex:f1", "p": "ex:lineCount"}).json()
    assert r["constraint"] == {"kind": "literal", "datatype": "xsd:integer"}
    # rdf:type -> target classes
    r = client.get("/api/suggest", params={"field": "o", "s": "ex:new", "p": "a"}).json()
    assert {"ex:File", "ex:Folder", "lr:ShellCall"} <= {i["value"] for i in r["items"]}
    # sh:in on the built-in tool shape
    client.post("/api/sheet/triples", json={"s": "ex:c", "p": "a", "o": "lr:ShellCall"})
    r = client.get("/api/suggest", params={"field": "o", "s": "ex:c", "p": "lr:status"}).json()
    assert [i["value"] for i in r["items"]] == ["lr:Pending", "lr:Done", "lr:Rejected", "lr:Failed"]


def test_suggest_full_and_typable(client):
    r = client.get("/api/suggest", params={"field": "o", "s": "ex:target", "p": "ex:path"}).json()
    assert "full" in r["constraint"]
    r = client.get("/api/suggest", params={"field": "p", "s": "ex:target"}).json()
    assert next(i for i in r["items"] if i["value"] == "ex:path")["status"] == "full"
    r = client.get("/api/suggest", params={"field": "s", "q": "targ"}).json()
    assert r["items"] == [{"value": "ex:target", "hint": "ex:Folder"}]


def test_remember_approval_then_autopilot_runs_unattended(client):
    client.post("/api/autopilot/step")  # scan folder -> ls call pending
    [call] = client.get("/api/state").json()["pending"]
    assert call["suggested"] == "ls -1p '{}'"
    bad = client.post("/api/approvals", json={"id": call["id"], "approve": True, "remember": "ls {}"})
    assert bad.status_code == 400
    client.post("/api/approvals", json={"id": call["id"], "approve": True, "remember": call["suggested"]})
    client.post("/api/trust", json={"template": "wc -l < '{}'"})
    assert {r["template"] for r in client.get("/api/trust").json()["rules"]} == {"ls -1p '{}'", "wc -l < '{}'"}
    for _ in range(50):
        if client.post("/api/autopilot/step").json()["status"] == "done":
            break
    st = client.get("/api/state").json()
    assert st["pending"] == []
    assert any(e.get("rule") == "wc -l < '{}'" for e in st["log"])
    triples = client.get("/api/sheet").json()["triples"]
    assert any(t["p"]["short"] == "ex:lineCount" for t in triples)


def test_undo_and_export_over_http(client):
    client.post("/api/sheet/triples", json={"s": "ex:x", "p": "rdfs:label", "o": '"hello"'})
    st = client.get("/api/state").json()
    assert st["undo"] == "edit"
    assert client.post("/api/undo").status_code == 200
    assert not any(t["s"]["short"] == "ex:x" for t in client.get("/api/sheet").json()["triples"])
    r = client.get("/api/export", params={"sheet": "state"})
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
    assert "folder-scan-0.5.0.lr.zip" in r.headers["content-disposition"]
    # pending calls say whether the package declared them
    client.post("/api/autopilot/step")
    [call] = client.get("/api/state").json()["pending"]
    assert call["declared"] is True


@pytest.mark.parametrize("action", ["start", "step"])
def test_a_failing_step_is_reported(client, monkeypatch, action):
    def boom(self):
        raise RuntimeError("boom")

    monkeypatch.setattr(Engine, "step", boom)
    client.post(f"/api/autopilot/{action}")
    for _ in range(100):
        state = client.get("/api/state").json()
        if state["autopilot"] == "failed":
            break
        time.sleep(0.05)
    assert state["autopilot"] == "failed" and state["error"] == "RuntimeError: boom"
    assert state["log"][-1]["kind"] == "error"
    monkeypatch.undo()
    client.post("/api/autopilot/step")
    assert client.get("/api/state").json()["error"] is None


def test_change_a_triple_in_place(client):
    def row(s):
        return next(t for t in client.get("/api/sheet").json()["triples"] if t["s"]["short"] == s and t["p"]["short"] == "ex:note")

    def change(subject, **new):
        old = {k: row(subject)[k]["n3"] for k in "spo"}
        return client.post("/api/sheet/change", json={"old": old, **new})

    client.post("/api/sheet/triples", json={"s": "ex:a", "p": "ex:note", "o": "first"})
    text = 'due righe:\n"perch\u00e9" \\ no'
    assert change("ex:a", text=text).status_code == 200
    assert row("ex:a")["o"]["value"] == text
    assert change("ex:a", s="ex:b").status_code == 200  # only the subject: the text is kept
    assert row("ex:b")["o"]["value"] == text
    assert change("ex:b", s="[]").status_code == 400
    assert change("ex:b", o="42").status_code == 200
    assert row("ex:b")["o"]["datatype"] == "xsd:integer"
    client.post("/api/undo")
    assert row("ex:b")["o"]["value"] == text  # one edit, one undo


def test_new_thing_and_class_descriptions(tmp_path):
    (tmp_path / "model.ttl").write_text("""@prefix ex: <https://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix lr: <https://loopingrules.org/ns#> . @prefix dcterms: <http://purl.org/dc/terms/> .
        <urn:lr:package> a lr:Package ; dcterms:title "trips" ; lr:listen true .
        ex:WantedShape a sh:NodeShape ; sh:targetClass ex:TripWanted ; sh:description "plan a trip" .
        ex:plan a lr:Operation ; lr:where "?o a ex:TripWanted ." ; lr:delete "?o a ex:TripWanted ." ;
          lr:insert "[] a ex:Trip ." .""", encoding="utf-8")
    with TestClient(create_app(tmp_path, trust_path=tmp_path / "trust")) as c:
        found = c.get("/api/suggest", params={"field": "o", "s": "[]", "p": "a", "q": "plan"}).json()["items"]
        assert found == [{"value": "ex:TripWanted", "hint": "plan a trip"}]
        added = c.post("/api/sheet/triples", json={"s": "", "p": "a", "o": "ex:TripWanted"})
        assert added.status_code == 200 and added.json()["subject"].startswith("gen:")
        for _ in range(100):  # lr:listen: autopilot is already on, and takes the occasion
            types = {t["o"]["short"] for t in c.get("/api/sheet").json()["triples"] if t["p"]["short"] == "a"}
            listening = c.get("/api/state").json()["autopilot"] == "listening"
            if "ex:Trip" in types and listening:
                break
            time.sleep(0.05)
        assert "ex:Trip" in types and "ex:TripWanted" not in types
        assert listening


def test_rename_everywhere(tmp_path):
    ex = "@prefix ex: <https://example.org/> . @prefix lr: <https://loopingrules.org/ns#> .\n"
    (tmp_path / "model.ttl").write_text(ex + 'ex:o a lr:Operation ; lr:where "ex:paul ex:knows ?x" ; lr:insert "?x ex:seen true ." .\n'
                                        "ex:paul ex:born 1990 .\n", encoding="utf-8")
    (tmp_path / "sheet.ttl").write_text(ex + "ex:paul a ex:Person ; ex:knows ex:paul, ex:ann .\n"
                                        "ex:ann ex:knows ex:paul . ex:paula ex:knows ex:ann .\n", encoding="utf-8")
    with TestClient(create_app(tmp_path, trust_path=tmp_path / "trust")) as c:
        def rows():
            return {" ".join(t[k]["short"] for k in "spo") for t in c.get("/api/sheet").json()["triples"] if not t.get("source")}

        def change(subject, **new):
            row = next(t for t in c.get("/api/sheet").json()["triples"] if t["s"]["short"] == subject and t["p"]["short"] == "a")
            return c.post("/api/sheet/change", json={"old": {k: row[k]["n3"] for k in "spo"}, **new})

        before = rows()
        uses = c.get("/api/sheet/uses", params={"term": "<https://example.org/paul>"}).json()
        assert (uses["properties"], uses["references"]) == (3, 2)
        assert uses["elsewhere"] == ["ex:o", "ex:paul"]  # the operation's query, and the knowledge
        assert change("ex:paul", s="ex:ann", rename=["s"]).status_code == 409 and rows() == before
        assert change("ex:paul", s="ex:pablo", rename=["s"]).status_code == 200
        assert rows() == {"ex:pablo a ex:Person", "ex:pablo ex:knows ex:pablo", "ex:pablo ex:knows ex:ann",
                          "ex:ann ex:knows ex:pablo", "ex:paula ex:knows ex:ann"}
        c.post("/api/undo")
        assert rows() == before  # one change, one undo
        assert change("ex:paul", s="ex:ann", rename=["s"], merge=True).status_code == 200
        assert "ex:ann ex:knows ex:ann" in rows() and not any(r.startswith("ex:paul ") for r in rows())
