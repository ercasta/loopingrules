"""bench_search_engine -- the search over readings, in the engine (doc/notes/interpretations.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_search_engine.py --check

The toy `bench_search.py` proved the mechanism standalone; this runs it through the **engine** --
`Engine.search` over `store.DeltaStack` -- so it can be pointed at real models. It builds a small
project whose goal needs a concept no judge derives: the **search** forks over the readings, gets one
that dead-ends, backs out, and finds the chain that carries the goal. Part 5 runs it through the
**tick** itself (`Engine.decide_actions`): a stall the greedy single pass cannot unstall is reached
by the search, and only the one winning action is applied (doc/notes/interpretations.md §6). Part 6
shows the **judges running on the read state**: a reading wakes a judge, and the judge wakes the
proposer that listens to it (interpretations.md §3).

Nothing is applied: the sheet is byte-for-byte what it was after the search (the tree is virtual).
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from rdflib import Literal, Namespace

from loopingrules.engine import Engine
from loopingrules.project import Project

EX = Namespace("urn:ex:")

PACKAGE = """
@prefix lr:      <https://loopingrules.org/ns#> .
@prefix dcterms: <http://purl.org/dc/terms/> .
<urn:lr:package:probe> a lr:Package ; dcterms:title "probe" ; lr:version "0.1.0" .
"""

MODEL = """
@prefix ex:   <urn:ex:> .
@prefix lr:   <https://loopingrules.org/ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

ex:doubled a lr:Judge ; rdfs:label "double the value" ;
  lr:query "CONSTRUCT { ?x ex:doubled ?d } WHERE { ?x ex:value ?v . BIND(?v * 2 AS ?d) }" .

ex:rawIsNumber a lr:Translation ; rdfs:label "a raw count is a number" ;
  lr:query "CONSTRUCT { ?x ex:number ?v } WHERE { ?x ex:raw ?v }" .
ex:numberIsValue a lr:Translation ; rdfs:label "a number is a value" ;
  lr:query "CONSTRUCT { ?x ex:value ?v } WHERE { ?x ex:number ?v }" .
ex:colorIsValue a lr:Translation ; rdfs:label "a colour is a value (a dead end here)" ;
  lr:query "CONSTRUCT { ?x ex:value ?c } WHERE { ?x ex:color ?c }" .
"""

SHEET = """
@prefix ex: <urn:ex:> .
ex:a ex:raw 21 .
ex:a ex:color 7 .
"""

# A second model: a counter. The goal (3) is reachable only by **moves** -- the engine's action
# proposers; and the higher-scored move ("jump to ten") is a dead end the search must back out of.
COUNTER_MODEL = """
@prefix ex:   <urn:ex:> .
@prefix lr:   <https://loopingrules.org/ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

ex:jump a lr:ActionProposer ; rdfs:label "jump to ten (a dead end here)" ;
  lr:where "?c ex:steps ?n" ;
  lr:consideration [ lr:pattern "?c ex:steps ?n" ; lr:weight 5 ] ;
  lr:params "c" ;
  lr:delete "?c ex:steps ?n ." ; lr:insert "?c ex:steps 10 ." .

ex:inc a lr:ActionProposer ; rdfs:label "add one" ;
  lr:where "?c ex:steps ?n . BIND(?n + 1 AS ?m)" ;
  lr:consideration [ lr:pattern "?c ex:steps ?n" ; lr:weight 1 ] ;
  lr:params "c" ;
  lr:delete "?c ex:steps ?n ." ; lr:insert "?c ex:steps ?m ." .
"""

COUNTER_SHEET = """
@prefix ex: <urn:ex:> .
ex:c ex:steps 0 .
"""

# A third model: the same readings, plus a **proposer** that needs the goal concept, and a flat depth
# of 2. The tick stalls (no `ex:value` anywhere); the greedy single pass cannot chain the two
# readings (in IRI order it looks at `ex:numberIsValue` before its prerequisite `ex:rawIsNumber`);
# the **search** forks, gets the raw->number hop, then the number->value hop, and reaches the goal.
TICK_MODEL = MODEL + """
lr:translations lr:depth 2 .

