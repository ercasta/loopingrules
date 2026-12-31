"""The clocked edge (doc/notes/circuit.md): flows in parallel, a pick for a decision, the merge reported.

One **edge** (`Engine.clock`) fires every enabled component from one snapshot; a **pick**
(`lr:pick true`) competes (one wins); the default is a **flow**. The **merge law is the author's** — the
engine reports the place a merge happened on (`ClockEdge.merged`), it never resolves it.
"""

from __future__ import annotations

from pathlib import Path

from rdflib import Namespace

from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.trust import TrustStore

EX = Namespace("urn:ex:")
PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rlf: <https://loopingrules.org/rl#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix ex: <urn:ex:> .\n')
PACKAGE = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix dcterms: <http://purl.org/dc/terms/> .\n'
           '<urn:lr:package:probe> a lr:Package ; dcterms:title "probe" .\n')

_CODE = '''from rdflib import Literal, URIRef
RATE, LEVEL = URIRef("urn:ex:rate"), URIRef("urn:ex:level")
def level(triples):
    total = {}
    for s, p, o in triples:
        if p == RATE:
            total[s] = total.get(s, 0) + int(o.toPython())
    return {(s, LEVEL, Literal(n)) for s, n in total.items()}
'''

_FLOW = ('ex:{n} a lr:ActionProposer ; rdfs:label "{n}" ; lr:where "?s a ex:Stock ." ;\n'
         '  lr:consideration [ rdfs:label "the stock" ; lr:pattern "?s a ex:Stock" ; lr:weight 1 ] ;\n'
         '  lr:combine lr:Sum ; lr:params "s" ; lr:insert "?s ex:rate {r} ." .\n')

STOCK = PFX + ('ex:level_tally a lr:Judge ; rdfs:label "the level" ;\n'
               '  lr:algorithm "total.py#level" ; lr:reads [ lr:predicate ex:rate ] ; lr:derives ex:level .\n'
               + _FLOW.format(n="flowA", r=3) + _FLOW.format(n="flowB", r=5) + _FLOW.format(n="flowC", r=-2))

PICKS = PFX + (
    'ex:p1 a lr:ActionProposer ; rdfs:label "pick one" ; lr:pick true ; lr:where "?s a ex:Stock ." ;\n'
    '  lr:consideration [ rdfs:label "the stock" ; lr:pattern "?s a ex:Stock" ; lr:weight 1 ] ;\n'
    '  lr:combine lr:Sum ; lr:params "s" ; lr:insert "?s ex:one true ." .\n'
    'ex:p2 a lr:ActionProposer ; rdfs:label "pick two" ; lr:pick true ; lr:where "?s a ex:Stock ." ;\n'
    '  lr:consideration [ rdfs:label "the stock" ; lr:pattern "?s a ex:Stock" ; lr:weight 2 ] ;\n'
    '  lr:combine lr:Sum ; lr:params "s" ; lr:insert "?s ex:two true ." .\n')


def _app(tmp_path: Path, model: str, code: bool = False) -> Engine:
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "package.ttl").write_text(PACKAGE, encoding="utf-8")
    (tmp_path / "model.ttl").write_text(model, encoding="utf-8")
    (tmp_path / "sheet.ttl").write_text(PFX + "ex:s a ex:Stock .\n", encoding="utf-8")
    eng = Engine(Project.load(tmp_path, persist=False), approver=lambda _c: True,
                 trust=TrustStore(tmp_path, tmp_path / "trust.ttl"))
    if code:
        (tmp_path / "total.py").write_text(_CODE, encoding="utf-8")
        eng.trust_algorithms()
    return eng


def _level(eng: Engine):
    eng.refresh()
    v = eng.view.value(EX.s, EX.level)
    return None if v is None else int(v)


# --- flows: every enabled component fires on one edge ---------------------------------------------

def test_the_edge_fires_every_flow(tmp_path):
    edge = _app(tmp_path, STOCK, code=True).clock()
    assert len(edge.fired) == 3 and edge.pick is None          # three flows, no pick


def test_a_flow_settles_the_level_on_one_edge(tmp_path):
    eng = _app(tmp_path, STOCK, code=True)
    eng.clock()
    assert _level(eng) == 6                                     # 3 + 5 - 2, all on one edge


def test_the_endpoint_is_the_same_number(tmp_path):
    seq = _app(tmp_path / "seq", STOCK, code=True)
    seq.step()
    assert _level(seq) == 3                                     # one flow per step
    for _ in range(2):
        seq.step()
    assert _level(seq) == 6                                     # the same endpoint as the clocked edge


def test_the_edge_reports_the_merged_place(tmp_path):
    """Three components write `ex:rate` on the edge: the engine reports it, it does not resolve it."""
    edge = _app(tmp_path, STOCK, code=True).clock()
    assert edge.merged == [EX.rate]


def test_a_single_writer_edge_reports_no_merge(tmp_path):
    eng = _app(tmp_path, PICKS)
    assert eng.clock().merged == []                             # one writer per place


# --- a pick: one wins -----------------------------------------------------------------------------

def test_a_pick_takes_one_of_the_competing(tmp_path):
    edge = _app(tmp_path, PICKS).clock()
    assert edge.pick is not None and len(edge.fired) == 1       # only the winning pick fires
    assert edge.pick.proposer.name == "pick two"                # the higher weight


def test_a_flow_and_a_pick_coexist_on_one_edge(tmp_path):
    """The flow applies (it always does); the pick adds exactly one decision."""
    model = PICKS + _FLOW.format(n="flowA", r=3)
    edge = _app(tmp_path, model).clock()
    assert len(edge.fired) == 2 and edge.pick is not None       # the flow + the winning pick


def test_a_proposer_is_a_flow_by_default(tmp_path):
    eng = _app(tmp_path, PICKS)
    by_name = {p.name: p.pick for p in eng.action_proposers}
    assert by_name == {"pick one": True, "pick two": True}
    stream = _app(tmp_path / "flow", PFX + _FLOW.format(n="flowA", r=3))
    assert [p.pick for p in stream.action_proposers] == [False]
