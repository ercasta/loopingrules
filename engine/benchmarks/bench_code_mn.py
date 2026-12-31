"""bench_code_mn -- one shared machine, two domains, a thin landing each (M+N).

    engine/.venv/Scripts/python engine/benchmarks/bench_code_mn.py --check

The M+N test of doc/notes/code_machine.md §5: an accrual is `principal * rate * days / basis`
*wherever it appears*. A Python function and a board game both lower onto the **same** `math:`
coordinate, so there is **one** math machine and each domain contributes a **thin landing**, not a
machine. If a domain has to fork the machine or the math pack, it is M×N and the coordinate was wrong.

  - **one `math` machine** -- domain-free and unchanged (the falsifier counts it);
  - **domain A (Python)**: `pyast` lowers the function; the `py` pack's landing names the code's leaves
    (`py:id` -> `math:name`), and the math machine computes the expression the code already is;
  - **domain B (a board game)**: a scoring description, and one landing that writes the *same* accrual
    expression from the game's terms;
  - both give the **same value** on the same inputs (values in -> value out);
  - the **bake control**: a landing that writes the *result* (`math:value`) instead of the *formula*
    fails the second input -- a number is not a rule.

Falsifiers, in `--check`:
  F1  the `math` machine is not one: the pack names a domain word (it was forked or copied per domain).
  F2  a domain is not thin: it needs more than one landing (its own machine).
  F3  the two domains do not compute the same rule (a different structure, or a different value).
  F4  a **baked** landing survives: a result written as data passes as a rule.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF  # noqa: E402

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules import rules as R  # noqa: E402
from loopingrules.tools import math_eval, pyast  # noqa: E402
from loopingrules.tools.decl import load_tools  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
MATH = EXAMPLES / "math"
PY = EXAMPLES / "py"

M = Namespace("https://loopingrules.org/math#")
P = Namespace("https://loopingrules.org/py#")
SC = Namespace("urn:sc:")

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . "
       "@prefix py: <https://loopingrules.org/py#> . @prefix math: <https://loopingrules.org/math#> . "
       "@prefix sc: <urn:sc:> . @prefix mn: <urn:mn:> . "
       "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

CODE = '''
def accrual_360(principal, rate, days):
    return principal * rate * days / 360
'''

# Domain B: a board game that scores a move by `principal * rate * days / 360` -- the same accrual, in
# the game's own words. Nothing here knows about Python; nothing here is a machine.
DESCRIPTION = PFX + '''
sc:score a sc:Scoring ;
  sc:principal sc:p ; sc:rate sc:r ; sc:days sc:d .
sc:p a sc:Term ; sc:name "principal" .
sc:r a sc:Term ; sc:name "rate" .
sc:d a sc:Term ; sc:name "days" .
'''

# The game's ONE landing: map the game's terms onto the shared `math:` expression (the formula, not a
# result). `mn:m1` / `mn:m2` / `mn:m3` are the expression's internal nodes; the leaves are the game's
# own terms, renamed into the shared coordinate.
GAME_LANDING = PFX + '''
mn:landsAccrual a rl:Rule ; rl:law rl:Judge ;
  rl:label "land: a game scoring -> the accrual expression (the shared coordinate)" ;
  rl:when ( [ rl:s rl:v:m ; rl:p sc:principal ; rl:o rl:v:p ]
            [ rl:s rl:v:m ; rl:p sc:rate      ; rl:o rl:v:r ]
            [ rl:s rl:v:m ; rl:p sc:days      ; rl:o rl:v:d ]
            [ rl:s rl:v:p ; rl:p sc:name ; rl:o rl:v:pn ]
            [ rl:s rl:v:r ; rl:p sc:name ; rl:o rl:v:rn ]
            [ rl:s rl:v:d ; rl:p sc:name ; rl:o rl:v:dn ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:m  ; rl:p math:op    ; rl:o math:div ] ]
            [ rl:add [ rl:s rl:v:m  ; rl:p math:left  ; rl:o mn:m2 ] ]
            [ rl:add [ rl:s rl:v:m  ; rl:p math:right ; rl:o mn:m3 ] ]
            [ rl:add [ rl:s mn:m2   ; rl:p math:op    ; rl:o math:mul ] ]
            [ rl:add [ rl:s mn:m2   ; rl:p math:left  ; rl:o mn:m1 ] ]
            [ rl:add [ rl:s mn:m2   ; rl:p math:right ; rl:o rl:v:d ] ]
            [ rl:add [ rl:s mn:m1   ; rl:p math:op    ; rl:o math:mul ] ]
            [ rl:add [ rl:s mn:m1   ; rl:p math:left  ; rl:o rl:v:p ] ]
            [ rl:add [ rl:s mn:m1   ; rl:p math:right ; rl:o rl:v:r ] ]
            [ rl:add [ rl:s mn:m3   ; rl:p math:const ; rl:o 360 ] ]
            [ rl:add [ rl:s rl:v:p  ; rl:p math:name  ; rl:o rl:v:pn ] ]
            [ rl:add [ rl:s rl:v:r  ; rl:p math:name  ; rl:o rl:v:rn ] ]
            [ rl:add [ rl:s rl:v:d  ; rl:p math:name  ; rl:o rl:v:dn ] ] ) .
'''

# The ANTIPATTERN, for the control: land the *result*, not the formula.
BAKE_LANDING = PFX + '''
mn:bakes a rl:Rule ; rl:law rl:Judge ;
  rl:label "ANTIPATTERN: write the result, not the formula" ;
  rl:when ( [ rl:s rl:v:m ; rl:p sc:principal ; rl:o rl:v:p ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:m ; rl:p math:value ; rl:o 25 ] ] ) .
'''

CASES = [({"principal": 1000, "rate": 0.05, "days": 180}, 25.0),      # 1000*0.05*180/360
         ({"principal": 2000, "rate": 0.10, "days": 90}, 50.0)]       # 2000*0.10*90/360


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


def _from_files(files) -> Graph:
    g = Graph()
    for f in files:
        g.parse(f, format="turtle")
    return g


def _land(rules, facts) -> Graph:
    """The assembly: run the landings over the description/material; the machine is the union."""
    g = Graph()
    for t in facts:
        g.add(t)
    for t in R.run(rules, set(facts)):
        g.add(t)
    return g


def _shape(graph: Graph, root) -> list:
    """The expression's operator sequence (the *form* of the rule), obtained by walking the math: tree."""
    ops: list = []

    def walk(node):
        if node is None or isinstance(node, Literal):
            return
        op = graph.value(node, M.op)
        if op is not None:
            ops.append(str(op).rsplit("#", 1)[-1])
            walk(graph.value(node, M.left))
            walk(graph.value(node, M.right))
            walk(graph.value(node, M.arg))

    walk(root)
    return sorted(ops)


