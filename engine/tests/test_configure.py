"""The assembler's configure: name the run-time values (doc/notes/assemble.md §3.6).

"Prefer engineering to tuning": the machine's few preferences are named **values**, with **defaults**,
so a run stays mostly silent. `lr assemble` reads every value the installed packs introduce
(`lr:configures`) and its `lr:default`, and emits the machine's **configuration surface** -- **data**,
so nothing is defined. A configured value with no default is an **ask**, never a guessed default.
"""

from __future__ import annotations

from rdflib import Graph, Literal, Namespace

from loopingrules.assemble import assemble_project, config_of

LR = Namespace("https://loopingrules.org/ns#")
D = Namespace("urn:d:")

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix d: <urn:d:> . '
       '@prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n')

PACKAGE = (PFX + '@prefix dcterms: <http://purl.org/dc/terms/> .\n'
           '<urn:lr:package:c> a lr:Package ; dcterms:title "c" ;\n'
           "  lr:configures d:level , d:mood .\n"
           "d:level lr:default 3 .\n")

ASSEMBLE = (PFX + "d:lands a rl:Rule ; rl:law rl:Judge ;\n"
            "  rl:when ( [ rl:s rl:v:d ; rl:p rdf:type ; rl:o d:Desc ] ) ;\n"
            "  rl:then ( [ rl:add [ rl:s rl:v:d ; rl:p d:lands ; rl:o d:Piece ] ] ) .\n"
            "d:myDesc a d:Desc .\n")


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


def _project(tmp_path) -> None:
    (tmp_path / "package.ttl").write_text(PACKAGE, encoding="utf-8")
    (tmp_path / "model.ttl").write_text(PFX, encoding="utf-8")
    (tmp_path / "sheet.ttl").write_text(PFX, encoding="utf-8")
    (tmp_path / "assemble.ttl").write_text(ASSEMBLE, encoding="utf-8")


def test_a_configured_value_and_its_default_are_read():
    defaults, asks = config_of(_graph(PACKAGE))
    assert (D.level, LR["default"], Literal(3)) in defaults
    assert asks == [D.mood]                                   # no default -> the ask


def test_a_model_with_no_signature_has_no_surface():
    assert config_of(_graph(PFX)) == (set(), [])


def test_assemble_writes_the_surface_and_reports_the_ask(tmp_path):
    _project(tmp_path)
    result = assemble_project(tmp_path)
    written = _graph((tmp_path / "assembled.ttl").read_text(encoding="utf-8"))
    assert (D.level, LR["default"], Literal(3)) in written
    assert result.asks == [D.mood]
    assert not any(o == LR.Judge for _s, _p, o in written)     # the surface is data, not a definition
