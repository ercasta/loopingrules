"""examples/train-recipes: recipes over the common vocabulary (layers/core, doc/notes/patterns.md §4)."""

import shutil
from pathlib import Path

import pytest
from rdflib import RDF, Literal, Namespace

from loopingrules.engine import Engine
from loopingrules.project import Project, mint

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "train-recipes"
T = Namespace("https://example.org/train#")
CR = Namespace("https://loopingrules.org/core#")
ST = Namespace("https://example.org/station#")
PUR = Namespace("https://example.org/purpose#")
REQ = Namespace("https://loopingrules.org/request#")
RC = Namespace("https://loopingrules.org/recipe#")
PICK = Namespace("https://example.org/pick#")


def _engine(tmp_path):
    proj = tmp_path / "train recipes"
    shutil.copytree(EXAMPLE, proj, ignore=shutil.ignore_patterns(".lr"))
    return Engine(Project.load(proj), approver=lambda call: True)


def test_the_recipe_chooses_the_first_train(tmp_path):
    eng = _engine(tmp_path)

    def settle():
        result = eng.run(max_ticks=80)
        assert result.status == "stopped" and result.application.operation.name == "wait for you", result
        eng.refresh()

    def questions():
        return sorted(str(eng.sheet.value(q, CR.text)) for q in eng.sheet.subjects(RDF.type, CR.Open))

    # The core vocabulary opens the questions the model declared, one per missing value.
    eng.edit(add=[(mint(), RDF.type, T.TripWanted)])
    settle()
    [trip] = eng.sheet.subjects(RDF.type, T.Trip)
    assert len(questions()) == 3 and not list(eng.sheet.subjects(RDF.type, T.TripWanted))

    eng.edit(add=[(trip, T["from"], ST.Milano), (trip, T.to, ST.Roma)])
    settle()
    assert questions() == ["Which day? (like 2026-12-20)"]
    assert not list(eng.sheet.subjects(RDF.type, T.Train))  # the gate: not ready until every need is present

    # The search is the project's own; the choice is the recipe's — from the data, not an operation.
    eng.edit(add=[(trip, T.date, Literal("2026-12-20"))])
    settle()
    departs = {t: str(eng.sheet.value(t, T.departs)) for t in eng.sheet.subjects(RDF.type, T.Train)}
    assert len(departs) == 3 and not questions()
    earliest = min(departs, key=departs.get)
    assert departs[earliest] == "07:00"
    assert eng.sheet.value(trip, T.chosen) == earliest
    # The core result is consumed, and the recipe is marked resolved for the trip.
    assert not list(eng.sheet.objects(trip, CR.selected))
    assert (trip, CR.resolved, CR.pickBest) in eng.sheet


def test_a_call_runs_a_sub_recipe_and_resumes_the_parent(tmp_path):
    """cr:Call (doc/notes/orchestration.md §9): the parent parks, the child runs, the parent resumes.

    The parent's Select chooses the train; the commit is handed to the sub-recipe cr:commitIt;
    the finished child is swept, and no run or frame is left behind."""
    eng = _engine(tmp_path)
    trip = mint()
    eng.edit(add=[(trip, RDF.type, T.Trip), (trip, RDF.type, T.SearchWanted),
                  (trip, T["from"], ST.Milano), (trip, T.to, ST.Roma),
                  (trip, T.date, Literal("2026-12-20"))])
    result = eng.run(max_ticks=120)
    assert result.status == "stopped", result
    eng.refresh()

    # The child did the commit, and the parent is the resolved recipe.
    departs = {t: str(eng.sheet.value(t, T.departs)) for t in eng.sheet.subjects(RDF.type, T.Train)}
    assert eng.sheet.value(trip, T.chosen) == min(departs, key=departs.get)
    assert (trip, CR.resolved, CR.pickBest) in eng.sheet
    # Both runs are done and swept: nothing is left waiting.
    assert not list(eng.sheet.subjects(RDF.type, CR.Run))
    assert not list(eng.sheet.subjects(RDF.type, REQ.Request))


def test_the_same_recipe_serves_another_domain(tmp_path):
    """The recipe is domain-free: a second use, over different terms, drives it unchanged.

    This is the second-app rule (doc/notes/grounding.md §5) in miniature: cr:pickBest is not
    train's — a project binds its roles (rc:link/option/order/commit) to its own vocabulary."""
    eng = _engine(tmp_path)
    task, early, late = mint(), mint(), mint()
    eng.edit(add=[
        (task, RDF.type, PICK.Task),
        # a use of the same recipe, bound to pick terms (no cr:lookup role: no staleness filter)
        (PICK.Task, CR.use, PICK.firstOption),
        (PICK.firstOption, RDF.type, CR.RecipeUse),
        (PICK.firstOption, CR.recipe, CR.pickBest),
        (PICK.firstOption, RC.link, PICK.forTask),
        (PICK.firstOption, RC.option, PICK.Option),
        (PICK.firstOption, RC.order, PICK.rank),
        (PICK.firstOption, RC.commit, PICK.chosen),
        (early, RDF.type, PICK.Option), (early, PICK.forTask, task), (early, PICK.rank, Literal(1)),
        (late, RDF.type, PICK.Option), (late, PICK.forTask, task), (late, PICK.rank, Literal(2)),
    ])
    result = eng.run(max_ticks=60)
    assert result.status == "stopped", result
    eng.refresh()

    assert eng.sheet.value(task, PICK.chosen) == early  # least rank
    assert (task, CR.resolved, CR.pickBest) in eng.sheet


