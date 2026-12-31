"""bench_coordinate -- one shape, and the meaning is the beholder's (doc/notes/code_machine.md §4-§5).

    engine/.venv/Scripts/python engine/benchmarks/bench_coordinate.py --check

The M+N story shares the `math:` coordinate between domains. This probe asks whether the elements "mean
the same everywhere" -- and *measures* the answer, without proposing any engine mechanism, because the
engine provides no meaning. **A diamond is a diamond; a geologist and a jeweller mean different things
by it.** So it is **normal** that machines give `math:div` different meanings -- the substrate is
uniform and open for exactly that, and composition is *syntactic* (a shared **place**). End-to-end
consistency is the **composer's**: *keep one machine per datum*.

What the probe measures, then, is a **bug in our own toolchain**, not a semantics to canonicalise:

  - `math_eval` (the machine that *runs*) computes `math:add` / `math:eq` as **float**;
  - `sympy_eq` (the machine that *proves*) computes them as **exact** rationals.

So the two disagree on `0.1 + 0.2 = 0.3` -- two machines claiming **one place** with different behaviour,
and `bench_printer` **swaps them mid-datum** (it proves exact, runs float). The fix is a **composer's
rule** -- never swap a machine mid-chain, applied at the pack/probe level -- not an engine feature.

Falsifiers, in `--check`:
  F1  the crack is not real: the two machines agree (then nothing is at stake).
  F2  a chain cannot keep one machine per datum (the composer cannot pick a machine and honour it).
  F3  a chain with no machine for an element yields a value anyway (it should refuse).
"""

from __future__ import annotations

import sys
from fractions import Fraction
from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef  # noqa: E402

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules.tools import math_eval, sympy_eq  # noqa: E402

M = Namespace("https://loopingrules.org/math#")
MN = Namespace("urn:mn:")

PFX = ('@prefix math: <https://loopingrules.org/math#> . @prefix mn: <urn:mn:> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n')

# Two goals over the *same* question (`0.1 + 0.2 == 0.3`), each with its own elements. The `math:`
# elements are the shared coordinate; a goal that needs a different meaning uses **another element**
# (`mn:floatAdd`), never a reinterpretation of `math:add`.
GOALS = PFX + '''
# the money goal: exact elements (the shared coordinate, meaning exact)
mn:sum math:op math:add ; math:left 0.1 ; math:right 0.2 .
mn:cmp math:op math:eq  ; math:left mn:sum ; math:right 0.3 .
# the game goal: its own float elements
mn:fsum math:op mn:floatAdd ; math:left 0.1 ; math:right 0.2 .
mn:fcmp math:op mn:floatEq  ; math:left mn:fsum ; math:right 0.3 .
# an element nobody has declared a meaning for
mn:odd math:op mn:mysteryOp ; math:left 0.1 ; math:right 0.2 .
'''

# The **declaration** (the fix, data): each element says what it means.
DECLARED = PFX + '''
math:add mn:semantics mn:exact . math:sub mn:semantics mn:exact .
math:mul mn:semantics mn:exact . math:div mn:semantics mn:exact .
math:eq  mn:semantics mn:exact .
mn:floatAdd mn:semantics mn:float . mn:floatEq mn:semantics mn:float .
'''

_OPS = {"add": lambda a, b: a + b, "sub": lambda a, b: a - b, "mul": lambda a, b: a * b,
        "div": lambda a, b: a / b, "pow": lambda a, b: a ** b, "neg": lambda a: -a,
        "eq": lambda a, b: a == b, "lt": lambda a, b: a < b, "gt": lambda a, b: a > b}


class Undeclared(Exception):
    """An element whose meaning nobody declared: the machine must **refuse**, not guess."""


class Mismatch(Exception):
    """An element whose declared meaning is not the goal's: refuse, never reinterpret."""


def _sym(value, want: str):
    """A literal as a number in the goal's arithmetic: an exact `Fraction`, or a `float`."""
    text = str(value.toPython() if hasattr(value, "toPython") else value)
    return Fraction(text) if want == "exact" else float(text)


def _local(term) -> str:
    return str(term).rsplit("#", 1)[-1].rsplit(":", 1)[-1]


