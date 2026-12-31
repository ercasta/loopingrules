"""bench_stock_flow -- the `stock-flow` pack: a quantity that accumulates, and the sum it needs.

    engine/.venv/Scripts/python engine/benchmarks/bench_stock_flow.py --check

The **second core machine** of the tower (doc/notes/waists.md), and the sibling of `state`
([`state.md`](../../doc/notes/state.md)): a state holds *one value* and **counts** its events; a stock
holds a *quantity* and **sums** its flows. Same machine shape (a vocabulary + a `when / then` rule + a
pure tool), a different algebra -- a `COUNT` and a `SUM`.

  - a pure **tool** (`sf:settle`) for the **aggregate**: initial + the open flows' rates. A `SUM` is what
    a composable rule cannot express (doc/notes/rule_triples.md section 5), so it is a tool -- and
    `lr:pure`, so a search may run it and roll it back;
  - a `when / then` **rule** (`sf:opens`) for the **reasoning**: a gated flow whose gate holds is open.
    The arithmetic is the tool's and the *selection* stays visible in the rule -- the rule/tool boundary.

It **provides the places** (`sf:Stock`, `sf:Flow`, `sf:level`, `sf:open`) and requires nothing; a domain
supplies its stocks, flows and gates as data, so it composes by place-sharing. The bar is that it is the
**same sum** as a `math:Fold` (add): the two machines agree, with the `math` machine unchanged.

Falsifiers, in `--check`:
  F1  the pack's tool is not read as a declared, **pure** tool, or the vocabulary is not provided.
  F2  the tool does not sum the flows into the level (the level is wrong).
  F3  the rule does not gate: a flow whose gate is off still counts.
  F4  the tool does not conserve: a flow out of a stock does not drain it.
  F5  the stock-flow is not the same sum as a `math:Fold` (add) over the same terms.
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, URIRef  # noqa: E402

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules.engine import Engine  # noqa: E402
from loopingrules.package import declared, manifests  # noqa: E402
from loopingrules.project import Project  # noqa: E402
from loopingrules.tools import math_eval, stock_settle  # noqa: E402
from loopingrules.vocab import LR  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
STOCKFLOW = EXAMPLES / "stock-flow"

SF = Namespace("https://loopingrules.org/stockflow#")
EX = Namespace("urn:ex:")
M = Namespace("https://loopingrules.org/math#")

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix sf: <https://loopingrules.org/stockflow#> . '
       '@prefix math: <https://loopingrules.org/math#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix ex: <urn:ex:> .\n')

SHEET = PFX + """
ex:tank a sf:Stock ; sf:initial 100 ; sf:flow ex:in , ex:out , ex:back .
ex:in   a sf:Flow ; sf:into ex:tank ; sf:rate 30 ; sf:gate ex:valve .
ex:out  a sf:Flow ; sf:into ex:tank ; sf:rate -10 .
ex:back a sf:Flow ; sf:into ex:other ; sf:from ex:tank ; sf:rate 5 .
ex:other a sf:Stock ; sf:initial 0 .
ex:valve sf:on true .
"""

# A `math:Fold` over 0, 3, 6, 9 -- the *same* sum a stock-flow computes on the same terms.
FOLD = PFX + """
ex:total a math:Fold ; math:op math:add ; math:index "i" ; math:from 0 ; math:to 4 ;
  math:term [ math:op math:mul ; math:left [ a math:Var ; math:name "i" ] ; math:right 3 ] .
"""
STOCK_SAME = PFX + "".join(
    f"ex:f{i} a sf:Flow ; sf:into ex:acc ; sf:rate {3 * i} .\n" for i in range(4)) + """
ex:acc a sf:Stock ; sf:initial 0 .
"""


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


def _app(root: Path) -> Engine:
    shutil.copytree(STOCKFLOW, root / "layers" / "stock-flow")
    (root / "model.ttl").write_text(PFX, encoding="utf-8")
    (root / "sheet.ttl").write_text(SHEET, encoding="utf-8")
    return Engine(Project.load(root, persist=False), approver=lambda _c: True)


def _tool(eng: Engine, name: str):
    return next((t for t in eng.tools if str(t.iri).endswith(name)), None)


def _level(eng: Engine) -> dict:
    """The stock levels, running the pack's tool **in process** -- the same code the `lr:Tool` spawns,
    without the ~0.9 s subprocess (doc/notes/algorithm_tools.md section 4). Part 2 still exercises the
    engine's `run_tool`, and Part 1 checks the pack's declaration, so the tool being *declared* is not
    lost by running it directly here."""
    keys = {SF.into, SF["from"], SF.rate, SF.gate, SF.on, SF.open, SF.initial}
    graph = Graph()
    for s, p, o in eng.view:
        if p in keys or (p == RDF.type and o in (SF.Stock, SF.Flow)):
            graph.add((s, p, o))
    return {str(s).rsplit(":", 1)[-1]: float(level) for s, level in stock_settle.settle(graph).items()}


def _formula() -> str:
    """A bathtub as one line of Turtle for the tool's `'{}'`: 100 in, +30, -10 -> 120."""
    return ("<urn:ex:tank> a sf:Stock ; sf:initial 100 . "
            "<urn:ex:in> a sf:Flow ; sf:into <urn:ex:tank> ; sf:rate 30 . "
            "<urn:ex:out> a sf:Flow ; sf:into <urn:ex:tank> ; sf:rate -10 .")


