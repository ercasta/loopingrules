"""D33: keeping candidates and scores across ticks must change nothing.

At every tick, the pick and the candidates with reuse must equal those computed
from scratch on the same state. Runs cover every way the sheet changes:
operations, tool results written directly, posts, edits, and undo.
"""

import random
import shutil
from pathlib import Path

from rdflib import URIRef

from loopingrules.engine import Engine
from loopingrules.project import Project

from test_lazy_pick import project as folder_project, stub_shell

ROOT = Path(__file__).resolve().parents[2] / "examples"
WHOLE_STATE = Path(__file__).resolve().parents[1] / "benchmarks" / "folder_scan_whole_state_controllers.ttl"


def unminted(triples):
    return frozenset(tuple(URIRef("urn:lr:gen:*") if str(x).startswith("urn:lr:gen:") else x for x in t)
                     for t in triples)


def key(app):
    if app is None:
        return None
    return (app.id, app.valid, app.op_total, app.total, unminted(app.deletes), unminted(app.inserts))


def from_scratch(eng: Engine, what):
    """`what(eng)` computed without reuse, leaving the caches as they were."""
    saved = (eng._kept, eng._scores, set(eng._stale), eng._op_scores)
    eng.reuse = False
    try:
        return what(eng)
    finally:
        eng.reuse = True
        eng._kept, eng._scores, eng._stale, eng._op_scores = saved


def candidates(eng):
    return [(a.id, a.valid, unminted(a.deletes), unminted(a.inserts)) for a in eng._enumerate()]


def same_as_from_scratch(eng: Engine):
    # pick first: it matches lazily (D34), so operations it skips stay stale, and the
    # full enumeration after it must still find them right
    reused = eng.pick()
    assert key(reused) == key(from_scratch(eng, Engine.pick))
    assert candidates(eng) == from_scratch(eng, candidates)
    return reused


def run(eng: Engine, limit: int = 1000) -> int:
    ticks = 0
    while ticks < limit:
        eng.tool_phase()  # tools write the sheet directly
        app = same_as_from_scratch(eng)
        if app is None or app.noop:
            break
        eng.apply(app, run_tools=False)
        ticks += 1
    return ticks


def test_folder_scan_with_tools(tmp_path):
    eng = Engine(folder_project(tmp_path, "folder-scan", False), shell=stub_shell(), approver=lambda c: True)
    assert run(eng) > 5


def test_folder_scan_with_a_pack(tmp_path):
    eng = Engine(folder_project(tmp_path, "folder-scan", True), shell=stub_shell(), approver=lambda c: True)
    assert run(eng) > 5


def test_folder_scan_controllers_read_only_the_change(tmp_path):
    eng = Engine(folder_project(tmp_path, "folder-scan", False), shell=stub_shell(), approver=lambda c: True)
    # they read nothing in the sheet: their scores are kept as long as the candidate is
    assert all(not r for iri, r in eng._ctl_reads.items())


def test_folder_scan_with_whole_state_controllers(tmp_path):
    # controllers that count over the sheet: re-scored whenever what they count changes
    proj = folder_project(tmp_path, "folder-scan", False)
    shutil.copy(WHOLE_STATE, proj.path / "controllers.ttl")
    eng = Engine(Project.load(proj.path, persist=False), shell=stub_shell(), approver=lambda c: True)
    assert all(r for iri, r in eng._ctl_reads.items())
    assert run(eng) > 5


def test_goal_model(tmp_path):
    eng = Engine(folder_project(tmp_path, "folder-scan-goal", False), shell=stub_shell(), approver=lambda c: True)
    assert run(eng) > 3


def test_planning_pack_counter_with_an_edit_and_an_undo(tmp_path):
    from test_d31 import EX, project as counter
    eng = counter(tmp_path, goal=7)
    assert run(eng, limit=8) == 8
    eng.edit(add=[(EX.counter, EX.note, EX.edited)])  # a direct edit
    run(eng, limit=5)
    eng.undo()  # takes the last change back
    assert run(eng) > 5


def test_rubik_with_posts(tmp_path):
    from test_rubik import solver_engine
    eng = solver_engine(tmp_path)
    rng = random.Random(11)
    moves = " ".join("mv:" + rng.choice("UDFBRL") + rng.choice(["", "i", "2"]) for _ in range(25))
    eng.post(f"[] a rk:Scramble ; rk:moves ( {moves} ) .")
    assert run(eng) >= 4
    eng.post("[] a rs:Solve .")
    # the solver's moves come from a proposer (D35): step, checking the built-in each tick
    ticks = 0
    while ticks < 25:
        same_as_from_scratch(eng)
        if eng.step().status != "applied":
            break
        ticks += 1
    assert ticks == 25


def test_tutorial(tmp_path):
    d = tmp_path / "tutorial"
    shutil.copytree(ROOT / "tutorial", d, ignore=shutil.ignore_patterns(".lr"))
    eng = Engine(Project.load(d, persist=False))
    run(eng, limit=30)
    eng.post("[] a tut:Next .")
    assert run(eng, limit=30) > 0


def test_applying_again_makes_new_nodes(tmp_path):
    """The candidate is kept across ticks (D33), but not the names it minted."""
    ex = "@prefix ex: <https://example.org/> . @prefix lr: <https://loopingrules.org/ns#> . "
    (tmp_path / "model.ttl").write_text(ex + 'ex:note a lr:Operation ; lr:params "x" ; lr:where "?x a ex:T ." ;'
                                        ' lr:insert "[] ex:about ?x ." .', encoding="utf-8")
    (tmp_path / "sheet.ttl").write_text(ex + "ex:a a ex:T .", encoding="utf-8")
    eng = Engine(Project.load(tmp_path))
    about = lambda: len(list(eng.sheet.triples((None, URIRef("https://example.org/about"), None))))  # noqa: E731
    for n in (1, 2, 3):  # listed as the UI does
        [app] = eng.applications()
        eng.apply(app)
        assert about() == n
    for n in (4, 5):  # and as autopilot does
        eng.step()
        assert about() == n

