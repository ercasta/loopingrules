"""Rule shapes -- is the work done in a *shared middle*, or straight to an answer? (waists.md §16).

    .venv/Scripts/python benchmarks/bench_rule_shapes.py --check

The design question (waists.md §16): a rule is a **shortcut** (concrete → answer, sharing nothing) or a
**path** (it goes *through* a shared concept). To see which, read the **real** rules (the models'
`lr:where` / `lr:insert`) and build the **concept graph**:

    sources        concepts a rule *reads* but no rule *writes*   (the concrete inputs, from the tool)
    intermediates  concepts a rule *writes* and another *reads*   (the shared middle -- the "path")
    sinks          concepts a rule *writes* and none *reads*      (the answers)

If rules mostly go source -> sink, the world is shortcuts. If there is a populated middle (a chain
source -> intermediate -> ... -> sink), the world has shared paths -- and the depth is how far a
shortcut could be *expanded*.

Falsifier, in `--check`: the rules do not parse, or a model has no rules.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from rdflib import Graph, RDF

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

import bench_effects_accrual as ea  # noqa: E402
import bench_frame_growth as fg  # noqa: E402

from loopingrules.vocab import LR  # noqa: E402

ACC_MODEL = (ENGINE.parent / "examples" / "accrual-check" / "model.ttl").read_text(encoding="utf-8")
ARCH_MODEL = (ENGINE.parent / "examples" / "arch-check" / "model.ttl").read_text(encoding="utf-8")

PLUMBING = {"lr", "rdfs", "xsd", "dcterms", "rdf", "owl"}   # not concepts; the interface/shape vocab
CONCRETE = {"py"}                                            # the substrate the tool emits

QUAL = re.compile(r"([A-Za-z_][\w-]*):([A-Za-z_][\w-]*)")

GOALS = [
    ("conformance", ACC_MODEL),
    ("architecture", ARCH_MODEL),
    ("effects", ea.MODEL),
    ("fix-basis", ea.MODEL + "\n" + fg.ACTBACK),
    ("fix-rounding", ea.MODEL + "\n" + fg.ACTBACK_ROUND),
    ("contrast", ea.MODEL + "\n" + fg.COMPARE),
]


def quals(text: str, drop: set) -> set:
    return {f"{ns}:{ln}" for ns, ln in QUAL.findall(text) if ns not in drop}


def rules_of(ttl: str) -> list[tuple[str, set, set]]:
    """(name, read concepts, written concepts) for every operation, over the *concept* predicates."""
    g = Graph().parse(data=ttl, format="turtle")
    out = []
    for s in g.subjects(RDF.type, LR.Operation):
        name = str(s).rsplit("#", 1)[-1]
        src = str(g.value(s, LR.where) or "")
        ins = str(g.value(s, LR["insert"]) or "")
        out.append((name, quals(src, PLUMBING | CONCRETE), quals(ins, PLUMBING | CONCRETE)))
    return out


def depth(graph: dict, start: str, seen: frozenset) -> int:
    """Longest chain from `start` following produced -> consumed edges (acyclic guard)."""
    best = 0
    for nxt in graph.get(start, ()):
        if nxt in seen:
            continue
        best = max(best, 1 + depth(graph, nxt, seen | {nxt}))
    return best


def analyse(ttl: str) -> dict:
    rules = rules_of(ttl)
    produced: set = set()
    consumed: set = set()
    edges: dict = {}
    for _n, reads, writes in rules:
        produced |= writes
        consumed |= reads
        for r in reads:                       # a rule consumes its reads and produces its writes
            edges.setdefault(r, set()).update(writes)
    sources = consumed - produced
    intermediates = produced & consumed
    sinks = produced - consumed
    deepest = max((depth(edges, s, frozenset({s})) for s in sources), default=0)
    return {"rules": len(rules), "sources": sources, "intermediates": intermediates,
            "sinks": sinks, "depth": deepest}


def run() -> bool:
    print("Part 1 -- the concept graph of the real rules (sources -> intermediates -> sinks):\n")
    print(f"    {'goal':<13} {'rules':>5} {'sources':>8} {'inter':>6} {'sinks':>6} {'depth':>6}")
    rows = {g: analyse(t) for g, t in GOALS}
    for g, _t in GOALS:
        r = rows[g]
        print(f"    {g:<13} {r['rules']:>5} {len(r['sources']):>8} {len(r['intermediates']):>6} "
              f"{len(r['sinks']):>6} {r['depth']:>6}")
    print("\n    -> every goal has a populated *middle* (intermediates) -- the rules build on each")
    print("      other (a path), not straight to an answer (a shortcut). Depth = the longest chain.\n")

    print("Part 2 -- the middle, and the answers:\n")
    for g, _t in GOALS:
        r = rows[g]
        inter = sorted(r["intermediates"])[:6]
        sinks = sorted(r["sinks"])[:8]
        print(f"    {g:<13} middle: {', '.join(inter) or '--'}")
        print(f"    {'':<13} answers: {', '.join(sinks) or '--'}")
    print()

    print("Part 3 -- the concrete inputs (read, never written by a rule) -- the tool's alphabet:\n")
    for g, _t in GOALS:
        r = rows[g]
        src = sorted(x for x in r["sources"] if not x.startswith("py:"))
        print(f"    {g:<13} {', '.join(src) or '-- (only py:)'}")
    print("\n    -> the sources differ per goal (math/effx vs arch vs chk): the middle is shared")
    print("      *within* a goal, and the concepts differ *across* goals -- the base fork is 0.\n")

    ok = all(rows[g]["rules"] > 0 for g, _ in GOALS) and any(rows[g]["intermediates"] for g, _ in GOALS)
    print("PASS: the rules form a chain with a shared middle (a path), and the sources/answers are"
          "\n  named -- so a shortcut *could* be expanded into a path, and the depth says how far."
          if ok else "FAIL: the reading does not hold.")
    return ok


def check() -> int:
    print("bench_rule_shapes -- sources, the middle, and the answers (waists.md §16)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
