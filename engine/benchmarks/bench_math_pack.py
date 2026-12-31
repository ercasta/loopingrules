"""bench_math_pack -- the `math` pack: arithmetic as data, and the pure tool that computes it.

    engine/.venv/Scripts/python engine/benchmarks/bench_math_pack.py --check

The **first core pack** a domain *stacks on*. It owns the `math:` vocabulary (an expression: `math:op`
over `math:const` / `math:value` leaves) and the **machine** that evaluates one -- a `lr:Tool`,
`lr:pure true`, running the bundled `loopingrules.tools.math_eval`. So:

  - a pack **writes a formula** (turtle) and the math machine **computes its value** -- the arithmetic
    is the pack's tool, not engine code;
  - the tool is **pure**, so the run is **speculative**: its `math:value` triples come back with nothing
    committed (a search may keep them or roll them back);
  - and another machine **stacks** on it -- a `when/then` judge that reads `math:value` and derives a
    fact (here, "over budget").

Falsifiers, in `--check`:
  F1  the pack's tool is not read as a declared, **pure** tool (or the vocabulary is not provided).
  F2  the math machine does not compute the expression (the value is wrong).
  F3  the speculative run commits something (the tool is not clean).
  F4  a second machine cannot stack on `math:value` (the derived fact does not appear).
  F5  the tool is not pure (a leftover effect a search would leave behind).
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from rdflib import Literal, Namespace, RDF  # noqa: E402

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project, mint  # noqa: E402
from loopingrules.vocab import LR  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
MATH = EXAMPLES / "math"
EX = Namespace("urn:ex:")
M = Namespace("https://loopingrules.org/math#")

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix math: <https://loopingrules.org/math#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix ex: <urn:ex:> .\n')

# a domain writes a **formula** (rate * days) and a **stacking** judge that reads its value.
DOMAIN = PFX + """
ex:over a lr:Judge ; rdfs:label "over budget" ;
  rl:when ( [ rl:s rl:v:e ; rl:p math:value ; rl:o rl:v:v ]
            [ rl:s rl:v:e ; rl:p ex:budget ; rl:o rl:v:b ]
            [ rl:s rl:v:v ; rl:op rl:gt ; rl:o rl:v:b ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:e ; rl:p ex:over ; rl:o true ] ] ) .
"""
SHEET = PFX + """
ex:interest a math:Expression ;
  math:op math:mul ; math:left ex:rate ; math:right ex:days ; ex:budget 10 .
ex:rate math:value 0.05 . ex:days math:value 360 .
"""


def _app(root: Path) -> Engine:
    shutil.copytree(MATH, root / "layers" / "math")
    (root / "model.ttl").write_text(DOMAIN, encoding="utf-8")
    (root / "sheet.ttl").write_text(SHEET, encoding="utf-8")
    return Engine(Project.load(root, persist=False), approver=lambda _c: True)


def _formula() -> str:
    """The expression as one-line Turtle for the tool's `'{}'` (no quote, no newline)."""
    return ("<urn:ex:interest> math:op math:mul ; math:left <urn:ex:rate> ; math:right <urn:ex:days> . "
            "<urn:ex:rate> math:value 0.05 . <urn:ex:days> math:value 360 .")


def run() -> bool:
    ok = True
    with tempfile.TemporaryDirectory() as d:
        eng = _app(Path(d) / "app")

        print("The `math` pack: a formula is data; a pure tool computes its value; a domain stacks.\n")
        print("Part 1 -- the pack: the vocabulary and the pure tool [F1, F5]\n")
        tool = next((t for t in eng.tools if str(t.iri).endswith("evaluator")), None)
        declared = (tool is not None and tool.pure and tool.format == LR.Turtle
                    and "math_eval" in tool.command)
        print(f"    tool {tool.label if tool else '-'}  pure {tool.pure if tool else '-'}  "
              f"command {tool.command if tool else '-'}")
        print(f"    provides math:Expression / math:value;  the tool is pure (a search may run it) "
              f"[F1, F5]: {declared}\n")
        ok = ok and declared

        print("Part 2 -- the math machine computes the expression, speculatively [F2, F3]\n")
        before, journal = set(eng.sheet), len(eng.project.journal)
        got = eng.run_tool(tool, [_formula()])
        value = next((o for s, p, o in got if s == EX.interest and p == M.value), None)
        quiet = set(eng.sheet) == before and len(eng.project.journal) == journal
        print(f"    rate * days = 0.05 * 360 -> math:value {value};  the pack's tool is a **tool this "
              f"pack ships**, not engine code")
        print(f"    the sheet and journal are untouched (speculative) [F3]: {quiet}")
        print(f"    -> the math machine computed the formula and committed nothing [F2, F3]: "
              f"{value is not None and float(value) == 18.0 and quiet}\n")
        ok = ok and value is not None and float(value) == 18.0 and quiet

        print("Part 3 -- a second machine stacks on `math:value` [F4]\n")
        call = mint()
        engine_command = tool.render([_formula()])
        eng.edit(add=[(call, RDF.type, LR.ShellCall), (call, LR.command, Literal(engine_command)),
                      (call, LR.status, LR.Pending), (call, LR.stdoutFormat, LR.Turtle)])
        eng.tool_phase()                     # the committed run: math:value joins the sheet
        eng.refresh()
        stacked = (EX.interest, M.value, None) in eng.sheet and (EX.interest, EX.over, Literal(True)) in eng.view
        print(f"    a pending ShellCall ran the same tool (committed): math:value "
              f"{eng.sheet.value(EX.interest, M.value)} is in the sheet")
        print(f"    the stacking judge read it and derived `ex:over true` (18 > 10): {stacked}")
        print(f"    -> a domain stack on the math pack -- write a formula, read the value [F4]: {stacked}\n")
        ok = ok and stacked

        print("Part 4 -- the ledger\n")
        print("    the `math` pack ships the `math:` vocabulary and one **pure tool**; a domain writes a")
        print("    formula as data and reads `math:value`. The tool's only effect is its triples, so a")
        print("    search may run it and roll it back -- the first stacking: a pack a pack builds on.\n")

    print("PASS: the `math` pack owns the vocabulary and a pure tool; a domain stacks on `math:value`"
          if ok else "FAIL: the math pack did not read, compute, stay clean, or stack.")
    if ok:
        print("  -- the arithmetic is the pack's machine, not the engine's.")
    return ok


def check() -> int:
    print("bench_math_pack -- the math pack: arithmetic as data + a pure tool (algorithm_tools.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
