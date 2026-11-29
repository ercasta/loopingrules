"""Design D39: live authoring. Model edits go back to the file they came from, rewriting
only the edited statements; packs are read-only; files edited elsewhere are reloaded;
drafts can be previewed."""

import shutil

import pytest
from fastapi.testclient import TestClient
from rdflib import RDF, RDFS, Graph, Literal, Namespace, URIRef

from loopingrules.api import create_app
from loopingrules.authoring import ModelEditor, ModelError, preview, rewrite, statements, subject_of
from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.vocab import LR

from test_lazy_pick import ROOT, project as folder_project, stub_shell

EX = Namespace("https://example.org/folderscan#")


def engine(tmp_path, layer=False):
    return Engine(folder_project(tmp_path, "folder-scan", layer), shell=stub_shell(), approver=lambda c: True)


# --- statements and rewriting ------------------------------------------------------

TRICKY = '''@prefix ex: <https://example.org/> .
PREFIX lr: <https://loopingrules.org/ns#>
# a comment with a . and "quotes" .
ex:a ex:p "a . string # not a comment" ;   # trailing comment .
     ex:q """multi
line . with "quotes" and . dots""" ;
     ex:r [ ex:s ( 1 2.5 ex:t ) ] .
<https://example.org/b#x> ex:p 'single . quoted' .
ex:c ex:p ex:d.
'''


def test_statements_respect_strings_comments_iris_and_nesting():
    sts = statements(TRICKY)
    assert [s.subject for s in sts] == ["@prefix", "PREFIX", "ex:a", "<https://example.org/b#x>", "ex:c"]
    assert TRICKY[sts[2].start:sts[2].end].endswith("ex:t ) ] .")


def test_rewriting_one_definition_leaves_the_rest_of_the_file_as_it_was(tmp_path):
    text = (ROOT / "folder-scan" / "model.ttl").read_text(encoding="utf-8")
    g = Graph()
    g.parse(data=text, format="turtle")
    g.set((EX.classifyFile, RDFS.label, Literal("classify")))
    new = rewrite(text, g, EX.classifyFile, g)
    span = next(s for s in statements(text) if subject_of(s.subject, g) == EX.classifyFile)
    assert new[:span.start] == text[:span.start]  # everything before, byte for byte
    after = text[span.end:]
    assert new.endswith(after)  # and everything after
    assert '"classify"' in new[span.start:len(new) - len(after)]
    again = Graph()
    again.parse(data=new, format="turtle")
    assert again.value(EX.classifyFile, RDFS.label) == Literal("classify")


# --- editing through the engine --------------------------------------------------------

def test_a_new_operation_is_appended_to_model_ttl_and_runs(tmp_path):
    eng = engine(tmp_path)
    ed = ModelEditor(eng)
    op = EX.noteFolder
    files = ed.edit(add=[(op, RDF.type, LR.Operation), (op, RDFS.label, Literal("note folder")),
                         (op, LR.where, Literal("?f a ex:Folder . FILTER NOT EXISTS { ?f ex:noted true }")),
                         (op, LR.insert, Literal("?f ex:noted true"))])
    assert [f.name for f in files] == ["model.ttl"]
    text = (eng.project.path / "model.ttl").read_text(encoding="utf-8")
    assert "ex:noteFolder a lr:Operation" in text
    assert "note folder" in [o.name for o in eng.operations]
    assert any(a.operation.name == "note folder" for a in eng.applications())


def test_editing_a_where_rewrites_only_that_statement_and_undo_restores_the_text(tmp_path):
    eng = engine(tmp_path)
    ed = ModelEditor(eng)
    path = eng.project.path / "model.ttl"
    before = path.read_text(encoding="utf-8")
    op = EX.classifyFile
    [old] = eng.project.model.objects(op, LR.where)
    ed.edit(add=[(op, LR.where, Literal(str(old).replace("CONTAINS", "contains")))], remove=[(op, LR.where, old)])
    after = path.read_text(encoding="utf-8")
    assert after != before and after.count("ex:classifyFile a lr:Operation") == 1
    assert "# ------------------------------------------------------------ operations" in after  # comments kept
    assert ed.undo() is not None
    assert path.read_text(encoding="utf-8") == before
    assert ed.undo() is None


def test_a_model_that_doesn_t_load_isn_t_saved(tmp_path):
    eng = engine(tmp_path)
    ed = ModelEditor(eng)
    path = eng.project.path / "model.ttl"
    before = path.read_text(encoding="utf-8")
    op = EX.classifyFile
    [old] = eng.project.model.objects(op, LR.where)
    with pytest.raises(ModelError, match="SERVICE"):
        ed.edit(add=[(op, LR.where, Literal("SERVICE <http://x> { ?a ?b ?c }"))], remove=[(op, LR.where, old)])
    assert path.read_text(encoding="utf-8") == before
    assert "classify file" in [o.name for o in eng.operations] and eng.step().status == "applied"


def test_packs_are_read_only_and_new_definitions_need_a_type(tmp_path):
    eng = engine(tmp_path, layer=True)
    ed = ModelEditor(eng)
    with pytest.raises(ModelError, match="read-only"):
        ed.edit(add=[(EX.batchWhenBig, RDFS.label, Literal("x"))])
    with pytest.raises(ModelError, match="starts with its type"):
        ed.edit(add=[(EX.brandNew, RDFS.label, Literal("x"))])


