"""pycode: a `py:`/`math:` machine back to a Python function -- the printer.

    python -m loopingrules.tools.pycode '<machine Turtle>'

The inverse of `pyast` (code manipulation step 8; doc/notes/code_machine.md §3): a lowered function --
statements as steps (`py:Assign` / `py:Return`), values as `math:` expressions -- rendered back as
Python. It is a **normal form**, not the original bytes: a `for`-loop sum prints as a generator (and the
generator as a loop), the parentheses and spacing are the printer's, and comments and the exact form are
lost. So the round-trip is checked by **meaning** (`sympy_eq` / the examples), never byte for byte.

`render_expr` is the expression half too: it turns one `math:` node into a **formula string** -- the form
`sympy_eq` compares -- so the printer and the comparer share the same rendering.
"""

from __future__ import annotations

import sys

from rdflib import Graph, Literal, Namespace, RDF, URIRef

PY = Namespace("https://loopingrules.org/py#")
MATH = Namespace("https://loopingrules.org/math#")
# `from` is a keyword, and `term` / `index` collide with methods: name them explicitly.
M_FROM = URIRef(str(MATH) + "from")
M_TERM = URIRef(str(MATH) + "term")
M_INDEX = URIRef(str(MATH) + "index")
PY_INDEX = URIRef(str(PY) + "index")
_PREFIX = (f"@prefix py: <{PY}> .\n@prefix math: <{MATH}> .\n"
           f"@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n")

_ARITH = {"add": "+", "sub": "-", "mul": "*", "div": "/", "pow": "**"}
_CMP = {"lt": "<", "le": "<=", "gt": ">", "ge": ">=", "eq": "==", "ne": "!="}
_BUILDER = {"add": "sum", "max": "max", "min": "min", "mul": "prod"}
_IDENTITY = {"add": "0", "mul": "1"}


def _local(term) -> str:
    return str(term).rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def _literal(value) -> str:
    v = value.toPython() if hasattr(value, "toPython") else value
    return repr(v)


def is_fold(graph: Graph, node) -> bool:
    return node is not None and graph.value(node, M_TERM) is not None


def expr(graph: Graph, node) -> str:
    """One `math:` / `py:` node as a Python expression string (the formula `sympy_eq` compares)."""
    if node is None:
        return "?"
    if isinstance(node, Literal):
        return _literal(node)
    if (node, RDF.type, PY.Name) in graph:
        return str(graph.value(node, PY.id))
    if (node, RDF.type, PY.Attribute) in graph:
        return f"{expr(graph, graph.value(node, PY.value))}.{graph.value(node, PY.attr)}"
    if (node, RDF.type, PY.Call) in graph:
        func = graph.value(node, PY.func)
        args = sorted(graph.objects(node, PY.arg), key=lambda a: str(graph.value(a, PY_INDEX)))
        return f"{func}({', '.join(expr(graph, graph.value(a, PY.value)) for a in args)})"
    const = graph.value(node, MATH.const)
    if const is not None:
        return _literal(const)
    name = graph.value(node, MATH.name)                 # a math:Var (a named leaf)
    if name is not None:
        return str(name)
    cond = graph.value(node, MATH.cond)                 # a branch
    if cond is not None:
        return (f"({expr(graph, graph.value(node, MATH.then))} if {expr(graph, cond)} "
                f"else {expr(graph, graph.value(node, MATH.otherwise))})")
    if is_fold(graph, node):                            # a fold (a loop)
        return _fold(graph, node)
    op = graph.value(node, MATH.op)
    if op is not None:
        name = _local(op)
        if name == "neg":
            return f"(-{expr(graph, graph.value(node, MATH.arg))})"
        if name in _CMP:
            return (f"({expr(graph, graph.value(node, MATH.left))} {_CMP[name]} "
                    f"{expr(graph, graph.value(node, MATH.right))})")
        if name in _ARITH:
            return (f"({expr(graph, graph.value(node, MATH.left))} {_ARITH[name]} "
                    f"{expr(graph, graph.value(node, MATH.right))})")
    return "?"


def _fold(graph: Graph, node) -> str:
    """A fold as its generator form: `sum|max|min|prod(term for i in range(lo, hi))`."""
    op = _local(graph.value(node, MATH.op) or MATH.add)
    index = graph.value(node, M_INDEX)
    lo = graph.value(node, M_FROM)
    lo_s = "0" if lo is None else expr(graph, lo)
    return (f"{_BUILDER.get(op, 'sum')}({expr(graph, graph.value(node, M_TERM))} "
            f"for {index} in range({lo_s}, {expr(graph, graph.value(node, MATH.to))}))")


def _params(graph: Graph, fn) -> list:
    params = sorted(graph.objects(fn, PY.param), key=lambda p: int(graph.value(p, PY_INDEX)))
    return [str(graph.value(p, PY.name)) for p in params]


def render(graph: Graph, fn) -> str:
    """The function `fn` as Python source: `def name(params):` and its statements in order. A fold in an
    assignment prints as a `for` loop (so it lowers back), a fold in a return as its generator form."""
    name = str(graph.value(fn, PY.name))
    lines = [f"def {name}({', '.join(_params(graph, fn))}):"]
    body = next(graph.subjects(PY.function, fn), None)
    if body is None:
        return "\n".join(lines + ["    pass"]) + "\n"
    for st in sorted(graph.objects(body, PY.statement), key=lambda s: int(graph.value(s, PY_INDEX))):
        if (st, RDF.type, PY.Unsupported) in graph:
            lines.append(f"    # py:Unsupported {graph.value(st, PY.kind)}")
            continue
        target, value = graph.value(st, PY.target), graph.value(st, PY.value)
        if target is not None and is_fold(graph, value):
            op = _local(graph.value(value, MATH.op) or MATH.add)
            index = graph.value(value, M_INDEX)
            lo = graph.value(value, M_FROM)
            lo_s = "0" if lo is None else expr(graph, lo)
            lines.append(f"    {target} = {_IDENTITY.get(op, '0')}")
            lines.append(f"    for {index} in range({lo_s}, {expr(graph, graph.value(value, MATH.to))}):")
            lines.append(f"        {target} {'+=' if op == 'add' else '*='} "
                         f"{expr(graph, graph.value(value, M_TERM))}")
        elif target is not None:
            lines.append(f"    {target} = {expr(graph, value)}")
        else:
            lines.append(f"    return {expr(graph, value)}")
    return "\n".join(lines) + "\n"


def render_function(graph: Graph, fn) -> str:
    return render(graph, fn)


def find_function(graph: Graph):
    fns = sorted(set(graph.subjects(RDF.type, PY.Function)), key=str)
    return fns[0] if fns else None


def main(argv: list[str]) -> int:
    text = argv[1] if len(argv) > 1 else sys.stdin.read()
    graph = Graph()
    try:
        graph.parse(data=_PREFIX + text, format="turtle")
    except Exception as e:                       # a tool's bad input is its own to report
        print(f"# the machine does not parse as Turtle: {e}", file=sys.stderr)
        return 1
    fn = find_function(graph)
    if fn is None:
        print("# the machine names no py:Function", file=sys.stderr)
        return 1
    sys.stdout.write(render(graph, fn))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
