"""The bugfix pack -- the capability tools cannot do (waists.md §16; bootstrap/circles.ttl).

    .venv/Scripts/python benchmarks/bench_bugfix.py --check

Linters and tests **report**; they do not **localize against a specification**, **choose a fix by
meaning**, **apply it**, and **verify it**. That whole loop is the pack's job -- and it is small,
because it reuses the shared base (the effects model: `basis`, `rounding`) and the shared funnel.

The pack hangs on seams of our bootstrap (`bootstrap/circles.ttl`):

    Computing / Algorithms and programming            the shared funnel (parse, resolve, value language)
    Computing / Data analysis and Artificial Intelligence (AI)   read the effect (the coordinate)
    Design and technology / Approaches to design decisions, problem framing and impact
                                                      localize: where, and the target from the spec
    Design and technology / Evaluative and critiquing processes  verify: does the fix conform?

It adds **2** operations to the base -- `proposeFix` (a day-count) and `proposeUnround` (a stray round)
-- each keyed on the *coordinate*, not the shape, so the fix transfers. The verify step re-runs the
funnel on the fixed source.

Falsifier, in `--check`: the proposed fix does not name a node/line, does not come from the
specification, or the applied fix does not conform.
"""

from __future__ import annotations

import sys
from pathlib import Path

from rdflib import Graph, RDF

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

import bench_effects_accrual as ea  # noqa: E402
import bench_frame_growth as fg  # noqa: E402

from loopingrules.vocab import LR  # noqa: E402

# the pack = the shared effects base + the two fix operations
PACK = ea.MODEL + "\n" + fg.ACTBACK + "\n" + fg.ACTBACK_ROUND

# the operations the pack adds, and the circles they fill (labels from bootstrap/circles.ttl)
NEW = {
    "proposeFix": ["Design and technology / Approaches to design decisions, problem framing and impact",
                   "Design and technology / Evaluative and critiquing processes"],
    "proposeUnround": ["Design and technology / Approaches to design decisions, problem framing and impact",
                       "Design and technology / Evaluative and critiquing processes"],
}
REUSED = {"basisDiv": ["Computing / Data analysis and Artificial Intelligence (AI)"],
          "roundMark": ["Computing / Data analysis and Artificial Intelligence (AI)"]}


def ops(ttl: str) -> set:
    g = Graph().parse(data=ttl, format="turtle")
    return {str(s).rsplit("#", 1)[-1] for s in g.subjects(RDF.type, LR.Operation)}


def run() -> bool:
    base, pack = ops(ea.MODEL), ops(PACK)
    new = pack - base
    print("Part 1 -- the pack, hung on the bootstrap circles:\n")
    print(f"    base (the effects model):  {len(base):>2} operations  {sorted(base)}")
    print(f"    the pack adds:             {len(new):>2} operations  {sorted(new)}")
    print("    -> a *capability* for the price of 2 operations, reusing the base -- the M+N shape.\n")
    print("    the circles it fills:")
    for op, circles in {**NEW, **REUSED}.items():
        for c in circles:
            print(f"      {op:<16} -> {c}")
    print()

    print("Part 2 -- the loop (tools stop at *report*; this localizes, decides, applies, verifies):\n")
    a = fg.actback()
    b = fg.actback_round()
    print(f"    bug 1  day-count  localize: target {a['to']} (from the specification) at line {a['line']}")
    print(f"                      decide:   py:ReplaceConstant {a['from']} -> {a['to']}")
    print(f"                      apply + verify (re-run the funnel): conforms = {a['fixed']}")
    print(f"    bug 2  rounding   localize: a stray round at line {b['line']}")
    print(f"                      decide:   py:UnwrapCall")
    print(f"                      apply + verify: conforms = {b['fixed']}")
    print()

    print("Part 3 -- why a tool cannot:\n")
    print("    the fix is keyed on the *coordinate* (meaning), not the shape. A linter fixes *syntax*;")
    print("    this fixes 'the day-count is conceptually wrong' -- and the same op covers plain, nested")
    print("    and scaled shapes (waists.md §14).\n")

    named = a["named"] and b["named"]
    from_spec = str(a["to"]) == "360" and str(a["from"]) == "365"
    ok = (new == {"proposeFix", "proposeUnround"} and named and from_spec
          and a["fixed"] and b["fixed"])
    print("PASS: the pack adds 2 operations on a shared base, hangs on the circles, and closes the loop"
          "\n  -- localize, decide, apply, verify -- which a reporting tool does not."
          if ok else "FAIL: the reading does not hold.")
    return ok


def check() -> int:
    print("bench_bugfix -- the bugfix pack on the bootstrap circles (waists.md §16)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
