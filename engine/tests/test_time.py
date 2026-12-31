"""The `time` pack: a period, and the union the rule language cannot express.

A **period** is a span from one instant to another (`tm:from` / `tm:to`), the facet an earlier pass refused
(doc/notes/waists.md section 13). Two `when / then` **rules** carry the reasoning -- two periods
**overlap**, a period **covers** an instant (comparisons, both positive) -- and a **pure tool**
(`tm:span`) computes the aggregate: each period's **length**, and a timeline's **covered** time (the union
of its periods, overlaps counted once). A union is arithmetic and merge, a new kind of computation, so it is
a tool and not a place already here (doc/notes/rule_triples.md section 5).
"""

from __future__ import annotations

import shutil
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, URIRef

from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.tools import time_span
from loopingrules.vocab import LR

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
TM = Namespace("https://loopingrules.org/time#")
EX = Namespace("urn:ex:")

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix tm: <https://loopingrules.org/time#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix ex: <urn:ex:> .\n')

SPANS = PFX + """
ex:t a tm:Timeline ; tm:period ex:a , ex:b , ex:c .
ex:u a tm:Timeline ; tm:period ex:c , ex:d .
ex:a tm:from 1  ; tm:to 4  .
ex:b tm:from 3  ; tm:to 6  .
ex:c tm:from 10 ; tm:to 12 .
ex:d tm:from 13 ; tm:to 14 .
ex:now a tm:Instant ; tm:at 5 .
"""


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


# --- the tool: the lengths and the covered time ---------------------------------------------------

def test_the_tool_gives_each_period_its_length():
    lengths, _covered = time_span.spans(_graph(SPANS))
    assert lengths[EX.a] == 3.0 and lengths[EX.c] == 2.0


def test_the_covered_time_is_the_union_not_the_sum():
    """a[1,4] and b[3,6] overlap, so their union is 5, not 6; plus c[10,12] makes 7, not the naive 8."""
    _lengths, covered = time_span.spans(_graph(SPANS))
    assert covered[EX.t] == 7.0


def test_disjoint_periods_covered_is_the_sum():
    """The duration case: with no overlap the union is exactly the summed lengths."""
    _lengths, covered = time_span.spans(_graph(SPANS))
    assert covered[EX.u] == 3.0


def test_a_reversed_period_is_skipped():
    ttl = PFX + "ex:bad tm:from 9 ; tm:to 2 . ex:t a tm:Timeline ; tm:period ex:bad ."
    lengths, covered = time_span.spans(_graph(ttl))
    assert lengths == {} and covered == {}                       # never a negative length


def test_a_non_numeric_bound_is_skipped():
    ttl = PFX + 'ex:bad tm:from "soon" ; tm:to 2 .'
    assert time_span.spans(_graph(ttl)) == ({}, {})


def test_the_spans_print_as_turtle():
    out = time_span.as_turtle(*time_span.spans(_graph(SPANS)))
    assert "tm:length" in out and "tm:covered" in out


# --- the pack: a pure tool, and the two rules -----------------------------------------------------

def _engine(root: Path) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    shutil.copytree(EXAMPLES / "time", root / "layers" / "time")
    (root / "model.ttl").write_text(PFX, encoding="utf-8")
    (root / "sheet.ttl").write_text(SPANS, encoding="utf-8")
    return Engine(Project.load(root, persist=False), approver=lambda _c: True)


def _tool(eng: Engine, name: str):
    return next((t for t in eng.tools if str(t.iri).endswith(name)), None)


def _spec(eng: Engine) -> str:
    g = Graph()
    keys = {TM["from"], TM.to, TM.at, TM.period}
    for s, p, o in eng.view:
        if p in keys or (p == RDF.type and o in (TM.Period, TM.Instant, TM.Timeline)):
            g.add((s, p, o))
    return " ".join(g.serialize(format="turtle").split())


def test_the_pack_declares_a_pure_tool(tmp_path):
    tool = _tool(_engine(tmp_path), "span")
    assert tool.pure and tool.format == LR.Turtle and "time_span" in tool.command


def test_the_pack_provides_the_places(tmp_path):
    eng = _engine(tmp_path)
    provides = set(eng.model.objects(URIRef("urn:lr:package:time"), LR.provides))
    assert {TM.Period, TM.Instant, TM.Timeline, TM.overlaps, TM.covers, TM.length, TM.covered} <= provides


# --- the rules: overlap, and cover an instant -----------------------------------------------------

def test_the_rule_finds_the_overlapping_pair(tmp_path):
    eng = _engine(tmp_path)
    pairs = {(a, b) for a, b in eng.view.subject_objects(TM.overlaps)}
    assert pairs == {(EX.a, EX.b), (EX.b, EX.a)}                 # symmetric, and only a-b collide


def test_periods_that_merely_touch_do_not_overlap(tmp_path):
    eng = _engine(tmp_path)
    eng.edit(add={(EX.z, TM["from"], Literal(6)), (EX.z, TM.to, Literal(9))})
    eng.refresh()
    assert (EX.z, TM.overlaps, EX.b) not in eng.view            # b ends at 6, z starts at 6: no shared time


def test_the_rule_covers_an_instant(tmp_path):
    eng = _engine(tmp_path)
    covering = set(eng.view.subjects(TM.covers, EX.now))
    assert covering == {EX.b}                                    # only b[3,6] contains 5


def test_the_tool_computes_speculatively(tmp_path):
    eng = _engine(tmp_path)
    before = set(eng.sheet)
    eng.run_tool(_tool(eng, "span"), [_spec(eng)])
    assert set(eng.sheet) == before


# --- the bar: the covered time is an independent union --------------------------------------------

def test_the_covered_time_matches_an_independent_sweep(tmp_path):
    eng = _engine(tmp_path)
    got = {(str(s).rsplit(":", 1)[-1], str(p).rsplit("#", 1)[-1]): float(o)
           for s, p, o in eng.run_tool(_tool(eng, "span"), [_spec(eng)])}
    assert got[("t", "covered")] == 7.0                          # [1,6] + [10,12]
    assert got[("u", "covered")] == 3.0                          # disjoint: the summed lengths
    assert got[("a", "length")] == 3.0
