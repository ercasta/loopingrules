"""Design D38: judges, triples derived from the state and kept up to date by the engine."""

import pytest
from rdflib import Literal, URIRef

from loopingrules.engine import Engine
from loopingrules.project import Project

EX = "https://example.org/"
PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/> . "
       "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
       "@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n")

MODEL = PFX + '''
ex:finish a lr:Operation ; rdfs:label "finish" ; lr:params "x" ;
  lr:where "?x a ex:Item . FILTER NOT EXISTS { ?x ex:done true }" ; lr:insert "?x ex:done true" .
ex:count a lr:Judge ; rdfs:label "done count" ;
  lr:query """CONSTRUCT { ex:stats ex:doneCount ?n } WHERE { SELECT (COUNT(?x) AS ?n) WHERE { ?x ex:done true } }""" .
'''
SHEET = PFX + "ex:a a ex:Item . ex:b a ex:Item . ex:c a ex:Item ."
COUNT = (URIRef(EX + "stats"), URIRef(EX + "doneCount"))


def trace(eng):
    """The operations the run chose, tick by tick (the choices must not depend on the judges)."""
    names = []
    for _ in range(200):
        result = eng.step()
        if result.status == "applied" and result.application is not None:
            names.append(result.application.operation.name)
        if result.status != "applied":
            break
    return names


def make(tmp_path, extra="", sheet=SHEET):
    (tmp_path / "model.ttl").write_text(MODEL + PFX + extra)
    (tmp_path / "sheet.ttl").write_text(sheet)
    return Engine(Project.load(tmp_path, persist=False))


def count(eng):
    return [int(o) for o in eng.view.objects(*COUNT)]


def test_a_derived_value_follows_the_state_and_isn_t_in_the_sheet(tmp_path):
    eng = make(tmp_path)
    assert count(eng) == [0]
    eng.step()
    eng._begin()
    assert count(eng) == [1]
    eng.run()
    assert count(eng) == [3]
    assert (*COUNT, Literal(3)) not in eng.sheet  # derived, never stated or journaled
    assert eng.derived.source[(*COUNT, Literal(3))] == "done count"
    eng.project.undo()
    eng._begin()
    assert count(eng) == [2]


def test_operations_read_derived_values(tmp_path):
    eng = make(tmp_path, '''ex:celebrate a lr:Operation ; rdfs:label "celebrate" ;
      lr:where "ex:stats ex:doneCount 3 . FILTER NOT EXISTS { ex:stats ex:party true }" ;
      lr:insert "ex:stats ex:party true" .''')
    names = [eng.step().application.operation.name for _ in range(4)]
    assert names == ["finish", "finish", "finish", "celebrate"]


def test_a_judge_runs_after_those_it_reads(tmp_path):
    eng = make(tmp_path, '''ex:aaTwice a lr:Judge ;
      lr:query """CONSTRUCT { ex:stats ex:twice ?t } WHERE { ex:stats ex:doneCount ?n BIND(?n * 2 AS ?t) }""" .''')
    assert [d.name for d in eng.judges] == ["done count", "ex:aaTwice"]
    eng.run()
    eng._begin()
    assert [int(o) for o in eng.view.objects(URIRef(EX + "stats"), URIRef(EX + "twice"))] == [6]


@pytest.mark.parametrize("ttl, problem", [
    ('ex:p a lr:Judge ; lr:query "CONSTRUCT { ex:s ex:q ?o } WHERE { ex:s ex:r ?o }" .\n'
     'ex:r2 a lr:Judge ; lr:query "CONSTRUCT { ex:s ex:r ?o } WHERE { ex:s ex:q ?o }" .', "cycle"),
    ('ex:p a lr:Judge ; lr:query "CONSTRUCT { ex:s ex:q ?n } WHERE { ex:s ex:q ?o BIND(1 AS ?n) }" .', "no recursion"),
    ('ex:p a lr:Judge ; lr:query "CONSTRUCT { ex:s ?p ?o } WHERE { ex:s ex:r ?o BIND(ex:q AS ?p) }" .', "constants"),
    ('ex:p a lr:Judge ; lr:query "CONSTRUCT { [] ex:q ?o } WHERE { ex:s ex:r ?o }" .', "blank nodes"),
    ('ex:p a lr:Judge ; lr:query "SELECT * WHERE { ?s ?p ?o }" .', "CONSTRUCT"),
    ('ex:p a lr:Judge .', "no lr:query"),
])
def test_bad_judges_are_refused(tmp_path, ttl, problem):
    with pytest.raises(ValueError, match=problem):
        make(tmp_path, ttl)


