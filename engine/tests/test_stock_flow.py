"""The `stock-flow` pack: a quantity that accumulates, and the sum of its flows.

A **stock** declares its `sf:initial` and its **flows** (`sf:into`, `sf:from`, `sf:rate`, and an optional
`sf:gate`). The **sum** -- initial + the open flows -- is a `SUM` the rule language cannot express, so it
is a **pure tool** (`sf:settle`); *which* flows are open is the **reasoning**, so it is a `when / then`
**rule** (`sf:opens`). It is the sibling of the `state` pack: a `COUNT` there, a `SUM` here
(doc/notes/rule_triples.md section 5, doc/notes/state.md).
"""

from __future__ import annotations

import shutil
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, URIRef

from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.tools import stock_settle
from loopingrules.vocab import LR

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
SF = Namespace("https://loopingrules.org/stockflow#")
EX = Namespace("urn:ex:")

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix sf: <https://loopingrules.org/stockflow#> . '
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


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


# --- the tool: the sum, and conservation -----------------------------------------------------------

def test_the_tool_sums_the_flows_into_the_level():
    ttl = PFX + """
ex:tank a sf:Stock ; sf:initial 100 .
ex:in  a sf:Flow ; sf:into ex:tank ; sf:rate 30 .
ex:out a sf:Flow ; sf:into ex:tank ; sf:rate -10 .
"""
    assert stock_settle.settle(_graph(ttl))[EX.tank] == 120.0


def test_a_stock_with_no_initial_starts_at_zero():
    ttl = PFX + "ex:x a sf:Stock . ex:f a sf:Flow ; sf:into ex:x ; sf:rate 7 ."
    assert stock_settle.settle(_graph(ttl))[EX.x] == 7.0


def test_a_flow_out_of_a_stock_drains_it():
    ttl = PFX + """
ex:a a sf:Stock ; sf:initial 10 . ex:b a sf:Stock ; sf:initial 0 .
ex:t a sf:Flow ; sf:from ex:a ; sf:into ex:b ; sf:rate 4 .
"""
    levels = stock_settle.settle(_graph(ttl))
    assert levels[EX.a] == 6.0 and levels[EX.b] == 4.0        # conserved


def test_a_gated_flow_counts_only_when_open():
    base = PFX + """
ex:tank a sf:Stock ; sf:initial 0 .
ex:in a sf:Flow ; sf:into ex:tank ; sf:rate 30 ; sf:gate ex:valve .
"""
    assert stock_settle.settle(_graph(base))[EX.tank] == 0.0                       # gate off
    open_ = base + "ex:in sf:open true ."
    assert stock_settle.settle(_graph(open_))[EX.tank] == 30.0                     # opened


def test_a_non_numeric_rate_is_skipped():
    ttl = PFX + 'ex:x a sf:Stock ; sf:initial 5 . ex:f a sf:Flow ; sf:into ex:x ; sf:rate "n/a" .'
    assert stock_settle.settle(_graph(ttl))[EX.x] == 5.0


def test_the_levels_print_as_turtle():
    out = stock_settle.as_turtle(stock_settle.settle(_graph(
        PFX + "ex:x a sf:Stock ; sf:initial 3 .")))
    assert "sf:level" in out and '"3"' in out


# --- the pack: a pure tool, and the rule ------------------------------------------------------------------

def _engine(root: Path) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    shutil.copytree(EXAMPLES / "stock-flow", root / "layers" / "stock-flow")
    (root / "model.ttl").write_text(PFX, encoding="utf-8")
    (root / "sheet.ttl").write_text(SHEET, encoding="utf-8")
    return Engine(Project.load(root, persist=False), approver=lambda _c: True)


def _tool(eng: Engine, name: str):
    return next((t for t in eng.tools if str(t.iri).endswith(name)), None)


def _spec(eng: Engine) -> str:
    g = Graph()
    keys = {SF.into, SF["from"], SF.rate, SF.gate, SF.on, SF.open, SF.initial}
    for s, p, o in eng.view:
        if p in keys or (p == RDF.type and o in (SF.Stock, SF.Flow)):
            g.add((s, p, o))
    return " ".join(g.serialize(format="turtle").split())


def test_the_pack_declares_a_pure_tool(tmp_path):
    tool = _tool(_engine(tmp_path), "settle")
    assert tool.pure and tool.format == LR.Turtle and "stock_settle" in tool.command


def test_the_pack_provides_the_places(tmp_path):
    eng = _engine(tmp_path)
    provides = set(eng.model.objects(URIRef("urn:lr:package:stock-flow"), LR.provides))
    assert {SF.Stock, SF.Flow, SF.level, SF.open} <= provides


def test_the_rule_opens_a_gated_flow(tmp_path):
    eng = _engine(tmp_path)
    assert (EX["in"], SF.open, Literal(True)) in eng.view          # ex:valve is on
    eng.edit(remove={(EX.valve, SF.on, Literal(True))})
    eng.refresh()
    assert (EX["in"], SF.open, Literal(True)) not in eng.view      # the gate is off


def test_the_level_follows_the_gate(tmp_path):
    eng = _engine(tmp_path)

    def level():
        keys = {SF.into, SF["from"], SF.rate, SF.gate, SF.on, SF.open, SF.initial}
        graph = Graph()
        for s, p, o in eng.view:
            if p in keys or (p == RDF.type and o in (SF.Stock, SF.Flow)):
                graph.add((s, p, o))
        return float(stock_settle.settle(graph)[EX.tank])

    assert level() == 115.0                                         # 100 + 30 - 10 - 5
    eng.edit(remove={(EX.valve, SF.on, Literal(True))})
    eng.refresh()
    assert level() == 85.0                                          # the +30 flow is closed


def test_the_tool_computes_speculatively(tmp_path):
    eng = _engine(tmp_path)
    before = set(eng.sheet)
    eng.run_tool(_tool(eng, "settle"), [_spec(eng)])
    assert set(eng.sheet) == before


# --- the bar: the same sum as a `math:Fold` (add) -----------------------------------------------------

def test_the_stock_flow_is_the_same_sum_as_a_math_fold(tmp_path):
    from loopingrules.tools import math_eval
    fold = _graph(PFX + """
@prefix math: <https://loopingrules.org/math#> .
ex:total a math:Fold ; math:op math:add ; math:index "i" ; math:from 0 ; math:to 4 ;
  math:term [ math:op math:mul ; math:left [ a math:Var ; math:name "i" ] ; math:right 3 ] .
""")
    assert math_eval.evaluate(fold)[EX.total] == 18.0
    stock = _graph(PFX + "".join(
        f"ex:f{i} a sf:Flow ; sf:into ex:acc ; sf:rate {3 * i} .\n" for i in range(4))
        + "ex:acc a sf:Stock ; sf:initial 0 .")
    assert stock_settle.settle(stock)[EX.acc] == 18.0
