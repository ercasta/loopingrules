"""pyast: one Python function as Turtle, for operations to analyse (code manipulation, step 2).

    python -m loopingrules.tools.pyast <file> <qualname> --scope <task IRI> [--module <name>]

Prints, on stdout (a call with `lr:stdoutFormat lr:Turtle`, D42):

- the function as a code entity, not scoped, so every load lands on the same IRI:
      <urn:py:loans.Loan.accrued_interest> a py:Function ; py:module "loans" ;
          py:qualname "Loan.accrued_interest" ; py:name "accrued_interest" ;
          py:inFile "code/loans.py" ; py:line 12 ; py:inClass <urn:py:loans.Loan> ;
          py:param <urn:py:loans.Loan.accrued_interest#days> .
      <urn:py:loans.Loan.accrued_interest#days> a py:Param ; py:name "days" ; py:index 1 .
- its body, every node with `py:scope <task>` (a cleanup deletes the scope's nodes):
      [] a py:Body ; py:function <fn> ; py:statement s0, s1 .
      s0 a py:Assign ; py:index 0 ; py:target "rate" ; py:value <expr> .
      s1 a py:Return ; py:index 1 ; py:value <expr> .
  Expressions use the math: vocabulary shared with business definitions:
      [ math:op math:mul ; math:left e1 ; math:right e2 ]   (add sub mul div pow)
      [ math:op math:neg ; math:arg e ]
      [ math:const 360 ]
      [ a py:Name ; py:id "days" ]
      [ a py:Attribute ; py:attr "annual_rate" ; py:value [ a py:Name ; py:id "self" ] ]
      [ a py:Call ; py:func "self._daily_rate" ; py:arg [ py:index 0 ; py:value e ] ]
  Anything not handled yet (if, loops, comparisons, ...) is a py:Unsupported node with
  py:kind (the ast class name) and py:line, so operations can say "can't check this yet".

Every body node has py:line. Only the standard library is used.
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path

PY = "https://loopingrules.org/py#"
MATH = "https://loopingrules.org/math#"
XSD = "http://www.w3.org/2001/XMLSchema#"

OPS = {ast.Add: "add", ast.Sub: "sub", ast.Mult: "mul", ast.Div: "div", ast.Pow: "pow"}


def entity(module: str, qualname: str) -> str:
    return f"<urn:py:{module}.{qualname}>"


def literal(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        r = repr(v)
        return f'"{r}"^^xsd:{"double" if "e" in r or "n" in r else "decimal"}'
    return json.dumps(str(v), ensure_ascii=False)


class Out:
    def __init__(self, scope: str):
        self.scope = scope
        self.lines: list[str] = []
        self.n = 0

    def add(self, s: str, p: str, o: str) -> None:
        self.lines.append(f"{s} {p} {o} .")

    def node(self, line: int | None) -> str:
        """A new scoped body node."""
        self.n += 1
        b = f"_:n{self.n}"
        self.add(b, "py:scope", self.scope)
        if line is not None:
            self.add(b, "py:line", literal(line))
        return b

    def text(self) -> str:
        head = (f"@prefix py: <{PY}> .\n@prefix math: <{MATH}> .\n@prefix xsd: <{XSD}> .\n")
        return head + "\n".join(self.lines) + "\n"


def find(tree: ast.Module, qualname: str):
    """The FunctionDef for a dotted qualname (Class.method or function)."""
    body, found = tree.body, None
    for part in qualname.split("."):
        found = next((n for n in body if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
                      and n.name == part), None)
        if found is None:
            return None
        body = found.body
    return found if isinstance(found, (ast.FunctionDef, ast.AsyncFunctionDef)) else None


def emit_entity(out: Out, fn, module: str, qualname: str, file: str) -> str:
    iri = entity(module, qualname)
    out.add(iri, "a", "py:Function")
    out.add(iri, "py:module", literal(module))
    out.add(iri, "py:qualname", literal(qualname))
    out.add(iri, "py:name", literal(fn.name))
    out.add(iri, "py:inFile", literal(file))
    out.add(iri, "py:line", literal(fn.lineno))
    if "." in qualname:
        cls_qual = qualname.rsplit(".", 1)[0]
        cls = entity(module, cls_qual)
        out.add(iri, "py:inClass", cls)
        out.add(cls, "a", "py:Class")
        out.add(cls, "py:module", literal(module))
        out.add(cls, "py:qualname", literal(cls_qual))
    a = fn.args
    params = [(x, None) for x in a.posonlyargs + a.args]
    params += [(a.vararg, "vararg")] if a.vararg else []
    params += [(x, "keywordOnly") for x in a.kwonlyargs]
    params += [(a.kwarg, "kwarg")] if a.kwarg else []
    for i, (arg, kind) in enumerate(params):
        p = f"<urn:py:{module}.{qualname}#{arg.arg}>"
        out.add(iri, "py:param", p)
        out.add(p, "a", "py:Param")
        out.add(p, "py:name", literal(arg.arg))
        out.add(p, "py:index", literal(i))
        if kind:
            out.add(p, "py:kind", literal(kind))
    return iri


def unsupported(out: Out, node: ast.AST) -> str:
    n = out.node(getattr(node, "lineno", None))
    out.add(n, "a", "py:Unsupported")
    out.add(n, "py:kind", literal(type(node).__name__))
    return n


def dotted(e: ast.expr) -> str | None:
    if isinstance(e, ast.Name):
        return e.id
    if isinstance(e, ast.Attribute) and (base := dotted(e.value)):
        return f"{base}.{e.attr}"
    return None


def expr(out: Out, e: ast.expr) -> str:
    line = e.lineno
    if isinstance(e, ast.BinOp) and type(e.op) in OPS:
        n = out.node(line)
        out.add(n, "math:op", f"math:{OPS[type(e.op)]}")
        out.add(n, "math:left", expr(out, e.left))
        out.add(n, "math:right", expr(out, e.right))
        return n
    if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.UAdd):
        return expr(out, e.operand)
    if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.USub):
        n = out.node(line)
        out.add(n, "math:op", "math:neg")
        out.add(n, "math:arg", expr(out, e.operand))
        return n
    if isinstance(e, ast.Constant) and type(e.value) in (int, float):
        n = out.node(line)
        out.add(n, "math:const", literal(e.value))
        return n
    if isinstance(e, ast.Name):
        n = out.node(line)
        out.add(n, "a", "py:Name")
        out.add(n, "py:id", literal(e.id))
        return n
    if isinstance(e, ast.Attribute):
        n = out.node(line)
        out.add(n, "a", "py:Attribute")
        out.add(n, "py:attr", literal(e.attr))
        out.add(n, "py:value", expr(out, e.value))
        return n
    if isinstance(e, ast.Call) and (func := dotted(e.func)):
        n = out.node(line)
        out.add(n, "a", "py:Call")
        out.add(n, "py:func", literal(func))
        for i, a in enumerate(e.args):
            arg = out.node(None)
            out.add(n, "py:arg", arg)
            out.add(arg, "py:index", literal(i))
            out.add(arg, "py:value", unsupported(out, a) if isinstance(a, ast.Starred) else expr(out, a))
        for k in e.keywords:
            arg = out.node(None)
            out.add(n, "py:arg", arg)
            out.add(arg, "py:keyword", literal(k.arg) if k.arg else literal("**"))
            out.add(arg, "py:value", expr(out, k.value))
        return n
    return unsupported(out, e)


def statements(fn) -> list[ast.stmt]:
    body = list(fn.body)
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
            and isinstance(body[0].value.value, str):
        body = body[1:]  # the docstring
    return [s for s in body if not isinstance(s, ast.Pass)]


def stmt(out: Out, s: ast.stmt) -> str:
    target = None
    if isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name):
        target, value = s.targets[0].id, expr(out, s.value)
    elif isinstance(s, ast.AnnAssign) and isinstance(s.target, ast.Name) and s.value is not None:
        target, value = s.target.id, expr(out, s.value)
    elif isinstance(s, ast.AugAssign) and isinstance(s.target, ast.Name) and type(s.op) in OPS:
        # x op= e is x = x op e
        target = s.target.id
        value = expr(out, ast.copy_location(ast.BinOp(ast.copy_location(ast.Name(target), s), s.op, s.value), s))
    if target is not None:
        n = out.node(s.lineno)
        out.add(n, "a", "py:Assign")
        out.add(n, "py:target", literal(target))
        out.add(n, "py:value", value)
        return n
    if isinstance(s, ast.Return) and s.value is not None:
        n = out.node(s.lineno)
        out.add(n, "a", "py:Return")
        out.add(n, "py:value", expr(out, s.value))
        return n
    return unsupported(out, s)


def run(file: str, qualname: str, scope: str, module: str | None = None) -> str:
    if not scope or any(c in scope for c in '<>"{}|\\^` \t\n') or ":" not in scope:
        raise LookupError(f"the scope must be an absolute IRI, not {scope!r}")
    source = Path(file).read_text(encoding="utf-8")
    tree = ast.parse(source, filename=file)
    fn = find(tree, qualname)
    if fn is None:
        raise LookupError(f"no function {qualname} in {file}")
    module = module or Path(file).stem
    out = Out(f"<{scope}>")
    iri = emit_entity(out, fn, module, qualname, Path(file).as_posix())
    body = out.node(fn.lineno)
    out.add(body, "a", "py:Body")
    out.add(body, "py:function", iri)
    for i, s in enumerate(statements(fn)):
        n = stmt(out, s)
        out.add(body, "py:statement", n)
        out.add(n, "py:index", literal(i))
    return out.text()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="pyast", description="One Python function as Turtle.")
    ap.add_argument("file")
    ap.add_argument("qualname", help="Class.method or function")
    ap.add_argument("--scope", required=True, help="the task's IRI: every body node gets py:scope <it>")
    ap.add_argument("--module", help="the module's dotted name (default: the file's stem)")
    a = ap.parse_args(argv)
    try:
        text = run(a.file, a.qualname, a.scope, a.module)
    except (OSError, SyntaxError, LookupError) as e:
        print(f"pyast: {e}", file=sys.stderr)
        return 1
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
