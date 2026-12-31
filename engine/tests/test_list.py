"""The `list` pack: a collection, composed on the `state` pack's count.

A **list** owns the vocabulary of a collection (`ls:List` / `ls:item` / `ls:status`) and **one
`when / then` rule** -- an open item is *landed* as an event of its list (`st:event`). Its aggregate,
*how many are still open*, is the `state` pack's **count** (`st:count`), read by place-sharing: the pack
ships **no tool**, it **requires** the state's places (doc/notes/state.md). So a list is the second
consumer of the count, and a composition -- not a second counter.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, URIRef

from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.trust import TrustStore
from loopingrules.vocab import LR

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
LS = Namespace("https://loopingrules.org/list#")
ST = Namespace("https://loopingrules.org/state#")
EX = Namespace("urn:ex:")
ST_COUNT = ST["count"]

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix ls: <https://loopingrules.org/list#> . @prefix st: <https://loopingrules.org/state#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix ex: <urn:ex:> .\n')

SHEET = PFX + """
ex:todo a st:State , ls:List ; ls:item ex:a , ex:b , ex:c .
ex:a ls:status ls:open . ex:b ls:status ls:done . ex:c ls:status ls:open .
"""


def _engine(root: Path) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    shutil.copytree(EXAMPLES / "state", root / "layers" / "state")
    shutil.copytree(EXAMPLES / "list", root / "layers" / "list")
    (root / "model.ttl").write_text(PFX, encoding="utf-8")
    (root / "sheet.ttl").write_text(SHEET, encoding="utf-8")
    eng = Engine(Project.load(root, persist=False), approver=lambda _c: True,
                 trust=TrustStore(root, root / "trust.ttl"))
    eng.trust_algorithms()
    return eng


def _count(eng: Engine) -> int:
    eng.refresh()                          # the count is `state`'s judge's, derived on the tick
    return int(eng.view.value(EX.todo, ST_COUNT))


# --- the pack is a composition --------------------------------------------------------------------

def test_the_pack_ships_no_tool_and_requires_the_state(tmp_path):
    eng = _engine(tmp_path)
    requires = set(eng.model.objects(URIRef("urn:lr:package:list"), LR.requires))
    assert {ST.State, ST.event, ST_COUNT} <= requires          # it needs the state's places
    model = Graph().parse(EXAMPLES / "list" / "model.ttl", format="turtle")
    assert not list(model.subjects(RDF.type, LR.Tool))         # and ships no tool of its own


def test_the_rule_lands_open_items_as_the_list_events(tmp_path):
    eng = _engine(tmp_path)
    events = set(eng.view.objects(EX.todo, ST.event))
    assert events == {EX.a, EX.c}                              # ex:b is done


# --- the count is state's, and follows the rule ---------------------------------------------------

def test_the_count_is_the_number_of_open_items(tmp_path):
    eng = _engine(tmp_path)
    assert _count(eng) == 2                                    # ex:a and ex:c are open


def test_finishing_an_item_leaves_the_count(tmp_path):
    eng = _engine(tmp_path)
    eng.edit(remove={(EX.a, LS.status, LS.open)}, add={(EX.a, LS.status, LS.done)})
    eng.refresh()
    assert _count(eng) == 1
