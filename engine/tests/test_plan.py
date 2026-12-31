"""The `plan` pack: a dependency DAG, a longest path, and what has to wait.

A **plan** declares its tasks (`pl:task`), their **durations** and their **dependencies** (`pl:needs`).
The **schedule** -- each task's earliest start and finish, and the plan's makespan -- is a longest path
over a DAG (arithmetic and order), so it is a **pure tool** (`pl:schedule`); *what is blocked* is the
**reasoning**, so it is a `when / then` **rule** (`pl:blocks`). Where `state`'s aggregate was a `COUNT`
and `stock-flow`'s a `SUM`, a plan's is a **longest path** -- a new kind, so a genuine tool of its own
(doc/notes/rule_triples.md section 5).
"""

from __future__ import annotations

import shutil
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, URIRef

from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.tools import plan_schedule
from loopingrules.vocab import LR

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
PL = Namespace("https://loopingrules.org/plan#")
EX = Namespace("urn:ex:")

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix pl: <https://loopingrules.org/plan#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix ex: <urn:ex:> .\n')

DAG = PFX + """
ex:p a pl:Plan ; pl:task ex:a , ex:b , ex:c , ex:d .
ex:a pl:duration 3 ; pl:status pl:open .
ex:b pl:duration 2 ; pl:needs ex:a ; pl:status pl:open .
ex:c pl:duration 4 ; pl:needs ex:a ; pl:status pl:done .
ex:d pl:duration 5 ; pl:needs ex:b , ex:c ; pl:status pl:open .
"""


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


# --- the tool: the schedule -----------------------------------------------------------------------

def test_the_tool_schedules_the_dag():
    start, finish, plans = plan_schedule.schedule(_graph(DAG))
    assert (start[EX.a], finish[EX.a]) == (0.0, 3.0)
    assert (start[EX.b], finish[EX.b]) == (3.0, 5.0)          # b waits for a
    assert (start[EX.d], finish[EX.d]) == (7.0, 12.0)         # d waits for the later of b, c
    assert plans[EX.p] == 12.0                                # the makespan is the critical path


def test_a_task_waits_for_its_latest_dependency():
    ttl = PFX + """
ex:a pl:duration 3 . ex:b pl:duration 5 . ex:c pl:duration 1 ; pl:needs ex:a , ex:b .
"""
    start, finish, _ = plan_schedule.schedule(_graph(ttl))
    assert start[EX.c] == 5.0 and finish[EX.c] == 6.0         # max(3, 5), not min


def test_a_dependency_cycle_has_no_schedule():
    ttl = PFX + "ex:e pl:duration 1 ; pl:needs ex:f . ex:f pl:duration 1 ; pl:needs ex:e ."
    start, _finish, _plans = plan_schedule.schedule(_graph(ttl))
    assert start == {}                                        # the honest "no schedule"


def test_a_non_numeric_duration_is_skipped():
    ttl = PFX + 'ex:x pl:duration "soon" .'
    start, _finish, _plans = plan_schedule.schedule(_graph(ttl))
    assert start == {}


def test_the_schedule_prints_as_turtle():
    out = plan_schedule.as_turtle(*plan_schedule.schedule(_graph(DAG)))
    assert "pl:start" in out and "pl:finish" in out and "pl:makespan" in out


# --- the pack: a pure tool, and the rule ----------------------------------------------------------

def _engine(root: Path) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    shutil.copytree(EXAMPLES / "plan", root / "layers" / "plan")
    (root / "model.ttl").write_text(PFX, encoding="utf-8")
    (root / "sheet.ttl").write_text(DAG, encoding="utf-8")
    return Engine(Project.load(root, persist=False), approver=lambda _c: True)


def _tool(eng: Engine, name: str):
    return next((t for t in eng.tools if str(t.iri).endswith(name)), None)


def _spec(eng: Engine) -> str:
    g = Graph()
    keys = {PL.task, PL.needs, PL.duration, PL.status}
    for s, p, o in eng.view:
        if p in keys or (p == RDF.type and o in (PL.Plan, PL.Task)):
            g.add((s, p, o))
    return " ".join(g.serialize(format="turtle").split())


def test_the_pack_declares_a_pure_tool(tmp_path):
    tool = _tool(_engine(tmp_path), "schedule")
    assert tool.pure and tool.format == LR.Turtle and "plan_schedule" in tool.command


def test_the_pack_provides_the_places(tmp_path):
    eng = _engine(tmp_path)
    provides = set(eng.model.objects(URIRef("urn:lr:package:plan"), LR.provides))
    assert {PL.Plan, PL.Task, PL.blocked, PL.start, PL.finish, PL.makespan} <= provides


def test_the_rule_blocks_an_open_task_waiting_on_an_open_task(tmp_path):
    eng = _engine(tmp_path)
    blocked = set(eng.view.subjects(PL.blocked, Literal(True)))
    assert blocked == {EX.b, EX.d}                            # c is done, so not blocked


def test_a_done_dependency_does_not_block(tmp_path):
    eng = _engine(tmp_path)
    eng.edit(remove={(EX.a, PL.status, PL.open)}, add={(EX.a, PL.status, PL.done)})
    eng.refresh()
    blocked = set(eng.view.subjects(PL.blocked, Literal(True)))
    assert EX.b not in blocked                                # a is done, so b waits on nothing open
    assert blocked == {EX.d}                                  # d still waits on b


def test_the_tool_computes_speculatively(tmp_path):
    eng = _engine(tmp_path)
    before = set(eng.sheet)
    eng.run_tool(_tool(eng, "schedule"), [_spec(eng)])
    assert set(eng.sheet) == before


# --- the bar: the makespan is an independent longest path -----------------------------------------

def test_the_makespan_is_the_longest_path(tmp_path):
    eng = _engine(tmp_path)
    got = {(str(s).rsplit(":", 1)[-1], str(p).rsplit("#", 1)[-1]): float(o)
           for s, p, o in eng.run_tool(_tool(eng, "schedule"), [_spec(eng)])}
    assert got[("p", "makespan")] == 12.0                     # a(3) + c(4) + d(5)
    assert got[("a", "finish")] == 3.0 and got[("b", "finish")] == 5.0