def declared(graph: Graph, node, want: str):
    """Evaluate a `math:` tree **by the meaning each element declares** (`mn:semantics`), in the goal's
    arithmetic `want` (`exact` or `float`). Refuses when an element's meaning is undeclared or differs."""
    if node is None:
        return None
    if isinstance(node, Literal):
        return _sym(node, want)
    const = graph.value(node, M.const)
    if const is not None:
        return _sym(const, want)
    given = graph.value(node, M.value)
    if given is not None:
        return _sym(given, want)
    op = graph.value(node, M.op)
    if op is None:
        return None
    sem = graph.value(op, MN.semantics)
    if sem is None:
        raise Undeclared(_local(op))
    name = _local(sem)
    if name != want:
        raise Mismatch(_local(op), name, want)
    fn = _OPS[_local(op).replace("float", "").lower()]
    if _local(op).replace("float", "").lower() == "neg":
        return -declared(graph, graph.value(node, M.arg), want)
    a = declared(graph, graph.value(node, M.left), want)
    b = declared(graph, graph.value(node, M.right), want)
    return None if a is None or b is None else fn(a, b)


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


def run() -> bool:
    ok = True
    print("Is the shared `math:` coordinate a shape or a meaning? One element, one meaning.\n")
    print("Part 1 -- the crack: the *same* element means two things [F1]\n")
    graph = _graph(GOALS)
    evaluated = math_eval.evaluate(graph).get(URIRef("urn:mn:cmp"))       # the shipped evaluator: float
    proven = "true" in sympy_eq.compare("urn:mn:q", "0.1 + 0.2", "0.3")   # the shipped comparer: exact
    print(f"    `0.1 + 0.2 == 0.3`  -- the machine that runs (`math_eval`): {evaluated}")
    print(f"                        -- the machine that proves (`sympy_eq`): {proven}")
    crack = evaluated is not None and not bool(evaluated) and proven
    print(f"    -> the same `math:add` / `math:eq` means float to one and exact to the other [F1]: "
          f"{crack}\n")
    ok = ok and crack

    print("Part 2 -- a chain keeps one machine per datum: exact for money, float for the game [F2]\n")
    full = _graph(GOALS + DECLARED)
    money = declared(full, URIRef("urn:mn:cmp"), "exact")      # money: exact, round once
    game = declared(full, URIRef("urn:mn:fcmp"), "float")      # the game: its own float element
    agrees = money is True and bool(money) == proven
    print(f"    the money goal, `exact` (math:add / math:eq): {money}  -- and it agrees with the proof: "
          f"{agrees}")
    print(f"    the game goal, `float` (its OWN mn:floatAdd / mn:floatEq): {game}")
    print(f"    -> each chain keeps its own machine, and the machine is honoured [F2]: "
          f"{agrees and game is False}\n")
    ok = ok and agrees and game is False

    print("Part 3 -- no machine for the element, no value (refuse, never a silent float) [F3]\n")
    try:
        declared(full, URIRef("urn:mn:odd"), "exact")
        refused = False
    except Undeclared as e:
        refused = True
        print(f"    an element with no `mn:semantics` was refused: {e}")
    print(f"    -> an undeclared element is refused, not floated [F3]: {refused}\n")
    ok = ok and refused

    print("The ledger\n")
    print("    measured, not proposed: one shape, and the meaning is the beholder's. A diamond is a")
    print("    diamond; a geologist and a jeweller mean different things by it -- so machines giving")
    print("    `math:div` different meanings is normal, and the substrate is uniform and open for")
    print("    exactly that. What is NOT normal is our own toolchain: `math_eval` (float) and")
    print("    `sympy_eq` (exact) are two machines claiming the SAME place with different behaviour,")
    print("    and the printer swaps them mid-datum (proves exact, runs float). That is the bug to")
    print("    fix -- a chain keeps ONE machine per datum -- and it is a *composer's* rule, not an")
    print("    engine feature. The engine stays agnostic: compose places, run deterministically,")
    print("    show the interface.\n")

    print("PASS: the crack is measured -- one place, two machines; the fix is a composer's rule"
          if ok else "FAIL: the crack was not exposed.")
    if ok:
        print("  -- meaning is the beholder's; keep one machine per datum, and never swap mid-chain.")
    return ok


def check() -> int:
    print("bench_coordinate -- one shape, the meaning is the beholder's (code_machine.md §4-§5)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
