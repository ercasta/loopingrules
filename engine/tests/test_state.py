"""The `state` pack: a place that holds one value, and the machine that keeps it.

A **state** declares its subject (`st:of`), the events that advance it (`st:counts`) and the values it
runs through (its `st:cycle`). The **aggregate** -- how many events have applied, and where that count
sits in the cycle -- is a `COUNT` the rule language cannot express, so it is a **pure tool**
(`st:tally`); the **value** is the *reasoning* (which cycle step the position names), so it is a
`when / then` **rule** (`st:current`). And `turn` -- the alternation a game reads -- is an instance: the
same two places, produced on the state machine (doc/notes/rule_triples.md section 5, waists.md).
"""

from __future__ import annotations

import shutil
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, URIRef

from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.tools import state_tally
from loopingrules.vocab import LR

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
ST = Namespace("https://loopingrules.org/state#")
TN = Namespace("https://loopingrules.org/turn#")
EX = Namespace("urn:ex:")
# `count` / `index` collide with `str` methods, so name them explicitly (as the tools do).
ST_COUNT = URIRef(str(ST) + "count")
ST_INDEX = URIRef(str(ST) + "index")

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix st: <https://loopingrules.org/state#> . @prefix tn: <https://loopingrules.org/turn#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix ex: <urn:ex:> .\n')

STATES = PFX + """
ex:phase a st:State ; st:of ex:job ; st:counts ex:step ;
  st:cycle [ st:at 0 ; st:holds ex:solid ] ,
            [ st:at 1 ; st:holds ex:liquid ] ,
            [ st:at 2 ; st:holds ex:gas ] .
ex:idle  a st:State ; st:of ex:idlejob ; st:counts ex:step ;
  st:cycle [ st:at 0 ; st:holds ex:solid ] .
ex:s1 ex:step ex:job . ex:s2 ex:step ex:job .
"""

STACK = PFX + """
ex:gaseous a lr:Judge ; rdfs:label "the job reached the gas phase" ; rl:law rl:Judge ;
  rl:when ( [ rl:s rl:v:s ; rl:p st:value ; rl:o ex:gas ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:s ; rl:p ex:gaseous ; rl:o true ] ] ) .
"""


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


# --- the tool: the aggregate and the position ------------------------------------------------------

def test_the_tool_counts_the_events_and_locates_the_cycle():
    assert state_tally.tally(_graph(STATES))[EX.phase] == (2, 2)     # 2 events on a 3-cycle


def test_the_position_wraps_within_the_cycle():
    ttl = PFX + """
ex:x a st:State ; st:of ex:job ; st:counts ex:step ;
  st:cycle [ st:at 0 ; st:holds ex:a ] , [ st:at 1 ; st:holds ex:b ] .
""" + "".join(f"ex:s{i} ex:step ex:job . " for i in range(5))  # 5 events, a 2-cycle
    assert state_tally.tally(_graph(ttl))[EX.x] == (5, 1)


def test_a_state_with_no_events_sits_at_zero():
    assert state_tally.tally(_graph(STATES))[EX.idle] == (0, 0)


def test_a_state_with_no_subject_is_skipped():
    assert state_tally.tally(_graph(PFX + "ex:orphan a st:State ; st:counts ex:step .")) == {}


def test_a_state_with_no_cycle_still_has_a_count():
    """The count needs no cycle -- only the position does (doc/notes/state.md): a plain counted
    collection has a count and no cycle, so `st:count` is a place a `list` can share."""
    ttl = PFX + "ex:bare a st:State ; st:of ex:job ; st:counts ex:step . ex:s1 ex:step ex:job ."
    assert state_tally.tally(_graph(ttl))[EX.bare] == (1, None)


def test_the_values_print_as_turtle():
    out = state_tally.as_turtle(state_tally.tally(_graph(STATES)))
    assert "st:count" in out and "st:index" in out and '"2"' in out


# --- the pack: a pure tool, the places, and the rule -----------------------------------------------

def _engine(root: Path) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    shutil.copytree(EXAMPLES / "state", root / "layers" / "state")
    (root / "model.ttl").write_text(STACK, encoding="utf-8")
    (root / "sheet.ttl").write_text(STATES, encoding="utf-8")
    return Engine(Project.load(root, persist=False), approver=lambda _c: True)


def _tool(eng: Engine, name: str):
    return next((t for t in eng.tools if str(t.iri).endswith(name)), None)


def test_the_pack_declares_a_pure_tool(tmp_path):
    tool = _tool(_engine(tmp_path), "tally")
    assert tool.pure and tool.format == LR.Turtle and "state_tally" in tool.command


def test_the_pack_provides_the_places(tmp_path):
    eng = _engine(tmp_path)
    provides = set(eng.model.objects(URIRef("urn:lr:package:state"), LR.provides))
    assert {ST.State, ST_COUNT, ST_INDEX, ST.value} <= provides


