"""Rules as data: the `when / then` reader, its direct matcher, and the edits (doc/notes/rule_triples.md).

A condition is a pattern of triples (variables are `rl:v:*` IRIs); the engine matches it directly --
no query is rendered -- and applies the `add` edits. F0 by construction, and bounded (D57).
"""

from __future__ import annotations

import pytest
from rdflib import Graph, Literal, Namespace, RDF

from loopingrules import rules as R
from loopingrules.readsets import ALL

EX = Namespace("urn:ex:")
PFX = ('@prefix rl: <https://loopingrules.org/rl#> . @prefix ex: <urn:ex:> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n')

IN_LINE = PFX + """
ex:inLine a rl:Rule ; rl:law rl:Judge ;
  rl:when ( [ rl:s rl:v:c ; rl:p rdf:type ; rl:o ex:Cell ]
            [ rl:s rl:v:c ; rl:p ex:onLine ; rl:o ex:L1 ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:c ; rl:p ex:inLine ; rl:o true ] ] ) .
"""

SHEET = PFX + """
ex:c1 a ex:Cell ; ex:onLine ex:L1 .
ex:c2 a ex:Cell ; ex:onLine ex:L2 .
ex:c3 ex:onLine ex:L1 .
"""


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


def _rule(ttl: str = IN_LINE) -> R.Rule:
    return R.load_rules(_graph(ttl))[0]


# --- the reader -------------------------------------------------------------------------------

def test_a_rule_reads_into_data():
    r = _rule()
    assert r.law == "Judge"
    assert len(r.when.triples) == 2
    assert r.when.variables == {R.RL["v:c"]}
    assert [e.op for e in r.then] == ["add"]


def test_the_read_set_is_bounded_and_f0():
    r = _rule()
    assert ALL not in r.when.reads                       # a constant predicate: bounded (D57)
    assert (RDF.type, EX.Cell) in r.when.reads
    assert EX.onLine in r.when.reads
    assert R.tier(r) == "F0"                             # by construction


# --- the direct match -------------------------------------------------------------------------

def test_the_direct_match_derives_the_expected_facts():
    r = _rule()
    facts = R.derive(r, _graph(SHEET))
    assert facts == {(EX.c1, EX.inLine, Literal(True))}   # only c1 is a Cell on L1


def test_a_three_triple_join():
    ttl = PFX + """
ex:reachable a rl:Rule ; rl:law rl:Judge ;
  rl:when ( [ rl:s rl:v:a ; rl:p ex:link ; rl:o rl:v:b ]
            [ rl:s rl:v:b ; rl:p ex:link ; rl:o rl:v:c ]
            [ rl:s rl:v:c ; rl:p ex:link ; rl:o rl:v:d ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:a ; rl:p ex:reaches ; rl:o rl:v:d ] ] ) .
"""
    sheet = PFX + "ex:n1 ex:link ex:n2 . ex:n2 ex:link ex:n3 . ex:n3 ex:link ex:n4 ."
    assert R.derive(_rule(ttl), _graph(sheet)) == {(EX.n1, EX.reaches, EX.n4)}


def test_the_match_binds_a_shared_variable_for_real():
    """A pattern that shares a variable between two triples matches only when they agree."""
    sheet = PFX + "ex:c1 a ex:Cell ; ex:onLine ex:L2 ."   # a Cell, but not on L1
    assert R.derive(_rule(), _graph(sheet)) == set()


# --- the refusals -----------------------------------------------------------------------------

def test_a_variable_predicate_is_refused():
    ttl = PFX + """
ex:any a rl:Rule ; rl:law rl:Judge ;
  rl:when ( [ rl:s rl:v:x ; rl:p rl:v:p ; rl:o rl:v:y ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:x ; rl:p ex:seen ; rl:o rl:v:y ] ] ) .
"""
    with pytest.raises(ValueError, match="variable predicate"):
        R.load_rules(_graph(ttl))


def test_an_unsafe_head_is_refused():
    """An `add` variable the condition never binds would derive an unbound triple."""
    ttl = PFX + """
ex:bad a rl:Rule ; rl:law rl:Judge ;
  rl:when ( [ rl:s rl:v:x ; rl:p rdf:type ; rl:o ex:Cell ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:x ; rl:p ex:has ; rl:o rl:v:unbound ] ] ) .
"""
    with pytest.raises(ValueError, match="never binds"):
        R.load_rules(_graph(ttl))


def test_an_action_reads_its_removes_too():
    ttl = PFX + """
ex:mark a rl:Rule ; rl:law rl:Action ;
  rl:when ( [ rl:s rl:v:c ; rl:p ex:onLine ; rl:o ex:L1 ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:c ; rl:p ex:marked ; rl:o true ] ]
            [ rl:remove [ rl:s rl:v:c ; rl:p ex:onLine ; rl:o ex:L1 ] ] ) .
"""
    r = _rule(ttl)
    assert r.law == "Action"
    assert [e.op for e in r.then] == ["add", "remove"]      # the program is ordered (an RDF list)


# --- the comparison (a filter in the condition) -------------------------------------------------

OVER = PFX + """
ex:over a rl:Rule ; rl:law rl:Judge ;
  rl:when ( [ rl:s rl:v:t ; rl:p ex:spend ; rl:o rl:v:s ]
            [ rl:s rl:v:t ; rl:p ex:budget ; rl:o rl:v:b ]
            [ rl:s rl:v:s ; rl:op rl:gt ; rl:o rl:v:b ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:t ; rl:p ex:over ; rl:o true ] ] ) .
"""
SPEND = PFX + "ex:t1 ex:spend 20 ; ex:budget 10 . ex:t2 ex:spend 20 ; ex:budget 30 ."