ex:take a lr:ActionProposer ; rdfs:label "take the doubled 42" ;
  lr:where "?x ex:doubled ?d . FILTER(?d = 42)" ;
  lr:consideration [ lr:pattern "?x ex:doubled ?d" ; lr:weight 1 ] ;
  lr:params "x" ;
  lr:insert "?x ex:taken true" .
"""

# A fourth model: the reading wakes a **judge** (not the proposer directly). The translation reads
# `ex:raw` as `ex:concept`; a judge turns that into `ex:ready`; the proposer listens to that judge. The
# judges must be computed on the *read* state -- the tick's own pre-search judge outputs would leave
# the proposer asleep, and the tick would stall (doc/notes/interpretations.md §3).
JUDGE_MODEL = """
@prefix ex:   <urn:ex:> .
@prefix lr:   <https://loopingrules.org/ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

ex:rawIsConcept a lr:Translation ; rdfs:label "a raw count is a concept" ;
  lr:query "CONSTRUCT { ?x ex:concept ?v } WHERE { ?x ex:raw ?v }" .
ex:ready a lr:Judge ; rdfs:label "a concept is ready" ;
  lr:query "CONSTRUCT { ?x ex:ready true } WHERE { ?x ex:concept ?v }" .
ex:do a lr:ActionProposer ; rdfs:label "do it" ;
  lr:listensTo ex:ready ;
  lr:where "?x ex:ready true" ;
  lr:consideration [ lr:pattern "?x ex:ready true" ; lr:weight 1 ] ;
  lr:params "x" ;
  lr:insert "?x ex:done true" .
