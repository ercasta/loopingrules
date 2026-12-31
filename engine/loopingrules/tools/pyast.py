"""pyast: one Python function as Turtle, for operations to analyse (code manipulation, step 2).

    python -m loopingrules.tools.pyast <file> <qualname> --scope <task IRI> [--module <name>] [--site <IRI>]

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
  A simple **fold** over a range is one math:Fold, emitted as a **statement** `total = Σ term(i)` so it
  *composes* with whatever uses `total` (`total = 0; for i in range(...): total += term; ... total ...`
  -- returned, divided, tested): the model's name-resolution binds the uses to the fold. The
  `return sum(term for i in range(...))` form is its own Return -- and so are the `max(...)` / `min(...)`
  generator forms. One idiom, several **algebras**: math:op is add (a sum), mul (a product), max, or min:
      [ a math:Fold ; math:op math:add ; math:index "i" ; math:from e ; math:to e ; math:term e ]
  A reference to the loop's own index inside math:term is a **named** leaf the evaluator can bind:
      [ a math:Var ; math:name "i" ]
  A **conditional** is one math:Cond (`a if c else b`, or an if/else that returns); a comparison is a
  `math:op` like the arithmetic ones (lt le gt ge eq ne):
      [ a math:Cond ; math:cond e ; math:then e ; math:otherwise e ]
      [ math:op math:lt ; math:left e ; math:right e ]
  Every node inside a statement has `py:stmt <the statement>`, so operations find the
  statement an expression belongs to without walking up the tree.
- what names resolve to within the module (parsing facts, so the tool states them):
      a call `self.m(...)` in a method, or `f(...)`, to a function of the same module:
          the call node `py:calls <urn:py:loans.Loan.m>`, and the function entity too;
      `self.x` in a method, when x isn't a method: the node `py:field <urn:py:loans.Loan.x>`,
          a py:Field entity (py:name, py:inClass): mappings to business terms stay on it.
- with `--site <call node>` (a helper loaded for one call), the body has `py:site <it>`.
  Anything not handled yet (a non-fold loop, if/else, an unsupported expression) is a py:Unsupported
  node with py:kind (the ast class name) and py:line, so operations can say "can't check this yet".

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
    def __init__(self, scope: str, module: str = "", cls: str | None = None, self_name: str | None = None,
                 methods: frozenset = frozenset(), functions: frozenset = frozenset()):
        self.scope = scope
        self.lines: list[str] = []
        self.n = 0
        self.stmt: str | None = None  # the statement being emitted: its expressions point at it
        # what names resolve to, within the module
        self.module, self.cls, self.self_name = module, cls, self_name
        self.methods, self.functions = methods, functions
        self.entities: set[str] = set()
        self.calls: set[str] = set()  # functions the body calls (resolved)

    def add(self, s: str, p: str, o: str) -> None:
        self.lines.append(f"{s} {p} {o} .")

    def node(self, line: int | None) -> str:
        """A new scoped body node."""
        self.n += 1
        b = f"_:n{self.n}"
        self.add(b, "py:scope", self.scope)
        if line is not None:
            self.add(b, "py:line", literal(line))
        if self.stmt is not None:
            self.add(b, "py:stmt", self.stmt)
        return b

    def entity_once(self, iri: str, *pairs: tuple[str, str]) -> None:
        if iri not in self.entities:
            self.entities.add(iri)
            for p, o in pairs:
                self.add(iri, p, o)

    def callee(self, func: str) -> str | None:
        """The function a call's dotted name resolves to in this module, if any."""
        if self.cls and self.self_name and func.startswith(self.self_name + "."):
            name = func[len(self.self_name) + 1:]
            if name in self.methods:
                return entity(self.module, f"{self.cls}.{name}")
        if func in self.functions:
            return entity(self.module, func)
        return None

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


