"""sympy_eq: are two arithmetic formulas equal? (code manipulation, step 3)

    python -m loopingrules.tools.sympy_eq <subject IRI> <spec formula> <code formula>

Prints Turtle about the subject (a call with `lr:stdoutFormat lr:Turtle`, D42):

    <subject> math:equivalent true .
or
    <subject> math:equivalent false ;
        math:difference "principal*rate*days/26280" ;   # spec - code, simplified
        math:ratio "72/73" .                             # code / spec, when it's a constant

The formulas use + - * / ** and unary minus, the comparisons `< <= > >= == !=`, a
`Piecewise((value, cond), ...)` conditional, a `Sum` / `Product(body, (i, lo, hi))` fold,
`True`/`False`,
numbers and names; nothing else is accepted. They are read with Python's `ast` and built into
sympy expressions here, never evaluated: a formula comes from the sheet. Needs sympy
(`loopingrules[code]`).
"""

from __future__ import annotations

import ast
import json
import sys

MATH = "https://loopingrules.org/math#"


class FormulaError(ValueError):
    pass


def to_sympy(text: str):
    import sympy

    ops = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b,
           ast.Div: lambda a, b: a / b, ast.Pow: lambda a, b: a ** b}
    symbols: dict[str, object] = {}

    def walk(e):
        if isinstance(e, ast.BinOp) and type(e.op) in ops:
            return ops[type(e.op)](walk(e.left), walk(e.right))
        if isinstance(e, ast.UnaryOp) and isinstance(e.op, (ast.USub, ast.UAdd)):
            v = walk(e.operand)
            return -v if isinstance(e.op, ast.USub) else v
        if isinstance(e, ast.Constant) and isinstance(e.value, bool):
            return sympy.true if e.value else sympy.false
        if isinstance(e, ast.Constant) and type(e.value) in (int, float):
            return sympy.Rational(str(e.value))  # exact: 0.05 is 1/20, 360.0 is 360
        if isinstance(e, ast.Name):
            return symbols.setdefault(e.id, sympy.Symbol(e.id))
        if isinstance(e, ast.Compare) and len(e.ops) == 1 and len(e.comparators) == 1:
            rel = {ast.Lt: sympy.Lt, ast.LtE: sympy.Le, ast.Gt: sympy.Gt,
                   ast.GtE: sympy.Ge, ast.Eq: sympy.Eq, ast.NotEq: sympy.Ne}.get(type(e.ops[0]))
            if rel is not None:
                return rel(walk(e.left), walk(e.comparators[0]))
        if isinstance(e, ast.Call) and isinstance(e.func, ast.Name) and e.func.id == "Piecewise":
            pairs = []
            for arg in e.args:
                if not (isinstance(arg, ast.Tuple) and len(arg.elts) == 2):
                    raise FormulaError(f"a Piecewise takes (value, condition): {ast.unparse(e)!r}")
                pairs.append((walk(arg.elts[0]), walk(arg.elts[1])))
            return sympy.Piecewise(*pairs)
        if (isinstance(e, ast.Call) and isinstance(e.func, ast.Name)
                and e.func.id in ("Sum", "Product")
                and not e.keywords and len(e.args) == 2 and isinstance(e.args[1], ast.Tuple)
                and len(e.args[1].elts) == 3 and isinstance(e.args[1].elts[0], ast.Name)):
            idx = e.args[1].elts[0].id
            sym = symbols.setdefault(idx, sympy.Symbol(idx))
            lo = walk(e.args[1].elts[1])
            hi = walk(e.args[1].elts[2]) - 1     # our bounds are half-open, like Python's range()
            constructor = sympy.Product if e.func.id == "Product" else sympy.Sum
            return constructor(walk(e.args[0]), (sym, lo, hi))
        raise FormulaError(f"not allowed in a formula: {ast.unparse(e)!r}")

    try:
        tree = ast.parse(text.strip(), mode="eval")
    except SyntaxError as e:
        raise FormulaError(f"not a formula: {text!r} ({e.msg})") from e
    return walk(tree.body)


def compare(subject: str, spec: str, code: str) -> str:
    import sympy

    s, c = to_sympy(spec), to_sympy(code)
    lines = [f"@prefix math: <{MATH}> .", f"<{subject}> math:equivalent "]
    diff = None
    if s != c:
        try:
            diff = sympy.simplify(s - c)
        except TypeError:               # a boolean formula (a bare comparison): no difference
            diff = None
    if s == c or diff == 0:
        lines[-1] += "true ."
        return "\n".join(lines) + "\n"
    lines[-1] += "false"
    if diff is not None:
        lines[-1] += f" ; math:difference {json.dumps(sympy.sstr(diff))}"
        if s != 0:
            try:
                ratio = sympy.simplify(c / s)
            except TypeError:
                ratio = None
            if ratio is not None and not ratio.free_symbols:
                lines[-1] += f" ; math:ratio {json.dumps(sympy.sstr(ratio))}"
    lines[-1] += " ."
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 3:
        print("usage: python -m loopingrules.tools.sympy_eq <subject IRI> <spec> <code>", file=sys.stderr)
        return 2
    subject, spec, code = args
    if not subject or any(ch in subject for ch in '<>"{}|\\^` \t\n') or ":" not in subject:
        print(f"sympy_eq: the subject must be an absolute IRI, not {subject!r}", file=sys.stderr)
        return 1
    try:
        text = compare(subject, spec, code)
    except FormulaError as e:
        print(f"sympy_eq: {e}", file=sys.stderr)
        return 1
    except ImportError:
        print("sympy_eq: needs sympy: pip install loopingrules[code]", file=sys.stderr)
        return 1
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