lr:translations lr:depth 1 .
"""

JUDGE_SHEET = """
@prefix ex: <urn:ex:> .
ex:a ex:raw 1 .
"""


def _project(root: Path, model: str = MODEL, sheet: str = SHEET) -> Project:
    root.mkdir(parents=True, exist_ok=True)
    (root / "package.ttl").write_text(PACKAGE, encoding="utf-8")
    (root / "model.ttl").write_text(model, encoding="utf-8")
    (root / "sheet.ttl").write_text(sheet, encoding="utf-8")
    return Project.load(root, persist=False)


def run() -> bool:
    ok = True

    def goal(v):  # `?v * 2` yields an xsd:decimal, so compare numerically
        return any(float(o) == 42.0 for (_, _, o) in v.triples((EX.a, EX.doubled, None)))

    with tempfile.TemporaryDirectory() as d:
        engine = Engine(_project(Path(d)))

        print("Part 1 -- the search finds the reading (the goal needs a concept no judge derives)\n")
        print("    the sheet says  ex:a ex:raw 21 ; ex:a ex:color 7   (no ex:value anywhere)")
        before = set(engine.sheet)
        found = engine.search(goal, max_depth=2)
        after = set(engine.sheet)
        print(f"    found path      {found.path if found else None}")
        print(f"    states          {found.explored if found else '--'} explored, "
              f"{found.pruned if found else '--'} pruned")
        print(f"    sheet unchanged {before == after}")
        ok = ok and found is not None and before == after
        ok = ok and len(found.steps) == 2 and all(s.kind == "read" for s in found.steps)

        print("\nPart 2 -- the honest stall (nothing is guessed)\n")
        shallow = engine.search(goal, max_depth=1)
        engine.set_translations(False)
        off = engine.search(goal, max_depth=2)
        engine.set_translations(True)
        print(f"    too shallow (max_depth 1):  {shallow.path if shallow else None}")
        print(f"    translations off:           {off.path if off else None}")
        ok = ok and shallow is None and off is None

        print("\nPart 3 -- the dead end is tried and backed out\n")
        print("    ex:colorIsValue sorts first and reads a colour as a value -- useless here; the")
        print("    search walks it, fails, snaps back (one step), and takes ex:rawIsNumber instead,")
        print("    so the found path holds only the two readings that actually carry the goal")

        print("\nPart 4 -- a move plan (the search explores *actions*, not only readings)\n")
        counter = Engine(_project(Path(d) / "counter", COUNTER_MODEL, COUNTER_SHEET))
        reach3 = lambda v: any(float(o) == 3.0 for (_, _, o) in v.triples((EX.c, EX.steps, None)))  # noqa: E731
        before_counter = set(counter.sheet)
        plan = counter.search(reach3, max_depth=3, include_moves=True)
        no_moves = counter.search(reach3, max_depth=3, include_moves=False)
        print(f"    found plan      {plan.path if plan else None}")
        print(f"    states          {plan.explored if plan else '--'} explored, "
              f"{plan.pruned if plan else '--'} pruned")
        print(f"    kinds           {[s.kind for s in plan.steps] if plan else None}")
        print(f"    sheet unchanged {set(counter.sheet) == before_counter}")
        print(f"    readings only:  {no_moves.path if no_moves else None}  (no move, no plan)")
        print("    the higher-scored ex:jump is tried first, lands on ten, dead-ends, and is backed")
        print("    out; the plan the search finds is three ex:inc steps -- it explores *all* moves,")
        print("    the score only orders them")
        ok = ok and plan is not None and [s.kind for s in plan.steps] == ["move", "move", "move"]
        ok = ok and set(counter.sheet) == before_counter and no_moves is None

        print("\nPart 5 -- the tick searches (a stall the greedy single pass cannot unstall)\n")
        tick = Engine(_project(Path(d) / "tick", TICK_MODEL, SHEET))
        _read, used = tick._translate()
        result = tick.step()
        report = result.report
        print(f"    greedy single pass    {[t.name for t in used]}  (reads a colour as a value first;")
        print("                           it never chains the raw -> number -> value path)")
        print(f"    tick status           {result.status}")
        print(f"    found reading chain   {report.translated}")
        print(f"    states                {report.explored} explored, {report.pruned} pruned")
        print(f"    applied               "
              f"{'; '.join(' '.join(x.n3() for x in t) for t in sorted(result.application.inserts, key=str))}")
        print("    only the one winning action is applied: the reading chain itself is not merged")
        ok = ok and result.status == "applied"
        ok = ok and report.translated == ["a raw count is a number", "a number is a value"]
        ok = ok and (EX.a, EX.taken, Literal(True)) in tick.sheet
        ok = ok and not list(tick.sheet.triples((None, EX.value, None)))  # the reading stayed a reading

        print("\nPart 6 -- the judges are based on the readings (a reading wakes a judge)\n")
        jm = Engine(_project(Path(d) / "judge", JUDGE_MODEL, JUDGE_SHEET))
        best, report = jm.decide_actions()
        chosen = next((r for r in report.records if r.status == "chosen"), None)
        print("    the translation reads ex:raw as ex:concept; a judge turns that into ex:ready;")
        print("    the proposer listens to that judge -- so the judges must run on the read state,")
        print("    not the tick's pre-search state (doc/notes/interpretations.md §3)")
        print(f"    tick winner         {best.operation.name if best else None}")
        print(f"    reading chain       {report.translated}")
        print(f"    woken by            {[n for n, _ in chosen.woken_by] if chosen else None}")
        ok = ok and best is not None and best.operation.name == "do it"
        ok = ok and report.translated == ["a raw count is a concept"]
        ok = ok and chosen is not None and [n for n, _ in chosen.woken_by] == ["a concept is ready"]

    print("\nPASS: through the engine, the search finds the two-reading chain by backtracking, leaves\n"
          "  the sheet untouched, and returns the honest stall when it cannot reach the goal; the\n"
          "  tick itself searches a stall the greedy single pass cannot unstall; and the judges run\n"
          "  on the read state, so a reading that wakes a judge wakes the proposer too."
          if ok else "FAIL: the chain was not found, the sheet changed, or a stall was not honest.")
    return ok


def check() -> int:
    print("bench_search_engine -- the search over readings, in the engine (doc/notes/interpretations.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