def expr(out: Out, e: ast.expr, index: str | None = None) -> str:
    """Emit an expression. `index` is the loop variable of the fold being emitted, if any: a reference
    to it becomes a **named** leaf (`math:Var`), so the evaluator can bind the current pass."""
    line = e.lineno
    if isinstance(e, ast.BinOp) and type(e.op) in OPS:
        n = out.node(line)
        out.add(n, "math:op", f"math:{OPS[type(e.op)]}")
        out.add(n, "math:left", expr(out, e.left, index))
        out.add(n, "math:right", expr(out, e.right, index))
        return n
    if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.UAdd):
        return expr(out, e.operand, index)
    if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.USub):
        n = out.node(line)
        out.add(n, "math:op", "math:neg")
        out.add(n, "math:arg", expr(out, e.operand, index))
        return n
    if isinstance(e, ast.Constant) and type(e.value) in (int, float):
        n = out.node(line)
        out.add(n, "math:const", literal(e.value))
        return n
    if isinstance(e, ast.Name):
        n = out.node(line)
        if index is not None and e.id == index:      # the loop's own index: a named leaf
            out.add(n, "a", "math:Var")
            out.add(n, "math:name", literal(e.id))
        else:
            out.add(n, "a", "py:Name")
            out.add(n, "py:id", literal(e.id))
        return n
    if isinstance(e, ast.Attribute):
        n = out.node(line)
        out.add(n, "a", "py:Attribute")
        out.add(n, "py:attr", literal(e.attr))
        out.add(n, "py:value", expr(out, e.value, index))
        if (out.cls and isinstance(e.value, ast.Name) and e.value.id == out.self_name
                and e.attr not in out.methods):
            field = entity(out.module, f"{out.cls}.{e.attr}")
            out.add(n, "py:field", field)
            out.entity_once(field, ("a", "py:Field"), ("py:name", literal(e.attr)),
                            ("py:inClass", entity(out.module, out.cls)))
        return n
    if isinstance(e, ast.Call) and (func := dotted(e.func)):
        n = out.node(line)
        out.add(n, "a", "py:Call")
        out.add(n, "py:func", literal(func))
        if callee := out.callee(func):
            out.add(n, "py:calls", callee)
            out.calls.add(callee)
        for i, a in enumerate(e.args):
            arg = out.node(None)
            out.add(n, "py:arg", arg)
            out.add(arg, "py:index", literal(i))
            out.add(arg, "py:value",
                    unsupported(out, a) if isinstance(a, ast.Starred) else expr(out, a, index))
        for k in e.keywords:
            arg = out.node(None)
            out.add(n, "py:arg", arg)
            out.add(arg, "py:keyword", literal(k.arg) if k.arg else literal("**"))
            out.add(arg, "py:value", expr(out, k.value, index))
        return n
    if isinstance(e, ast.IfExp):
        # `a if c else b` -- a conditional expression, the branch of code manipulation, step 4
        n = out.node(line)
        out.add(n, "a", "math:Cond")
        out.add(n, "math:cond", expr(out, e.test, index))
        out.add(n, "math:then", expr(out, e.body, index))
        out.add(n, "math:otherwise", expr(out, e.orelse, index))
        return n
    if isinstance(e, ast.Compare) and len(e.ops) == 1 and len(e.comparators) == 1:
        cmp = {ast.Lt: "lt", ast.LtE: "le", ast.Gt: "gt", ast.GtE: "ge",
               ast.Eq: "eq", ast.NotEq: "ne"}.get(type(e.ops[0]))
        if cmp is not None:
            n = out.node(line)
            out.add(n, "math:op", f"math:{cmp}")
            out.add(n, "math:left", expr(out, e.left, index))
            out.add(n, "math:right", expr(out, e.comparators[0], index))
            return n
    return unsupported(out, e)


def statements(fn) -> list[ast.stmt]:
    body = list(fn.body)
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
            and isinstance(body[0].value.value, str):
        body = body[1:]  # the docstring
    return [s for s in body if not isinstance(s, ast.Pass)]


def stmt(out: Out, s: ast.stmt) -> str:
    target = value = None
    if isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name):
        target, value = s.targets[0].id, s.value
    elif isinstance(s, ast.AnnAssign) and isinstance(s.target, ast.Name) and s.value is not None:
        target, value = s.target.id, s.value
    elif isinstance(s, ast.AugAssign) and isinstance(s.target, ast.Name) and type(s.op) in OPS:
        # x op= e is x = x op e
        target = s.target.id
        value = ast.copy_location(ast.BinOp(ast.copy_location(ast.Name(target), s), s.op, s.value), s)
    elif isinstance(s, ast.Return) and s.value is not None:
        value = s.value
    if value is None:
        return unsupported(out, s)
    n = out.node(s.lineno)
    out.add(n, "a", "py:Assign" if target is not None else "py:Return")
    if target is not None:
        out.add(n, "py:target", literal(target))
    out.stmt = n
    try:
        out.add(n, "py:value", expr(out, value))
    finally:
        out.stmt = None
    return n


def _const(out: Out, value: int, line=None) -> str:
    n = out.node(line)
    out.add(n, "math:const", literal(value))
    return n


def _range_bounds(call) -> tuple | None:
    """`range(stop)` or `range(start, stop)` -> `(start_or_None, stop)`; None for a step or a
    non-`range` iterable (a step is out of scope)."""
    if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
            and call.func.id == "range" and not call.keywords):
        return None
    if len(call.args) == 1:
        return (None, call.args[0])
    if len(call.args) == 2:
        return (call.args[0], call.args[1])
    return None


