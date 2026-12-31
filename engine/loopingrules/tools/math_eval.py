"""The math evaluator: a `math:` expression in, its value out -- as Turtle.

    python -m loopingrules.tools.math_eval < expression.ttl      # read Turtle, print Turtle
    python -m loopingrules.tools.math_eval '<e> math:op math:add ; math:left 2 ; math:right 3 .'

Reads a `math:` expression (Turtle: `math:op` / `math:const` / `math:left` / `math:right` / `math:arg`,
and a leaf's `math:value` where one is given) and prints `<expr> math:value <literal>` for **every**
node it can evaluate, bottom up. It is the **`math` pack's machine** (doc/notes/algorithm_tools.md §10):
a small computation, declared as a tool, and **pure** -- it reads nothing but its input and writes
nothing but stdout -- so a pack marks it `lr:pure` and a **search may run it** without a commit.

The `math:` vocabulary is the one shared with the business definitions ([`code_manipulation.md`]):
`add sub mul div pow neg`, `math:const`, `math:left` / `math:right` / `math:arg`.
"""

from __future__ import annotations

import operator
import sys

from rdflib import Graph, Literal, Namespace

MATH = Namespace("https://loopingrules.org/math#")
OPS = {"add": operator.add, "sub": operator.sub, "mul": operator.mul,
       "div": operator.truediv, "pow": operator.pow}
PREFIX = f"@prefix math: <{MATH}> .\n@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n"


def _local(term) -> str:
    return str(term).rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def _number(value):
    try:
        return float(value.toPython())
    except (TypeError, ValueError, AttributeError):
        return None


def evaluate(graph: Graph) -> dict:
    """The value of every evaluable `math:` node in `graph`: `{node: number}`. A `math:const` is
    itself; a node with a given `math:value` keeps it (a bound leaf); an `math:op` applies its op to
    its operands' values. A node whose operands are unvalued is skipped (the honest partial answer)."""
    values: dict = {}

    def value_of(node):
        if node is None:
            return None
        if isinstance(node, Literal):
            return _number(node)
        if node in values:
            return values[node]
        const = graph.value(node, MATH.const)
        if const is not None:
            values[node] = _number(const)
            return values[node]
        given = graph.value(node, MATH.value)          # a leaf already carrying a value
        if given is not None:
            values[node] = _number(given)
            return values[node]
        op = graph.value(node, MATH.op)
        if op is None:
            return None
        name = _local(op)
        if name == "neg":
            a = value_of(graph.value(node, MATH.arg))
            result = -a if a is not None else None
        else:
            a = value_of(graph.value(node, MATH.left))
            b = value_of(graph.value(node, MATH.right))
            fn = OPS.get(name)
            result = None
            if a is not None and b is not None and fn is not None:
                try:
                    result = fn(a, b)
                except (ZeroDivisionError, OverflowError, ValueError):
                    result = None
        if result is not None:
            values[node] = result
        return result

    nodes = set(graph.subjects(MATH.op, None)) | set(graph.subjects(MATH.const, None))
    for node in sorted(nodes, key=str):
        value_of(node)
    return values


def as_turtle(values: dict) -> str:
    """The evaluated values as Turtle: `<node> math:value <literal>`."""
    lines = [PREFIX]
    for node, number in sorted(values.items(), key=lambda kv: str(kv[0])):
        literal = Literal(int(number)) if float(number).is_integer() else Literal(number)
        lines.append(f"<{node}> math:value {literal.n3()} .")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    text = argv[1] if len(argv) > 1 else sys.stdin.read()
    graph = Graph()
    try:
        graph.parse(data=PREFIX + text, format="turtle")
    except Exception as e:                       # a tool's bad input is its own to report
        print(f"# the expression does not parse as Turtle: {e}", file=sys.stderr)
        return 1
    sys.stdout.write(as_turtle(evaluate(graph)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
