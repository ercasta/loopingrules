"""Design D34: two-step scoring. Operation controllers rank the operations; controllers
rank the applications of the operation that wins."""

import pytest
from rdflib import Graph

from loopingrules.controllers import APPLICATION, OPERATION, load_controllers
from loopingrules.engine import Engine, choose
from loopingrules.project import Project

from test_lazy_pick import project as folder_project, stub_shell

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

# Two operations over the same items: "pick" and "drop".
MODEL = PFX + '''
ex:pick a lr:Operation ; rdfs:label "pick" ; lr:params "x" ;
  lr:where "?x a ex:Item . FILTER NOT EXISTS { ?x ex:done true }" ; lr:insert "?x ex:done true" .
ex:drop a lr:Operation ; rdfs:label "drop" ; lr:params "x" ;
  lr:where "?x a ex:Item . FILTER NOT EXISTS { ?x ex:done true }" ; lr:delete "?x a ex:Item" .
'''
SHEET = PFX + "ex:a a ex:Item . ex:b a ex:Item . ex:c a ex:Item ."

# "pick" is the better operation; within it, prefer ex:b. A huge score for dropping ex:c
# can't reach across: it only ranks drop's own candidates.
CONTROLLERS = PFX + '''
ex:preferPick a lr:OperationController ; rdfs:label "prefer pick" ;
  lr:query """SELECT (1 AS ?score) WHERE { GRAPH lr:action { lr:this lr:operation ex:pick } }""" .
ex:likeB a lr:Controller ; rdfs:label "like b" ;
  lr:query """SELECT (1 AS ?score) WHERE { GRAPH lr:action { lr:this lr:binds [ lr:var "x" ; lr:value ex:b ] } }""" .
ex:dropC a lr:Controller ; rdfs:label "drop c" ;
  lr:query """SELECT (100 AS ?score) WHERE {
                GRAPH lr:action { lr:this lr:operation ex:drop ; lr:binds [ lr:var "x" ; lr:value ex:c ] } }""" .
'''


def make(tmp_path, controllers=CONTROLLERS, model=MODEL, sheet=SHEET) -> Engine:
    (tmp_path / "model.ttl").write_text(model)
    (tmp_path / "controllers.ttl").write_text(controllers)
    (tmp_path / "sheet.ttl").write_text(sheet)
    return Engine(Project.load(tmp_path, persist=False))


def name(app):
    return f"{app.operation.name} {app.bindings['x'].n3().split('/')[-1][:-1]}"


def test_the_best_operation_first_then_its_best_application(tmp_path):
    eng = make(tmp_path)
    assert name(eng.pick()) == name(choose(eng.applications())) == "pick b"
    apps = {name(a): a for a in eng.applications()}
    assert apps["drop c"].total == 100 and apps["drop c"].op_total == 0
    assert apps["pick b"].total == 1 and apps["pick b"].op_total == 1


def test_operations_ranked_below_the_winner_are_not_matched(tmp_path):
    eng = make(tmp_path)
    eng.pick()
    pick, drop = sorted(eng.operations, key=lambda op: op.name, reverse=True)
    assert pick.iri in eng._kept and drop.iri not in eng._kept
    assert drop.iri in eng._stale  # matched when it's needed, e.g. by applications()
    assert {a.operation.name for a in eng.applications()} == {"pick", "drop"}


def test_the_next_operation_when_the_best_has_no_candidate(tmp_path):
    eng = make(tmp_path)
    for _ in range(3):
        assert eng.step().application.operation.name == "pick"
    assert eng.step().status == "done"  # nothing left for either


def test_a_toggled_operation_controller_changes_the_ranking(tmp_path):
    eng = make(tmp_path)
    next(c for c in eng.controllers if c.name == "prefer pick").active = False
    # pick and drop tie at 0: the first by IRI (ex:drop), then its best candidate
    assert name(eng.pick()) == "drop c"


@pytest.mark.parametrize("query, problem", [
    ('SELECT (1 AS ?score) WHERE { GRAPH lr:action { lr:this lr:binds ?b } }', "lr:binds"),
    ('SELECT (COUNT(*) AS ?score) WHERE { GRAPH lr:inserted { ?s ?p ?o } }', "lr:inserted"),
    ('SELECT (COUNT(*) AS ?score) WHERE { GRAPH lr:deleted { ?s ?p ?o } }', "lr:deleted"),
    ('SELECT (COUNT(*) AS ?score) WHERE { GRAPH ?g { ?s ?p ?o } }', "variable"),
    ('SELECT (1 AS ?score) WHERE { FILTER NOT EXISTS { GRAPH lr:inserted { ?s ex:p ?o } } }', "lr:inserted"),
])
def test_an_operation_controller_cannot_read_the_application(query, problem):
    g = Graph().parse(data=PFX + f'ex:c a lr:OperationController ; lr:query """{query}""" .', format="turtle")
    with pytest.raises(ValueError, match=problem):
        load_controllers(g)