# the accumulation operators a fold recognizes: an AugAssign op -> (the math: operator, its identity)
FOLD_OP = {ast.Add: ("add", 0), ast.Mult: ("mul", 1)}


def fold_prefix(stmts: list) -> tuple | None:
    """A simple **fold** at the head of a body -> `(target, index, start_or_None, stop, term, op)`;
    None otherwise (code manipulation, step 4 -- "simple loops"). It is emitted as *one assignment*,
    `target = fold(term(i))`, so it **composes**: whatever uses `target` afterwards (a
    `return target`, a `return target / 360`, a `target if c else …`) is handled by the model's
    ordinary name-resolution, not by a new kind. The accumulator starts at the operator's identity
    (`0` for `+`, `1` for `*`), so `+=` and `*=` are recognized; anything else is left unsupported.

        total = 0
        for i in range(...):
            total += term
        ... total ...            # returned, divided, tested -- it composes
    """
    if (len(stmts) >= 2 and isinstance(stmts[0], ast.Assign) and len(stmts[0].targets) == 1
            and isinstance(stmts[0].targets[0], ast.Name)
            and isinstance(stmts[0].value, ast.Constant)
            and isinstance(stmts[1], ast.For) and isinstance(stmts[1].target, ast.Name)
            and len(stmts[1].body) == 1 and isinstance(stmts[1].body[0], ast.AugAssign)
            and isinstance(stmts[1].body[0].target, ast.Name)
            and stmts[1].body[0].target.id == stmts[0].targets[0].id):
        spec = FOLD_OP.get(type(stmts[1].body[0].op))
        if spec is not None and stmts[0].value.value == spec[1]:
            bounds = _range_bounds(stmts[1].iter)
            if bounds is not None:
                return (stmts[0].targets[0].id, stmts[1].target.id, bounds[0], bounds[1],
                        stmts[1].body[0].value, spec[0])
    return None


GEN_FOLD = {"sum": "add", "max": "max", "min": "min"}


def gen_fold(stmts: list) -> tuple | None:
    """`return sum|max|min(term for i in range(...))` -> `(index, start_or_None, stop, term, op)`;
    None otherwise. One idiom, three algebras (a sum, a largest, a smallest)."""
    if (len(stmts) == 1 and isinstance(stmts[0], ast.Return) and isinstance(stmts[0].value, ast.Call)
            and isinstance(stmts[0].value.func, ast.Name) and not stmts[0].value.keywords
            and len(stmts[0].value.args) == 1
            and (op := GEN_FOLD.get(stmts[0].value.func.id)) is not None):
        gen = stmts[0].value.args[0]
        if isinstance(gen, ast.GeneratorExp) and len(gen.generators) == 1:
            comp = gen.generators[0]
            if isinstance(comp.target, ast.Name) and not comp.ifs and not comp.is_async:
                bounds = _range_bounds(comp.iter)
                if bounds is not None:
                    return (comp.target.id, bounds[0], bounds[1], gen.elt, op)
    return None


def cond_of(fn) -> tuple | None:
    """An **if/else branch that returns** -> `(test, then, otherwise)`; None otherwise. A ternary
    (`a if c else b`) is handled by `expr`; these are the statement forms:

        if cond:              if cond:
            return a              return a
        return b              else:
                                  return b
    """
    body = statements(fn)
    if (len(body) == 1 and isinstance(body[0], ast.If) and len(body[0].body) == 1
            and isinstance(body[0].body[0], ast.Return) and len(body[0].orelse) == 1
            and isinstance(body[0].orelse[0], ast.Return)):
        return (body[0].test, body[0].body[0].value, body[0].orelse[0].value)
    if (len(body) == 2 and isinstance(body[0], ast.If) and len(body[0].body) == 1
            and isinstance(body[0].body[0], ast.Return) and not body[0].orelse
            and isinstance(body[1], ast.Return)):
        return (body[0].test, body[0].body[0].value, body[1].value)
    return None


def _iri(value: str, what: str) -> str:
    if not value or any(c in value for c in '<>"{}|\\^` \t\n') or ":" not in value:
        raise LookupError(f"the {what} must be an absolute IRI, not {value!r}")
    return f"<{value}>"


