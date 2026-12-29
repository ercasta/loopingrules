"""The semantic matcher (`loopingrules.semantic`): the pure core shared by runtime NL input and pack
authoring (doc/notes/pack_authoring.md §1, doc/notes/matching.md). These are the unit properties the
probe (`bench_authoring.py`) exercises end to end."""

from __future__ import annotations

from loopingrules.semantic import (entities, outcome, parse, relation_kinds, rotated,
                                   rotated_names, unknown_words)

# (term, [types], [surfaces])
LEXICON = [
    ("ar:proj", ["Design"], ["design", "project"]),
    ("ar:Storage", ["Capability"], ["storage", "data store"]),
    ("ar:Auth", ["Capability"], ["auth"]),
    ("ar:Redundancy", ["Capability", "Risk"], ["redundancy"]),
    ("ar:Gateway", ["Component"], ["gateway", "api gateway"]),
]
# (name, relation, {port: type})
SHAPES = [
    ("missing", "absence", {"design": "Design", "capability": "Capability"}),
    ("duplicate", "count", {"subject": "Design", "component": "Component"}),
    ("singlePoint", "absence", {"design": "Design", "kind": "Risk"}),
]
CUES = {"absence": ["missing", "lacks", "without", "doesn't have"],
        "count": ["twice", "duplicated"]}


def test_maximal_munch_takes_the_longest_span():
    lex = [("m:rds", ["DB"], ["rds postgresql"]), ("m:pg", ["DB"], ["postgresql"])]
    got = {iri for iri, _t, _s in entities("rds postgresql is up", lex)}
    assert got == {"m:rds"}                       # the longer surface wins, the short one is dropped


def test_longest_cue_wins():
    cues = {"absence": ["need"], "drop": ["doesn't need"]}
    assert relation_kinds("a doesn't need b", cues) == {"drop"}   # the specific cue suppresses "need"


def test_a_shape_fires_when_cued_and_its_ports_are_filled():
    cands = parse("the design is missing auth", LEXICON, SHAPES, CUES)
    assert outcome("the design is missing auth", cands) == "missing"
    assert {c["binding"]["capability"] for c in cands} == {"ar:Auth"}
    assert all(c["cost"] == 0 for c in cands)


def test_the_outcomes():
    assert outcome("the budget is missing", parse("the budget is missing", LEXICON, SHAPES, CUES)) == "?none"
    plural = parse("the design is missing auth and storage", LEXICON, SHAPES, CUES)
    assert outcome("the design is missing auth and storage", plural) == "?plural"
    ambiguous = parse("the design is missing redundancy", LEXICON, SHAPES, CUES)
    assert outcome("the design is missing redundancy", ambiguous) == "?ambiguous"   # a polysemy


def test_a_name_lowers_to_its_shape_at_cost_one():
    names = {"m:soldier": ("missing", {"design": "ar:proj", "capability": "ar:Auth"})}
    lex = LEXICON + [("m:soldier", ["Soldier"], ["soldier"])]
    cands = parse("a soldier", lex, SHAPES, CUES, names=names)
    assert any(c["shape"] == "missing" and c["cost"] == 1 for c in cands)


def test_unknown_words_ignore_stopwords_and_covered_spans():
    assert unknown_words("the design needs a qwerty", LEXICON, CUES) == ["qwerty"]
    assert unknown_words("the design is missing auth", LEXICON, CUES) == []


def test_the_controls_reshape_the_maps():
    assert set(rotated(CUES)) == set(CUES)                                 # same kinds, shuffled words
    assert rotated(CUES) != CUES
    names = {"a": ("s1", {}), "b": ("s2", {})}
    assert rotated_names(names) == {"a": ("s2", {}), "b": ("s1", {})}
