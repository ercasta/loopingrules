"""Design D40: the query box, Turtle paste, and the model view's vocabulary and previews."""

import shutil

from fastapi.testclient import TestClient
from rdflib import RDFS, Namespace

from loopingrules.api import create_app
from loopingrules.authoring import preview
from loopingrules.engine import Engine

from test_lazy_pick import ROOT, project as folder_project, stub_shell

EX = Namespace("https://example.org/folderscan#")


def client(tmp_path, app_mode=False):
    proj = tmp_path / "proj"
    shutil.copytree(ROOT / "folder-scan", proj, ignore=shutil.ignore_patterns(".lr"))
    if app_mode:
        with open(proj / "package.ttl", "a", encoding="utf-8") as f:
            f.write("\n<urn:lr:package> lr:directEdits false .\n")
    return TestClient(create_app(proj, tmp_path / "trust.ttl", watch_files=None))


def test_the_query_box_answers_select_construct_and_ask(tmp_path):
    c = client(tmp_path)
    r = c.post("/api/query", json={"query": "SELECT ?f ?p WHERE { ?f a ex:Folder ; ex:path ?p }"}).json()
    assert r["kind"] == "select" and r["vars"] == ["f", "p"] and r["rows"][0][0]["short"] == "ex:target"
    r = c.post("/api/query", json={"query": "CONSTRUCT { ?f ex:seen true } WHERE { ?f a ex:Folder }"}).json()
    assert r["kind"] == "triples" and r["count"] == 1
    assert c.post("/api/query", json={"query": "ASK { ex:target a ex:Folder }"}).json() == {"kind": "ask", "value": True}
    # derived triples are part of what it reads (D38)
    r = c.post("/api/query", json={"query": "SELECT * WHERE { ?f ex:txtFiles ?n }"}).json()
    assert r["kind"] == "select"


def test_the_query_box_is_read_only_and_local(tmp_path):
    c = client(tmp_path)
    assert c.post("/api/query", json={"query": "INSERT DATA { ex:a ex:b ex:c }"}).status_code == 400
    r = c.post("/api/query", json={"query": "SELECT * WHERE { SERVICE <http://x> { ?a ?b ?c } }"})
    assert r.status_code == 400 and "SERVICE" in r.json()["detail"]
    assert c.post("/api/query", json={"query": "SELECT * WHERE {"}).status_code == 400


def test_pasting_turtle_into_the_sheet_is_one_undoable_edit(tmp_path):
    c = client(tmp_path)
    ttl = 'ex:x a ex:Folder ; ex:path "x" . ex:y a ex:File ; ex:name "y" ; ex:inFolder ex:x . [] ex:note "anon" .'
    dry = c.post("/api/paste", json={"turtle": ttl, "dry_run": True}).json()
    assert dry["count"] == 6 and dry["violations"] == []
    assert not any(t["s"]["short"] == "ex:x" for t in c.get("/api/sheet").json()["triples"])
    assert c.post("/api/paste", json={"turtle": ttl}).json()["count"] == 6
    triples = c.get("/api/sheet").json()["triples"]
    assert any(t["s"]["short"] == "ex:x" for t in triples)
    assert any(t["o"]["short"] == '"anon"' and t["s"]["short"].startswith("gen:") for t in triples)  # minted
    assert c.post("/api/undo").status_code == 200
    assert not any(t["s"]["short"] == "ex:x" for t in c.get("/api/sheet").json()["triples"])


def test_a_paste_reports_the_violations_it_would_cause(tmp_path):
    c = client(tmp_path)
    r = c.post("/api/paste", json={"turtle": 'ex:z a ex:Folder .', "dry_run": True}).json()  # no ex:path
    assert r["violations"] and r["count"] == 1
    assert c.post("/api/paste", json={"turtle": "this is not turtle"}).status_code == 400


def test_pasting_into_the_model_adds_definitions(tmp_path):
    c = client(tmp_path)
    ttl = '''ex:mark a lr:Operation ; rdfs:label "mark" ; lr:params "f" ;
               lr:where "?f a ex:Folder . FILTER NOT EXISTS { ?f ex:marked true }" ; lr:insert "?f ex:marked true" ;
               lr:requires [ rdfs:label "always" ; lr:ask "FILTER(true)" ] .'''
    assert c.post("/api/paste", json={"turtle": ttl, "model": True, "dry_run": True}).json()["count"] == 8
    assert c.post("/api/paste", json={"turtle": ttl, "model": True}).status_code == 200
    assert "mark" in c.get("/api/state").json()["operations"]


