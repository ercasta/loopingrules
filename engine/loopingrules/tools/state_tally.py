"""The state tally: a state and its events in, how many applied and where in the cycle out -- as turtle.

    python -m loopingrules.tools.state_tally < state.ttl      # read Turtle, print Turtle
    python -m loopingrules.tools.state_tally '<s> a st:State ; st:of <g> ; st:counts tn:game ; ...'

Reads a `st:` **state** -- a place that holds one value over a run (`st:of` says what it is a state of,
`st:counts` names the predicate whose triples about that subject are its **events**, and `st:cycle`
lists the values it runs through) -- together with its events, and prints two facts per state:

    <state> st:count <n> .      # how many events have applied (the **aggregate**)
    <state> st:index <i> .      # where in the cycle that count sits: n mod the cycle's length

It is the `state` pack's machine (doc/notes/algorithm_tools.md section 10): a COUNT the rule language
cannot express (doc/notes/rule_triples.md section 5), declared as a tool and **pure** -- it reads
nothing but its input and writes nothing but stdout -- so a pack marks it `lr:pure` and a **search may
run it** without a commit.

The tool computes the **aggregate** and the **position**, nothing else: it does **not** say what the
value is. The `st:value` is the pack's own `when / then` rule, which joins the position to the cycle
(`state/current`). So the arithmetic is the tool's and the *reasoning* -- which value, from which
cycle -- stays visible in the rule (the rule/tool boundary, doc/notes/rule_triples.md section 5).
"""

from __future__ import annotations

import sys

from rdflib import Graph, Literal, Namespace, RDF

ST = Namespace("https://loopingrules.org/state#")
PREFIX = (f"@prefix st: <{ST}> .\n"
          "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n")


def tally(graph: Graph) -> dict:
    """Every state's `(count, index)` in `graph`: `count` is how many events (`?event <counts> <of>`)
    have applied, `index` is that count within the declared cycle (`count` modulo the number of
    `st:cycle` steps). A state with no `st:of` / `st:counts`, or an empty cycle, is skipped (the
    honest partial answer)."""
    out: dict = {}
    for state in sorted(set(graph.subjects(RDF.type, ST.State)), key=str):
        subject = graph.value(state, ST.of)
        predicate = graph.value(state, ST.counts)
        if subject is None or predicate is None:
            continue
        count = sum(1 for _ in graph.subjects(predicate, subject))
        length = sum(1 for _ in graph.objects(state, ST.cycle))
        # the **count** needs no cycle -- only the *position* does -- so a state with no cycle still has a
        # count (a plain counted collection), and `state:current` simply derives no value for it.
        out[state] = (count, count % length if length else None)
    return out


def as_turtle(values: dict) -> str:
    """The tally as Turtle: `<state> st:count <n>` and, when the state has a cycle, `; st:index <i>`."""
    lines = [PREFIX]
    for state, (count, index) in sorted(values.items(), key=lambda kv: str(kv[0])):
        line = f"<{state}> st:count {Literal(count).n3()}"
        if index is not None:
            line += f" ; st:index {Literal(index).n3()}"
        lines.append(line + " .")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    text = argv[1] if len(argv) > 1 else sys.stdin.read()
    graph = Graph()
    try:
        graph.parse(data=PREFIX + text, format="turtle")
    except Exception as e:                       # a tool's bad input is its own to report
        print(f"# the state does not parse as Turtle: {e}", file=sys.stderr)
        return 1
    sys.stdout.write(as_turtle(tally(graph)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
