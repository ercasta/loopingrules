"""bench_rule_triples -- a rule as `when / then` data, matched directly (doc/notes/rule_triples.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_rule_triples.py --check

The first slice of "rules as triples". A rule is a **condition** (a pattern: triple patterns joined by
shared variables, the variables `rl:v:*` IRIs) and an **action** (a bounded list of graph edits). The
engine **matches** the condition directly -- a nested-loop join, no query is rendered -- and applies the
`add` edits. This probe shows the mechanism end to end:

  - the reader (a rule read into data: its law, its pattern, its edits);
  - the direct match and the derived facts, with the D57 read set and the F0 tier (by construction);
  - the **behavioural control**: the same facts as the SPARQL judge it replaces, on the same sample --
    and a **rotated** control, so the check is not vacuous.

The shape edits (`swap` / `collapse` / `interpose`) are read but **not applied** yet; a computed value
(a `COUNT`) is a **tool**, not a rule (doc/notes/rule_triples.md section 5).
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from rdflib import Graph, Literal, Namespace  # noqa: E402

from loopingrules import rules as R  # noqa: E402
from loopingrules.readsets import ALL  # noqa: E402

EX = Namespace("urn:ex:")
PFX = ('@prefix rl: <https://loopingrules.org/rl#> . @prefix ex: <urn:ex:> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n')

# A rule as data: "a cell that is on line L1 is in the line".
RULE = PFX + """
ex:inLine a rl:Rule ; rl:law rl:Judge ;
  rl:when ( [ rl:s rl:v:c ; rl:p rdf:type ; rl:o ex:Cell ]
            [ rl:s rl:v:c ; rl:p ex:onLine ; rl:o ex:L1 ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:c ; rl:p ex:inLine ; rl:o true ] ] ) .
"""

# The judge it replaces -- the same meaning, written as a SPARQL string. The control runs this.
TWIN = "PREFIX ex: <urn:ex:> CONSTRUCT { ?c ex:inLine true } WHERE { ?c a ex:Cell . ?c ex:onLine ex:L1 }"
ROTATED = "PREFIX ex: <urn:ex:> CONSTRUCT { ?c ex:inLine true } WHERE { ?c a ex:Cell . ?c ex:onLine ex:L9 }"

SHEET = PFX + """
ex:c1 a ex:Cell ; ex:onLine ex:L1 .
ex:c2 a ex:Cell ; ex:onLine ex:L2 .
ex:c3 ex:onLine ex:L1 .
"""


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


def _short(t) -> str:
    return str(t).rsplit("#", 1)[-1].rsplit("/", 1)[-1].rsplit(":", 1)[-1]


def _triple(t) -> str:
    return f"{_short(t[0])} {_short(t[1])} {_short(t[2])}"


def run() -> bool:
    rule = R.load_rules(_graph(RULE))[0]
    sheet = _graph(SHEET)

    print("A rule as data: a condition (a pattern) and an action (edits). No SPARQL string.\n")
    print("Part 0 -- the rule (doc/notes/rule_triples.md: 'when / then')\n")
    print("    ex:inLine a rl:Rule ; rl:law rl:Judge ;")
    print("      rl:when ( [ rl:s rl:v:c ; rl:p rdf:type ; rl:o ex:Cell ]")
    print("                [ rl:s rl:v:c ; rl:p ex:onLine ; rl:o ex:L1 ] ) ;")
    print("      rl:then ( [ rl:add [ rl:s rl:v:c ; rl:p ex:inLine ; rl:o true ] ] ) .\n")

    print("Part 1 -- the reader: a rule read into data\n")
    print(f"    law {rule.law};  condition {len(rule.when.triples)} triple patterns;  "
          f"action {len(rule.then)} edit(s)")
    print(f"    variables {sorted(_short(v) for v in rule.when.variables)};  "
          f"edits {[str(e).split(' ', 1)[0] for e in rule.then]}\n")

    print("Part 2 -- the direct match: a nested-loop join, no query rendered\n")
    print(f"    the sample: {_short(EX.c1)} and {_short(EX.c2)} are cells; only {_short(EX.c1)} "
          f"is on {_short(EX.L1)}")
    facts = R.derive(rule, sheet)
    for t in sorted(facts, key=str):
        print(f"    derived: {_triple(t)}")
    bounded = ALL not in rule.when.reads
    print(f"    read set {sorted(_short(k[1]) if isinstance(k, tuple) else _short(k) for k in rule.when.reads)}"
          f";  bounded (D57): {bounded};  tier: {R.tier(rule)} (by construction)\n")

    print("Part 3 -- the behavioural control: the same facts as the SPARQL judge it replaces\n")
    via_twin = set(sheet.query(TWIN).graph)
    same = facts == via_twin
    print(f"    a rule as data == its SPARQL twin, on the sample: {same}  "
          f"({len(facts)} fact(s) each)")
    rotated = set(sheet.query(ROTATED).graph)
    print(f"    rotated control (onLine ex:L9): {len(rotated)} fact(s) -- the check is not vacuous: "
          f"{rotated == set()}\n")

    print("Part 4 -- the ledger\n")
    print("    a rule is data (a pattern of triples + a list of edits); the engine matches it directly")
    print("    and applies the edits -- no CONSTRUCT is rendered, no query runs. F0 by construction, so")
    print(f"    the read set is bounded. The shape edits (swap / collapse / interpose) are read but not")
    print("    applied yet; a computed value is a tool, not a rule.\n")

    ok = (rule.law == "Judge" and len(rule.then) == 1
          and facts == {(EX.c1, EX.inLine, Literal(True))}
          and same and rotated == set() and bounded and R.tier(rule) == "F0")
    print("PASS: a rule is `when / then` data; the engine matches the condition directly (no SPARQL) and"
          if ok else "FAIL: the rule did not read, derive, stay bounded, or match its twin.")
    print("  applies its edits, deriving exactly what the SPARQL judge it replaces derives.")
    return ok


def check() -> int:
    print("bench_rule_triples -- a rule as data, matched directly (doc/notes/rule_triples.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
