"""A declared tool (`lr:Tool`), and whether it is side-effect free (`lr:pure`).

A tool is an external process whose Turtle output joins the sheet (D7/D42). Declared as data, with
`lr:command` a template (each `'{}'` an argument) and `lr:pure true` when its **only** effect is its
triples, it may run **speculatively** (`Engine.run_tool`) and be rolled back -- the sheet and the
journal are untouched. An effectful tool is refused a speculative run; the engine trusts the flag, it
does not verify it (doc/notes/algorithm_tools.md).
"""

from __future__ import annotations

import pytest
from rdflib import Graph, Namespace, RDF

from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.tools.decl import ToolEffectError, load_tools
from loopingrules.tools.shell import ShellTool
from loopingrules.vocab import LR

EX = Namespace("https://example.org/")
GD = Namespace("https://loopingrules.org/grid#")

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/> . "
       "@prefix gd: <https://loopingrules.org/grid#> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

MODEL = PFX + (
    'ex:gen a lr:Tool ; rdfs:label "the generator" ;\n'
    "  lr:command \"python gen.py --cols '{}' --rows '{}'\" ;\n"
    '  lr:stdoutFormat lr:Turtle ; lr:pure true .\n'
    'ex:wipe a lr:Tool ; rdfs:label "the effectful one" ; lr:command "rm -rf \'{}\'" ; lr:pure false .\n')

OUTPUT = "<https://example.org/cell> a <https://loopingrules.org/grid#Cell> ."


class Fake:
    """An executor that records every command and answers Turtle for the pure tool."""

    def __init__(self, code=0, out=OUTPUT):
        self.calls: list = []
        self.code, self.out = code, out

    def __call__(self, command: str):
        self.calls.append(command)
        return self.code, self.out, ""


def _engine(tmp_path, executor) -> Engine:
    (tmp_path / "model.ttl").write_text(MODEL, encoding="utf-8")
    (tmp_path / "sheet.ttl").write_text(PFX, encoding="utf-8")
    return Engine(Project.load(tmp_path, persist=False), shell=ShellTool(executor=executor))


def _tool(eng, local) -> object:
    return next(t for t in eng.tools if str(t.iri).endswith(local))


# --- the declaration ------------------------------------------------------------------------------

def test_a_pack_declares_a_tool_as_data(tmp_path):
    tools = {str(t.iri).rsplit("/", 1)[-1]: t for t in load_tools(
        _engine(tmp_path, Fake()).model)}
    assert tools["gen"].pure and tools["gen"].format == LR.Turtle
    assert tools["gen"].command.startswith("python gen.py")
    assert tools["wipe"].pure is False


def test_the_engine_lists_the_declared_tools(tmp_path):
    names = sorted(str(t.iri).rsplit("/", 1)[-1] for t in _engine(tmp_path, Fake()).tools)
    assert names == ["gen", "wipe"]


# --- the command template -------------------------------------------------------------------------

def test_render_fills_the_arguments_in_order(tmp_path):
    tool = _tool(_engine(tmp_path, Fake()), "gen")
    assert tool.render([7, 6]) == "python gen.py --cols '7' --rows '6'"


def test_render_refuses_the_wrong_number_of_arguments(tmp_path):
    tool = _tool(_engine(tmp_path, Fake()), "gen")
    with pytest.raises(ValueError, match="takes 2 argument"):
        tool.render([7])


def test_render_refuses_an_argument_that_could_break_out(tmp_path):
    tool = _tool(_engine(tmp_path, Fake()), "gen")
    with pytest.raises(ValueError, match="single quote"):
        tool.render(["7'; rm -rf / #", 6])


# --- the speculative run --------------------------------------------------------------------------

def test_a_pure_tool_runs_speculatively_and_returns_its_triples(tmp_path):
    eng = _engine(tmp_path, Fake())
    got = eng.run_tool(_tool(eng, "gen"), [7, 6])
    assert got == {(EX.cell, RDF.type, GD.Cell)}


def test_a_speculative_run_commits_nothing(tmp_path):
    eng = _engine(tmp_path, Fake())
    before_sheet, before_journal = set(eng.sheet), len(eng.project.journal)
    eng.run_tool(_tool(eng, "gen"), [7, 6])
    assert set(eng.sheet) == before_sheet
    assert len(eng.project.journal) == before_journal


def test_a_speculative_run_computes_over_the_state_it_is_given(tmp_path):
    # the triples only exist in the scratch state the caller passed -- nothing lands anywhere else
    eng = _engine(tmp_path, Fake())
    scratch = Graph()
    eng.run_tool(_tool(eng, "gen"), [7, 6], state=scratch)
    assert (EX.cell, RDF.type, GD.Cell) not in eng.sheet


# --- the purity guard -----------------------------------------------------------------------------

def test_an_effectful_tool_is_refused_a_speculative_run(tmp_path):
    eng = _engine(tmp_path, Fake())
    with pytest.raises(ToolEffectError, match="lr:pure"):
        eng.run_tool(_tool(eng, "wipe"))


def test_a_refused_tool_is_never_executed(tmp_path):
    fake = Fake()
    eng = _engine(tmp_path, fake)
    with pytest.raises(ToolEffectError):
        eng.run_tool(_tool(eng, "wipe"))
    assert fake.calls == []


def test_a_failed_tool_yields_no_triples_and_records_why(tmp_path):
    eng = _engine(tmp_path, Fake(code=1, out=""))
    assert eng.run_tool(_tool(eng, "gen"), [7, 6]) == set()
    assert eng.tool_errors()          # the reason is kept
