"""A landing lands an action proposer attached to a judge -- the second composability slice.

`bench_assemble_mover.py` is the probe; these are the invariants it rests on. The assembler's own
mechanism is used end to end: a **description** names the machine's requirements and **landings**
(`when / then` rules) write the pieces -- here a **judge** (which materialises an output place) and an
**ordinary** `lr:ActionProposer` whose anchor **reads that place**. The mover names **no judge**: the
attachment is the place, so a judge switched off (the `lr:enabled` slice) takes the mover with it.
"""

from rdflib import Graph, Literal, Namespace, RDF, URIRef

from loopingrules import rules as R
from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.vocab import LR, RL

EX = Namespace("https://example.org/")
GAME = Namespace("https://example.org/game#")
ITEM = EX.item
OPEN_ITEMS = EX.openItems
FINISH = EX.finish
GOAL, OPEN, STATE = EX.goal, EX.open, EX.state

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . "
       "@prefix ex: <https://example.org/> . @prefix game: <https://example.org/game#> . "
       "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

DESCRIPTION = PFX + """
game:app a game:App ; game:todo ex:openItems ; game:mover ex:finish .
ex:openItems a game:OpenItems .
ex:finish a game:FinishOne .
"""
DESCRIPTION_OTHER = DESCRIPTION.replace("game:FinishOne", "game:RandomMover")

# The two landings: a judge (its output place), and the mover whose anchor reads that place.
LANDINGS = PFX + '''
game:landsOpen a rl:Rule ; rl:when ( [ rl:s rl:v:d ; rl:p game:todo ; rl:o rl:v:j ]
                                     [ rl:s rl:v:j ; rl:p rdf:type ; rl:o game:OpenItems ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:d ; rl:p game:lands ; rl:o rl:v:j ] ]
            [ rl:add [ rl:s rl:v:j ; rl:p rdf:type ; rl:o lr:Judge ] ]
            [ rl:add [ rl:s rl:v:j ; rl:p lr:query ;
                       rl:o """CONSTRUCT { ex:goal ex:open ?x } WHERE { ?x a ex:Item ; ex:state "todo" }""" ] ] ) .
game:landsFinish a rl:Rule ; rl:when ( [ rl:s rl:v:d ; rl:p game:mover ; rl:o rl:v:m ]
                                       [ rl:s rl:v:m ; rl:p rdf:type ; rl:o game:FinishOne ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:d ; rl:p game:lands ; rl:o rl:v:m ] ]
            [ rl:add [ rl:s rl:v:m ; rl:p rdf:type ; rl:o lr:ActionProposer ] ]
            [ rl:add [ rl:s rl:v:m ; rl:p lr:params ; rl:o "x" ] ]
            [ rl:add [ rl:s rl:v:m ; rl:p lr:where ; rl:o "ex:goal ex:open ?x ." ] ]
            [ rl:add [ rl:s rl:v:m ; rl:p lr:delete ; rl:o "?x ex:state \\"todo\\" " ] ]
            [ rl:add [ rl:s rl:v:m ; rl:p lr:insert ; rl:o "?x ex:state \\"done\\" " ] ]
            [ rl:add [ rl:s rl:v:m ; rl:p lr:consideration ; rl:o _:c ] ]
            [ rl:add [ rl:s _:c ; rl:p lr:pattern ; rl:o "ex:goal ex:open ?x" ] ]
            [ rl:add [ rl:s _:c ; rl:p lr:weight ; rl:o 1 ] ] ) .
'''
SHEET = PFX + 'ex:item a ex:Item ; ex:state "todo" .'


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


def _land(description: str = DESCRIPTION) -> set:
    return R.run(R.load_rules(_graph(LANDINGS)), set(_graph(description)))


def _engine(tmp_path, model: set, sheet: str = SHEET) -> Engine:
    """An engine whose model is the **landed** triples (nothing hand-written)."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    g = Graph()
    for t in model:
        g.add(t)
    for p, ns in (("lr", LR), ("ex", EX), ("game", GAME), ("rdf", RDF)):
        g.bind(p, ns)
    (tmp_path / "model.ttl").write_text(g.serialize(format="turtle"), encoding="utf-8")
    (tmp_path / "sheet.ttl").write_text(sheet, encoding="utf-8")
    return Engine(Project.load(tmp_path, persist=False))


def test_a_landing_lands_a_judge_and_an_attached_proposer():
    landed = _land()
    judges = {s for s, p, o in landed if p == RDF.type and o == LR.Judge}
    proposers = {s for s, p, o in landed if p == RDF.type and o == LR.ActionProposer}
    assert judges == {OPEN_ITEMS} and proposers == {FINISH}  # both ordinary classes, no new one
    where = next(o for s, p, o in landed if s == FINISH and p == LR.where)
    assert "ex:open" in str(where)  # the mover's anchor reads the judge's output place
    assert not any(s == FINISH and p == LR.listensTo for s, p, o in landed)  # the wire is the place


def test_a_description_naming_another_mover_lands_no_proposer():
    landed = _land(DESCRIPTION_OTHER)
    assert not any(p == RDF.type and o == LR.ActionProposer for _s, p, o in landed)
    assert not any(o == FINISH for _s, p, o in landed)  # the mover requirement is the ask


def test_the_engine_honours_the_landed_pair(tmp_path):
    eng = _engine(tmp_path, _land())
    assert eng.step().status == "applied"
    assert eng.sheet.value(ITEM, STATE) == Literal("done")


def test_the_mover_acts_only_where_the_judge_materialised(tmp_path):
    """The wire, tested: switch the judge off and the landed mover has nothing to read."""
    landed = _land()
    sheet = SHEET + PFX + f"<{OPEN_ITEMS}> lr:enabled false .\n"
    eng = _engine(tmp_path, landed, sheet)
    assert not eng.derived.outputs.get(OPEN_ITEMS)
    assert eng.step().status == "done"  # nothing to move
    assert eng.sheet.value(ITEM, STATE) == Literal("todo")
    # and with no item open at all, the mover is equally idle (the same place)
    eng2 = _engine(tmp_path / "empty", landed, PFX + 'ex:item a ex:Item ; ex:state "done" .')
    assert eng2.step().status == "done"
    assert not [(s, p, o) for s, p, o in eng2.view if p == URIRef(str(OPEN))]  # no open place
