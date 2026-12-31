"""The pack signature: provides / requires, and the fit/rent lint (doc/notes/assemble.md §9).

A signature is a **convention on the packages** (D16), never a gate: the lint warns about a
**requires** nobody provides (an unanswerable request) and a **provides** nobody requires (no rent).
The assembler's inventory reads the same declarations.
"""

from __future__ import annotations

from rdflib import Graph, Namespace

from loopingrules.engine import Engine
from loopingrules.lint import lint_signature
from loopingrules.project import Project

D = Namespace("urn:d:")
PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix d: <urn:d:> .\n')


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


def test_a_requires_nobody_provides_is_an_unanswerable_request():
    out = lint_signature(_graph(PFX + "d:a a lr:Package ; lr:requires d:x ."))
    assert len(out) == 1 and "requires" in out[0] and "unanswerable" in out[0]


def test_a_provides_nobody_requires_has_no_rent():
    out = lint_signature(_graph(PFX + "d:a a lr:Package ; lr:provides d:y ."))
    assert len(out) == 1 and "provides" in out[0] and "no rent" in out[0]


def test_a_matched_pair_is_clean():
    g = _graph(PFX + "d:a a lr:Package ; lr:provides d:x . "
                    "d:b a lr:Package ; lr:requires d:x .")
    assert lint_signature(g) == []


def test_a_model_with_no_signature_is_clean():
    assert lint_signature(_graph(PFX)) == []


def test_the_lint_is_reported_through_the_engine(tmp_path):
    (tmp_path / "package.ttl").write_text(PFX + "d:app a lr:Package ; lr:requires d:absent .",
                                          encoding="utf-8")
    (tmp_path / "model.ttl").write_text(PFX, encoding="utf-8")
    (tmp_path / "sheet.ttl").write_text(PFX, encoding="utf-8")
    engine = Engine(Project.load(tmp_path, persist=False))
    assert any("unanswerable" in w for w in engine.lint)
