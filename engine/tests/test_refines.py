"""One vocabulary: `vocab:refines` (doc/notes/shape_surface.md, D61).

D61 makes one relation carry both entailments of the old two-relation taxonomy: a single
`vocab:refines` edge means `?x a Sub -> ?x a Super` *and* `?s Sub ?o -> ?s Super ?o`, so *usage is
position*, not kind. The engine compiles one constant-predicate judge per side; the ordered derive
chains the edges, so a long chain is reached at load without a closure. A model with no `vocab:refines`
is unchanged.
"""

from __future__ import annotations

import pytest
from rdflib import Literal, Namespace

from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.readsets import ALL

EX = Namespace("https://example.org/")
PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/> . "
       "@prefix vocab: <urn:vocab:> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

# A judge wakes a proposer from a plain flag; the proposer's own `lr:where` reads the *general* name,
# which a refinement makes true.
READY = '''
ex:ready a lr:Judge ; rdfs:label "ready things" ;
  lr:query """CONSTRUCT { ex:goal ex:open ?x } WHERE { ?x ex:ready true }""" .
'''
TAG_ANIMAL = '''
ex:tagAnimal a lr:ActionProposer ; rdfs:label "tag an animal" ;
  lr:listensTo ex:ready ;
  lr:consideration [ lr:pattern """ex:goal ex:open ?x""" ; lr:weight 1 ; lr:hard true ] ;
  lr:combine lr:Sum ;
  lr:params "x" ;
  lr:where """ex:goal ex:open ?x . ?x a ex:Animal .
FILTER NOT EXISTS { ?x ex:tagged true }""" ;
  lr:insert """?x ex:tagged true""" .
'''
NOTE_RELATES = '''
ex:noteRel a lr:ActionProposer ; rdfs:label "note a relation" ;
  lr:listensTo ex:ready ;
  lr:consideration [ lr:pattern """ex:goal ex:open ?s""" ; lr:weight 1 ; lr:hard true ] ;
  lr:combine lr:Sum ;
  lr:params "s" ;
  lr:where """ex:goal ex:open ?s . ?s ex:relatesTo ?o .
FILTER NOT EXISTS { ?s ex:noted ?o }""" ;
  lr:insert """?s ex:noted ?o""" .
'''

DOG_SHEET = PFX + "ex:rex a ex:Dog ; ex:ready true ."
LIKES_SHEET = PFX + "ex:a a ex:Thing ; ex:ready true ; ex:likes ex:b ."


def make(tmp_path, model: str, sheet: str) -> Engine:
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "model.ttl").write_text(model)
    (tmp_path / "sheet.ttl").write_text(sheet)
    return Engine(Project.load(tmp_path, persist=False))


def n_refines(eng: Engine) -> int:
    return len([d for d in eng.judges if str(d.iri).startswith("urn:lr:refines")])


def test_a_rule_over_a_super_type_fires_on_a_sub(tmp_path):
    """`?x a ex:Animal` matches a `Dog` once `Dog vocab:refines Animal` is materialized (usage as type)."""
    eng = make(tmp_path, PFX + READY + TAG_ANIMAL + "ex:Dog vocab:refines ex:Animal .", DOG_SHEET)
    assert eng.step().status == "applied"
    assert eng.sheet.value(EX.rex, EX.tagged) == Literal(True)


def test_a_rule_over_a_super_predicate_fires_on_a_sub(tmp_path):
    """`?s ex:relatesTo ?o` matches `ex:likes` once `likes vocab:refines relatesTo` is materialized
    (usage as predicate)."""
    eng = make(tmp_path, PFX + READY + NOTE_RELATES + "ex:likes vocab:refines ex:relatesTo .",
               LIKES_SHEET)
    assert eng.step().status == "applied"
    assert eng.sheet.value(EX.a, EX.noted) == EX.b


def test_without_the_refinement_nothing_fires(tmp_path):
    """No `vocab:refines`, no derived type: the same rule does not fire (the control)."""
    eng = make(tmp_path, PFX + READY + TAG_ANIMAL, DOG_SHEET)
    assert eng.step().status == "done"
    assert eng.sheet.value(EX.rex, EX.tagged) is None
    assert n_refines(eng) == 0


def test_a_model_with_no_refinement_adds_no_refines_judges(tmp_path):
    eng = make(tmp_path, PFX + READY + TAG_ANIMAL, DOG_SHEET)
    assert not [d for d in eng.judges if str(d.iri).startswith("urn:lr:refines")]

    eng2 = make(tmp_path / "r", PFX + READY + TAG_ANIMAL + "ex:Dog vocab:refines ex:Animal .", DOG_SHEET)
    assert [d for d in eng2.judges if str(d.iri).startswith("urn:lr:refines")]


def test_a_punned_node_gets_both_entailments(tmp_path):
    """A node used as a type *and* a predicate, refined once, gets both entailments -- the uniform read."""
    model = (PFX + "ex:p vocab:refines ex:q .")
    sheet = PFX + "ex:i a ex:p ; ex:p ex:v ."
    eng = make(tmp_path, model, sheet)
    g = eng.derived.graph
    assert any(True for _ in g.triples((EX.i, None, EX.q)))          # the type side fired
    assert any(True for _ in g.triples((EX.i, EX.q, EX.v)))          # the predicate side fired


def test_a_long_chain_is_reached_by_the_ordered_derive(tmp_path):
    """No closure: the ordered derive chains the edges, so A refines B refines C reaches C at load."""
    model = PFX + "ex:A vocab:refines ex:B . ex:B vocab:refines ex:C ."
    sheet = PFX + "ex:x a ex:A ."
    eng = make(tmp_path, model, sheet)
    g = eng.derived.graph
    assert any(True for _ in g.triples((EX.x, None, EX.C)))
    # one judge per edge per side: 2 edges x 2 sides
    assert n_refines(eng) == 4


def test_every_refines_judge_read_set_is_bounded(tmp_path):
    """D57: each judge is constant-predicate, so the read set is finite -- never ALL."""
    model = PFX + "ex:Dog vocab:refines ex:Animal . ex:likes vocab:refines ex:relatesTo ."
    eng = make(tmp_path, model, DOG_SHEET)
    judges = [d for d in eng.judges if str(d.iri).startswith("urn:lr:refines")]
    assert judges and all(ALL not in d.reads for d in judges)


def test_a_refinement_cycle_is_refused_at_load(tmp_path):
    """`a refines b` and `b refines a` is a cycle in the judge graph: a load error, not a hang (D38)."""
    model = PFX + "ex:A vocab:refines ex:B . ex:B vocab:refines ex:A ."
    with pytest.raises(ValueError, match="cycle"):
        make(tmp_path, model, PFX + "ex:x a ex:A .")


def test_a_self_loop_is_refused_at_load(tmp_path):
    """`a refines a` would read the triples it makes: refused by the judge order (D38)."""
    model = PFX + "ex:A vocab:refines ex:A ."
    with pytest.raises(ValueError, match="reads the triples it makes"):
        make(tmp_path, model, PFX + "ex:x a ex:A .")
