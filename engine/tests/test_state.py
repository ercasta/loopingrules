"""The `state` pack: a place that holds one value, its aggregate **in process**, and the turn it subsumes.

A **state** declares its subject (`st:of`), the events that advance it (`st:event`, a **fixed** place) and
the values it runs through (its `st:cycle`). The **aggregate** -- how many events have applied, and where
that count sits in the cycle -- is a `COUNT` the rule language cannot express, so it is code; and it runs
**in process, during derive** (an **algorithm judge**, D59), with no subprocess and no sheet write. The
**value** is the *reasoning* (which cycle step the position names), so it is a `when / then` **rule**
(`st:current`). Turn is an instance: the same two places, produced on the state machine
(doc/notes/rule_triples.md section 5, doc/notes/state.md).
"""

from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, URIRef

from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.trust import TrustStore
from loopingrules.vocab import LR

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
ST = Namespace("https://loopingrules.org/state#")
TN = Namespace("https://loopingrules.org/turn#")
EX = Namespace("urn:ex:")
ST_COUNT = ST["count"]
ST_INDEX = ST["index"]


def _code():
    """The pack's tally code, imported directly (it is data the judge names, not an engine module)."""
    spec = importlib.util.spec_from_file_location("state_tally_code", EXAMPLES / "state" / "state_tally.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix st: <https://loopingrules.org/state#> . @prefix tn: <https://loopingrules.org/turn#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix ex: <urn:ex:> .\n')

SHEET = PFX + """
ex:phase a st:State ; st:of ex:job ;
  st:cycle [ st:at 0 ; st:holds ex:solid ] ,
            [ st:at 1 ; st:holds ex:liquid ] ,
            [ st:at 2 ; st:holds ex:gas ] .
ex:phase st:event ex:s1 , ex:s2 .
"""
STACK = PFX + """
ex:gaseous a lr:Judge ; rdfs:label "the job reached the gas phase" ; rl:law rl:Judge ;
  rl:when ( [ rl:s rl:v:s ; rl:p st:value ; rl:o ex:gas ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:s ; rl:p ex:gaseous ; rl:o true ] ] ) .
"""


# --- the code: the aggregate ---------------------------------------------------------------------

def test_the_code_counts_the_events_and_locates_the_cycle():
    triples = {(EX.s, ST.event, EX.m1), (EX.s, ST.event, EX.m2), (EX.s, ST.cycle, EX.e0),
               (EX.s, ST.cycle, EX.e1), (EX.s, ST.cycle, EX.e2)}
    facts = {(s, p, int(o)) for s, p, o in _code().tally(triples)}
    assert (EX.s, ST_COUNT, 2) in facts and (EX.s, ST_INDEX, 2) in facts


def test_the_code_wraps_within_the_cycle():
    triples = {(EX.s, ST.cycle, EX.e0), (EX.s, ST.cycle, EX.e1)}
    triples |= {(EX.s, ST.event, URIRef(f"urn:ex:m{i}")) for i in range(5)}   # 5 events, a 2-cycle
    facts = {p: int(o) for s, p, o in _code().tally(triples)}
    assert facts[ST_COUNT] == 5 and facts[ST_INDEX] == 1


def test_a_state_with_no_cycle_still_has_a_count():
    facts = {(s, p, int(o)) for s, p, o in _code().tally({(EX.s, ST.event, EX.m1)})}
    assert (EX.s, ST_COUNT, 1) in facts and not any(p == ST_INDEX for _s, p, _o in facts)


def test_a_state_with_no_events_sits_at_zero():
    facts = {(s, p, int(o)) for s, p, o in _code().tally({(EX.s, ST.cycle, EX.e0)})}
    assert (EX.s, ST_COUNT, 0) in facts and (EX.s, ST_INDEX, 0) in facts


# --- the pack: an algorithm judge, and the rule --------------------------------------------------

def _engine(root: Path) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    shutil.copytree(EXAMPLES / "state", root / "layers" / "state")
    (root / "model.ttl").write_text(STACK, encoding="utf-8")
    (root / "sheet.ttl").write_text(SHEET, encoding="utf-8")
    return Engine(Project.load(root, persist=False), approver=lambda _c: True,
                  trust=TrustStore(root, root / "trust.ttl"))


def _judge(eng: Engine, name: str):
    return next((j for j in eng.judges if str(j.iri).endswith(name)), None)


def test_the_pack_declares_an_algorithm_judge(tmp_path):
    judge = _judge(_engine(tmp_path), "tallies")
    assert judge.algorithm and judge.code.endswith("state_tally.py#tally")


def test_the_pack_provides_the_places(tmp_path):
    eng = _engine(tmp_path)
    provides = set(eng.model.objects(URIRef("urn:lr:package:state"), LR.provides))
    assert {ST.State, ST_COUNT, ST_INDEX, ST.value} <= provides


def test_the_judge_is_inert_until_approved(tmp_path):
    eng = _engine(tmp_path)
    assert eng.algorithm_notes()                                  # needs approval
    assert not list(eng.derived.graph.triples((EX.phase, ST_COUNT, None)))


def test_approved_it_derives_the_count_and_position(tmp_path):
    eng = _engine(tmp_path)
    eng.trust_algorithms()
    assert int(eng.view.value(EX.phase, ST_COUNT)) == 2           # two events
    assert int(eng.view.value(EX.phase, ST_INDEX)) == 2           # 2 mod 3


def test_the_rule_selects_the_value_from_the_cycle(tmp_path):
    eng = _engine(tmp_path)
    eng.trust_algorithms()
    assert (EX.phase, ST.value, EX.gas) in eng.view               # index 2 -> gas
    assert (EX.phase, EX.gaseous, Literal(True)) in eng.view      # a domain stacks on st:value


# --- subsumption: turn, re-expressed on the state machine, plays the game identically --------------

def _state_turn_model() -> str:
    src = (EXAMPLES / "turn" / "model.ttl").read_text(encoding="utf-8")
    head = PFX.replace("@prefix ex: <urn:ex:> .\n", "") + """
@prefix sh:  <http://www.w3.org/ns/shacl#> .
@prefix req: <https://loopingrules.org/request#> .

# the landing: a move -> the state's event place (the thin join a domain contributes)
tn:landsEvents a lr:Judge ; rdfs:label "land: a move -> the state's event" ; rl:law rl:Judge ;
  rl:when ( [ rl:s rl:v:s ; rl:p st:of   ; rl:o rl:v:g ]
            [ rl:s rl:v:m ; rl:p tn:game ; rl:o rl:v:g ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:s ; rl:p st:event ; rl:o rl:v:m ] ] ) .
tn:judgeTurns a lr:Judge ; rdfs:label "turns played" ; rl:law rl:Judge ;
  rl:when ( [ rl:s rl:v:s ; rl:p st:of    ; rl:o rl:v:g ]
            [ rl:s rl:v:s ; rl:p st:count ; rl:o rl:v:n ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:g ; rl:p tn:turns ; rl:o rl:v:n ] ] ) .
tn:judgeTurn a lr:Judge ; rdfs:label "whose turn" ; rl:law rl:Judge ;
  rl:when ( [ rl:s rl:v:s ; rl:p st:of    ; rl:o rl:v:g ]
            [ rl:s rl:v:s ; rl:p st:value ; rl:o rl:v:p ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:g ; rl:p tn:turnOf ; rl:o rl:v:p ] ] ) .

"""
    return head + src[src.index("# A move is one turn"):]


def _states_for(eng: Engine) -> set:
    """One state per round: the cycle is the players in play order; the state is *about* the game."""
    out = set()
    for game in set(eng.sheet.subjects(TN.startWith, None)):
        starter = eng.sheet.value(game, TN.startWith)
        cycle = [starter] + [p for p in eng.sheet.objects(game, TN.player) if p != starter]
        state = URIRef(f"urn:state:{str(game).rsplit('#', 1)[-1]}")
        out.add((state, RDF.type, ST.State))
        out.add((state, ST.of, game))
        for i, v in enumerate(cycle):
            el = URIRef(f"urn:state:{str(game).rsplit('#', 1)[-1]}/{i}")
            out |= {(el, ST.at, Literal(i)), (el, ST.holds, v), (state, ST.cycle, el)}
    return out


def _play(eng: Engine, snapshots: list, limit: int = 400) -> list:
    seq = []
    for _ in range(limit):
        snapshots.append({(str(g).rsplit("#", 1)[-1], str(p).rsplit("#", 1)[-1])
                          for g, p in eng.view.subject_objects(TN.turnOf)})
        result = eng.step()
        if result.status != "applied":
            return seq
        record = next((r for r in result.report.records if r.status == "chosen"), None)
        if record is None:
            return seq
        b = record.bindings
        seq.append((str(b.get("g")).rsplit("#", 1)[-1], record.proposer,
                    str(b.get("cell")).rsplit("#", 1)[-1], str(b.get("p")).rsplit("#", 1)[-1]))
    return seq


def test_state_subsumes_turn(tmp_path):
    """The bar: re-express turn on the state machine and the shipping tic-tac-toe plays the same game,
    with the same `tn:turnOf` at every tick -- subsumption, not a fork."""
    app = EXAMPLES / "tic-tac-toe"
    ship_turns = []
    ship_seq = _play(Engine(Project.load(app, persist=False), approver=lambda _c: True), ship_turns)

    root = tmp_path / "app"
    shutil.copytree(app, root)
    shutil.rmtree(root / "layers" / "grid" / "__pycache__", ignore_errors=True)
    (root / "layers" / "turn" / "model.ttl").write_text(_state_turn_model(), encoding="utf-8")
    shutil.copytree(EXAMPLES / "state", root / "layers" / "state")
    eng = Engine(Project.load(root, persist=False), approver=lambda _c: True,
                 trust=TrustStore(root, root / "trust.ttl"))
    eng.edit(add=_states_for(eng))
    eng.trust_algorithms()
    state_turns = []
    state_seq = _play(eng, state_turns)

    assert ship_seq and state_seq
    assert state_seq == ship_seq
    assert state_turns == ship_turns
