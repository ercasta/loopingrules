"""bench_py_pack -- the `py` pack: a Python function as a value machine, and the loop idiom.

    engine/.venv/Scripts/python engine/benchmarks/bench_py_pack.py --check

The **code machine** (doc/notes/code_machine.md): a function lowered to a value pipeline by a pure
tool (`pyast`), its values the **shared** `math:` vocabulary -- so the code machine and the business
definitions meet on one coordinate, and the `math` machine computes the result **unchanged**.

  - the pack declares two **pure** tools (`py:parse`, `py:compare`); a search may run them;
  - a function lowers to a `py:` + `math:` machine: statements as steps, a name as a leaf, a **loop as
    a `math:Fold`** (one idiom, several algebras: a sum, a largest);
  - **values in -> value out**: bind the leaves, resolve the names, and the `math` machine computes;
  - a **lie is caught**: a function that divides by 365 does not pass an example that expects /360;
  - a loop the tool **cannot** lower is a `py:Unsupported` node -- the honest boundary, not a guess.

Falsifiers, in `--check`:
  F1  the pack's tools are not read as declared, **pure** tools.
  F2  a function does not lower to a `py:`/`math:` machine (or a loop is refused that should lower).
  F3  the machine does not compute the value from the inputs (values in -> value out is wrong).
  F4  a **lie** survives the example (a wrong function passes).
  F5  a loop the tool cannot lower is silently accepted (no `py:Unsupported`).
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
from loopingrules.project import Project  # noqa: E402
from loopingrules.vocab import LR  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
MATH = EXAMPLES / "math"
PY = EXAMPLES / "py"
EX = Namespace("urn:ex:")
M = Namespace("https://loopingrules.org/math#")
P = Namespace("https://loopingrules.org/py#")

# `from` / `term` / `index` collide with Python methods, so name them explicitly (as the tools do).
M_FROM = URIRef(str(M) + "from")
M_TERM = URIRef(str(M) + "term")
M_INDEX = URIRef(str(M) + "index")
P_INDEX = URIRef(str(P) + "index")
STRUCTURAL = (M.left, M.right, M.arg, M.cond, M.then, M.otherwise, M_FROM, M.to, M_TERM)

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix py: <https://loopingrules.org/py#> . '
       '@prefix math: <https://loopingrules.org/math#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix ex: <urn:ex:> .\n')

# the code under check: a class method (def-use + fields) with a deliberate /365 bug, two loop
# idioms, and one function whose loop the tool cannot lower (the honest boundary).
CODE = '''
class Loan:
    def accrued_interest(self, days):
        daily = self.annual_rate / 360
        return self.principal * daily * days

    def accrued_interest_buggy(self, days):
        daily = self.annual_rate / 365
        return self.principal * daily * days

def sum_squares(n):
    total = 0
    for i in range(n):
        total += i * i
    return total

def biggest(n):
    return max(i * 2 for i in range(n))

def collect(values):
    out = []
    for v in values:
        out.append(v)
    return out
'''

# the examples: values in -> the value out. Bindings are keyed by the leaf's name (`py:id`) or
# attribute (`py:attr`); this is the `asm:Example` shape, run by the probe (assemble.md §3.5).
EXAMPLES_TABLE = [
    ("Loan.accrued_interest", {"principal": 1000, "annual_rate": 0.05, "days": 180}, 25.0),
    ("sum_squares", {"n": 4}, 14.0),                     # 0 + 1 + 4 + 9
    ("biggest", {"n": 4}, 6.0),                          # max(0, 2, 4, 6)
]


class Unresolved(Exception):
    """A leaf the resolver cannot bind to a value -- the honest "can't evaluate this"."""


def _app(root: Path) -> Engine:
    shutil.copytree(MATH, root / "layers" / "math")
    shutil.copytree(PY, root / "layers" / "py")
    (root / "code").mkdir()
    (root / "code" / "loans.py").write_text(CODE, encoding="utf-8")
    (root / "model.ttl").write_text(PFX, encoding="utf-8")
    (root / "sheet.ttl").write_text(PFX, encoding="utf-8")
    (root / "package.ttl").write_text(
        PFX + "<urn:lr:package:app> a lr:Package ; lr:requires py:Function .",
        encoding="utf-8")
    return Engine(Project.load(root, persist=False), approver=lambda _c: True)


def _tool(eng: Engine, name: str):
    return next((t for t in eng.tools if str(t.iri).endswith(name)), None)


def _lower(eng: Engine, file: Path, qualname: str) -> set:
    """Run the pack's pure `py:parse` tool: the function as a `py:`/`math:` machine (speculatively)."""
    parse = _tool(eng, "parse")
    return eng.run_tool(parse, [file.as_posix(), qualname, "urn:code:task"])