def test_app_mode_needs_unlocking_to_paste(tmp_path):
    c = client(tmp_path, app_mode=True)
    assert c.post("/api/paste", json={"turtle": "ex:a ex:b ex:c ."}).status_code == 403
    assert c.post("/api/paste", json={"turtle": "ex:a ex:b ex:c .", "force": True}).status_code == 200


def test_the_model_view_suggests_the_lr_vocabulary(tmp_path):
    c = client(tmp_path)
    r = c.get("/api/suggest", params={"field": "p", "s": "ex:classifyFile", "model": "true"}).json()
    values = {i["value"] for i in r["items"]}
    assert {"lr:where", "lr:insert", "lr:params", "lr:requires"} <= values
    # a bare type doesn't load (an operation needs lr:where): the UI starts from a template
    assert c.post("/api/paste", json={"turtle": 'ex:fresh a lr:Operation .', "model": True}).status_code == 422
    assert c.post("/api/paste", json={"turtle": 'ex:fresh a lr:Operation ; lr:where "" .', "model": True}).status_code == 200
    r = c.get("/api/suggest", params={"field": "p", "s": "ex:fresh", "model": "true"}).json()
    assert "lr:insert" in {i["value"] for i in r["items"]}
    # an action proposer gets the action-proposer vocabulary (doc/notes/domino.md)
    ap = 'ex:ap a lr:ActionProposer ; lr:consideration [ lr:pattern "?x a ex:Folder" ] ; lr:insert "?x ex:seen true" .'
    assert c.post("/api/paste", json={"turtle": ap, "model": True}).status_code == 200
    r = c.get("/api/suggest", params={"field": "p", "s": "ex:ap", "model": "true"}).json()
    assert {"lr:consideration", "lr:combine", "lr:listensTo"} <= {i["value"] for i in r["items"]}


def test_previews_of_controllers_and_shapes(tmp_path):
    eng = Engine(folder_project(tmp_path, "folder-scan", False), shell=stub_shell(), approver=lambda c: True)
    eng.run(max_ticks=8)
    out = preview(eng, EX.preferFewPendingCalls, RDFS.comment, "x")
    assert out["kind"] == "controller" and out["scores"]
    from loopingrules.validation import SH
    [ps] = [o for o in eng.project.model.objects(EX.FolderShape, SH.property)]
    out = preview(eng, ps, SH.description, "x")  # a node under the shape: its definition is the shape
    assert out["kind"] == "shape" and out["count"] == 0


def test_preview_of_an_action_proposer(tmp_path):
    c = client(tmp_path)
    ttl = ('ex:fix a lr:ActionProposer ; rdfs:label "fix" ;\n'
           '  lr:consideration [ lr:pattern "?f a ex:Folder ; ex:path ?p" ; lr:weight 1 ; lr:hard true ] ;\n'
           '  lr:insert "?f ex:seen true" .')
    assert c.post("/api/paste", json={"turtle": ttl, "model": True}).status_code == 200
    p = c.post("/api/model/preview", json={"s": "ex:fix", "p": "lr:insert", "text": "?f ex:seen true"}).json()
    assert p["kind"] == "action" and p["count"] >= 1 and p["scores"]


def test_the_ui_s_templates_for_new_definitions_load(tmp_path):
    c = client(tmp_path)
    nl = chr(10)
    bodies = {
        "lr:Operation": f'lr:where """{nl}  """ ; lr:insert """{nl}  """ .',
        "lr:OperationController": 'lr:query """SELECT (0 AS ?score) WHERE { }""" .',
        "lr:Controller": 'lr:query """SELECT (0 AS ?score) WHERE { }""" .',
        "lr:Judge": 'lr:query """CONSTRUCT { } WHERE { }""" .',
        "lr:ActionProposer": 'lr:combine lr:Sum ; lr:consideration [ lr:pattern """' + nl + '    ' + nl
                             + '  """ ; lr:weight 1 ; lr:hard true ] ; lr:insert """' + nl + '    ?s lr:note true .'
                             + nl + '  """ .',
        "lr:Proposer": 'lr:input lr:builtinProposer ; lr:query """CONSTRUCT { } WHERE { }""" .',
    }
    for i, (kind, body) in enumerate(bodies.items()):
        r = c.post("/api/paste", json={"turtle": f'ex:new{i} a {kind} ; rdfs:label "new{i}" ; {body}', "model": True})
        assert r.status_code == 200, (kind, r.json())
