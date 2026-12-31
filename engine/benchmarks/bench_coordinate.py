"""bench_coordinate -- one element, one meaning: is the shared `math:` coordinate a *shape* or a
*meaning*? (doc/notes/code_machine.md §4-§5: "a shared element must mean the same everywhere";
"money is Decimal ... declare or refuse").

    engine/.venv/Scripts/python engine/benchmarks/bench_coordinate.py --check

The M+N story shares the `math:` coordinate between domains -- but our test used the *same* float
expression in both, so it never asked whether an element **means** the same thing everywhere. This
probe asks, and finds that it does not, today:

  - `math_eval` (the machine that *runs*) computes `math:add` / `math:div` as **float**;
  - `sympy_eq` (the machine that *proves*) computes them as **exact** rationals.

So the *same element* means two things: `0.1 + 0.2 = 0.3` is **false** to the evaluator and **true** to
the comparer. For a game that is fine; for **money** (`Decimal`, "round once") it is a wrong cent. The
note's answer is **declare or refuse** -- a domain declares the meaning it needs, the machine honours it,
and a goal whose meaning is undeclared is **refused**, never silently floated.

Falsifiers, in `--check`:
  F1  the crack is not real: the evaluator and the comparer agree (then nothing is at stake).
  F2  the declaration does not fix it: a goal that *declares* exact still floats.
  F3  a change of meaning is silent: an element with no declared semantics yields a value anyway.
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

    print("Part 2 -- declare: the element says what it means, and the goal says what it needs [F2]\n")
    full = _graph(GOALS + DECLARED)
    money = declared(full, URIRef("urn:mn:cmp"), "exact")      # money: exact, round once
    game = declared(full, URIRef("urn:mn:fcmp"), "float")      # the game: its own float element
    agrees = money is True and bool(money) == proven
    print(f"    the money goal, `exact` (math:add / math:eq): {money}  -- and it agrees with the proof: "
          f"{agrees}")
    print(f"    the game goal, `float` (its OWN mn:floatAdd / mn:floatEq): {game}")
    print(f"    -> each element means one thing, and the declared goal is honoured [F2]: "
          f"{agrees and game is False}\n")
    ok = ok and agrees and game is False

    print("Part 3 -- refuse: no declared meaning, no value (never a silent float) [F3]\n")
    try:
        declared(full, URIRef("urn:mn:odd"), "exact")
        refused = False
    except Undeclared as e:
        refused = True
        print(f"    an element with no `mn:semantics` was refused: {e}")
    print(f"    -> an undeclared element is refused, not floated [F3]: {refused}\n")
    ok = ok and refused

    print("The ledger\n")
    print("    the answer to 'must mean the same everywhere' is: **it does not, today**. `math:` is a")
    print("    *shape*; the two machines we ship already read one element two ways (float / exact), so")
    print("    the coordinate is ambiguous and, for money, wrong. The note's fix is **declare or refuse**:")
    print("    an element declares its meaning (`mn:semantics`), a goal declares the meaning it needs,")
    print("    and the machine honours it -- or refuses. A domain that needs another semantics uses")
    print("    **another element**, never a reinterpretation. This is a slice of *data*, not engine code:")
    print("    element meanings and goal needs, both declared.\n")

    print("PASS: the coordinate is a shape, the two shipped machines disagree, and declare-or-refuse fixes it"
          if ok else "FAIL: the coordinate's meaning was not exposed, fixed, or refused.")
    if ok:
        print("  -- 'the value is shared' really means 'the shape is shared'; the meaning must be declared.")
    return ok


def check() -> int:
    print("bench_coordinate -- one element, one meaning; declare or refuse (code_machine.md §4-§5)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