def _value(graph: Graph, root, env: dict):
    given = graph.value(root, M.value)                  # a bound leaf (the baked antipattern)
    if given is not None:
        return float(given)
    value = math_eval.evaluate(graph, env).get(root)
    return None if value is None else float(value)


def _python_machine(file: Path):
    """Domain A: lower the function, then the `py` pack's one landing names the leaves."""
    lowered = _graph(pyast.run(file.as_posix(), "accrual_360", "urn:mn:task"))
    landing = R.load_rules(_graph((PY / "landings.ttl").read_text(encoding="utf-8")))
    machine = _land(landing, set(lowered))
    body = next(machine.subjects(RDF.type, P.Body))
    ret = next(s for s in machine.objects(body, P.statement) if (s, RDF.type, P.Return) in machine)
    return machine, machine.value(ret, P.value), landing


def _game_machine(landing_ttl: str):
    """Domain B: one landing maps the game's description onto the shared expression."""
    landing = R.load_rules(_graph(landing_ttl))
    machine = _land(landing, set(_graph(DESCRIPTION)))
    return machine, next(_graph(DESCRIPTION).subjects(RDF.type, SC.Scoring)), landing


def run() -> bool:
    ok = True
    with tempfile.TemporaryDirectory() as d:
        file = Path(d) / "accrual.py"
        file.write_text(CODE, encoding="utf-8")

        print("The M+N test: one shared `math` machine, a thin landing per domain (code_machine.md §5).\n")
        print("Part 1 -- the machine is one, and domain-free [F1]\n")
        math_files = sorted(MATH.glob("*.ttl"))
        text = " ".join(f.read_text(encoding="utf-8") for f in math_files)
        domain_free = not any(w in text for w in ("urn:py", "urn:sc", "urn:mn",
                                                 "loopingrules.org/py#", "urn:sc:", "urn:mn:"))
        evaluator = next((t for t in load_tools(_from_files(math_files))
                          if str(t.iri).endswith("evaluator")), None)
        print(f"    the `math` pack names no domain word (py / sc / mn): {domain_free}")
        print(f"    its machine: {evaluator.label if evaluator else '-'} (pure "
              f"{evaluator.pure if evaluator else '-'})")
        print(f"    -> the machine both domains use, untouched [F1]: {domain_free and bool(evaluator)}\n")
        ok = ok and domain_free and evaluator is not None

        print("Part 2 -- domain A (Python): one thin landing; the machine computes the code's own value\n")
        py_machine, py_root, py_landing = _python_machine(file)
        print(f"    the `py` pack ships **{len(py_landing)}** landing "
              f"({py_landing[0].name if py_landing else '-'})")
        print("    it gives each lowered leaf its `math:` name; the math machine computes the formula")
        print("    the code already is -- no result baked.")
        ok = ok and len(py_landing) == 1

        print("Part 3 -- domain B (a board game): one thin landing; the same expression\n")
        game_machine, game_root, game_landing = _game_machine(GAME_LANDING)
        print(f"    the game's pack ships **{len(game_landing)}** landing "
              f"({game_landing[0].name if game_landing else '-'})")
        print("    it maps the game's own terms onto the same `math:` expression.")
        ok = ok and len(game_landing) == 1

        print("Part 4 -- both domains compute the same rule; values in -> value out [F2, F3]\n")
        py_shape, game_shape = _shape(py_machine, py_root), _shape(game_machine, game_root)
        same_rule = py_shape == game_shape and bool(py_shape)
        print(f"    the rule's form: python {py_shape}   game {game_shape}   -> the same rule: {same_rule}")
        all_values = True
        for env, expected in CASES:
            pv, gv = _value(py_machine, py_root, env), _value(game_machine, game_root, env)
            good = (pv is not None and gv is not None
                    and abs(pv - expected) < 1e-9 and abs(gv - expected) < 1e-9 and abs(pv - gv) < 1e-9)
            all_values = all_values and good
            print(f"    {', '.join(f'{k}={v}' for k, v in env.items())}:  python {pv}   game {gv}"
                  f"   (expected {expected})")
        print(f"    -> one machine, two domains, the same rule [F3]: {same_rule and all_values}\n")
        ok = ok and same_rule and all_values

        print("Part 5 -- the falsifier: no fork, no bake [F2, F4]\n")
        thin = len(py_landing) == 1 and len(game_landing) == 1
        baked_machine, baked_root, _ = _game_machine(BAKE_LANDING)
        baked = [_value(baked_machine, baked_root, env) for env, _expected in CASES]
        caught = abs(baked[0] - 25.0) < 1e-9 and abs(baked[1] - 50.0) > 1e-9   # wrong on the 2nd input
        print(f"    landings: python {len(py_landing)}, game {len(game_landing)} -- one each (thin): {thin}")
        print(f"    a **baked** landing (writes `math:value 25`) gives {baked} for inputs "
              f"{[case[1] for case in CASES]}")
        print(f"    -> a result written as data is not a rule, and the second input catches it [F4]: "
              f"{caught}\n")
        ok = ok and thin and caught

        print("The ledger\n")
        print("    one `math` machine, reused **unchanged**; each domain contributes **one** thin landing")
        print("    that lands a **formula**, never a result. A board game and a Python function compute")
        print("    the same accrual on the same coordinate -- M+N, no fork. The agency (which variant to")
        print("    land, when to repair) is a *later* layer; this is the deterministic one.\n")

    print("PASS: one math machine, a thin landing per domain, the same rule, no bake"
          if ok else "FAIL: the machine was forked, a domain was not thin, or a bake survived.")
    if ok:
        print("  -- the value is the shared machine; the landing is the domain's; the assembler is generic.")
    return ok


def check() -> int:
    print("bench_code_mn -- one shared machine, two domains, a thin landing each (code_machine.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
