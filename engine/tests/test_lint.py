"""The merge rule and its detection (doc/notes/circuit.md §3-4).

Under parallel firing a place (a predicate) written by more than one component needs a determinate
merge — a lattice — or one driver. That is the **author's** rule; the engine **detects** only what is
statically visible (`lint_write_conflicts`) and **never resolves** a merge.
"""

from __future__ import annotations

from pathlib import Path

from loopingrules.engine import Engine
from loopingrules.lint import lint_write_conflicts
from loopingrules.project import Project

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix d: <urn:d:> .\n')

PACKAGE = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix dcterms: <http://purl.org/dc/terms/> .\n'
           '<urn:lr:package:probe> a lr:Package ; dcterms:title "probe" .\n')


def _engine(tmp_path: Path, model: str) -> Engine:
    (tmp_path / "package.ttl").write_text(PACKAGE, encoding="utf-8")
    (tmp_path / "model.ttl").write_text(PFX + model, encoding="utf-8")
    (tmp_path / "sheet.ttl").write_text(PFX, encoding="utf-8")
    return Engine(Project.load(tmp_path, persist=False))


def _proposer(name: str, insert: str = "", delete: str = "") -> str:
    change = (f'  lr:insert "{insert}" .\n' if insert else f'  lr:delete "{delete}" .\n')
    return (f"d:{name} a lr:ActionProposer ; rdfs:label \"{name}\" ;\n"
            '  lr:where "?x a d:Thing ." ;\n'
            '  lr:consideration [ rdfs:label "a thing" ; lr:pattern "?x a d:Thing" ; lr:weight 1 ] ;\n'
            '  lr:combine lr:Sum ; lr:params "x" ;\n' + change)


# --- a place written, one driver ------------------------------------------------------------------

def test_one_writer_is_clean(tmp_path):
    eng = _engine(tmp_path, _proposer("only", insert="?x d:flag true ."))
    assert lint_write_conflicts(eng) == []


def test_two_same_kind_writers_are_clean(tmp_path):
    """Two competing proposers writing the same place is *declared*: the competition merges them (one
    fires). So the lint leaves it alone."""
    eng = _engine(tmp_path, _proposer("a", insert="?x d:flag true .")
                  + _proposer("b", insert="?x d:flag true ."))
    assert lint_write_conflicts(eng) == []


def test_two_judges_writing_a_place_are_clean(tmp_path):
    """Judges merge by union -- the engine tolerates a triple owned by two (D38's owned_elsewhere)."""
    judge = ('d:j1 a lr:Judge ; rl:law rl:Judge ;\n'
             '  rl:when ( [ rl:s rl:v:x ; rl:p rdf:type ; rl:o d:Thing ] ) ;\n'
             '  rl:then ( [ rl:add [ rl:s rl:v:x ; rl:p d:flag ; rl:o true ] ] ) .\n')
    eng = _engine(tmp_path, judge + judge.replace("d:j1", "d:j2"))
    assert lint_write_conflicts(eng) == []


def test_a_type_is_not_a_place(tmp_path):
    """`rdf:type` is checked by shapes, not merged -- a judge and a proposer both typing a node is fine."""
    judge = ('d:j a lr:Judge ; rl:law rl:Judge ;\n'
             '  rl:when ( [ rl:s rl:v:x ; rl:p rdf:type ; rl:o d:Thing ] ) ;\n'
             '  rl:then ( [ rl:add [ rl:s rl:v:x ; rl:p rdf:type ; rl:o d:Special ] ] ) .\n')
    eng = _engine(tmp_path, judge + _proposer("types", insert="[] a d:Marker ; d:of ?x ."))
    assert lint_write_conflicts(eng) == []


# --- the conflicts it detects ---------------------------------------------------------------------

def test_a_polarity_clash_is_detected(tmp_path):
    """One component adds a place, another removes it -- opposite polarity, no declared merge."""
    eng = _engine(tmp_path, _proposer("adds", insert="?x d:flag true .")
                  + _proposer("removes", delete="?x d:flag true ."))
    out = lint_write_conflicts(eng)
    assert len(out) == 1 and "polarity clash" in out[0] and "d:flag" in out[0]


def test_a_mixed_kind_place_is_detected(tmp_path):
    """A place written as *derived* (a judge) and as *stated* (a proposer): no single merge applies."""
    judge = ('d:j a lr:Judge ; rl:law rl:Judge ;\n'
             '  rl:when ( [ rl:s rl:v:x ; rl:p rdf:type ; rl:o d:Thing ] ) ;\n'
             '  rl:then ( [ rl:add [ rl:s rl:v:x ; rl:p d:q ; rl:o true ] ] ) .\n')
    eng = _engine(tmp_path, judge + _proposer("states", insert="?x d:q true ."))
    out = lint_write_conflicts(eng)
    assert len(out) == 1 and "derived" in out[0] and "stated" in out[0] and "d:q" in out[0]


def test_the_one_component_that_changes_a_value_is_clean(tmp_path):
    """A single component that removes the old value and adds the new (a status change) is one driver."""
    eng = _engine(tmp_path, _proposer("closes", insert="?x d:status d:Done .",
                                      delete="?x d:status d:Pending ."))
    assert lint_write_conflicts(eng) == []
