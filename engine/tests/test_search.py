"""The delta stack and the search over readings (doc/notes/interpretations.md)."""

from __future__ import annotations

from pathlib import Path

from rdflib import Graph, Namespace, RDF, URIRef

from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.search import derive
from loopingrules.store import DeltaStack, prologue

EX = Namespace("urn:ex:")

PACKAGE = """
@prefix lr:      <https://loopingrules.org/ns#> .
@prefix dcterms: <http://purl.org/dc/terms/> .
<urn:lr:package:probe> a lr:Package ; dcterms:title "probe" ; lr:version "0.1.0" .
"""

MODEL = """
@prefix ex:   <urn:ex:> .
@prefix lr:   <https://loopingrules.org/ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

ex:doubled a lr:Judge ; rdfs:label "double the value" ;
  lr:query "CONSTRUCT { ?x ex:doubled ?d } WHERE { ?x ex:value ?v . BIND(?v * 2 AS ?d) }" .

ex:rawIsNumber a lr:Translation ; rdfs:label "a raw count is a number" ;
  lr:query "CONSTRUCT { ?x ex:number ?v } WHERE { ?x ex:raw ?v }" .
ex:numberIsValue a lr:Translation ; rdfs:label "a number is a value" ;
  lr:query "CONSTRUCT { ?x ex:value ?v } WHERE { ?x ex:number ?v }" .
ex:colorIsValue a lr:Translation ; rdfs:label "a colour is a value (a dead end)" ;
  lr:query "CONSTRUCT { ?x ex:value ?c } WHERE { ?x ex:color ?c }" .
"""

SHEET = """
@prefix ex: <urn:ex:> .
ex:a ex:raw 21 .
ex:a ex:color 7 .
"""


# --- the delta stack -------------------------------------------------------------------------

def test_delta_stack_folds_and_pops():
    base = Graph()
    a, c = (EX.s, EX.p, URIRef("urn:ex:a")), (EX.s, EX.p, URIRef("urn:ex:c"))
    base.add(a)
    st = DeltaStack(base)
    assert set(st.graph()) == {a}
    st.push(set(), {c})                     # a reading: add a new triple
    assert c in st.graph()
    st.push({a}, set())                     # a move: delete a base triple
    assert a not in st.graph()
    st.push(set(), {a})                     # re-add it: the deltas cancel (the net)
    assert a in st.graph()
    assert st.changes() == (set(), {c})     # only net new is c
    st.pop()
    st.pop()                                # surrender twice: back to just {c} added
    assert a in st.graph() and c in st.graph()
    st.pop()
    assert c not in st.graph()
    assert set(st.graph()) == {a}
    assert set(base) == {a}                 # the base was never touched


# --- the search ------------------------------------------------------------------------------

def _engine(root: Path, model: str = MODEL, sheet: str = SHEET) -> Engine:
    (root / "package.ttl").write_text(PACKAGE, encoding="utf-8")
    (root / "model.ttl").write_text(model, encoding="utf-8")
    (root / "sheet.ttl").write_text(sheet, encoding="utf-8")
    return Engine(Project.load(root, persist=False))


def _goal(v) -> bool:  # `?v * 2` yields an xsd:decimal, so compare numerically
    return any(float(o) == 42.0 for (_, _, o) in v.triples((EX.a, EX.doubled, None)))


def test_search_finds_the_reading_without_touching_the_sheet(tmp_path):
    eng = _engine(tmp_path)
    before = set(eng.sheet)
    found = eng.search(_goal, max_depth=2)
    assert found is not None
    assert [s.kind for s in found.steps] == ["read", "read"]
    assert set(eng.sheet) == before            # the tree is virtual
    assert found.steps[0].name == "a raw count is a number"


def test_search_returns_the_honest_stall(tmp_path):
    eng = _engine(tmp_path)
    assert eng.search(_goal, max_depth=1) is None   # too shallow to reach the goal
    eng.set_translations(False)
    assert eng.search(_goal, max_depth=2) is None    # no readings at all


