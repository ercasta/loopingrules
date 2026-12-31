"""bench_plan -- the `plan` pack: a dependency DAG, and the longest path it needs.

    engine/.venv/Scripts/python engine/benchmarks/bench_plan.py --check

The **fourth core machine** of the tower (doc/notes/waists.md), after `state` (a `COUNT`), `stock-flow`
(a `SUM`) and `list` (a composition). A **plan** is a dependency DAG of tasks, and its aggregate is the
**critical path** -- a **longest path**, a *new kind* of computation, not a place already here. So unlike
`list`, `plan` ships a tool of its own:

  - a pure **tool** (`pl:schedule`) for the **aggregate**: each task's earliest start and finish, and the
    plan's makespan. A longest path over a DAG is arithmetic and order -- what a composable rule cannot
    express (doc/notes/rule_triples.md section 5) -- so it is a tool, and **pure**;
  - a `when / then` **rule** (`pl:blocks`) for the **reasoning**: a task that needs a task still open is
    blocked. The reasoning is *positive* (no absence to express), and it stays a rule.

It **provides the places** (`pl:Plan`, `pl:Task`, `pl:blocked`, `pl:start`, `pl:finish`, `pl:makespan`)
and requires nothing; a domain supplies its tasks, durations and dependencies as data. The bar is that
the schedule is **right**: the makespan equals an independent longest path over the same DAG.

Falsifiers, in `--check`:
  F1  the pack's tool is not read as a declared, **pure** tool (or its command is not declared).
  F2  the tool does not schedule (start / finish / makespan wrong, or it committed something).
  F3  the rule does not block: a task waiting on an open task is not blocked.
  F4  the makespan is not the longest path (an independent walk disagrees).
  F5  a dependency cycle is scheduled anyway (a made-up number, not the honest "no schedule").
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, URIRef  # noqa: E402

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules.engine import Engine  # noqa: E402
from loopingrules.package import declared, manifests  # noqa: E402
from loopingrules.project import Project  # noqa: E402
from loopingrules.vocab import LR  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
PLAN = EXAMPLES / "plan"

PL = Namespace("https://loopingrules.org/plan#")
EX = Namespace("urn:ex:")

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix pl: <https://loopingrules.org/plan#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix ex: <urn:ex:> .\n')

# a:3 -> b:2 -> d:5, and a:3 -> c:4 -> d:5.  The critical path is a(3) + c(4) + d(5) = 12.
SHEET = PFX + """
ex:p a pl:Plan ; pl:task ex:a , ex:b , ex:c , ex:d .
ex:a pl:duration 3 ; pl:status pl:open .
ex:b pl:duration 2 ; pl:needs ex:a ; pl:status pl:open .
ex:c pl:duration 4 ; pl:needs ex:a ; pl:status pl:done .
ex:d pl:duration 5 ; pl:needs ex:b , ex:c ; pl:status pl:open .
"""
CYCLE = PFX + """
ex:p a pl:Plan ; pl:task ex:e , ex:f .
ex:e pl:duration 1 ; pl:needs ex:f .
ex:f pl:duration 1 ; pl:needs ex:e .
"""


def _app(root: Path, sheet: str = SHEET) -> Engine:
    shutil.copytree(PLAN, root / "layers" / "plan")
    (root / "model.ttl").write_text(PFX, encoding="utf-8")
    (root / "sheet.ttl").write_text(sheet, encoding="utf-8")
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


def _schedule(eng: Engine, tool) -> dict:
    got = eng.run_tool(tool, [_spec(eng)])
    return {(str(s).rsplit(":", 1)[-1], str(p).rsplit("#", 1)[-1]): float(o) for s, p, o in got}


def _longest(duration: dict, needs: dict) -> float:
    """An independent longest path to each task (a memoized walk), for the cross-check."""
    memo: dict = {}
    visiting: set = set()

    def path(t):
        if t in memo:
            return memo[t]
        if t in visiting:
            return None                                   # a cycle: no path
        visiting.add(t)
        best = 0.0
        for d in needs.get(t, ()):
            if d not in duration:
                continue
            p = path(d)
            if p is None:
                return None
            best = max(best, p)
        visiting.discard(t)
        memo[t] = best + duration[t]
        return memo[t]

    ends = [path(t) for t in duration]
    return max((e for e in ends if e is not None), default=None)


def run() -> bool:
    ok = True
    with tempfile.TemporaryDirectory() as d:
        root = Path(d) / "app"
        eng = _app(root)
        tool = _tool(eng, "schedule")

        print("The `plan` pack: a dependency DAG; a tool for the longest path, a rule for what waits.\n")
        print("Part 1 -- the pack: the places, the pure tool, and the declared command [F1]\n")
        package = URIRef("urn:lr:package:plan")
        provides = set(eng.model.objects(package, LR.provides))
        declares = bool(tool) and declared(manifests(root), tool.render(["x"])) is True
        pack_ok = (tool is not None and tool.pure and tool.format == LR.Turtle
                   and "plan_schedule" in tool.command and declares
                   and {PL.Plan, PL.Task, PL.blocked, PL.start, PL.finish, PL.makespan} <= provides)
        print(f"    tool {tool.label if tool else '-'}  pure {tool.pure if tool else '-'}  "
              f"command {tool.command if tool else '-'}")
        print(f"    provides the plan's words and the schedule places: {PL.makespan in provides}; "
              f"declares its command: {declares}")
        print(f"    -> a vocabulary, a pure tool, a declared command [F1]: {pack_ok}\n")
        ok = ok and pack_ok

        print("Part 2 -- the tool: the schedule, speculatively [F2]\n")
        before = set(eng.sheet)
        got = _schedule(eng, tool)
        quiet = set(eng.sheet) == before
        good = (got[("a", "start")], got[("a", "finish")]) == (0.0, 3.0)
        crit = (got[("c", "start")], got[("d", "start")], got[("d", "finish")]) == (3.0, 7.0, 12.0)
        print("    a:3 -> b:2 -> d:5 and a:3 -> c:4 -> d:5")
        print(f"    a starts {got[('a', 'start')]} finishes {got[('a', 'finish')]}; "
              f"c starts {got[('c', 'start')]}; d starts {got[('d', 'start')]} finishes {got[('d', 'finish')]}")
        print(f"    the sheet is untouched (speculative): {quiet}")
        print(f"    -> the earliest start and finish, the tool's [F2]: {good and crit and quiet}\n")
        ok = ok and good and crit and quiet

        print("Part 3 -- the rule: a task waiting on an open task is blocked [F3]\n")
        blocked = sorted(str(s).rsplit(":", 1)[-1] for s in eng.view.subjects(PL.blocked, Literal(True)))
        print(f"    b waits on a (open) and d waits on b (open); c waits on a (done): blocked {blocked}")
        print(f"    -> the rule blocked exactly the waiting tasks [F3]: {blocked == ['b', 'd']}\n")
        ok = ok and blocked == ["b", "d"]

        print("Part 4 -- the bar: the makespan is the longest path [F4]\n")
        duration = {str(t).rsplit(":", 1)[-1]: float(o) for t, o in eng.sheet.subject_objects(PL.duration)}
        needs = {str(t).rsplit(":", 1)[-1]: [str(d).rsplit(":", 1)[-1] for d in eng.sheet.objects(t, PL.needs)]
                 for t in eng.sheet.subjects(PL.duration, None)}
        independent = _longest(duration, needs)
        makespan = got[("p", "makespan")]
        print(f"    durations: a 3, b 2, c 4, d 5;  the tool's makespan {makespan}")
        print(f"    an independent longest path over the same DAG gives {independent}")
        print(f"    -> the makespan is the critical path [F4]: {makespan == 12.0 == independent}\n")
        ok = ok and makespan == 12.0 == independent

        print("Part 5 -- the honest boundary: a cycle has no schedule [F5]\n")
        cyc = _app(Path(d) / "cycle", CYCLE)
        cyc_got = _schedule(cyc, _tool(cyc, "schedule"))
        print(f"    e needs f and f needs e -- a cycle; the tool schedules {len(cyc_got)} things")
        print(f"    -> a cycle is left unscheduled, never a made-up number [F5]: {not cyc_got}\n")
        ok = ok and not cyc_got

        print("The ledger\n")
        print("    the `plan` pack owns the vocabulary and a **pure tool** for a **new kind** of\n"
              "    aggregate -- a longest path, where `state`'s was a `COUNT` and `stock-flow`'s a `SUM`.\n"
              "    The tool schedules, the rule decides what waits -- the boundary declared.\n")

    print("PASS: the plan pack schedules the DAG, blocks the waiting tasks, and matches the longest path"
          if ok else "FAIL: the plan pack did not schedule, block, or match the longest path.")
    if ok:
        print("  -- the aggregate is a new kind, so it is a genuine tool, not a shared place.")
    return ok


def check() -> int:
    print("bench_plan -- the plan pack: a longest path, a rule for what waits (waists.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