def test_a_comparison_reads_into_a_filter():
    r = _rule(OVER)
    assert len(r.when.triples) == 2                       # the comparison is not a triple pattern
    assert [op for op, _l, _r in r.when.filters] == ["gt"]
    assert r.when.variables == {R.RL["v:t"], R.RL["v:s"], R.RL["v:b"]}


def test_a_comparison_filters_the_match():
    """Only t1 spends more than its budget."""
    assert R.derive(_rule(OVER), _graph(SPEND)) == {(EX.t1, EX.over, Literal(True))}


def test_a_comparison_adds_no_read_key():
    # the comparison's variables are bound by the triples, so the read set is the triples' alone
    r = _rule(OVER)
    assert r.when.reads == frozenset({EX.spend, EX.budget})


def test_the_comparison_agrees_with_its_sparql_twin():
    twin = ("PREFIX ex: <urn:ex:> CONSTRUCT { ?t ex:over true } "
            "WHERE { ?t ex:spend ?s ; ex:budget ?b . FILTER(?s > ?b) }")
    assert R.derive(_rule(OVER), _graph(SPEND)) == set(_graph(SPEND).query(twin).graph)


def test_an_unknown_comparison_is_refused():
    ttl = PFX + """
ex:bad a rl:Rule ; rl:law rl:Judge ;
  rl:when ( [ rl:s rl:v:t ; rl:p ex:spend ; rl:o rl:v:s ]
            [ rl:s rl:v:s ; rl:op rl:nope ; rl:o 3 ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:t ; rl:p ex:x ; rl:o true ] ] ) .
"""
    with pytest.raises(ValueError, match="unknown comparison"):
        R.load_rules(_graph(ttl))


def test_an_incomparable_comparison_matches_nothing():
    """An operand that is not a number just does not match -- like a FILTER, never an error."""
    assert R.derive(_rule(OVER), _graph(PFX + 'ex:t1 ex:spend "lots" ; ex:budget 10 .')) == set()


# --- the behavioural control (the SPARQL twin) -------------------------------------------------

def test_the_rule_derives_the_same_facts_as_its_sparql_twin():
    """The point of the slice: a rule as data must mean the same as the judge it replaces."""
    twin = ("PREFIX ex: <urn:ex:> CONSTRUCT { ?c ex:inLine true } "
            "WHERE { ?c a ex:Cell . ?c ex:onLine ex:L1 }")
    via_sparql = set(_graph(SHEET).query(twin).graph)
    assert R.derive(_rule(), _graph(SHEET)) == via_sparql


# --- the run verb: a fixpoint (flow is not a judge) -------------------------------------------

FLOW_PACK = PFX + """
ex:reacts a rl:Rule ; rl:law rl:Action ;
  rl:when ( [ rl:s rl:v:m ; rl:p ex:has ; rl:o rl:v:a ]
            [ rl:s rl:v:m ; rl:p ex:has ; rl:o rl:v:b ]
            [ rl:s rl:v:r ; rl:p ex:of ; rl:o rl:v:a ]
            [ rl:s rl:v:r ; rl:p ex:and ; rl:o rl:v:b ]
            [ rl:s rl:v:r ; rl:p ex:gives ; rl:o rl:v:p ] ) ;
  rl:then ( [ rl:remove [ rl:s rl:v:m ; rl:p ex:has ; rl:o rl:v:a ] ]
            [ rl:remove [ rl:s rl:v:m ; rl:p ex:has ; rl:o rl:v:b ] ]
            [ rl:add    [ rl:s rl:v:m ; rl:p ex:has ; rl:o rl:v:p ] ] ) .

ex:flows a rl:Rule ; rl:law rl:Action ;
  rl:when ( [ rl:s rl:v:x ; rl:p ex:pours ; rl:o rl:v:y ]
            [ rl:s rl:v:x ; rl:p ex:has ; rl:o rl:v:m ] ) ;
  rl:then ( [ rl:remove [ rl:s rl:v:x ; rl:p ex:has ; rl:o rl:v:m ] ]
            [ rl:add    [ rl:s rl:v:y ; rl:p ex:has ; rl:o rl:v:m ] ] ) .
"""

FLOW_SHEET = PFX + """
ex:A ex:pours ex:B . ex:C ex:pours ex:B .
ex:A ex:has ex:h . ex:A ex:has ex:o . ex:C ex:has ex:d .
ex:r1 ex:of ex:h ; ex:and ex:o ; ex:gives ex:w .
ex:r2 ex:of ex:w ; ex:and ex:d ; ex:gives ex:mud .
"""


def _name(rule) -> str:
    return str(rule.iri).rsplit(":", 1)[-1]


def test_apply_gives_inserts_and_deletes():
    reacts = next(r for r in R.load_rules(_graph(FLOW_PACK)) if _name(r) == "reacts")
    inserts, deletes = R.apply(reacts, _graph(FLOW_SHEET))
    assert (EX.A, EX.has, EX.w) in inserts          # hydrogen + oxygen -> water
    assert (EX.A, EX.has, EX.h) in deletes


def test_run_carries_a_flow_to_a_fixpoint():
    """A flow reads `has` and writes `has` (not a judge, D38); the `run` verb iterates it."""
    rules = R.load_rules(_graph(FLOW_PACK))
    ordered = sorted(rules, key=lambda r: 0 if _name(r) == "reacts" else 1)
    derived = R.run(ordered, _graph(FLOW_SHEET))
    assert (EX.B, EX.has, EX.mud) in derived         # water + dirt = mud, through the flow
