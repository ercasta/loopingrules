"""The geometry vocabulary: a position word -> a cell (doc/notes/router.md §7).

A person names a cell by a **position** ("the upper left corner"), and the grid pack exposes the words
as data: each **axis** (`lr:Axis`) names the coordinate a cell carries (`lr:coordinate`), a word for its
**kind** and a word for each **end**. `geometry.locate` composes them into **a cell** -- one cell is a
land, none or several is an ask. `nl.create` reads it through the local parse, so a routed command
lands.
"""

from __future__ import annotations

from rdflib import Graph, Namespace, RDF

from loopingrules import geometry
from loopingrules.engine import Engine
from loopingrules.nl import create
from loopingrules.project import Project

GD = Namespace("https://loopingrules.org/grid#")
D = Namespace("https://example.org/d#")
MOVE = Namespace("https://example.org/m#")

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . "
       "@prefix gd: <https://loopingrules.org/grid#> . @prefix gm: <https://loopingrules.org/game#> . "
       "@prefix d: <https://example.org/d#> . @prefix m: <https://example.org/m#> . "
       "@prefix sh: <http://www.w3.org/ns/shacl#> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

# a 3 by 3 board: cells at x, y in 0..2, and the geometry's axes as data.
KNOWLEDGE = PFX + (
    'gd:column a lr:Axis ; lr:coordinate gd:x ; lr:lowWord "left" ; lr:highWord "right" .\n'
    'gd:row a lr:Axis ; lr:coordinate gd:y ; lr:lowWord "bottom" , "lower" ; lr:highWord "top" , "upper" .\n'
    'd:board a gd:Board .\n'
    + "".join(f"d:c_{x}_{y} a gd:Cell ; gd:x {x} ; gd:y {y} . d:board gd:cell d:c_{x}_{y} .\n"
              for x in range(3) for y in range(3))
    + "m:MoveShape a sh:NodeShape ; sh:targetClass m:Move ;\n"
      "  sh:property [ sh:path m:cell ; lr:input true ; sh:class gd:Cell ] .\n")


def _engine(tmp_path) -> Engine:
    (tmp_path / "knowledge.ttl").write_text(KNOWLEDGE, encoding="utf-8")
    (tmp_path / "sheet.ttl").write_text(PFX, encoding="utf-8")
    (tmp_path / "model.ttl").write_text(PFX, encoding="utf-8")
    return Engine(Project.load(tmp_path, persist=False))


def _cells(engine) -> list:
    return [D[f"c_{x}_{y}"] for x in range(3) for y in range(3)]


def _locate(engine, sentence: str, scope=None) -> list:
    graphs = [engine.model, engine.shapes, engine.knowledge, engine.sheet]
    cells = _cells(engine)
    if scope is not None:
        cells = [c for c in cells if c in scope]
    return [c for c, _span in geometry.locate(graphs, cells, sentence)]


# --- the axis vocabulary is data ------------------------------------------------------------------

def test_the_axes_are_read_from_the_pack():
    g = Graph().parse(data=KNOWLEDGE, format="turtle")
    axes = {a.predicate: a for a in geometry.axes([g])}
    assert set(axes) == {GD.x, GD.y}
    assert axes[GD.x].words == ["column"]
    assert axes[GD.x].low == ["left"] and axes[GD.x].high == ["right"]
    assert "top" in axes[GD.y].high and "upper" in axes[GD.y].high


# --- compose a position into a cell ---------------------------------------------------------------

def test_a_position_composes_into_one_cell(tmp_path):
    engine = _engine(tmp_path)
    assert _locate(engine, " place the token on the upper left corner ") == [D.c_0_2]
    assert _locate(engine, "place the token on the lower right corner") == [D.c_2_0]


def test_a_name_and_a_position_agree(tmp_path):
    # 'left' is the low end of x, 'bottom' the low end of y -- the origin cell
    assert _locate(_engine(tmp_path), "place on the left bottom") == [D.c_0_0]


def test_an_ordinal_picks_the_nth(tmp_path):
    engine = _engine(tmp_path)
    assert _locate(engine, "place on the second column and third row") == [D.c_1_2]
    assert _locate(engine, "place on the last column and the first row") == [D.c_2_0]


def test_the_span_is_the_words_that_cued(tmp_path):
    # the evidence is the words as they appear in the sentence ("upper left", not the axis order)
    engine = _engine(tmp_path)
    got = geometry.locate([engine.knowledge], _cells(engine), " the upper left corner ")
    assert got and got[0][1] == "upper left"


# --- none or several is an ask --------------------------------------------------------------------

def test_a_whole_row_is_an_ask(tmp_path):
    # three cells satisfy it: not a cell, so nothing lands (never a pick)
    assert _locate(_engine(tmp_path), "place on the top row") == []


def test_a_word_no_axis_has_is_an_ask(tmp_path):
    assert _locate(_engine(tmp_path), "place on the corner") == []


def test_a_contradiction_is_an_ask(tmp_path):
    assert _locate(_engine(tmp_path), "place on the left right edge") == []


def test_an_ordinal_out_of_range_is_an_ask(tmp_path):
    assert _locate(_engine(tmp_path), "place on the ninth column") == []


def test_no_axis_word_composes_nothing(tmp_path):
    # nothing to compose -> the name match (elsewhere) stands
    assert _locate(_engine(tmp_path), "place a token") == []


# --- through the local parse ----------------------------------------------------------------------

def test_create_lands_a_position(tmp_path):
    engine = _engine(tmp_path)
    board = D.board
    scope = {board} | {D[f"c_{x}_{y}"] for x in range(3) for y in range(3)}
    got = create(engine, "put a mark on the upper left corner", MOVE.Move, scope=scope)
    cells = [o for _s, p, o in got["triples"] if p == MOVE.cell]
    assert cells == [D.c_0_2]
    assert any(p == RDF.type and o == MOVE.Move for _s, p, o in got["triples"])


def test_a_position_out_of_scope_lands_nothing(tmp_path):
    engine = _engine(tmp_path)
    # a scope with no cells: the composition has nothing to compose over
    got = create(engine, "put a mark on the upper left corner", MOVE.Move, scope={D.board})
    assert [o for _s, p, o in got["triples"] if p == MOVE.cell] == []


def test_local_name_still_falls_back_to_the_coordinate(tmp_path):
    engine = _engine(tmp_path)
    scope = {D[f"c_{x}_{y}"] for x in range(3) for y in range(3)}
    assert _locate(engine, "place at c 0 2") == []      # locate is position-only ...
    got = create(engine, "place at c 0 2", MOVE.Move, scope=scope)
    # ... but the name lands through the ordinary match
    assert [o for _s, p, o in got["triples"] if p == MOVE.cell] == [D.c_0_2]
