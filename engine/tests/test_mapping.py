"""The bridge (doc/notes/nl_mapping.md): a loaded model -> the matcher's inputs.

Slice 1 is the hub half -- a slot's surfaces include the labels of the roles bound to it, so a word
defined once in a hub surfaces the slot in every domain that binds the role (doc/notes/hubs.md
section 6). These are the properties the note pins; the shape/cue/name halves are the next slices.
"""

from __future__ import annotations

from rdflib import Graph, Namespace

from loopingrules.mapping import (build, lexicon, role_bindings, shacl_shapes, shapes,
                                   slot_surfaces, surfaces)
from loopingrules.semantic import outcome, parse

HUB = Namespace("https://loopingrules.org/hub#")
EX = Namespace("https://example.org/design#")
BUY = Namespace("https://example.org/buy#")

MODEL = """
@prefix hub:  <https://loopingrules.org/hub#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix ex:   <https://example.org/design#> .
@prefix buy:  <https://example.org/buy#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

# What a hub is: roles, and the words that name them (defined once).
hub:budget a hub:Role ; rdfs:label "budget" ; skos:altLabel "spending cap" .

# Two domains bind the same role to their own predicate -- one line each (the M+N claim).
ex:Design  hub:budget ex:designBudget .
buy:Request hub:budget buy:budget .

# A predicate nobody binds: only its own words.
ex:totalCost rdfs:label "total cost" .
"""


def model() -> Graph:
    g = Graph()
    g.parse(data=MODEL, format="turtle")
    return g


def test_a_role_surfaces_the_slot_it_is_bound_to():
    """The domain's predicate (ex:designBudget) is surfaced by the hub role's words, "budget" and
    "spending cap" -- not only by its own (unlabelled) name."""
    words = slot_surfaces(model(), EX.designBudget)
    assert "budget" in words and "spending cap" in words        # the role's label and synonym
    assert "designBudget" in words                              # and the slot's own local name


def test_one_role_serves_two_domains():
    """The same role, bound by two domains, surfaces *both* slots -- the word is defined once and
    inherited by every domain that binds it (what the hub pays for)."""
    g = model()
    assert "budget" in slot_surfaces(g, EX.designBudget)
    assert "budget" in slot_surfaces(g, BUY.budget)
    # the binding walk names, for each predicate, the class and the role it serves
    assert (EX.Design, HUB.budget) in role_bindings(g)[EX.designBudget]
    assert (BUY.Request, HUB.budget) in role_bindings(g)[BUY.budget]


def test_an_unbound_slot_keeps_only_its_own_words():
    """A predicate nobody binds is surfaced by its own label and local name alone -- no role leaks in."""
    assert set(slot_surfaces(model(), EX.totalCost)) == {"total cost", "totalCost"}


def test_a_term_with_no_label_still_has_its_local_name():
    """Surfaces always end with the local name, so a bare term is still nameable."""
    g = Graph()
    g.parse(data="@prefix ex: <https://example.org/design#> . ex:thing a ex:Kind .", format="turtle")
    assert surfaces([g], EX.thing) == ["thing"]


def test_the_lexicon_carries_each_terms_words_and_types():
    """The lexicon is the model's vocabulary: a term, the types it is an instance of, its surfaces."""
    entries = {term: (types, words) for term, types, words in lexicon(model())}
    assert str(HUB.budget) in entries
    assert entries[str(HUB.budget)][0] == ["Role"]              # hub:budget a hub:Role
    assert "budget" in entries[str(HUB.budget)][1]
    assert entries[str(EX.totalCost)][0] == []                  # typed by nothing


# --- the shapes half: SHACL (what may be stated) and the rules' read patterns (what is used) -----

MODEL_APP = """
@prefix lr:   <https://loopingrules.org/ns#> .
@prefix sh:   <http://www.w3.org/ns/shacl#> .
@prefix ex:   <https://example.org/design#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

ex:Design a rdfs:Class ; rdfs:label "design" .
ex:Capability a rdfs:Class ; rdfs:label "capability" .
ex:Risk a rdfs:Class ; rdfs:label "risk" .

# a SHACL node shape: what a design may carry (its label names the class, not the shape)
ex:DesignShape a sh:NodeShape ; sh:targetClass ex:Design ; rdfs:label "a design" ;
  sh:property [ sh:path ex:capability ; sh:class ex:Capability ] .

# a judge: what is reasoned over -- the read side becomes a shape
ex:flagged a lr:Judge ; rdfs:label "flagged designs" ;
  lr:query "CONSTRUCT { ?d ex:flagged true } WHERE { ?d a ex:Design ; ex:concerns ?r . ?r a ex:Risk }" .
"""


def app_graph() -> Graph:
    g = Graph()
    g.parse(data=MODEL_APP, format="turtle")
    return g


def test_shacl_shapes_come_from_the_node_shapes():
    """A property of a node shape is a shape: relation = the predicate, ports its class and the object's."""
    sh = shacl_shapes(app_graph())
    assert ("capability", "capability", {"subject": "Design", "object": "Capability"}) in sh


def test_a_rules_read_pattern_becomes_a_shape():
    """A judge reads `?d a Design ; concerns ?r . ?r a Risk`, so `concerns` is a shape: Design -> Risk."""
    sh = shapes(app_graph())
    assert ("concerns", "concerns", {"subject": "Design", "object": "Risk"}) in sh


def test_cues_are_seeded_from_the_predicates():
    """Every shape's relation is cued by its predicate's own words."""
    out = build(app_graph())
    assert "capability" in out["cues"]["capability"]
    assert "concerns" in out["cues"]["concerns"]


def test_the_lexicon_keeps_the_vocabulary_and_drops_the_scaffolding():
    """The node shape is scaffolding, not a word: its label ("a design") must not shadow the class."""
    terms = {t for t, _types, _words in build(app_graph())["lexicon"]}
    assert str(EX.Design) in terms and str(EX.Risk) in terms
    assert str(EX.DesignShape) not in terms


def test_a_sentence_parses_on_the_bridged_inputs():
    """The end to end: SHACL + the read pattern supply the shape, the lexicon the words."""
    out = build(app_graph())
    sentence = "the design concerns a risk"
    assert outcome(sentence, parse(sentence, out["lexicon"], out["shapes"], out["cues"],
                                   names=out["names"])) == "concerns"


def test_names_is_empty_until_the_form_is_decided():
    """A term that *names a shape* needs a declared definition edge; its form is open, so names is {}."""
    assert build(app_graph())["names"] == {}
