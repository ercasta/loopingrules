"""The train trip planner (doc/train_planner.md), played through with its real tool."""

import shutil
from pathlib import Path

import pytest
from rdflib import RDF, RDFS, Literal, Namespace, URIRef

from loopingrules.engine import Engine
from loopingrules.package import PackageError, add_layer, export_project, import_export
from loopingrules.project import Project, mint
from loopingrules.suggest import Suggester

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "train-trip"
REASONS = Path(__file__).resolve().parents[2] / "examples" / "travel-reasons"
T = Namespace("https://example.org/train#")
ST = Namespace("https://example.org/station#")
PUR = Namespace("https://example.org/purpose#")


def test_plan_a_trip(tmp_path):
    proj = tmp_path / "train trip"  # a space, which the command must survive
    shutil.copytree(EXAMPLE, proj, ignore=shutil.ignore_patterns(".lr"))
    eng = Engine(Project.load(proj), approver=lambda call: True)

    def settle():
        result = eng.run(max_ticks=40)
        assert result.status == "stopped" and result.application.operation.name == "wait for you", result
        eng.refresh()

    def subjects(cls):
        return set(eng.sheet.subjects(RDF.type, cls))

    def questions():
        return sorted(str(q) for q in eng.sheet.objects(None, T.question))

    def offered(name):
        return [a for a in eng.applications() if a.operation.name == name and a.valid]

    eng.edit(add=[(mint(), RDF.type, T.TripWanted)])
    settle()
    [trip] = subjects(T.Trip)
    assert not subjects(T.TripWanted) and len(questions()) == 3

    eng.edit(add=[(trip, T["from"], ST.Milano), (trip, T.to, ST.Roma)])
    settle()
    assert questions() == ["Which day? (like 2026-12-20)"] and not subjects(T.Train)

    # typed text must not reach the command: no search until the values are right
    for bad in ((trip, T.date, Literal("'; echo oops; '")), (trip, T.date, Literal("tomorrow"))):
        eng.edit(add=[bad])
        settle()
        assert not set(eng.sheet.subjects(RDF.type, URIRef("https://loopingrules.org/ns#ShellCall")))
        eng.edit(remove=[bad])
        settle()

    eng.edit(add=[(trip, T.date, Literal("2026-12-20"))])
    settle()
    first = subjects(T.Train)
    assert len(first) == 3 and not questions() and (trip, RDF.type, T.SearchWanted) not in eng.sheet

    # looking is yours to ask for: a line per train, or one train in full
    def said():
        out = eng.messages("out")
        eng.ack([m.iri for m in out])
        return [m.text for m in out]

    said()
    [listing] = offered("list trains")
    eng.apply(listing)
    settle()
    lines = said()
    assert len(lines) == 3 and all("2026-12-20" in line and "→" in line for line in lines), lines
    assert len(offered("show train")) == 3
    eng.apply(offered("show train")[0])
    settle()
    [card] = said()
    assert len(card.splitlines()) == 4 and "Milano Centrale" in card and "Roma Termini" in card, card

    [one, *_] = offered("choose this train")
    eng.apply(one)
    settle()
    chosen = eng.sheet.value(trip, T.chosen)
    assert chosen in first and not offered("choose this train")

    # a change searches nothing, removes nothing: it only offers to
    eng.edit(add=[(trip, T.date, Literal("2026-12-21"))], remove=[(trip, T.date, Literal("2026-12-20"))])
    settle()
    assert subjects(T.Train) == first and eng.sheet.value(trip, T.chosen) == chosen
    # the chosen train can't go while it is chosen: the shapes block that one
    assert len(offered("discard outdated trains")) == 2 and offered("withdraw an outdated choice")

    eng.edit(add=[(trip, RDF.type, T.SearchWanted)])
    settle()
    assert len(subjects(T.Train)) == 6
    assert not offered("choose this train")  # the outdated choice is still there

    for c in eng.controllers:
        if c.name == "tidy up automatically":
            c.active = True
    eng.edit(add=[(trip, URIRef("urn:test:poke"), Literal(1))])
    settle()
    assert len(subjects(T.Train)) == 3 and not subjects(T.Train) & first
    assert eng.sheet.value(trip, T.chosen) is None and len(offered("choose this train")) == 3

    # a pair with no direct train says so
    eng.edit(add=[(trip, T.to, ST.Milano), (trip, RDF.type, T.SearchWanted)], remove=[(trip, T.to, ST.Roma)])
    settle()
    assert len(subjects(T.NoTrains)) == 1 and not subjects(T.Train)


