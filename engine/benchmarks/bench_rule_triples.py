"""bench_rule_triples -- `when / then` rules: code, evaluated by the judge machine in the sheet.

    engine/.venv/Scripts/python engine/benchmarks/bench_rule_triples.py --check

A rule is **code** (doc/notes/rule_triples.md) -- a **condition** (a pattern) and an **action** (a
bounded list of graph edits) -- written as triples instead of a SPARQL string. It is *evaluated by the
**judge machine***: the engine matches the condition **directly** (a nested-loop join, no query
rendered) and, for a `Judge`, puts the derived facts in the **derived layer** -- the same working, in
the same sheet, as the SPARQL judge it replaces. A judge is **add-only**; a **comparison** (`rl:op`) in
the condition filters the match, like a `FILTER`.

The first slice was the reader, the direct match, and the `add` / `remove` edits. This slice adds the
**comparison** and the rule as a **judge the engine runs** (a `when / then` `lr:Judge`, no query).

Falsifiers, in `--check`:
  F1  the condition does not read into data (its pattern, its read set, its F0 tier).
  F2  the direct match derives the wrong facts (a join; a comparison).
  F3  the engine does not derive the rule's facts into the view (the judge machine does no working).
  F4  a comparison does not filter (a false or incomparable operand still matches).
  F5  the check is vacuous (a rotated control still fires).
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Literal, Namespace  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from loopingrules import rules as R  # noqa: E402
from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402
from loopingrules.readsets import ALL  # noqa: E402

EX = Namespace("urn:ex:")
PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix ex: <urn:ex:> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n')

# A rule as data: "a cell that is on line L1 is in the line".
RULE = PFX + """
ex:inLine a rl:Rule ; rl:law rl:Judge ;
  rl:when ( [ rl:s rl:v:c ; rl:p rdf:type ; rl:o ex:Cell ]
            [ rl:s rl:v:c ; rl:p ex:onLine ; rl:o ex:L1 ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:c ; rl:p ex:inLine ; rl:o true ] ] ) .
"""
# The judge it replaces -- the same meaning, as a SPARQL string. The control runs this.
TWIN = "PREFIX ex: <urn:ex:> CONSTRUCT { ?c ex:inLine true } WHERE { ?c a ex:Cell . ?c ex:onLine ex:L1 }"
ROTATED = "PREFIX ex: <urn:ex:> CONSTRUCT { ?c ex:inLine true } WHERE { ?c a ex:Cell . ?c ex:onLine ex:L9 }"

SHEET = PFX + """
ex:c1 a ex:Cell ; ex:onLine ex:L1 .
ex:c2 a ex:Cell ; ex:onLine ex:L2 .
ex:c3 ex:onLine ex:L1 .
"""

# A rule with a **comparison** (the hub's `?s > ?b`): "a thing that spends more than its budget is over".
OVER = PFX + """
ex:over a rl:Rule ; rl:law rl:Judge ;
  rl:when ( [ rl:s rl:v:t ; rl:p ex:spend ; rl:o rl:v:s ]
            [ rl:s rl:v:t ; rl:p ex:budget ; rl:o rl:v:b ]
            [ rl:s rl:v:s ; rl:op rl:gt ; rl:o rl:v:b ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:t ; rl:p ex:over ; rl:o true ] ] ) .
"""
OVER_TWIN = ("PREFIX ex: <urn:ex:> CONSTRUCT { ?t ex:over true } "
             "WHERE { ?t ex:spend ?s ; ex:budget ?b . FILTER(?s > ?b) }")
SPEND = PFX + "ex:t1 ex:spend 20 ; ex:budget 10 . ex:t2 ex:spend 20 ; ex:budget 30 ."

# The same judge, written as a `when / then` `lr:Judge` the engine runs (no `lr:query`).
JUDGE_MODEL = PFX + """
ex:over a lr:Judge ; rdfs:label "over budget" ;
  rl:when ( [ rl:s rl:v:t ; rl:p ex:spend ; rl:o rl:v:s ]
            [ rl:s rl:v:t ; rl:p ex:budget ; rl:o rl:v:b ]
            [ rl:s rl:v:s ; rl:op rl:gt ; rl:o rl:v:b ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:t ; rl:p ex:over ; rl:o true ] ] ) .
"""
TWIN_MODEL = PFX + """
ex:over a lr:Judge ; rdfs:label "over budget" ;
  lr:query \"""" + OVER_TWIN + """\" .