def run() -> bool:
    ok = True
    with tempfile.TemporaryDirectory() as d:
        root = Path(d) / "app"
        eng = _app(root)
        tally = _tool(eng, "settle")

        print("The `stock-flow` pack: a quantity that accumulates; a tool for the sum, a rule for the\n"
              "gate; and the same sum as a `math:Fold`.\n")
        print("Part 1 -- the pack: the places, the pure tool, and the declared command [F1]\n")
        package = URIRef("urn:lr:package:stock-flow")
        provides = set(eng.model.objects(package, LR.provides))
        declares = bool(tally) and declared(manifests(root), tally.render(["x"])) is True
        pack_ok = (tally is not None and tally.pure and tally.format == LR.Turtle
                   and "stock_settle" in tally.command
                   and {SF.Stock, SF.Flow, SF.level, SF.open} <= provides and declares)
        print(f"    tool {tally.label if tally else '-'}  pure {tally.pure if tally else '-'}  "
              f"command {tally.command if tally else '-'}")
        print(f"    provides sf:Stock / sf:Flow / sf:level / sf:open: {SF.Stock in provides}")
        print(f"    the pack **declares** its command (`lr:mayRun`), so a composite may run it: {declares}")
        print(f"    -> a vocabulary, a pure tool, and a declared command [F1]: {pack_ok}\n")
        ok = ok and pack_ok

        print("Part 2 -- the tool: the level is initial + the flows, speculatively [F2]\n")
        before = set(eng.sheet)
        got = eng.run_tool(tally, [_formula()])
        level = next((o for s, p, o in got if s == EX.tank and p == SF.level), None)
        quiet = set(eng.sheet) == before
        print("    a bathtub starts at 100, fills +30, drains -10")
        print(f"    the tool writes sf:level {level} ;  the sheet is untouched (speculative): {quiet}")
        print(f"    -> the sum is the tool's [F2]: {level is not None and float(level) == 120.0 and quiet}\n")
        ok = ok and level is not None and float(level) == 120.0 and quiet

        print("Part 3 -- the rule: a gate turns a flow on [F3]\n")
        open_level = _level(eng)                                     # ex:valve is on
        eng.edit(remove={(EX.valve, SF.on, Literal(True))})           # close the valve
        eng.refresh()
        closed_level = _level(eng)
        gate_ok = open_level.get("tank") == 115.0 and closed_level.get("tank") == 85.0
        print(f"    the gate is on:  tank {open_level} (100 + 30 - 10 - 5 conserved)")
        print(f"    the gate is off: tank {closed_level} (100 - 10 - 5); the +30 flow is closed")
        print(f"    -> the rule decides which flows are open, and the level follows [F3]: {gate_ok}\n")
        ok = ok and gate_ok

        print("Part 4 -- the tool conserves: a flow out of a stock drains it [F4]\n")
        conserved = open_level.get("other") == 5.0                    # ex:back: tank -> other, rate 5
        print(f"    ex:back flows out of the tank and into ex:other at 5: other {open_level.get('other')}")
        print(f"    -> a flow out of one stock fills another (conservation) [F4]: {conserved}\n")
        ok = ok and conserved

        print("Part 5 -- the bar: the same sum as a `math:Fold` (add) [F5]\n")
        fold_value = math_eval.evaluate(_graph(FOLD)).get(EX.total)
        same = stock_settle.settle(_graph(STOCK_SAME)).get(EX.acc)
        print("    a fold over 0, 3, 6, 9 with `math:add`, and a stock with those four rates:")
        print(f"    the `math` machine (unchanged) gives {fold_value};  the stock-flow gives {same}")
        print(f"    -> the stock-flow is the same sum as the fold -- COUNT : state = SUM : stock-flow "
              f"[F5]: {fold_value is not None and float(same) == float(fold_value)}\n")
        ok = ok and same is not None and float(same) == float(fold_value)

        print("The ledger\n")
        print("    the `stock-flow` pack owns the vocabulary and one **pure tool**; a domain says its\n"
              "    stocks, its flows and its gates, and reads `sf:level`. The tool sums, the rule gates\n"
              "    -- the boundary is declared, and the same SUM a `math:Fold` computes comes out.\n")

    print("PASS: the stock-flow pack sums, gates, conserves, and matches the fold"
          if ok else "FAIL: the stock-flow pack did not sum, gate, conserve, or match the fold.")
    if ok:
        print("  -- the same machine shape as state: a vocabulary, a rule, a pure tool.")
    return ok


def check() -> int:
    print("bench_stock_flow -- the stock-flow pack (waists.md, state.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