# --- the search's own derive reaches a chain of any length (wire 2, D61) ----------------------

CHAIN_MODEL = ("@prefix ex: <urn:ex:> . @prefix lr: <https://loopingrules.org/ns#> . "
               "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
               + "\n".join(
                   f'ex:c{i} a lr:Judge ; rdfs:label "chain {i}" ; '
                   f'lr:query "CONSTRUCT {{ ?x a ex:c{i + 1} }} WHERE {{ ?x a ex:c{i} }}" .'
                   for i in range(12)) + "\n")

CHAIN_SHEET = "@prefix ex: <urn:ex:> .\nex:x a ex:c0 .\n"


def test_the_search_derive_reaches_a_long_chain(tmp_path):
    """The search's own derive adds each ordered judge's output at once, so a single pass reaches a
    chain of any length. It was a fixpoint with a round budget that stopped at L = 7; a 12-link chain
    pins that the horizon is gone."""
    eng = _engine(tmp_path, CHAIN_MODEL, CHAIN_SHEET)
    judges = [d for d in eng.judges if not d.algorithm]
    derived, _fired = derive(eng.sheet, judges, prologue(eng.model, eng.sheet))
    assert (EX.x, RDF.type, EX.c12) in derived


# --- the search over moves (actions in the overlay) ------------------------------------------

COUNTER_MODEL = """
@prefix ex:   <urn:ex:> .
@prefix lr:   <https://loopingrules.org/ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

ex:jump a lr:ActionProposer ; rdfs:label "jump to ten" ;
  lr:where "?c ex:steps ?n" ;
  lr:consideration [ lr:pattern "?c ex:steps ?n" ; lr:weight 5 ] ;
  lr:params "c" ;
  lr:delete "?c ex:steps ?n ." ; lr:insert "?c ex:steps 10 ." .

ex:inc a lr:ActionProposer ; rdfs:label "add one" ;
  lr:where "?c ex:steps ?n . BIND(?n + 1 AS ?m)" ;
  lr:consideration [ lr:pattern "?c ex:steps ?n" ; lr:weight 1 ] ;
  lr:params "c" ;
  lr:delete "?c ex:steps ?n ." ; lr:insert "?c ex:steps ?m ." .
"""

COUNTER_SHEET = """
@prefix ex: <urn:ex:> .
ex:c ex:steps 0 .
"""


def test_search_plans_with_moves(tmp_path):
    eng = _engine(tmp_path, COUNTER_MODEL, COUNTER_SHEET)
    goal = lambda v: any(float(o) == 3.0 for (_, _, o) in v.triples((EX.c, EX.steps, None)))  # noqa: E731
    before = set(eng.sheet)
    plan = eng.search(goal, max_depth=3, include_moves=True)
    assert plan is not None
    assert [s.kind for s in plan.steps] == ["move", "move", "move"]
    assert set(eng.sheet) == before                  # the plan is not applied
    assert eng.search(goal, max_depth=3, include_moves=False) is None   # readings alone cannot


# --- the tick searches (a stalled tick, not one greedy pass) ---------------------------------

# The order matters: a stalled tick first tries the greedy depth-1 read (recency, here IRI order),
# which reads `ex:numberIsValue` before its prerequisite `ex:rawIsNumber` and so never chains them.
# The search forks, gets the raw->number hop, then the number->value hop, and reaches the goal.
TICK_MODEL = """
@prefix ex:   <urn:ex:> .
@prefix lr:   <https://loopingrules.org/ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

ex:doubled a lr:Judge ; rdfs:label "double the value" ;
  lr:query "CONSTRUCT { ?x ex:doubled ?d } WHERE { ?x ex:value ?v . BIND(?v * 2 AS ?d) }" .

ex:numberIsValue a lr:Translation ; rdfs:label "a number is a value" ;
  lr:query "CONSTRUCT { ?x ex:value ?v } WHERE { ?x ex:number ?v }" .
ex:rawIsNumber a lr:Translation ; rdfs:label "a raw count is a number" ;
  lr:query "CONSTRUCT { ?x ex:number ?v } WHERE { ?x ex:raw ?v }" .

ex:take a lr:ActionProposer ; rdfs:label "take the doubled 42" ;
  lr:where "?x ex:doubled ?d . FILTER(?d = 42)" ;
  lr:consideration [ lr:pattern "?x ex:doubled ?d" ; lr:weight 1 ] ;
  lr:params "x" ;
  lr:insert "?x ex:taken true" .

lr:translations lr:depth 2 .
"""