def test_new_derivations_and_controllers_go_to_their_files(tmp_path):
    eng = engine(tmp_path)
    ed = ModelEditor(eng)
    d = EX.fileCount
    files = ed.edit(add=[(d, RDF.type, LR.Derivation), (d, LR.query, Literal(
        "CONSTRUCT { ?f ex:fileCount ?n } WHERE { SELECT ?f (COUNT(?x) AS ?n) WHERE { ?x ex:inFolder ?f } GROUP BY ?f }"))])
    assert [f.name for f in files] == ["derivations.ttl"]
    c = EX.likeClassifying
    files = ed.edit(add=[(c, RDF.type, LR.OperationController), (c, LR.query, Literal(
        "SELECT (1 AS ?score) WHERE { GRAPH lr:action { lr:this lr:operation ex:classifyFile } }"))])
    assert [f.name for f in files] == ["controllers.ttl"]
    assert {x.name for x in eng.derivations} >= {"ex:fileCount"}


def test_removing_a_link_to_a_blank_node_removes_what_hangs_from_it(tmp_path):
    eng = engine(tmp_path)
    ed = ModelEditor(eng)
    op = EX.forget
    ed.edit(add=[(op, RDF.type, LR.Operation), (op, LR.where, Literal("?f a ex:Folder"))])
    g = Graph()
    from rdflib import BNode
    b = BNode()
    ed.edit(add=[(op, LR.requires, b), (b, RDFS.label, Literal("never")), (b, LR.ask, Literal("FILTER(false)"))])
    assert "never" in (eng.project.path / "model.ttl").read_text(encoding="utf-8")
    [b] = eng.project.model.objects(op, LR.requires)
    ed.edit(remove=[(op, LR.requires, b)])
    assert "never" not in (eng.project.path / "model.ttl").read_text(encoding="utf-8")
    assert (b, None, None) not in eng.project.model


def test_files_edited_elsewhere_are_reloaded_and_broken_ones_reported(tmp_path):
    import os
    eng = engine(tmp_path)
    ed = ModelEditor(eng)
    path = eng.project.path / "model.ttl"
    assert ed.check_files() is None
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace('rdfs:label "classify file"', 'rdfs:label "sort file"'), encoding="utf-8")
    os.utime(path, ns=(path.stat().st_atime_ns, path.stat().st_mtime_ns + 10**9))
    assert ed.check_files() == ""
    assert "sort file" in [o.name for o in eng.operations]
    path.write_text(text + "\nex:broken a lr:Operation ; lr:where \"SERVICE <x> { ?a ?b ?c }\" .\n", encoding="utf-8")
    os.utime(path, ns=(path.stat().st_atime_ns, path.stat().st_mtime_ns + 2 * 10**9))
    assert "don't load" in ed.check_files()
    assert "sort file" in [o.name for o in eng.operations]  # the running model stays


def test_preview_shows_what_a_draft_would_do(tmp_path):
    eng = engine(tmp_path)
    eng.run(max_ticks=30)
    out = preview(eng, EX.classifyFile, RDFS.comment, "x")  # an unrelated property: same matches
    assert out["kind"] == "operation"
    out = preview(eng, EX.classifyFile, LR.where, "?file a ex:File ; ex:name ?name . BIND(\"x\" AS ?ext)")
    assert out["kind"] == "operation" and out["count"] > 0 and out["applications"][0].inserts
    assert "error" in preview(eng, EX.classifyFile, LR.where, "?file a ex:File . { SELECT * WHERE { ?a ?b ?c } }")
    out = preview(eng, EX.txtFiles, LR.query, "CONSTRUCT { ?f ex:any 1 } WHERE { ?f a ex:Folder }")
    assert out["kind"] == "derivation" and out["count"] == 1


# --- over HTTP ---------------------------------------------------------------------------

def test_the_api_lists_edits_undoes_and_previews_the_model(tmp_path):
    proj = tmp_path / "proj"
    shutil.copytree(ROOT / "folder-scan", proj, ignore=shutil.ignore_patterns(".lr"))
    client = TestClient(create_app(proj, tmp_path / "trust.ttl", watch_files=None))
    rows = client.get("/api/model").json()["triples"]
    row = next(r for r in rows if r["s"]["short"] == "ex:classifyFile" and r["p"]["short"] == "rdfs:label")
    assert row["file"] == "model.ttl"
    r = client.post("/api/model/edit", json={"add": [{"s": "ex:classifyFile", "p": "rdfs:label", "o": '"sort file"'}],
                                              "remove": [{"s": row["s"]["n3"], "p": row["p"]["n3"], "o": row["o"]["n3"]}]})
    assert r.status_code == 200 and r.json()["undo"] == "edit ex:classifyFile"
    assert "sort file" in client.get("/api/state").json()["operations"]
    bad = client.post("/api/model/edit", json={"add": [{"s": "ex:nothing", "p": "rdfs:label", "o": '"x"'}]})
    assert bad.status_code == 422
    p = client.post("/api/model/preview", json={"s": "ex:classifyFile", "p": "lr:where", "text": "?file a ex:Folder"})
    assert p.json()["kind"] == "operation"
    assert client.post("/api/model/undo").status_code == 200
    assert "classify file" in client.get("/api/state").json()["operations"]