def test_help_is_offered_for_the_type_selected(tmp_path):
    proj = tmp_path / "trip"
    shutil.copytree(EXAMPLE, proj, ignore=shutil.ignore_patterns(".lr"))
    eng = Engine(Project.load(proj), approver=lambda call: True)
    trip = mint()
    eng.edit(add=[(trip, RDF.type, T.Trip), (trip, T["from"], ST.Milano)])
    eng.refresh()

    def help_for(thing):
        return [a for a in eng.applications() if a.operation.name == "help" and a.valid and thing in a.bindings.values()]

    [a] = help_for(trip)  # the trip's help, not a station's
    [b] = help_for(ST.Milano)
    assert a.operation.iri != b.operation.iri
    eng.apply(a)
    said = [m.text for m in eng.messages("out")]
    assert any(s.startswith("A trip you are planning") for s in said)
    assert "  open: to (the arrival station)" in said and "  open: date (like 2026-12-20)" in said
    assert not any("open: from" in s for s in said)  # it has a departure


# --- the choicier scenario: search again on other terms, or a reason that elicits a preference ---

def _trip(tmp_path, extra=()):
    proj = tmp_path / "trip"
    shutil.copytree(EXAMPLE, proj, ignore=shutil.ignore_patterns(".lr"))
    eng = Engine(Project.load(proj), approver=lambda call: True)
    trip = mint()
    eng.edit(add=[(trip, RDF.type, T.Trip), (trip, RDF.type, T.SearchWanted),
                  (trip, T["from"], ST.Milano), (trip, T.to, ST.Roma), (trip, T.date, Literal("2026-12-20")),
                  *extra])

    def settle():
        r = eng.run(max_ticks=40)
        assert r.status == "stopped", r
        eng.refresh()

    return eng, trip, settle


def test_allow_a_change_widens_the_search(tmp_path):
    eng, trip, settle = _trip(tmp_path)
    settle()
    assert len(set(eng.sheet.subjects(RDF.type, T.Train))) == 3
    [a] = [x for x in eng.applications() if x.operation.name == "also allow a change" and x.valid]
    eng.apply(a)
    settle()
    trains = set(eng.sheet.subjects(RDF.type, T.Train))
    assert len(trains) == 6  # the three direct ones, plus a one-change alternative each
    assert any(eng.sheet.value(t, T.changes) == Literal(1) for t in trains)


def test_the_budget_can_be_raised(tmp_path):
    eng, trip, settle = _trip(tmp_path)
    settle()
    eng.edit(add=[(trip, T.budget, Literal(50))])
    eng.refresh()
    [a] = [x for x in eng.applications() if x.operation.name == "raise the budget by 20" and x.valid]
    eng.apply(a)
    eng.refresh()
    assert eng.sheet.value(trip, T.budget) == Literal(70)


@pytest.mark.parametrize("reason, prop, value", [
    (PUR.Appointment, T.riskAversion, Literal("high")),
    (PUR.Holiday, T.preferFewChanges, Literal(True)),
])
def test_a_reason_elicits_a_preference(tmp_path, reason, prop, value):
    eng, trip, settle = _trip(tmp_path)
    settle()
    eng.edit(add=[(trip, T.reason, reason)])
    settle()  # the net asks, the answerer replies (both automatic)
    assert eng.sheet.value(trip, prop) == value
    assert not [x for x in eng.applications() if x.operation.name.startswith("ask:") and x.valid]


def test_the_travel_reasons_pack_is_a_library_any_project_can_install(tmp_path):
    (tmp_path / "sheet.ttl").write_text("@prefix ex: <https://example.org/> .\n")
    pack = tmp_path / "travel-reasons.lr.zip"
    export_project(REASONS, pack)
    add_layer(pack.read_bytes(), tmp_path)  # a library: no lr:extends, installs anywhere
    assert (tmp_path / "layers" / "travel-reasons" / "knowledge.ttl").exists()
    eng = Engine(Project.load(tmp_path, persist=False))
    assert (PUR.Appointment, RDF.type, PUR.Reason) in eng.knowledge
    with pytest.raises(PackageError, match="library"):  # a pack, not a project to import
        import_export(pack.read_bytes(), tmp_path / "elsewhere")


def test_pur_reason_is_offered_when_creating_a_thing(tmp_path):
    eng, trip, settle = _trip(tmp_path)
    settle()
    sug = Suggester(eng.shapes, eng.sheet)
    assert PUR.Reason in sug.target_classes()  # offered as a type for a new thing (D15)
    reason = mint()
    eng.edit(add=[(reason, RDF.type, PUR.Reason)])
    preds = {r["term"] for r in sug.predicates(reason)}
    assert {RDFS.label, PUR.timeSensitive, PUR.bulky} <= preds  # its properties come up too