TICK_SHEET = """
@prefix ex: <urn:ex:> .
ex:a ex:raw 21 .
"""


def test_a_stalled_tick_searches_the_readings(tmp_path):
    eng = _engine(tmp_path, TICK_MODEL, TICK_SHEET)
    # the greedy depth-1 read finds only the first hop -- and in IRI order it looks at
    # `numberIsValue` before its prerequisite, so it can never chain them.
    _read, used = eng._translate()
    assert [t.name for t in used] == ["a raw count is a number"]
    # the search (the tick's fallback) reaches the goal the greedy pass cannot.
    best, report = eng.decide_actions()
    assert best is not None and best.operation.name == "take the doubled 42"
    assert report.translated == ["a raw count is a number", "a number is a value"]
    assert report.explored > 0


def test_the_winning_reading_chain_is_recorded(tmp_path):
    (tmp_path / "package.ttl").write_text(PACKAGE, encoding="utf-8")
    (tmp_path / "model.ttl").write_text(TICK_MODEL, encoding="utf-8")
    (tmp_path / "sheet.ttl").write_text(TICK_SHEET, encoding="utf-8")
    eng = Engine(Project.load(tmp_path, persist=True), activity_path=tmp_path / "activity.jsonl")
    assert eng.step().status == "applied"
    [rec] = eng.activity_log()
    # D52: the chain the decision leaned on is durable, pinned with the flat depth (translations.md §4)
    assert rec["choice"]["readings"] == ["a raw count is a number", "a number is a value"]
    assert rec["readings"]["depth"] == 2


# --- the judges are based on the readings (doc/notes/interpretations.md §3) -------------------

# A reading that wakes a **judge** (not the proposer directly): the translation reads `ex:raw` as
# `ex:concept`; a judge turns that into `ex:ready`; the proposer listens to that judge and reads its
# fact. The judges must be computed on the *read* state -- the tick's own pre-search judge outputs
# would leave the proposer asleep, and the tick would stall.
JUDGE_MODEL = """
@prefix ex:   <urn:ex:> .
@prefix lr:   <https://loopingrules.org/ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

ex:rawIsConcept a lr:Translation ; rdfs:label "a raw count is a concept" ;
  lr:query "CONSTRUCT { ?x ex:concept ?v } WHERE { ?x ex:raw ?v }" .

ex:ready a lr:Judge ; rdfs:label "a concept is ready" ;
  lr:query "CONSTRUCT { ?x ex:ready true } WHERE { ?x ex:concept ?v }" .

ex:do a lr:ActionProposer ; rdfs:label "do it" ;
  lr:listensTo ex:ready ;
  lr:where "?x ex:ready true" ;
  lr:consideration [ lr:pattern "?x ex:ready true" ; lr:weight 1 ] ;
  lr:params "x" ;
  lr:insert "?x ex:done true" .

lr:translations lr:depth 1 .
"""

JUDGE_SHEET = """
@prefix ex: <urn:ex:> .
ex:a ex:raw 1 .
"""


def test_a_reading_wakes_a_judge_that_wakes_the_proposer(tmp_path):
    eng = _engine(tmp_path, JUDGE_MODEL, JUDGE_SHEET)
    best, report = eng.decide_actions()
    assert best is not None and best.operation.name == "do it"
    assert report.translated == ["a raw count is a concept"]
    chosen = next(r for r in report.records if r.status == "chosen")
    # the judge the reading woke is named as the reason the proposer woke
    assert [name for name, _ in chosen.woken_by] == ["a concept is ready"]