@pytest.mark.parametrize("urgent, expected", [(False, "a"), (True, "b")])
def test_a_branch_picks_a_different_option(tmp_path, urgent, expected):
    """cr:Branch (doc/notes/patterns.md §4): the constraint's presence switches the order key.

    The same recipe orders by rc:order (rank) normally, and by rc:cost when the thing carries the
    rc:constraint property (pick:urgent). optA has the least rank and optB the least cost, so a
    unique option is chosen either way — unlike the train data, where a line's services share a
    price and a tied order key selects several options (the tie-break is still open)."""
    eng = _engine(tmp_path)
    task, opt_a, opt_b = mint(), mint(), mint()
    add = [
        (task, RDF.type, PICK.Task),
        (PICK.Task, CR.use, PICK.urgentPick),
        (PICK.urgentPick, RDF.type, CR.RecipeUse),
        (PICK.urgentPick, CR.recipe, CR.pickBest),
        (PICK.urgentPick, RC.link, PICK.forTask),
        (PICK.urgentPick, RC.option, PICK.Option),
        (PICK.urgentPick, RC.order, PICK.rank),
        (PICK.urgentPick, RC.constraint, PICK.urgent),
        (PICK.urgentPick, RC.cost, PICK.cost),
        (PICK.urgentPick, RC.commit, PICK.chosen),
        (opt_a, RDF.type, PICK.Option), (opt_a, PICK.forTask, task),
        (opt_a, PICK.rank, Literal(1)), (opt_a, PICK.cost, Literal(9)),
        (opt_b, RDF.type, PICK.Option), (opt_b, PICK.forTask, task),
        (opt_b, PICK.rank, Literal(2)), (opt_b, PICK.cost, Literal(5)),
    ]
    if urgent:
        add.append((task, PICK.urgent, Literal(True)))
    eng.edit(add=add)
    result = eng.run(max_ticks=60)
    assert result.status == "stopped", result
    eng.refresh()

    assert eng.sheet.value(task, PICK.chosen) == (opt_b if expected == "b" else opt_a)


@pytest.mark.parametrize("reason, prop, value", [
    (PUR.Appointment, T.riskAversion, Literal("high")),
    (PUR.Holiday, T.preferFewChanges, Literal(True)),
])
def test_a_reason_elicits_a_preference(tmp_path, reason, prop, value):
    """The reason is a category from another domain; the mapping to a preference is data."""
    eng = _engine(tmp_path)
    trip = mint()
    eng.edit(add=[(trip, RDF.type, T.Trip), (trip, RDF.type, T.SearchWanted),
                  (trip, T["from"], ST.Milano), (trip, T.to, ST.Roma), (trip, T.date, Literal("2026-12-20")),
                  (trip, T.reason, reason)])
    result = eng.run(max_ticks=80)
    assert result.status == "stopped", result
    eng.refresh()
    assert eng.sheet.value(trip, prop) == value
    # The ask/answer is recorded and then closed: no question is left open for the preference.
    assert not [q for q in eng.sheet.subjects(RDF.type, CR.Open) if eng.sheet.value(q, CR.property) == prop]


def test_stale_results_are_discarded(tmp_path):
    """Core's cr:stale drops results whose recorded inputs no longer match the thing."""
    eng = _engine(tmp_path)
    trip = mint()
    eng.edit(add=[(trip, RDF.type, T.Trip), (trip, RDF.type, T.SearchWanted),
                  (trip, T["from"], ST.Milano), (trip, T.to, ST.Roma), (trip, T.date, Literal("2026-12-20"))])
    result = eng.run(max_ticks=100)
    assert result.status == "stopped", result
    eng.refresh()
    chosen = eng.sheet.value(trip, T.chosen)
    assert chosen and len(list(eng.sheet.subjects(RDF.type, T.Train))) == 3

    for c in eng.controllers:
        if c.name == "tidy up automatically":
            c.active = True
    # Every result is now stale; the chosen one is kept (the shape blocks discarding it).
    eng.edit(add=[(trip, T.date, Literal("2026-12-21"))], remove=[(trip, T.date, Literal("2026-12-20"))])
    result = eng.run(max_ticks=100)
    assert result.status == "stopped", result
    eng.refresh()
    assert list(eng.sheet.subjects(RDF.type, T.Train)) == [chosen]


def test_a_new_search_supersedes_the_choice(tmp_path):
    """A re-search re-resolves on the current results (cr:select only counts current options)."""
    eng = _engine(tmp_path)
    trip = mint()
    eng.edit(add=[(trip, RDF.type, T.Trip), (trip, RDF.type, T.SearchWanted),
                  (trip, T["from"], ST.Milano), (trip, T.to, ST.Roma), (trip, T.date, Literal("2026-12-20"))])
    result = eng.run(max_ticks=100)
    assert result.status == "stopped", result
    eng.refresh()
    assert eng.sheet.value(eng.sheet.value(trip, T.chosen), T.date) == Literal("2026-12-20")

    eng.edit(add=[(trip, T.date, Literal("2026-12-21")), (trip, RDF.type, T.SearchWanted)],
             remove=[(trip, T.date, Literal("2026-12-20"))])
    result = eng.run(max_ticks=100)
    assert result.status == "stopped", result
    eng.refresh()
    chosen = eng.sheet.value(trip, T.chosen)
    assert eng.sheet.value(chosen, T.date) == Literal("2026-12-21")  # the current train, not the stale one
    assert eng.sheet.value(chosen, T.departs) == Literal("07:00")
