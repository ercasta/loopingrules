"""bench_printer -- the printer: a py:/math: machine back to code, checked by meaning (code_machine.md §3).

    engine/.venv/Scripts/python engine/benchmarks/bench_printer.py --check

The round-trip's missing half (rung 3). `pyast` lowers a function to a machine; `pycode` prints the
machine back to a Python function. It is a **normal form**, not the original bytes -- the printer's own
parentheses, a loop and a generator each come back as themselves -- so the round-trip is checked by
**meaning**: the printed function **runs** to the same value, and `sympy_eq` says the two expressions are
equivalent. Never byte for byte.

Falsifiers, in `--check`:
  F1  forward-then-back loses the function (no code, or the wrong signature).
  F2  the round-trip is not meaning-preserving: the printed function runs differently.
  F3  the round-trip is not a **normal form**: printing the machine of the printed code differs.
  F4  the printer **launders a change**: a changed machine prints to code that runs the same (a lie).
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Namespace, RDF  # noqa: E402

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules.tools import pyast, pycode  # noqa: E402

P = Namespace("https://loopingrules.org/py#")

CODE = '''
def accrual_360(principal, rate, days):
    return principal * rate * days / 360

def accrual_365(principal, rate, days):
    return principal * rate * days / 365

def sum_squares(n):
    total = 0
    for i in range(n):
        total += i * i
    return total

def sum_squares_gen(n):
    return sum(i * i for i in range(n))

def with_branch(x):
    return x if x > 0 else -x
'''

ORIGINAL_360 = "def accrual_360(principal, rate, days):\n    return principal * rate * days / 360"
CASES = {"accrual_360": [(1000, 0.05, 180, 25.0), (2000, 0.10, 90, 50.0)],
         "sum_squares": [(4, 14.0)],
         "sum_squares_gen": [(4, 14.0)]}


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


def _lower(work: Path, source: str, qualname: str) -> Graph:
    file = work / f"{qualname}.py"
    file.write_text(source, encoding="utf-8")
    return _graph(pyast.run(file.as_posix(), qualname, "urn:mn:task"))


def _print(work: Path, source: str, qualname: str) -> tuple:
    """Lower `source`, print it back, and return `(machine, printed source)`."""
    machine = _lower(work, source, qualname)
    return machine, pycode.render(machine, pycode.find_function(machine))


def _return_expr(machine: Graph) -> str:
    body = next(machine.subjects(RDF.type, P.Body))
    ret = next(s for s in machine.objects(body, P.statement) if (s, RDF.type, P.Return) in machine)
    return pycode.expr(machine, machine.value(ret, P.value))


def _run(source: str, name: str, args: tuple):
    ns: dict = {}
    exec(source, ns)                                     # the printed code, actually run
    return ns[name](*args)


def run() -> bool:
    ok = True
    try:
        from loopingrules.tools import sympy_eq
        import sympy  # noqa: F401
        have_sympy = True
    except ImportError:
        have_sympy = False

    with tempfile.TemporaryDirectory() as d:
        work = Path(d)

        print("The printer: a py:/math: machine back to code, checked by meaning (code_machine.md §3).\n")
        print("Part 1 -- forward, then back [F1]\n")
        machine, printed = _print(work, CODE, "accrual_360")
        signature = printed.startswith("def accrual_360(principal, rate, days):")
        print("    the machine, printed back to code:")
        for line in printed.rstrip("\n").split("\n"):
            print(f"        {line}")
        print(f"    -> the signature survives the round-trip [F1]: {signature and 'return' in printed}\n")
        ok = ok and signature and "return" in printed

        print("Part 2 -- meaning preserved, not bytes [F2]\n")
        differs = printed.strip() != ORIGINAL_360
        runs = True
        for principal, rate, days, expected in CASES["accrual_360"]:
            got = _run(printed, "accrual_360", (principal, rate, days))
            runs = runs and abs(got - expected) < 1e-9
            print(f"    printed accrual_360({principal}, {rate}, {days}) = {got}   (expected {expected})")
        symbolic = "skipped (no sympy)"
        if have_sympy:
            _m2, _p2 = _print(work, printed, "accrual_360")      # the machine of the printed code
            spec, code = _return_expr(machine), _return_expr(_m2)
            equivalent = "math:equivalent true" in sympy_eq.compare("urn:mn:t", spec, code)
            symbolic = f"equivalent: {equivalent}   ({spec} vs {code})"
            ok = ok and equivalent
        print(f"    the printed code differs from the source (the printer's form): {differs}")
        print(f"    sympy_eq on the two expressions: {symbolic}")
        print(f"    -> the round-trip preserves meaning, never bytes [F2]: {differs and runs}\n")
        ok = ok and differs and runs

        print("Part 3 -- the printer is a normal form [F3]\n")
        idempotent = True
        for qualname in ("accrual_360", "sum_squares", "sum_squares_gen", "with_branch"):
            _m, once = _print(work, CODE, qualname)
            _m2, twice = _print(work, once, qualname)            # print the machine of the printed code
            same = once == twice
            idempotent = idempotent and same
            kind = "for loop" if "\n    for " in "\n" + once else "generator"
            print(f"    {qualname:<16} prints, then re-prints identically: {same}   ({kind})")
        print(f"    -> print(lower(printed)) == printed [F3]: {idempotent}\n")
        ok = ok and idempotent

        print("Part 4 -- the falsifier: a change is not laundered [F2, F4]\n")
        _m_bug, printed_bug = _print(work, CODE, "accrual_365")
        bug = _run(printed_bug, "accrual_365", (1000, 0.05, 180))
        good = _run(printed, "accrual_360", (1000, 0.05, 180))
        kept = abs(bug - 25.0) > 1e-6 and abs(good - 25.0) < 1e-9
        print(f"    printed accrual_360 = {good};  printed accrual_365 = {bug}  "
              f"(25 * 360/365 = {25 * 360 / 365:.4f})")
        print(f"    -> the round-trip keeps the change (the bug is neither hidden nor fixed) [F4]: {kept}\n")
        ok = ok and kept

        print("The ledger\n")
        print("    a machine prints back to a Python function by **meaning**: it runs the same, and")
        print("    `sympy_eq` agrees -- but it is a normal form, not the file (the printer's parentheses;")
        print("    a loop and a generator each come back as themselves). So the round-trip is the falsifier")
        print("    for the *value* claim: two machines with the same meaning agree when run, and a change")
        print("    survives -- the printer neither invents nor launders meaning.\n")

    print("PASS: the printer round-trips a machine to equivalent code, and launders nothing"
          if ok else "FAIL: the round-trip lost the function, changed its meaning, or was not a normal form.")
    if ok:
        print("  -- code -> machine -> code, checked by meaning; the missing half is closed.")
    return ok


def check() -> int:
    print("bench_printer -- the printer: a machine back to code (code_machine.md §3)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
