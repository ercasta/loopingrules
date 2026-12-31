"""The plan schedule: a dependency DAG with durations in, the earliest start and finish out -- as Turtle.

    python -m loopingrules.tools.plan_schedule < plan.ttl      # read Turtle, print Turtle
    python -m loopingrules.tools.plan_schedule '<p> a pl:Plan ; pl:task <t> . ...'

Reads a `pl:` **plan** -- its **tasks** (`?plan pl:task ?t`), a task's **dependencies** (`?t pl:needs ?d`,
so `?t` waits for `?d`) and its **duration** (`?t pl:duration n`) -- and prints, for every task, its
**earliest start and finish** (`pl:start` / `pl:finish`), and for every plan its **makespan**
(`pl:makespan`, the length of the critical path):

    <t> pl:start 3 ; pl:finish 8 .
    <plan> pl:makespan 14 .

It is the `plan` pack's machine (doc/notes/algorithm_tools.md section 10): a **longest path over a DAG**
-- the arithmetic and the order the rule language cannot express -- declared as a tool and **pure**, so a
pack marks it `lr:pure` and a search may run it. A **cycle** among the dependencies has no schedule; the
tasks on it are left unscheduled (the honest partial answer), never a wrong number.
"""

from __future__ import annotations

import sys

from rdflib import Graph, Literal, Namespace, RDF

PL = Namespace("https://loopingrules.org/plan#")
PREFIX = (f"@prefix pl: <{PL}> .\n"
          "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n")


def _number(value):
    try:
        return float(value.toPython())
    except (TypeError, AttributeError, ValueError):
        return None


def schedule(graph: Graph) -> tuple:
    """The earliest `{task: (start, finish)}` and the `{plan: makespan}` in `graph`. A task starts when
    its latest dependency finishes (`start = max(finish(d))`), and finishes `duration` later. A task on a
    dependency **cycle** is unscheduled; a plan whose tasks are all on cycles has no makespan. A
    non-numeric duration is skipped."""
    duration = {}
    for task in graph.subjects(PL.duration, None):
        d = _number(graph.value(task, PL.duration))
        if d is not None:
            duration[task] = d
    needs = {t: [d for d in graph.objects(t, PL.needs) if d in duration] for t in duration}

    start, finish, done = {}, {}, set()
    remaining = set(duration)
    progress = True
    while remaining and progress:                       # Kahn, without a queue (small graphs)
        progress = False
        for task in sorted(remaining, key=str):
            if all(d in done for d in needs[task]):
                s = max((finish[d] for d in needs[task]), default=0.0)
                start[task] = s
                finish[task] = s + duration[task]
                done.add(task)
                progress = True
        remaining -= done

    plans = {}
    for plan in sorted(set(graph.subjects(PL.task, None)), key=str):
        ends = [finish[t] for t in graph.objects(plan, PL.task) if t in finish]
        if ends:
            plans[plan] = max(ends)
    return start, finish, plans


def as_turtle(start: dict, finish: dict, plans: dict) -> str:
    """The schedule as Turtle: tasks' starts and finishes, and each plan's makespan."""
    lines = [PREFIX]

    def num(v):
        return Literal(int(v)) if float(v).is_integer() else Literal(v)

    for task in sorted(start, key=str):
        lines.append(f"<{task}> pl:start {num(start[task]).n3()} ; pl:finish {num(finish[task]).n3()} .")
    for plan in sorted(plans, key=str):
        lines.append(f"<{plan}> pl:makespan {num(plans[plan]).n3()} .")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    text = argv[1] if len(argv) > 1 else sys.stdin.read()
    graph = Graph()
    try:
        graph.parse(data=PREFIX + text, format="turtle")
    except Exception as e:                              # a tool's bad input is its own to report
        print(f"# the plan does not parse as Turtle: {e}", file=sys.stderr)
        return 1
    sys.stdout.write(as_turtle(*schedule(graph)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
