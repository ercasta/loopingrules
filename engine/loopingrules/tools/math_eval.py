"""The math evaluator: a `math:` expression in, its value out -- as Turtle.

    python -m loopingrules.tools.math_eval < expression.ttl      # read Turtle, print Turtle
    python -m loopingrules.tools.math_eval '<e> math:op math:add ; math:left 2 ; math:right 3 .'

Reads a `math:` expression (Turtle: `math:op` / `math:const` / `math:left` / `math:right` / `math:arg`,
and a leaf's `math:value` where one is given) and prints `<expr> math:value <literal>` for **every**
node it can evaluate, bottom up. It is the **`math` pack's machine** (doc/notes/algorithm_tools.md §10):
a small computation, declared as a tool, and **pure** -- it reads nothing but its input and writes
nothing but stdout -- so a pack marks it `lr:pure` and a **search may run it** without a commit.

The vocabulary covers the three shapes a value can take, not just arithmetic:

- **arithmetic** -- `add sub mul div pow neg` over `math:const` and leaves;
- **a branch** -- `math:Cond` (`math:cond` / `math:then` / `math:otherwise`): a value or another;
- **a comparison** -- `lt le gt ge eq ne`, a boolean value;
- **a fold** -- `math:Fold`: combine `math:term` over `math:index` from `math:from` to `math:to`
  (half-open, like `range`) with the associative operator `math:op` -- `add` / `mul` / `max` / `min`.
  One idiom, several **algebras**: a sum, a product, a largest, a smallest. (`math:Sum`, the older
  name, is read as a fold with `add`.) A **named** leaf is a `math:Var` (`math:name "i"`), bound by
  the fold's index or by a caller's `env`.

This is the `math` vocabulary shared with the business definitions and the code lowering
([`code_manipulation.md`](../../../doc/notes/code_manipulation.md),
[`code_machine.md`](../../../doc/notes/code_machine.md)). A fold the evaluator cannot enumerate
(unbounded, or beyond `MAX_FOLD`) is left unevaluated -- the honest partial answer, not a wrong one.
"""

from __future__ import annotations

import operator
import sys

from rdflib import Graph, Literal, Namespace, URIRef

MATH = Namespace("https://loopingrules.org/math#")
OPS = {"add": operator.add, "sub": operator.sub, "mul": operator.mul,
       "div": operator.truediv, "pow": operator.pow}
CMP = {"lt": operator.lt, "le": operator.le, "gt": operator.gt, "ge": operator.ge,
       "eq": operator.eq, "ne": operator.ne}
MONOID = {"add": operator.add, "mul": operator.mul, "max": max, "min": min}
IDENTITY = {"add": 0, "mul": 1}          # max / min have no finite identity (acc starts at the first term)
MAX_FOLD = 100_000                       # a fold larger than this is left unevaluated (the honest skip)
# `from` is a Python keyword, and `term` / `index` collide with methods (`Namespace.term`, `str.index`),
# so these three predicates are named explicitly rather than by attribute access.
FROM = getattr(MATH, "from")
TERM = URIRef(str(MATH) + "term")
INDEX = URIRef(str(MATH) + "index")
PREFIX = f"@prefix math: <{MATH}> .\n@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n"


def _local(term) -> str:
    return str(term).rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def _number(value):
    try:
        return float(value.toPython())
    except (TypeError, ValueError, AttributeError):
        return None


