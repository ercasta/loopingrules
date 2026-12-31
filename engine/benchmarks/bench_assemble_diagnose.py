"""bench_assemble_diagnose -- a diagnostic **judge machine**: judges that observe the assembled machine's
work on the sheet and derive, backwards, what went wrong (doc/notes/assemble.md §6, §8).

    engine/.venv/Scripts/python engine/benchmarks/bench_assemble_diagnose.py --check

The engine is a **blackboard**: the sheet is the state, the tick is the only control flow, and every
derivation is a triple in the view. So a machine's *work* is already **data**, and a second machine --
made of **judges** -- reads it and diagnoses, with **no** Python analysis and **no** read of the first
machine's definitions. The example is data too: the expectation is on the sheet, and the diagnosis is
`CONSTRUCT`ed over the view.

The machine is a one-hop derivation (`?x ex:link ?y -> ?x ex:reaches ?y`); the goal is `ex:a ex:reaches
ex:c`. With only `ex:a ex:link ex:b` on the sheet the machine reaches `b`, not `c` -- and the diagnostic
judges derive the diagnosis: the expectation is missing, the coordinate is unfilled, and what *was*
reached (the backwards reading).

Two findings, in `--check`:
  - a diagnostic judge over a **dynamic** coordinate reads ALL and is refused (D38) -- the diagnosis
    must **name** the coordinate, so the assembler can *land* one judge per declared coordinate;
  - a passing expectation is diagnosed as fine (the check does not cry wolf).

Falsifiers, in `--check`:
  F1  the diagnosis is not derived (it needs Python, or reads the model).
  F2  a machine that reached nothing is reported as fine.
  F3  a passing expectation is reported as missing (false alarm).
  F4  a data-driven coordinate is accepted silently (it must be refused, D38).
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules.assemble import assemble_project  # noqa: E402
from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402

EX = "https://example.org/d#"
PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/d#> . "
       "@prefix asm: <https://loopingrules.org/assembly#> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

# The assembled machine: one derivation. Its work lands in the view.
MACHINE = PFX + '''
ex:reaches a lr:Judge ; rdfs:label "what a reaches" ;
  lr:query """CONSTRUCT { ?x ex:reaches ?y } WHERE { ?x ex:link ?y }""" .
'''

# The diagnostic judge machine: it NAMES the coordinate it watches (`ex:reaches`), because a dynamic
# predicate reads ALL and is refused (D38). It reads only the sheet and the view.
DIAGNOSE = PFX + '''
asm:Coordinate a rdfs:Class .
asm:Expectation a rdfs:Class .
ex:reaches a asm:Coordinate .

asm:missing a lr:Judge ; rdfs:label "the expectation the machine did not reach" ;
  lr:query """CONSTRUCT { ?ex asm:missing true } WHERE {
      ?ex a asm:Expectation ; asm:subject ?s ; asm:coordinate ex:reaches ; asm:object ?o .
      FILTER NOT EXISTS { ?s ex:reaches ?o } }""" .

asm:reached a lr:Judge ; rdfs:label "what it did reach toward the goal" ;
  lr:query """CONSTRUCT { ?ex asm:reached ?o } WHERE {
      ?ex a asm:Expectation ; asm:subject ?s ; asm:coordinate ex:reaches .
      ?s ex:reaches ?o }""" .

asm:unfilled a lr:Judge ; rdfs:label "the coordinate never filled (the residual)" ;
  lr:query """CONSTRUCT { ?s asm:unfilled ex:reaches } WHERE {
      ?ex a asm:Expectation ; asm:subject ?s ; asm:coordinate ex:reaches ; asm:object ?o .
      FILTER NOT EXISTS { ?s ex:reaches ?o } }""" .
'''

# A dynamic coordinate -- the wall: it reads ALL, so the judge depends on itself.
DYNAMIC = PFX + '''
asm:unfilledAny a lr:Judge ; rdfs:label "the residual, over any coordinate" ;
  lr:query """CONSTRUCT { ?s asm:unfilledAny ?p } WHERE {
      ?ex a asm:Expectation ; asm:subject ?s ; asm:coordinate ?p .
      FILTER NOT EXISTS { ?s ?p ?o } }""" .
'''

GOAL = ('ex:goal a asm:Expectation ; rdfs:label "a reaches c" ;\n'
        "  asm:subject ex:a ; asm:coordinate ex:reaches ; asm:object ex:c .\n")
SHEET = PFX + "ex:a ex:link ex:b .\n" + GOAL
SHEET_PASS = PFX + "ex:a ex:link ex:b .\nex:a ex:link ex:c .\n" + GOAL


def _engine(model: str, sheet: str):
    d = Path(tempfile.mkdtemp(prefix="lr-diagnose-"))
    (d / "model.ttl").write_text(model, encoding="utf-8")
    (d / "sheet.ttl").write_text(sheet, encoding="utf-8")
    return Engine(Project.load(d, persist=False))


def _short(t) -> str:
    return " ".join(str(x).rsplit("#", 1)[-1].rsplit("/", 1)[-1] for x in t)


def run() -> bool:
    ok = True

    print("Part 1 -- the machine's work is observed on the sheet\n")
    eng = _engine(MACHINE + DIAGNOSE, SHEET)
    derived = set(eng.derived.graph)
    view = {_short(t) for t in eng.view}
    print(f"    the machine derived: {sorted(t for t in {_short(x) for x in derived})}")
    print(f"    -> its work is data in the view (no Python read the machine) [F1]: {'a reaches b' in view}\n")
    ok = ok and "a reaches b" in view

    print("Part 2 -- the diagnosis is derived (a judge machine over the sheet)\n")
    diag = {_short(t) for t in derived}
    missing = "goal missing true" in diag
    unfilled = "a unfilled reaches" in diag
    reached = "goal reached b" in diag
    print(f"    asm:missing  (the expectation not reached): {missing}")
    print(f"    asm:unfilled (the residual coordinate):     {unfilled}")
    print(f"    asm:reached  (what it DID reach):           {reached}")
    print(f"    -> the diagnosis is judges, read off the view [F1, F2]: {missing and unfilled and reached}\n")
    ok = ok and missing and unfilled and reached

    print("Part 3 -- a passing expectation is diagnosed as fine (no crying wolf)\n")
    good = {_short(t) for t in _engine(MACHINE + DIAGNOSE, SHEET_PASS).derived.graph}
    quiet = "goal missing true" not in good and "a unfilled reaches" not in good
    print(f"    with `ex:a ex:link ex:c` on the sheet: missing {'goal missing true' in good}, "
          f"unfilled {'a unfilled reaches' in good}, reached-c {'goal reached c' in good}")
    print(f"    -> the check does not cry wolf on a goal that holds [F3]: {quiet and 'goal reached c' in good}\n")
    ok = ok and quiet and "goal reached c" in good

    print("Part 4 -- the wall: a dynamic coordinate reads ALL and is refused (D38)\n")
    try:
        _engine(MACHINE + DIAGNOSE + DYNAMIC, SHEET)
        refused = False
    except ValueError as e:
        refused = "reads the triples it makes" in str(e)
    print(f"    a judge over `?p` (any coordinate) is refused: {refused}")
    print(f"    -> the diagnosis must NAME its coordinate, so the assembler can land one judge per")
    print(f"    declared coordinate [F4]: {refused}\n")
    ok = ok and refused

    print("Part 5 -- the debug is landed: `lr assemble` writes one judge pair per declared coordinate\n")
    root5 = Path(tempfile.mkdtemp(prefix="lr-land-"))
    (root5 / "machine.ttl").write_text(MACHINE, encoding="utf-8")
    (root5 / "sheet.ttl").write_text(SHEET, encoding="utf-8")
    (root5 / "assemble.ttl").write_text(
        PFX + "@prefix rl: <https://loopingrules.org/rl#> .\n"
        + "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n"
        + "ex:reaches a asm:Coordinate .\n"
        + 'ex:lands a rl:Rule ; rl:law rl:Judge ;\n'
          '  rl:when ( [ rl:s rl:v:c ; rl:p rdf:type ; rl:o asm:Coordinate ] ) ;\n'
          '  rl:then ( [ rl:add [ rl:s rl:v:c ; rl:p asm:watched ; rl:o true ] ] ) .\n',
        encoding="utf-8")
    landed = assemble_project(root5)
    diagnosis = {_short(t) for t in Engine(Project.load(root5, persist=False)).derived.graph}
    wrote = (root5 / "assembled.ttl").exists()
    print(f"    landed {len(landed.landed)} rule(s) + the diagnostic judges -> assembled.ttl: {wrote}")
    print(f"    the landed judges derive: {sorted(d for d in diagnosis if 'missing' in d or 'unfilled' in d or 'reached' in d)}")
    built = landed.ok and wrote and "goal missing true" in diagnosis and "a unfilled reaches" in diagnosis
    print(f"    -> the debug is a machine the assembler lands, one judge pair per coordinate [F1]: {built}\n")
    ok = ok and built

    print("PASS: a judge machine observes the assembled machine's work on the sheet and derives, "
          if ok else "FAIL: the diagnostic judge machine did not hold.")
    if ok:
        print("  backwards, what went wrong -- the missing expectation, the residual coordinate, and")
        print("  what was reached. It is entirely data: no Python analysis, no read of the machine's")
        print("  definitions, and the coordinate must be named (which is what makes it assemblable).")
    return ok


def check() -> int:
    print("bench_assemble_diagnose -- a diagnostic judge machine (doc/notes/assemble.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
