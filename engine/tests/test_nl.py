"""Runtime NL input (`loopingrules/nl.py`, `doc/notes/nl_mapping.md`): a sentence -> triples about a
focus, from the model's shapes and its vocabulary.

The model declares what may be *stated* by flagging a property shape `lr:input true` (no separate
registry). A datatype slot is filled only when a word names it -- the predicate's own words, or a hub
role bound to it -- so the hub is what lets "budget 40" fill this domain's slot.
"""

from __future__ import annotations

from rdflib import Literal, Namespace

from loopingrules import mapping, nl
from loopingrules.engine import Engine
from loopingrules.project import Project

EX = Namespace("https://example.org/design#")

MODEL = """
@prefix lr:   <https://loopingrules.org/ns#> .
@prefix sh:   <http://www.w3.org/ns/shacl#> .
@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .
@prefix hub:  <https://loopingrules.org/hub#> .
@prefix ex:   <https://example.org/design#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

# a hub role, bound by this domain to its own predicate: the word "budget" lives in the hub
hub:budget a hub:Role ; rdfs:label "budget" .
ex:Design hub:budget ex:spendLimit .

ex:Design a rdfs:Class ; rdfs:label "design" .
ex:Hosting a rdfs:Class ; rdfs:label "hosting" .
ex:Cloud a ex:Hosting ; rdfs:label "cloud" .
ex:Auth a ex:Hosting ; rdfs:label "auth" .

# what a person may state (lr:input true); ex:selected is not flagged, so it is not input
ex:DesignShape a sh:NodeShape ; sh:targetClass ex:Design ;
  sh:property [ sh:path ex:hosting ; sh:class ex:Hosting ; lr:input true ] ;
  sh:property [ sh:path ex:spendLimit ; sh:datatype xsd:integer ; lr:input true ] ;
  sh:property [ sh:path ex:selected ] .
"""

SHEET = "@prefix ex: <https://example.org/design#> . ex:d a ex:Design ."


def make(tmp_path) -> Engine:
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "model.ttl").write_text(MODEL)
    (tmp_path / "sheet.ttl").write_text(SHEET)
    return Engine(Project.load(tmp_path, persist=False))


def test_a_sentence_fills_a_focus(tmp_path):
    """The instances of a sh:class slot are matched by their words; the datatype slot by its word."""
    eng = make(tmp_path)
    t = set(nl.convert(eng, "cloud and auth, budget 40", EX.d)["triples"])
    assert (EX.d, EX.hosting, EX.Cloud) in t
    assert (EX.d, EX.hosting, EX.Auth) in t
    assert (EX.d, EX.spendLimit, Literal(40)) in t


def test_the_hub_word_names_the_slot(tmp_path):
    """The predicate is `ex:spendLimit` with no label; "budget" is the *hub role*, so only the hub
    surfaces the slot -- the concrete payoff of `mapping.slot_surfaces`."""
    eng = make(tmp_path)
    assert (EX.d, EX.spendLimit, Literal(40)) in set(nl.convert(eng, "budget 40", EX.d)["triples"])
    # a word nobody binds does not name the slot, so a bare number is not enough
    assert nl.convert(eng, "cost 40", EX.d)["triples"] == []
    assert nl.convert(eng, "40", EX.d)["triples"] == []


def test_only_flagged_properties_are_input(tmp_path):
    """`lr:input true` is the declaration: a property the shape allows but does not flag is not
    offered for input (the engine may write it; a person may not)."""
    eng = make(tmp_path)
    assert set(mapping.input_paths(eng.shapes, EX.Design)) == {EX.hosting, EX.spendLimit}
    assert nl.convert(eng, "ex:selected true", EX.d)["triples"] == []


def test_a_sentence_matches_an_instance_by_a_label(tmp_path):
    """A sh:class slot's instances are matched by their labels (an altLabel would work the same)."""
    eng = make(tmp_path)
    t = set(nl.convert(eng, "we need auth", EX.d)["triples"])
    assert (EX.d, EX.hosting, EX.Auth) in t and (EX.d, EX.hosting, EX.Cloud) not in t