"""


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


def _engine(root: Path, model: str) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    (root / "model.ttl").write_text(model, encoding="utf-8")
    (root / "sheet.ttl").write_text(SPEND, encoding="utf-8")
    return Engine(Project.load(root, persist=False))


def _short(t) -> str:
    return str(t).rsplit("#", 1)[-1].rsplit("/", 1)[-1].rsplit(":", 1)[-1]


def _triple(t) -> str:
    return f"{_short(t[0])} {_short(t[1])} {_short(t[2])}"


def run() -> bool:
    rule = R.load_rules(_graph(RULE))[0]
    sheet = _graph(SHEET)
    ok = True

    print("A rule is `when / then` code; the **judge machine** evaluates it in the sheet.\n")
    print("Part 0 -- the rule (doc/notes/rule_triples.md: 'when / then')\n")
    print("    ex:inLine a rl:Rule ; rl:law rl:Judge ;")
    print("      rl:when ( [ rl:s rl:v:c ; rl:p rdf:type ; rl:o ex:Cell ]")
    print("                [ rl:s rl:v:c ; rl:p ex:onLine ; rl:o ex:L1 ] ) ;")
    print("      rl:then ( [ rl:add [ rl:s rl:v:c ; rl:p ex:inLine ; rl:o true ] ] ) .\n")

    print("Part 1 -- the reader: a rule read into data\n")
    print(f"    law {rule.law};  condition {len(rule.when.triples)} triple patterns;  "
          f"action {len(rule.then)} edit(s)")
    print(f"    variables {sorted(_short(v) for v in rule.when.variables)};  "
          f"edits {[str(e).split(' ', 1)[0] for e in rule.then]}")
    print(f"    read set {sorted(_short(k[1]) if isinstance(k, tuple) else _short(k) for k in rule.when.reads)}"
          f";  bounded (D57): {ALL not in rule.when.reads};  tier {R.tier(rule)} [F1]\n")
    ok = ok and rule.law == "Judge" and R.tier(rule) == "F0" and ALL not in rule.when.reads

    print("Part 2 -- the direct match: a nested-loop join, no query rendered\n")
    print(f"    the sample: {_short(EX.c1)} and {_short(EX.c2)} are cells; only {_short(EX.c1)} "
          f"is on {_short(EX.L1)}")
    facts = R.derive(rule, sheet)
    for t in sorted(facts, key=str):
        print(f"    derived: {_triple(t)}")
    print()
    ok = ok and facts == {(EX.c1, EX.inLine, Literal(True))}

    print("Part 3 -- the behavioural control: the same facts as the SPARQL judge it replaces [F2]\n")
    via_twin = set(sheet.query(TWIN).graph)
    rotated = set(sheet.query(ROTATED).graph)
    print(f"    a rule as data == its SPARQL twin, on the sample: {facts == via_twin}  "
          f"({len(facts)} fact(s) each)")
    print(f"    rotated control (onLine ex:L9): {len(rotated)} fact(s) -- not vacuous: {rotated == set()}\n")
    ok = ok and facts == via_twin and rotated == set()

    print("Part 4 -- the comparison: a `FILTER` in the condition (`?s > ?b`) [F4]\n")
    over = R.load_rules(_graph(OVER))[0]
    print(f"    filter {[op for op, _l, _r in over.when.filters]};  it adds no read key "
          f"(the triples bind its variables)")
    got = R.derive(over, _graph(SPEND))
    twin = set(_graph(SPEND).query(OVER_TWIN).graph)
    print(f"    'spend > budget': derived {sorted(_triple(t) for t in got)};  == its SPARQL twin "
          f"FILTER: {got == twin}")
    incomparable = R.derive(over, _graph(PFX + 'ex:t1 ex:spend "lots" ; ex:budget 10 .'))
    print(f"    an incomparable operand matches nothing (like a FILTER): {incomparable == set()}\n")
    ok = ok and got == {(EX.t1, EX.over, Literal(True))} and got == twin and incomparable == set()

    print("Part 5 -- the rule as a judge the engine runs: the judge machine works in the sheet [F3]\n")
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        as_rule = _engine(root / "rule", JUDGE_MODEL)
        as_sparql = _engine(root / "sparql", TWIN_MODEL)
        j = next(x for x in as_rule.judges if str(x.iri).endswith("over"))
        print(f"    the judge: pattern {j.pattern is not None}, query {j.query!r}, "
              f"reads {sorted(_short(k) for k in j.reads)}, writes {sorted(_short(k) for k in j.writes)}")
        in_sheet = {(EX.t1, EX.over, Literal(True))} <= set(as_rule.view)
        same = set(as_rule.derived.graph) == set(as_sparql.derived.graph)
        print(f"    the derived fact is in the view: {in_sheet};  the same working as the SPARQL judge "
              f"it replaces: {same}")
        print(f"    -> the engine derives the rule's facts into the sheet, no query rendered [F3]: "
              f"{j.pattern is not None and j.query == '' and in_sheet and same}\n")
        ok = ok and j.pattern is not None and j.query == "" and in_sheet and same

    print("Part 6 -- the ledger\n")
    print("    a rule is `when / then` **code** written as triples; the **judge machine** evaluates it in")
    print("    the sheet -- a direct match, the derived layer, kept current by the read set -- so the")
    print("    working is the same as the SPARQL judge it replaces. A comparison stays in the condition;")
    print("    a computed value is a tool, not a rule. A judge is add-only; the shape edits and the")
    print("    *action* form are the next slices.\n")

    print("PASS: a rule is `when / then` code; the judge machine matches it directly (no SPARQL) and"
          if ok else "FAIL: the rule did not read, derive, compare, or run in the engine.")
    if ok:
        print("  works it in the sheet -- deriving exactly what the SPARQL judge it replaces derives,")
        print("  with a comparison filtering the match.")
    return ok


def check() -> int:
    print("bench_rule_triples -- a rule as code, evaluated by the judge machine (doc/notes/rule_triples.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