def evaluate(graph: Graph, env: dict | None = None) -> dict:
    """The value of every evaluable `math:` node in `graph`: `{node: number}`. A `math:const` is
    itself; a `math:Var` is looked up in `env` by `math:name`; a node with a given `math:value` keeps
    it (a bound leaf); an `math:op` applies its op to its operands' values; a `math:Cond` picks a
    branch; a `math:Fold` combines its term over its index range. A node whose operands are unvalued,
    or a fold too large to enumerate, is skipped (the honest partial answer)."""
    env = {str(k): v for k, v in (env or {}).items()}

    def eval_node(node, cache: dict):
        if node is None:
            return None
        if isinstance(node, Literal):
            return _number(node)
        if node in cache:
            return cache[node]
        const = graph.value(node, MATH.const)
        if const is not None:
            cache[node] = _number(const)
            return cache[node]
        name = graph.value(node, MATH.name)                 # a math:Var (a named leaf)
        if name is not None:
            value = env.get(str(name))
            if value is not None:
                cache[node] = value
            return value
        given = graph.value(node, MATH.value)               # a leaf already carrying a value
        if given is not None:
            cache[node] = _number(given)
            return cache[node]
        cond = graph.value(node, MATH.cond)                 # a math:Cond (the branch)
        if cond is not None:
            which = eval_node(cond, cache)
            result = None
            if which is not None:
                result = eval_node(graph.value(node, MATH.then if which else MATH.otherwise), cache)
            if result is not None:
                cache[node] = result
            return result
        term = graph.value(node, TERM)                      # a math:Fold (the loop idiom)
        if term is not None:
            return fold(node, term, cache)
        op = graph.value(node, MATH.op)
        if op is None:
            return None
        name_of = _local(op)
        if name_of in CMP:
            a = eval_node(graph.value(node, MATH.left), cache)
            b = eval_node(graph.value(node, MATH.right), cache)
            result = CMP[name_of](a, b) if a is not None and b is not None else None
            if result is not None:
                cache[node] = result
            return result
        if name_of == "neg":
            a = eval_node(graph.value(node, MATH.arg), cache)
            result = -a if a is not None else None
            if result is not None:
                cache[node] = result
            return result
        fn = OPS.get(name_of)
        a = eval_node(graph.value(node, MATH.left), cache)
        b = eval_node(graph.value(node, MATH.right), cache)
        result = None
        if a is not None and b is not None and fn is not None:
            try:
                result = fn(a, b)
            except (ZeroDivisionError, OverflowError, ValueError):
                result = None
        if result is not None:
            cache[node] = result
        return result

    def fold(node, term, cache: dict):
        """Combine `term` over the half-open index range with the fold's monoid. The term is
        re-evaluated each pass (a fresh cache): it depends on the index, so a cached value would be
        the first pass's, not the k-th's. `math:Sum` (no `math:op`) is read as a fold with `add`."""
        name_of = _local(graph.value(node, MATH.op) or MATH.add)
        fn = MONOID.get(name_of)
        if fn is None:
            return None
        lo = eval_node(graph.value(node, FROM), cache)
        hi = eval_node(graph.value(node, MATH.to), cache)
        lo = 0 if lo is None else lo
        if hi is None:
            return None
        try:
            lo, hi = int(lo), int(hi)
        except (TypeError, ValueError):
            return None
        if hi - lo > MAX_FOLD:
            return None
        index = graph.value(node, INDEX)
        key = str(index) if index is not None else None
        saved = env.get(key) if key is not None else None
        acc = IDENTITY.get(name_of)
        try:
            for k in range(lo, hi):
                if key is not None:
                    env[key] = float(k)
                value = eval_node(term, {})
                if value is None:
                    return None
                acc = value if acc is None else fn(acc, value)
        finally:
            if key is not None:
                if saved is None:
                    env.pop(key, None)
                else:
                    env[key] = saved
        if acc is not None:
            cache[node] = acc
        return acc

    roots = (set(graph.subjects(MATH.op, None)) | set(graph.subjects(MATH.const, None))
             | set(graph.subjects(MATH.cond, None)) | set(graph.subjects(TERM, None)))
    values: dict = {}
    for node in sorted(roots, key=str):
        eval_node(node, values)
    return values


def as_turtle(values: dict) -> str:
    """The evaluated values as Turtle: `<node> math:value <literal>`."""
    lines = [PREFIX]
    for node, number in sorted(values.items(), key=lambda kv: str(kv[0])):
        if isinstance(number, bool):
            literal = Literal(number)
        elif float(number).is_integer():
            literal = Literal(int(number))
        else:
            literal = Literal(number)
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