def test_the_tool_computes_speculatively(tmp_path):
    eng = _engine(tmp_path)
    before = set(eng.sheet)
    got = eng.run_tool(_tool(eng, "tally"), [(
        "<urn:ex:phase> a st:State ; st:of <urn:ex:job> ; st:counts <urn:ex:step> ; "
        "st:cycle <urn:ex:e0> , <urn:ex:e1> , <urn:ex:e2> . "
        "<urn:ex:s1> <urn:ex:step> <urn:ex:job> . <urn:ex:s2> <urn:ex:step> <urn:ex:job> .")])
    assert any(s == EX.phase and p == ST_COUNT and int(o) == 2 for s, p, o in got)
    assert set(eng.sheet) == before                          # nothing committed


def test_the_rule_selects_the_value_from_the_cycle(tmp_path):
    eng = _engine(tmp_path)
    eng.edit(add={(EX.phase, ST_INDEX, Literal(2))})
    eng.refresh()
    assert (EX.phase, ST.value, EX.gas) in eng.view
    assert (EX.phase, EX.gaseous, Literal(True)) in eng.view   # a domain stacks on st:value


def test_the_tool_leaves_the_value_to_the_rule(tmp_path):
    """The boundary: the tool writes the aggregate and the position, never the value (the reasoning
    stays visible in the rule, doc/notes/rule_triples.md section 5)."""
    eng = _engine(tmp_path)
    got = eng.run_tool(_tool(eng, "tally"), [(
        "<urn:ex:phase> a st:State ; st:of <urn:ex:job> ; st:counts <urn:ex:step> ; "
        "st:cycle <urn:ex:e0> , <urn:ex:e1> . "
        "<urn:ex:s1> <urn:ex:step> <urn:ex:job> .")])
    assert got and not any(p == ST.value for _s, p, _o in got)


# --- subsumption: turn, re-expressed on the state machine, plays the game identically --------------

def _state_turn_model() -> str:
    src = (EXAMPLES / "turn" / "model.ttl").read_text(encoding="utf-8")
    head = PFX.replace("@prefix ex: <urn:ex:> .\n", "") + """
@prefix sh:  <http://www.w3.org/ns/shacl#> .
@prefix req: <https://loopingrules.org/request#> .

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
    """One state per round: the cycle is the players in play order (the starter, then the rest)."""
    out = set()
    for game in set(eng.sheet.subjects(TN.startWith, None)):
        starter = eng.sheet.value(game, TN.startWith)
        cycle = [starter] + [p for p in eng.sheet.objects(game, TN.player) if p != starter]
        state = URIRef(f"urn:state:{str(game).rsplit('#', 1)[-1]}")
        out.add((state, RDF.type, ST.State))
        out.add((state, ST.of, game))
        out.add((state, ST.counts, TN.game))
        for i, v in enumerate(cycle):
            el = URIRef(f"urn:state:{str(game).rsplit('#', 1)[-1]}/{i}")
            out |= {(el, ST.at, Literal(i)), (el, ST.holds, v), (state, ST.cycle, el)}
    return out


def _play(eng: Engine, keep_tally: bool, snapshots: list, limit: int = 400) -> list:
    seq = []
    for _ in range(limit):
        if keep_tally:
            # run the pack's tool **in process** -- the same code the `lr:Tool` spawns, without the
            # ~0.9 s subprocess (doc/notes/algorithm_tools.md section 4), which a per-tick call cannot pay
            keys = {ST.of, ST.counts, ST.cycle, ST.at, ST.holds, TN.game}
            graph = Graph()
            for s, p, o in eng.sheet:
                if p in keys or (p == RDF.type and o == ST.State):
                    graph.add((s, p, o))
            old = {t for t in eng.sheet if t[1] in (ST_COUNT, ST_INDEX)}
            if old:
                eng.edit(remove=old)
            produced = Graph()
            produced.parse(data=state_tally.as_turtle(state_tally.tally(graph)), format="turtle")
            if set(produced):
                eng.edit(add=set(produced))
            eng.refresh()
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
    ship_seq = _play(Engine(Project.load(app, persist=False), approver=lambda _c: True),
                     False, ship_turns)

    root = tmp_path / "app"
    shutil.copytree(app, root)
    shutil.rmtree(root / "layers" / "grid" / "__pycache__", ignore_errors=True)
    (root / "layers" / "turn" / "model.ttl").write_text(_state_turn_model(), encoding="utf-8")
    shutil.copytree(EXAMPLES / "state", root / "layers" / "state")
    eng = Engine(Project.load(root, persist=False), approver=lambda _c: True)
    eng.edit(add=_states_for(eng))
    state_turns = []
    state_seq = _play(eng, True, state_turns)

    assert ship_seq and state_seq
    assert state_seq == ship_seq
    assert state_turns == ship_turns