def _resolve(triples: set, bindings: dict) -> tuple:
    """Turn the lowered machine into a self-contained `math:` expression for the function's **return**:
    resolve each name (`py:Name` / `py:Attribute`) to a value (a bound leaf) or to the expression it
    was assigned (`py:target`, the def-use DAG). This is the funnel's *resolve names* stage; it is the
    printer's expression half, and it is not yet data (doc/notes/code_machine.md, the gaps)."""
    g = Graph()
    for t in triples:
        g.add(t)
    node = {"n": 0}

    def mint(iri=None):
        if iri is not None:
            return URIRef(iri)
        node["n"] += 1
        return URIRef(f"urn:code:e{node['n']}")

    body = next(iter(g.subjects(RDF.type, P.Body)), None)
    assigns: dict = {}
    returns = []
    for st in g.objects(body, P.statement):
        if (st, RDF.type, P.Assign) in g:
            assigns.setdefault(str(g.value(st, P.target)), g.value(st, P.value))
        elif (st, RDF.type, P.Return) in g:
            returns.append((int(g.value(st, P_INDEX)), st))
    if not returns:
        raise Unresolved("the function has no return")
    ret = max(returns)[1]
    out = Graph()

    def copy(source, root=None):
        if (source, RDF.type, P.Name) in g:
            name = str(g.value(source, P.id))
            if name in bindings:
                return leaf(bindings[name], root)
            if name in assigns:
                return copy(assigns[name], root)
            raise Unresolved(name)
        if (source, RDF.type, P.Attribute) in g:
            attr = str(g.value(source, P.attr))
            if attr in bindings:
                return leaf(bindings[attr], root)
            if attr in assigns:
                return copy(assigns[attr], root)
            raise Unresolved(attr)
        if (source, RDF.type, P.Unsupported) in g:
            raise Unresolved("a py:Unsupported construct (" + str(g.value(source, P.kind)) + ")")
        if (source, RDF.type, M.Var) in g:                 # a named leaf (the loop index)
            n = mint(root)
            out.add((n, RDF.type, M.Var))
            out.add((n, M.name, g.value(source, M.name)))
            return n
        n = mint(root)
        found = False
        for pred in (M.op, M.const, M_INDEX, M.name):
            value = g.value(source, pred)
            if value is not None:
                out.add((n, pred, value))
                found = True
        for pred in STRUCTURAL:
            value = g.value(source, pred)
            if value is not None:
                found = True
                out.add((n, pred, value if isinstance(value, Literal) else copy(value)))
        if not found:
            raise Unresolved("a node the resolver does not know")
        return n

    def leaf(value, root=None):
        n = mint(root)
        out.add((n, M.const, Literal(value)))
        return n

    root = copy(g.value(ret, P.value), root="urn:code:result")
    return out, root


def _compute(eng: Engine, expr: Graph, root: URIRef):
    """Run the pack's **`math` machine** (unchanged) on the resolved expression: the value out."""
    evaluator = _tool(eng, "evaluator")
    text = " ".join(expr.serialize(format="turtle").split())
    got = eng.run_tool(evaluator, [text])
    value = next((o for s, p, o in got if s == root and p == M.value), None)
    return float(value) if value is not None else None


def _run(eng: Engine, file: Path, qualname: str, bindings: dict):
    triples = _lower(eng, file, qualname)
    try:
        expr, root = _resolve(triples, bindings)
    except Unresolved as e:
        return triples, None, str(e)
    return triples, _compute(eng, expr, root), None


