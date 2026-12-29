"""bench_fragments -- the SPARQL tier of every rule (doc/notes/rule_ir.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_fragments.py --check

SPARQL is the engine's **notation for a rule**, not its semantics. A rule's **tier** says how far it
strays from a plain conjunctive rule -- the fragment that *composes* -- so that anything needing a
composition (the translation compile, `translations.md` §9) can **require** a tier and refuse the
rest. This probe does two things:

  - **Part 1, the classifier** -- hand-labelled queries, one per tier, so the classifier is checked.
  - **Part 2, the assessment** -- every rule in the shipped examples, classified, so we can *see*
    which tier the assistant is writing in (a report, not a gate).

The `.ttl` is read **directly** (rdflib, no engine API), so a pack port cannot break it.
"""

from __future__ import annotations

import sys
from pathlib import Path

from rdflib import Graph

from loopingrules import fragments

ROOT = Path(__file__).resolve().parents[2]
EX = ROOT / "examples"
BOOT = ROOT / "bootstrap"

PREFIXES = ("PREFIX ex: <https://example.org/#> "
            "PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> ")

# One hand-labelled query per tier (doc/notes/rule_ir.md §3--§4).
CASES = [
    ("conjunctive", "SELECT * WHERE { ?x a ex:A . ?x ex:p ?y . FILTER(?y > 3) }", "F0"),
    ("a join with BIND", "SELECT * WHERE { ?x a ex:A BIND(?x + 1 AS ?y) }", "F0"),
    ("union", "SELECT * WHERE { { ?x a ex:A } UNION { ?x a ex:B } }", "F1"),
    ("positive exists", "SELECT * WHERE { ?x a ex:A . FILTER EXISTS { ?x ex:p ?y } }", "F1"),
    ("finite path", "SELECT * WHERE { ?x ex:p/ex:q ?y }", "F1"),
    ("not exists", "SELECT * WHERE { ?x a ex:A . FILTER NOT EXISTS { ?x ex:p ?y } }", "F2"),
    ("minus", "SELECT * WHERE { ?x a ex:A MINUS { ?x ex:p ?y } }", "F2"),
    ("count", "SELECT (COUNT(?x) AS ?n) WHERE { ?x a ex:A }", "F3"),
    ("optional", "SELECT * WHERE { ?x a ex:A OPTIONAL { ?x ex:p ?y } }", "F4"),
    ("subquery", "SELECT * WHERE { { SELECT ?x WHERE { ?x a ex:A } } }", "F4"),
    ("open path", "SELECT * WHERE { ?x ex:p+ ?y }", "F4"),
    ("limit", "SELECT * WHERE { ?x a ex:A } LIMIT 5", "F4"),
]

_TIERS = (fragments.F0, fragments.F1, fragments.F2, fragments.F3, fragments.F4)


def _files(*dirs: Path) -> list:
    out = []
    for d in dirs:
        if d.exists():
            out += [f for f in d.rglob("*.ttl") if "__pycache__" not in f.parts]
    return sorted(out)


def run() -> bool:
    print("Part 1 -- the classifier, hand-labelled one query per tier\n")
    ok = True
    for name, query, want in CASES:
        got = fragments.tier_of_query(PREFIXES + query)
        hit = got == want
        ok = ok and hit
        print(f"    {'ok ' if hit else 'XX '}{name:<18} -> {got:<3} (want {want})")

    print("\nPart 2 -- the assessment: every rule in the shipped examples, by tier\n")
    g = Graph()
    for f in _files(EX, BOOT):
        try:
            g.parse(f)
        except Exception as e:  # a pack port in progress: skip, don't break the probe
            print(f"    SKIP {f.name}: {e}")
    rules = fragments.classify(g)
    hist: dict = {}
    unknown = []
    for r in rules:
        hist[(r["kind"], r["tier"])] = hist.get((r["kind"], r["tier"]), 0) + 1
        if r["tier"] == "?":
            unknown.append(r)

    kinds = sorted({r["kind"] for r in rules})
    header = "    " + "kind".ljust(18) + " " + " ".join(t.ljust(4) for t in _TIERS) + "  total"
    print(header)
    for kind in kinds:
        row = [str(hist.get((kind, t), 0)) for t in _TIERS]
        total = sum(int(x) for x in row)
        print("    " + kind.ljust(18) + " " + " ".join(x.ljust(4) for x in row) + f"  {total}")
    print(f"\n    {len(rules)} rules across {len(_files(EX, BOOT))} files; "
          f"composable (F0--F2) {sum(hist.get((k, t), 0) for k in kinds for t in fragments.COMPOSABLE)}")
    if unknown:
        print(f"    unclassified: {', '.join(r['name'] for r in unknown)}")

    noncomp = [r for r in rules if r["kind"] == "translation" and not fragments.composes(r["tier"])]
    named = ", ".join(f"{r['name']} ({r['tier']})" for r in noncomp)
    print(f"\n    translations that cannot compose: {named or 'none'}")
    noncomp_all = [r for r in rules if not fragments.composes(r["tier"])]
    listed = ", ".join(f"{r['kind']} {r['name']} ({r['tier']})" for r in noncomp_all)
    print(f"    rules that cannot compose: {listed or 'none'}")

    ok = ok and not unknown and not noncomp
    print("\nPASS: the classifier is right on every tier, every shipped rule is classified, and no\n"
          "  translation is outside the composable fragment (doc/notes/rule_ir.md)."
          if ok else "FAIL: a misclassified query, an unclassified rule, or a non-composable translation.")
    return ok


def check() -> int:
    print("bench_fragments -- the SPARQL tier of every rule (doc/notes/rule_ir.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
