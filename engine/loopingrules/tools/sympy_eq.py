"""sympy_eq: are two arithmetic formulas equal? (code manipulation, step 3)

    python -m loopingrules.tools.sympy_eq <subject IRI> <spec formula> <code formula>

Prints Turtle about the subject (a call with `lr:stdoutFormat lr:Turtle`, D42):

    <subject> math:equivalent true .
or
    <subject> math:equivalent false ;
        math:difference "principal*rate*days/26280" ;   # spec - code, simplified
        math:ratio "72/73" .                             # code / spec, when it's a constant

The formulas use + - * / ** and unary minus, numbers and names; nothing else is
accepted. They are read with Python's `ast` and built into sympy expressions here,
never evaluated: a formula comes from the sheet. Needs sympy (`loopingrules[code]`).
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
        if isinstance(e, ast.Constant) and type(e.value) in (int, float):
            return sympy.Rational(str(e.value))  # exact: 0.05 is 1/20, 360.0 is 360
        if isinstance(e, ast.Name):
            return symbols.setdefault(e.id, sympy.Symbol(e.id))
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
    diff = sympy.simplify(s - c)
    if diff == 0:
        lines[-1] += "true ."
        return "\n".join(lines) + "\n"
    lines[-1] += f"false ; math:difference {json.dumps(sympy.sstr(diff))}"
    if s != 0:
        ratio = sympy.simplify(c / s)
        if not ratio.free_symbols:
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