def run() -> bool:
    ok = True
    with tempfile.TemporaryDirectory() as d:
        eng = _app(Path(d) / "app")
        code = Path(d) / "app" / "code" / "loans.py"

        print("The `py` pack: a function as a value machine, computed by the `math` machine.\n")
        print("Part 1 -- the pack: the vocabulary and the two pure tools [F1]\n")
        parse, compare, evaluator = _tool(eng, "parse"), _tool(eng, "compare"), _tool(eng, "evaluator")
        declared = (parse is not None and parse.pure and "pyast" in parse.command
                    and compare is not None and compare.pure and "sympy_eq" in compare.command
                    and evaluator is not None)                    # the math pack's own machine
        print(f"    py:parse   pure {parse.pure if parse else '-'}   {parse.command if parse else '-'}")
        print(f"    py:compare pure {compare.pure if compare else '-'}   {compare.command if compare else '-'}")
        print(f"    plus the `math` pack's evaluator: {evaluator.label if evaluator else '-'}")
        print(f"    -> the pack declares two pure tools, over the shared `math:` coordinate [F1]: "
              f"{declared}\n")
        ok = ok and declared

        print("Part 2 -- a function lowers to a py:/math: machine; a loop becomes a fold [F2]\n")
        lowered = _lower(eng, code, "sum_squares")
        g = Graph()
        for t in lowered:
            g.add(t)
        has_fold = any(True for _ in g.subjects(RDF.type, M.Fold))
        has_return = any(True for _ in g.subjects(RDF.type, P.Return))
        has_unsupported = any(True for _ in g.subjects(RDF.type, P.Unsupported))
        print("    sum_squares: total = 0; for i in range(n): total += i*i  ->  one math:Fold")
        print(f"    a py:Return: {has_return};  a math:Fold: {has_fold};  py:Unsupported: {has_unsupported}")
        print(f"    -> the loop is a fold (one idiom), not a refusal [F2]: "
              f"{has_fold and has_return and not has_unsupported}\n")
        ok = ok and has_fold and has_return and not has_unsupported

        print("Part 3 -- values in -> value out, through the math machine [F3]\n")
        for qualname, bindings, expected in EXAMPLES_TABLE:
            _triples, value, why = _run(eng, code, qualname, bindings)
            good = value is not None and abs(value - expected) < 1e-9
            print(f"    {qualname}({', '.join(f'{k}={v}' for k, v in bindings.items())})"
                  f" = {value}   (expected {expected})   {'' if good else 'FAILED ' + str(why)}")
            ok = ok and good
        print("    -> the code machine computes the value from the inputs [F3].\n")

        print("Part 4 -- the falsifier: a lie is caught [F4]\n")
        bindings = {"principal": 1000, "annual_rate": 0.05, "days": 180}
        _t, good, _ = _run(eng, code, "Loan.accrued_interest", bindings)          # /360
        _t, bug, _ = _run(eng, code, "Loan.accrued_interest_buggy", bindings)     # /365
        caught = (good is not None and abs(good - 25.0) < 1e-9
                  and bug is not None and abs(bug - 25.0) > 1e-6)
        print(f"    accrued_interest (/360) = {good}   (the example expects 25.0)")
        print(f"    accrued_interest_buggy (/365) = {bug}   -- 25 * 360/365 = {25 * 360 / 365:.4f}")
        print(f"    -> the example that expects /360 catches the /365 function [F4]: {caught}\n")
        ok = ok and bool(caught)

        print("Part 5 -- the honest boundary: a loop the tool cannot lower [F5]\n")
        lowered = _lower(eng, code, "collect")
        g2 = Graph()
        for t in lowered:
            g2.add(t)
        kinds = sorted(str(k) for k in g2.objects(None, P.kind))
        refused = any(True for _ in g2.subjects(RDF.type, P.Unsupported))
        print(f"    collect(values): out = []; for v in values: out.append(v)  ->  py:Unsupported")
        print(f"    the unsupported kinds: {kinds};  a py:Unsupported node: {refused}")
        print(f"    -> a mutation the tool cannot lower is refused with its kind, not guessed [F5]: "
              f"{refused and not _resolve_ok(lowered)}\n")
        ok = ok and refused

        print("The ledger\n")
        print("    the `py` pack ships the code-machine vocabulary and two **pure tools**; a function")
        print("    lowers to statements + `math:` values, a loop to a `math:Fold`, and the `math`")
        print("    machine computes the value **unchanged**. The value coordinate is shared; the")
        print("    lowering is the pack's own tool. A construct outside the fragment is refused with")
        print("    its kind -- never a wrong answer.\n")

    print("PASS: the code machine lowers, folds a loop, computes, and catches a lie"
          if ok else "FAIL: the code machine did not lower, fold, compute, or catch a lie.")
    if ok:
        print("  -- one shared value coordinate; the code is the pack's tool.")
    return ok


def _resolve_ok(triples: set) -> bool:
    """Whether the resolver can bind `collect`'s body -- it must not (the honest refusal)."""
    try:
        _resolve(triples, {"values": 1})
        return True
    except Unresolved:
        return False


def check() -> int:
    print("bench_py_pack -- the `py` pack: a Python function as a value machine (code_machine.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
