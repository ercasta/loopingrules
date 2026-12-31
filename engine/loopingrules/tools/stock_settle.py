"""The stock-flow settle: a stock and its flows in, the level out -- as Turtle.

    python -m loopingrules.tools.stock_settle < stock.ttl      # read Turtle, print Turtle
    python -m loopingrules.tools.stock_settle '<s> a sf:Stock ; sf:initial 100 ; ...'

Reads a `sf:` **stock** -- a quantity that accumulates over a run (`sf:initial` is what it starts at) --
together with its **flows** (a flow `sf:into` a stock, `sf:from` another where it conserves, a signed
`sf:rate`, and optionally a `sf:gate` that only lets it through when it is `sf:open`), and prints:

    <stock> sf:level <n> .     # initial + every flow into it - every flow out of it

It is the `stock-flow` pack's machine (doc/notes/algorithm_tools.md section 10): a **SUM** the rule
language cannot express (doc/notes/rule_triples.md section 5) -- exactly what a `COUNT` is to the `state`
pack -- declared as a tool and **pure**, so a pack marks it `lr:pure` and a search may run it.

The tool computes the **arithmetic** and nothing else: it never decides *which* flows apply beyond the
default (an unconditional flow applies; a gated flow applies only when the rule has opened it). *Which*
flows are on is the **reasoning**, and it stays the pack's `when / then` rule (`stockflow:opens`).
"""

from __future__ import annotations

import sys

from rdflib import Graph, Literal, Namespace, RDF

SF = Namespace("https://loopingrules.org/stockflow#")
PREFIX = (f"@prefix sf: <{SF}> .\n"
          "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n")


def _number(value):
    try:
        return float(value.toPython())
    except (TypeError, AttributeError, ValueError):
        return None


def settle(graph: Graph) -> dict:
    """Every stock's level in `graph`: its `sf:initial` plus every **applying** flow's `sf:rate` into it,
    minus every applying flow's rate out of it (a flow `sf:from` a stock drains it). A flow applies when
    it has **no gate**, or when the rule has made it `sf:open true`. A stock with no `sf:initial` starts
    at 0. A non-numeric rate is skipped (the honest partial answer)."""
    levels: dict = {}
    for stock in sorted(set(graph.subjects(RDF.type, SF.Stock)), key=str):
        start = _number(graph.value(stock, SF.initial))
        levels[stock] = 0.0 if start is None else start
    for flow in sorted(set(graph.subjects(SF.into, None)) | set(graph.subjects(SF["from"], None)),
                       key=str):
        gate = graph.value(flow, SF.gate)
        if gate is not None and graph.value(flow, SF.open) != Literal(True):
            continue                                  # gated, and the rule has not opened it
        rate = _number(graph.value(flow, SF.rate))
        if rate is None:
            continue
        target = graph.value(flow, SF.into)
        source = graph.value(flow, SF["from"])
        if target in levels:
            levels[target] += rate
        if source in levels:
            levels[source] -= rate
    return {stock: level for stock, level in levels.items() if level is not None}


def as_turtle(levels: dict) -> str:
    """The levels as Turtle: `<stock> sf:level <n>`."""
    lines = [PREFIX]
    for stock, level in sorted(levels.items(), key=lambda kv: str(kv[0])):
        literal = Literal(int(level)) if float(level).is_integer() else Literal(level)
        lines.append(f"<{stock}> sf:level {literal.n3()} .")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    text = argv[1] if len(argv) > 1 else sys.stdin.read()
    graph = Graph()
    try:
        graph.parse(data=PREFIX + text, format="turtle")
    except Exception as e:                            # a tool's bad input is its own to report
        print(f"# the stock does not parse as Turtle: {e}", file=sys.stderr)
        return 1
    sys.stdout.write(as_turtle(settle(graph)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