def run(file: str, qualname: str, scope: str, module: str | None = None, site: str | None = None) -> str:
    scope_iri = _iri(scope, "scope")
    site_iri = _iri(site, "site") if site else None
    source = Path(file).read_text(encoding="utf-8")
    tree = ast.parse(source, filename=file)
    fn = find(tree, qualname)
    if fn is None:
        raise LookupError(f"no function {qualname} in {file}")
    module = module or Path(file).stem
    cls = qualname.rsplit(".", 1)[0] if "." in qualname else None
    owner = find_class(tree, cls) if cls else None
    a = fn.args
    first = (a.posonlyargs + a.args)[:1]
    out = Out(scope_iri, module, cls if owner else None, first[0].arg if first and owner else None,
              frozenset(n.name for n in owner.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)))
              if owner else frozenset(),
              frozenset(n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))))
    iri = emit_entity(out, fn, module, qualname, Path(file).as_posix())
    body = out.node(fn.lineno)
    out.add(body, "a", "py:Body")
    out.add(body, "py:function", iri)
    if site_iri:
        out.add(body, "py:site", site_iri)
    stmts = statements(fn)
    fold = fold_prefix(stmts)
    gen = gen_fold(stmts) if fold is None else None
    cond = cond_of(fn) if fold is None and gen is None else None
    if fold is not None:
        # `total = 0; for i in range(...): total += term` -> one statement `total = fold(term)`, so the
        # loop composes with whatever uses `total` afterwards (the model resolves the uses to it).
        target, index, start, stop, term, opname = fold
        n0 = out.node(fn.lineno)
        out.add(n0, "a", "py:Assign")
        out.add(n0, "py:target", literal(target))
        out.stmt = n0
        try:
            s = out.node(fn.lineno)
            out.add(s, "a", "math:Fold")
            out.add(s, "math:op", f"math:{opname}")
            out.add(s, "math:index", literal(index))
            out.add(s, "math:from", expr(out, start, index) if start is not None else _const(out, 0))
            out.add(s, "math:to", expr(out, stop, index))
            out.add(s, "math:term", expr(out, term, index))
            out.add(n0, "py:value", s)
        finally:
            out.stmt = None
        out.add(body, "py:statement", n0)
        out.add(n0, "py:index", literal(0))
        for i, rest in enumerate(stmts[2:], start=1):
            m = stmt(out, rest)
            out.add(body, "py:statement", m)
            out.add(m, "py:index", literal(i))
    elif gen is not None:
        index, start, stop, term, opname = gen
        ret = out.node(fn.lineno)
        out.add(ret, "a", "py:Return")
        out.stmt = ret
        try:
            s = out.node(fn.lineno)
            out.add(s, "a", "math:Fold")
            out.add(s, "math:op", f"math:{opname}")
            out.add(s, "math:index", literal(index))
            out.add(s, "math:from", expr(out, start, index) if start is not None else _const(out, 0))
            out.add(s, "math:to", expr(out, stop, index))
            out.add(s, "math:term", expr(out, term, index))
            out.add(ret, "py:value", s)
        finally:
            out.stmt = None
        out.add(body, "py:statement", ret)
        out.add(ret, "py:index", literal(0))
    elif cond is not None:
        test, then, other = cond
        ret = out.node(fn.lineno)
        out.add(ret, "a", "py:Return")
        out.stmt = ret
        try:
            n = out.node(fn.lineno)
            out.add(n, "a", "math:Cond")
            out.add(n, "math:cond", expr(out, test))
            out.add(n, "math:then", expr(out, then))
            out.add(n, "math:otherwise", expr(out, other))
            out.add(ret, "py:value", n)
        finally:
            out.stmt = None
        out.add(body, "py:statement", ret)
        out.add(ret, "py:index", literal(0))
    else:
        for i, s in enumerate(stmts):
            n = stmt(out, s)
            out.add(body, "py:statement", n)
            out.add(n, "py:index", literal(i))
    for callee in sorted(out.calls):
        out.add(iri, "py:calls", callee)  # a declaration-level fact: not scoped
    return out.text()


def find_class(tree: ast.Module, qualname: str):
    body, found = tree.body, None
    for part in qualname.split("."):
        found = next((n for n in body if isinstance(n, ast.ClassDef) and n.name == part), None)
        if found is None:
            return None
        body = found.body
    return found


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="pyast", description="One Python function as Turtle.")
    ap.add_argument("file")
    ap.add_argument("qualname", help="Class.method or function")
    ap.add_argument("--scope", required=True, help="the task's IRI: every body node gets py:scope <it>")
    ap.add_argument("--module", help="the module's dotted name (default: the file's stem)")
    ap.add_argument("--site", help="the call node this body is loaded for (an inlined helper): py:site <it>")
    a = ap.parse_args(argv)
    try:
        text = run(a.file, a.qualname, a.scope, a.module, a.site)
    except (OSError, SyntaxError, LookupError) as e:
        print(f"pyast: {e}", file=sys.stderr)
        return 1
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