AT_MOST_ONE = '''ex:statsShape a sh:NodeShape ; sh:targetNode ex:stats ;
  sh:property [ sh:path ex:doneCount ; sh:maxInclusive 1 ; sh:message "at most one done" ] .'''


def test_an_invalid_derived_triple_disappears_without_blocking(tmp_path):
    eng = make(tmp_path, AT_MOST_ONE)
    eng.step()
    eng._begin()
    assert count(eng) == [1]
    r = eng.step()  # the derived count would be 2: it's dropped, the operation isn't blocked
    assert r.status == "applied"
    eng._begin()
    assert count(eng) == []
    [d] = eng.dropped_judges()
    assert d.triple == (*COUNT, Literal(2)) and d.message == "at most one done" and d.judge == "done count"
    assert eng.sheet_violations() == []
    eng.project.undo()  # back to one: valid again, so it's derived again
    eng._begin()
    assert count(eng) == [1] and eng.dropped_judges() == []


def test_a_stated_value_and_a_derived_one_can_coexist_and_the_derived_one_yields(tmp_path):
    shape = '''ex:statsShape a sh:NodeShape ; sh:targetNode ex:stats ; sh:property [ sh:path ex:doneCount ; sh:maxCount 1 ] .
    ex:state a lr:Operation ; rdfs:label "state" ; lr:where "FILTER NOT EXISTS { ex:stats ex:doneCount 99 }" ;
      lr:insert "ex:stats ex:doneCount 99" .'''
    eng = make(tmp_path, shape, sheet=SHEET + " ex:a ex:done true .")
    assert count(eng) == [1]
    eng.edit(add=[(*COUNT, Literal(99))])  # an operation or an edit may state a derived predicate
    eng._begin()
    assert count(eng) == [99]  # two values break maxCount 1: the derived one is dropped
    assert eng.sheet_violations() == []


def test_deleting_a_derived_only_triple_changes_nothing(tmp_path):
    eng = make(tmp_path, '''ex:forget a lr:Operation ; rdfs:label "forget" ; lr:params "n" ;
      lr:where "ex:stats ex:doneCount ?n" ; lr:delete "ex:stats ex:doneCount ?n" .''',
               sheet=PFX + "ex:x ex:done true .")
    assert [a.operation.name for a in eng.applications()] == []  # nothing to do: it changes nothing
    assert count(eng) == [1]


def test_without_judges_nothing_changes(tmp_path):
    (tmp_path / "model.ttl").write_text(MODEL.split("ex:count a lr:Judge")[0])
    (tmp_path / "sheet.ttl").write_text(SHEET)
    eng = Engine(Project.load(tmp_path, persist=False))
    assert eng.judges == [] and len(eng.derived.graph) == 0 and eng.view is eng.sheet


def test_folder_scan_s_judges_change_none_of_its_choices(tmp_path):
    """Its judges (per-folder totals) are read by no operation or controller: the
    run makes the same choices with and without them, and the totals match the files."""
    from test_lazy_pick import project as folder_project, stub_shell
    plain = folder_project(tmp_path / "a", "folder-scan", False)
    (plain.path / "judges.ttl").unlink()
    with_d = Engine(folder_project(tmp_path / "b", "folder-scan", False), shell=stub_shell(), approver=lambda c: True)
    assert [d.name for d in with_d.judges] == ["lines per folder", "txt files per folder"]
    assert trace(with_d) == trace(Engine(Project.load(plain.path, persist=False), shell=stub_shell(),
                                         approver=lambda c: True))
    FS = "https://example.org/folderscan#"
    files = list(with_d.view.subjects(URIRef(FS + "extension"), Literal("txt")))
    lines = sum(int(with_d.view.value(f, URIRef(FS + "lineCount"))) for f in files)
    folder = URIRef(FS + "target")
    assert with_d.view.value(folder, URIRef(FS + "txtFiles")) == Literal(len(files))
    assert with_d.view.value(folder, URIRef(FS + "totalLines")) == Literal(lines)
