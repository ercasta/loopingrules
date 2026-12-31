"""The time span: periods in, their lengths and the covered time out -- as Turtle.

    python -m loopingrules.tools.time_span < time.ttl      # read Turtle, print Turtle
    python -m loopingrules.tools.time_span '<p> a tm:Period ; tm:from 1 ; tm:to 4 . ...'

Reads a `tm:` model -- **periods** (anything with `tm:from` / `tm:to`, a span on the line) and
**timelines** (`?timeline a tm:Timeline ; tm:period ?p`, a set of periods whose coverage is asked) -- and
prints, for every period, its **length** (`tm:length`, `to - from`), and for every timeline its
**covered** time (`tm:covered`, the length of the **union** of its periods, overlapping periods merged
so time covered twice is counted once):

    <p> tm:length 3 .
    <t> tm:covered 5 .

It is the `time` pack's machine (doc/notes/algorithm_tools.md section 10): a **union of periods** -- the
arithmetic and the merge the rule language cannot express (doc/notes/rule_triples.md section 5) -- so it
is a tool, and **pure**: its only effect is the triples it writes, so a search may run it and roll it
back. A period with a non-numeric or reversed bound (`to < from`) is skipped -- the honest partial
answer, never a wrong number; a timeline with no usable period has no covered time.
"""

from __future__ import annotations

import sys

from rdflib import Graph, Literal, Namespace, RDF

TM = Namespace("https://loopingrules.org/time#")
FROM = TM["from"]
PREFIX = (f"@prefix tm: <{TM}> .\n"
          "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n")


def _number(value):
    try:
        return float(value.toPython())
    except (TypeError, AttributeError, ValueError):
        return None


def periods(graph: Graph) -> dict:
    """`{period: (from, to)}` for every period with two numeric bounds and `to >= from` (a reversed or
    half-typed span is dropped). A period is anything carrying `tm:from`."""
    out = {}
    for p in sorted(set(graph.subjects(FROM, None)), key=str):
        f = _number(graph.value(p, FROM))
        t = _number(graph.value(p, TM.to))
        if f is not None and t is not None and t >= f:
            out[p] = (f, t)
    return out


def _union_length(intervals) -> float:
    """The length of the union of `intervals` -- sorted and merged, so an overlap is counted once."""
    total, lo, hi = 0.0, None, None
    for f, t in sorted(intervals):
        if lo is None:
            lo, hi = f, t
        elif f <= hi:
            hi = max(hi, t)
        else:
            total += hi - lo
            lo, hi = f, t
    return total + (hi - lo) if lo is not None else 0.0


def spans(graph: Graph) -> tuple:
    """`({period: length}, {timeline: covered})` in `graph`. The length is arithmetic; the covered time
    is the union of a timeline's periods."""
    known = periods(graph)
    lengths = {p: t - f for p, (f, t) in known.items()}
    covered = {}
    for timeline in sorted(set(graph.subjects(RDF.type, TM.Timeline)), key=str):
        spans_of = [known[p] for p in graph.objects(timeline, TM.period) if p in known]
        if spans_of:
            covered[timeline] = _union_length(spans_of)
    return lengths, covered


def as_turtle(lengths: dict, covered: dict) -> str:
    """The spans as Turtle: each period's length, each timeline's covered time."""
    lines = [PREFIX]

    def num(v):
        return Literal(int(v)) if float(v).is_integer() else Literal(v)

    for p in sorted(lengths, key=str):
        lines.append(f"<{p}> tm:length {num(lengths[p]).n3()} .")
    for t in sorted(covered, key=str):
        lines.append(f"<{t}> tm:covered {num(covered[t]).n3()} .")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    text = argv[1] if len(argv) > 1 else sys.stdin.read()
    graph = Graph()
    try:
        graph.parse(data=PREFIX + text, format="turtle")
    except Exception as e:                              # a tool's bad input is its own to report
        print(f"# the time model does not parse as Turtle: {e}", file=sys.stderr)
        return 1
    sys.stdout.write(as_turtle(*spans(graph)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