def test_an_operation_controller_may_read_the_state_and_the_operation():
    g = Graph().parse(data=PFX + '''ex:c a lr:OperationController ; lr:query """
        SELECT (COUNT(?x) AS ?score) WHERE {
          GRAPH lr:action { lr:this lr:operation ex:pick }
          GRAPH lr:before { ?x a ex:Item } ?x a ex:Item }""" .''', format="turtle")
    [c] = load_controllers(g)
    assert c.kind == OPERATION


def test_a_controller_cannot_be_both():
    g = Graph().parse(data=PFX + 'ex:c a lr:Controller, lr:OperationController ; '
                      'lr:query "SELECT (1 AS ?score) WHERE {}" .', format="turtle")
    with pytest.raises(ValueError, match="both"):
        load_controllers(g)


def test_operation_controllers_in_a_pack_are_definitions(tmp_path):
    eng = Engine(folder_project(tmp_path, "folder-scan", True), shell=stub_shell(), approver=lambda c: True)
    kinds = {c.name: c.kind for c in eng.controllers}
    assert kinds["batch when many files"] == OPERATION
    assert kinds["batch the big folders"] == APPLICATION
    assert kinds["progress"] == OPERATION


# --- the lint ---------------------------------------------------------------------

def lint_of(tmp_path, controllers):
    return make(tmp_path, controllers=PFX + controllers).lint


def test_lint_a_controller_that_cannot_rank_within_an_operation(tmp_path):
    [w] = lint_of(tmp_path, '''ex:c a lr:Controller ; rdfs:label "pick first" ;
        lr:query """SELECT (1 AS ?score) WHERE { GRAPH lr:action { lr:this lr:operation ex:pick } }""" .''')
    assert "'pick first'" in w and "lr:OperationController" in w


def test_lint_a_controller_that_reads_only_the_state(tmp_path):
    # D36: the default graph is the current state, the same for every candidate
    [w] = lint_of(tmp_path, '''ex:c a lr:Controller ; rdfs:label "count done" ;
        lr:query """SELECT (COUNT(?x) AS ?score) WHERE { ?x ex:done true }""" .''')
    assert "'count done'" in w and "lr:OperationController" in w


def test_no_lint_for_parameter_and_operation_controllers(tmp_path):
    assert lint_of(tmp_path, '''
        ex:d a lr:Controller ;
          lr:query """SELECT (1 AS ?score) WHERE { GRAPH lr:action { lr:this lr:binds ?b } }""" .
        ex:e a lr:OperationController ;
          lr:query """SELECT (COUNT(?x) AS ?score) WHERE { ?x ex:done true }""" .''') == []


SHOW_WITHOUT_SOLVER = ("proposer 'pace the solver with the display' takes input from "
                       "https://example.org/rubik/solver#solver, which isn't declared: that input is empty")


@pytest.mark.parametrize("example, packs, expected", [
    ("folder-scan", ("big-folders",), []), ("folder-scan-goal", (), []), ("tutorial", (), []),
    ("train-recipes", (), []),  # D53: recipes over the common vocabulary (layers/core)
    ("purchase", (), []),       # a second app over core, reused unchanged (layers/core, layers/approver)
    ("two-jobs", (), []),       # two intentions competing for one machine (Phase 2 probe)
    ("architect", (), []),      # a catalog, requirements, and a repair trajectory
    ("call-protocol", (), []),  # the request/answer protocol (layers/requests, layers/adder)
    ("rubik", ("rubik-show",), [SHOW_WITHOUT_SOLVER]),  # D36: it paces the solver when there is one
])
def test_the_examples_are_lint_free(tmp_path, example, packs, expected):
    import shutil
    from test_lazy_pick import ROOT
    d = tmp_path / example
    shutil.copytree(ROOT / example, d, ignore=shutil.ignore_patterns(".lr", "*.py", "app", "node_modules"))
    for pack in packs:
        shutil.copytree(ROOT / pack, d / "layers" / pack, ignore=shutil.ignore_patterns("app", "node_modules", "*.py"))
    assert Engine(Project.load(d, persist=False)).lint == expected
