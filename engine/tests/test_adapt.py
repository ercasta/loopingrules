"""The assembler's adapt: where a reading should live (doc/notes/assemble.md §3.4).

The glue finds a **reading** (a path of declared pieces). By default it is **local** -- the requiring
pack names the coordinate it needs, so the projection lives with the side that may name the other. It is
**lifted** to a shared **readings pack** only when the two sides are **siblings** (neither requires the
other) or a **second consumer** needs it (the rent rule); when it must be lifted and no readings pack is
installed, the honest outcome is the **ask**. The decision reads the signature and writes nothing.
"""

from __future__ import annotations

from rdflib import Graph, Namespace

from loopingrules.assemble import adapt, assemble_project, consumers, readings_pack

LR = Namespace("https://loopingrules.org/ns#")
D = Namespace("urn:d:")

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix d: <urn:d:> . '
       '@prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix asm: <https://loopingrules.org/assembly#> . '
       '@prefix dcterms: <http://purl.org/dc/terms/> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n')

INPUTS = {D.a, D.b}

LOCAL = PFX + ('d:app a lr:Package ; lr:requires d:out , d:a .\n'
               'd:buy a lr:Package ; lr:provides d:a , d:b .\n')
SECOND = PFX + ('d:app1 a lr:Package ; lr:requires d:out , d:a .\n'
                'd:app2 a lr:Package ; lr:requires d:out .\n'
                'd:buy a lr:Package ; lr:provides d:a , d:b .\n')
SIBLINGS = PFX + ('d:app a lr:Package ; lr:requires d:out .\n'
                  'd:buy a lr:Package ; lr:provides d:a , d:b .\n')
LIFTED = LOCAL + 'd:hub a lr:Package ; lr:library true ; lr:provides d:out .\n'
DEAD = LOCAL + 'd:dead a lr:Package ; lr:library true .\n'


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


def test_consumers_are_the_packs_that_require_a_coordinate():
    assert consumers(_graph(LOCAL), D.out) == {D.app}
    assert consumers(_graph(SECOND), D.out) == {D.app1, D.app2}


def test_a_readings_pack_is_a_library_pack_that_provides_the_coordinate():
    assert readings_pack(_graph(LIFTED), D.out) == D.hub
    assert readings_pack(_graph(LOCAL), D.out) is None


def test_a_pack_that_carries_but_does_not_provide_is_not_a_home():
    assert readings_pack(_graph(DEAD), D.out) is None      # the description-length trap


def test_a_lonely_consumer_that_names_the_material_hosts_the_reading():
    a = adapt(_graph(LOCAL), D.out, INPUTS)
    assert a.kind == "local" and a.ok


def test_siblings_must_be_lifted_and_without_a_pack_that_is_the_ask():
    a = adapt(_graph(SIBLINGS), D.out, INPUTS)
    assert a.kind == "ask" and not a.ok


def test_a_second_consumer_must_be_lifted_and_without_a_pack_that_is_the_ask():
    a = adapt(_graph(SECOND), D.out, INPUTS)
    assert a.kind == "ask" and "rent" in a.why


def test_an_installed_readings_pack_is_the_home():
    a = adapt(_graph(LIFTED), D.out, INPUTS)
    assert a.kind == "lifted" and a.home == D.hub and a.ok


# --- the fold: `lr assemble` reports the decision and writes no definition ----------------------

PACKAGE = (PFX + 'd:app a lr:Package ; lr:provides d:a , d:b ; lr:requires d:out .\n')
MODEL = (PFX + 'd:tx a lr:Translation ; asm:edit asm:collapse ; '
               'lr:query "CONSTRUCT { ?r d:out ?v } WHERE { ?r d:a ?q . ?q d:b ?v }" .\n')
ASSEMBLE = (PFX + "d:lands a rl:Rule ; rl:law rl:Judge ;\n"
            "  rl:when ( [ rl:s rl:v:d ; rl:p rdf:type ; rl:o d:Desc ] ) ;\n"
            "  rl:then ( [ rl:add [ rl:s rl:v:d ; rl:p d:lands ; rl:o d:Piece ] ] ) .\n"
            "d:myDesc a d:Desc .\n")


def _project(tmp_path) -> None:
    (tmp_path / "package.ttl").write_text(PACKAGE, encoding="utf-8")
    (tmp_path / "model.ttl").write_text(MODEL, encoding="utf-8")
    (tmp_path / "sheet.ttl").write_text(PFX, encoding="utf-8")
    (tmp_path / "assemble.ttl").write_text(ASSEMBLE, encoding="utf-8")


def test_assemble_reports_the_adapt_decision(tmp_path):
    _project(tmp_path)
    result = assemble_project(tmp_path)
    assert [a.kind for a in result.adapters] == ["local"]


def test_the_adapt_decision_writes_no_definition(tmp_path):
    _project(tmp_path)
    assemble_project(tmp_path)
    written = _graph((tmp_path / "assembled.ttl").read_text(encoding="utf-8"))
    assert not any(o in (LR.Judge, LR.ActionProposer, LR.Operation)
                   for _s, _p, o in written.triples((None, None, None)))
