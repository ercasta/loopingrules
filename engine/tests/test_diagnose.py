"""A diagnostic **judge machine** (doc/notes/assemble.md §6, §8): judges that observe the assembled
machine's work on the sheet and derive, backwards, what went wrong.

The probe (`bench_assemble_diagnose.py`) exercises it end to end; these are the unit properties. The
diagnosis is entirely data -- no Python analysis, no read of the machine's definitions -- and it must
**name** its coordinate (a dynamic predicate reads ALL and is refused, D38).
"""

from __future__ import annotations

import pytest

from loopingrules.engine import Engine
from loopingrules.project import Project

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/d#> . "
       "@prefix asm: <https://loopingrules.org/assembly#> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")
MACHINE = PFX + ('ex:reaches a lr:Judge ; rdfs:label "what a reaches" ;\n'
                 '  lr:query """CONSTRUCT { ?x ex:reaches ?y } WHERE { ?x ex:link ?y }""" .\n')
DIAGNOSE = PFX + '''
asm:Coordinate a rdfs:Class .
asm:Expectation a rdfs:Class .
ex:reaches a asm:Coordinate .
asm:missing a lr:Judge ; rdfs:label "the expectation the machine did not reach" ;
  lr:query """CONSTRUCT { ?ex asm:missing true } WHERE {
      ?ex a asm:Expectation ; asm:subject ?s ; asm:coordinate ex:reaches ; asm:object ?o .
      FILTER NOT EXISTS { ?s ex:reaches ?o } }""" .
asm:unfilled a lr:Judge ; rdfs:label "the residual coordinate" ;
  lr:query """CONSTRUCT { ?s asm:unfilled ex:reaches } WHERE {
      ?ex a asm:Expectation ; asm:subject ?s ; asm:coordinate ex:reaches ; asm:object ?o .
      FILTER NOT EXISTS { ?s ex:reaches ?o } }""" .
asm:reached a lr:Judge ; rdfs:label "what it did reach" ;
  lr:query """CONSTRUCT { ?ex asm:reached ?o } WHERE {
      ?ex a asm:Expectation ; asm:subject ?s ; asm:coordinate ex:reaches .
      ?s ex:reaches ?o }""" .
'''
DYNAMIC = PFX + ('asm:any a lr:Judge ; rdfs:label "the residual, over any coordinate" ;\n'
                 '  lr:query """CONSTRUCT { ?s asm:unfilledAny ?p } WHERE {\n'
                 '      ?ex a asm:Expectation ; asm:subject ?s ; asm:coordinate ?p .\n'
                 '      FILTER NOT EXISTS { ?s ?p ?o } }""" .\n')
GOAL = ("ex:goal a asm:Expectation ; rdfs:label \"a reaches c\" ;\n"
        "  asm:subject ex:a ; asm:coordinate ex:reaches ; asm:object ex:c .\n")


def _engine(tmp_path, sheet: str):
    (tmp_path / "model.ttl").write_text(MACHINE + DIAGNOSE, encoding="utf-8")
    (tmp_path / "sheet.ttl").write_text(PFX + sheet, encoding="utf-8")
    return Engine(Project.load(tmp_path, persist=False))


def _short(eng) -> set:
    return {" ".join(str(x).rsplit("#", 1)[-1] for x in t) for t in eng.derived.graph}


def test_a_judge_machine_diagnoses_a_failed_expectation(tmp_path):
    diag = _short(_engine(tmp_path, "ex:a ex:link ex:b .\n" + GOAL))
    assert "a reaches b" in diag            # the machine's own work, observed on the sheet
    assert "goal missing true" in diag      # the expectation was not reached
    assert "a unfilled reaches" in diag     # the residual coordinate
    assert "goal reached b" in diag         # what it DID reach (the backwards reading)


def test_a_passing_expectation_is_not_flagged(tmp_path):
    diag = _short(_engine(tmp_path, "ex:a ex:link ex:b .\nex:a ex:link ex:c .\n" + GOAL))
    assert "goal missing true" not in diag and "a unfilled reaches" not in diag
    assert "goal reached c" in diag


def test_a_dynamic_coordinate_is_refused(tmp_path):
    (tmp_path / "model.ttl").write_text(MACHINE + DIAGNOSE + DYNAMIC, encoding="utf-8")
    (tmp_path / "sheet.ttl").write_text(PFX + "ex:a ex:link ex:b .\n" + GOAL, encoding="utf-8")
    with pytest.raises(ValueError, match="reads the triples it makes"):
        Engine(Project.load(tmp_path, persist=False))


# --- the debug is *landed*: one judge pair per declared coordinate (assemble.md §10) ---------

DESCRIPTION = PFX + "ex:reaches a asm:Coordinate .\n"


def test_the_debug_is_landed_one_judge_pair_per_coordinate():
    """Enumerating one judge per coordinate is a **tool** landing (§10), not a `when / then` rule (no
    negation, no minted nodes); the judges it writes are ordinary, and each **names** its coordinate."""
    from rdflib import Graph, RDF

    from loopingrules.assemble import diagnostics
    from loopingrules.vocab import LR

    out = diagnostics(Graph().parse(data=DESCRIPTION))
    judges = {s for s, p, o in out if p == RDF.type and o == LR.Judge}
    queries = [str(o) for _s, p, o in out if p == LR.query]
    assert len(judges) == 2 and len(queries) == 2
    assert all("https://example.org/d#reaches" in q for q in queries)  # each names the coordinate


def test_a_description_with_no_coordinate_lands_no_diagnostic():
    from rdflib import Graph

    from loopingrules.assemble import diagnostics

    assert diagnostics(Graph().parse(data=PFX)) == set()
