"""Subsumption: the safe translation (doc/notes/subsumption.md).

`rdfs:subClassOf` / `rdfs:subPropertyOf` are always on -- an instance of a subclass *is* the
superclass. They are materialized as **derived triples** by compiled judges, so a rule over a general
type fires on a specific one, with no change to matching.
"""

from __future__ import annotations

from rdflib import Graph, Literal, Namespace, RDF

from loopingrules import taxonomy
from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.vocab import LR

EX = Namespace("https://example.org/")
PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

# A judge that wakes a proposer from a plain flag (not from a type, so the subsumption order does not
# matter); the proposer's own `lr:where` reads the *general* type, which subsumption makes true.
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


def test_a_rule_over_a_superclass_fires_on_a_subclass(tmp_path):
    """`?x a ex:Animal` matches a `Dog` once `Dog ⊑ Animal` is materialized."""
    eng = make(tmp_path, PFX + READY + TAG_ANIMAL + "ex:Dog rdfs:subClassOf ex:Animal .", DOG_SHEET)
    assert eng.step().status == "applied"
    assert eng.sheet.value(EX.rex, EX.tagged) == Literal(True)


def test_without_the_hierarchy_nothing_fires(tmp_path):
    """No `subClassOf`, no derived type: the pose succeeds by *ignoring* a rule that should not fire."""
    eng = make(tmp_path, PFX + READY + TAG_ANIMAL, DOG_SHEET)
    assert eng.step().status == "done"
    assert eng.sheet.value(EX.rex, EX.tagged) is None


def test_a_rule_over_a_superproperty_fires_on_a_subproperty(tmp_path):
    """`?s ex:relatesTo ?o` matches `ex:likes` once `likes ⊑ relatesTo` is materialized."""
    eng = make(tmp_path, PFX + READY + NOTE_RELATES + "ex:likes rdfs:subPropertyOf ex:relatesTo .",
               LIKES_SHEET)
    assert eng.step().status == "applied"
    assert eng.sheet.value(EX.a, EX.noted) == EX.b


def test_a_model_with_no_hierarchy_adds_no_judges(tmp_path):
    """The engine only compiles subsumption judges when the model declares a hierarchy (unchanged)."""
    eng = make(tmp_path, PFX + READY + TAG_ANIMAL, DOG_SHEET)
    assert not [d for d in eng.judges if str(d.iri).startswith("urn:lr:subsumption")]

    eng2 = make(tmp_path / "sub", PFX + READY + TAG_ANIMAL + "ex:Dog rdfs:subClassOf ex:Animal .", DOG_SHEET)
    assert [d for d in eng2.judges if str(d.iri).startswith("urn:lr:subsumption")]


def test_the_closure_is_transitive():
    """A chain A ⊑ B ⊑ C gives A the ancestors {B, C} -- so one judge per (sub, super) pair suffices."""
    g = Graph()
    g.parse(data="@prefix ex: <https://example.org/> . "
                 "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
                 "ex:A rdfs:subClassOf ex:B . ex:B rdfs:subClassOf ex:C .", format="turtle")
    classes, properties = taxonomy.subsumption(g)
    assert classes[EX.A] == {EX.B, EX.C}
    assert classes[EX.B] == {EX.C}
    assert properties == {}
    # one judge per pair: A->B, A->C, B->C
    assert len(list(taxonomy.judges(g).subjects(RDF.type, LR.Judge))) == 3


def test_a_cycle_terminates_and_a_term_is_not_its_own_ancestor():
    g = Graph()
    g.parse(data="@prefix ex: <https://example.org/> . "
                 "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
                 "ex:A rdfs:subClassOf ex:B . ex:B rdfs:subClassOf ex:A .", format="turtle")
    classes, _ = taxonomy.subsumption(g)
    assert classes[EX.A] == {EX.B} and classes[EX.B] == {EX.A}
