"""The `list` pack: a collection, composed on the `state` pack's count.

A **list** owns the vocabulary of a collection (`ls:List` / `ls:item` / `ls:status`) and **one
`when / then` rule** -- an open item is *pending on* its list. Its aggregate, *how many are still open*,
is the `state` pack's **count** (`st:count`), read by place-sharing: the pack ships **no tool**, it
**requires** the count place (doc/notes/state.md). So a list is the second consumer of the count, and a
composition -- not a second counter.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, URIRef

from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.vocab import LR

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
LS = Namespace("https://loopingrules.org/list#")
ST = Namespace("https://loopingrules.org/state#")
EX = Namespace("urn:ex:")
ST_COUNT = URIRef(str(ST) + "count")
ST_INDEX = URIRef(str(ST) + "index")

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix ls: <https://loopingrules.org/list#> . @prefix st: <https://loopingrules.org/state#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix ex: <urn:ex:> .\n')

SHEET = PFX + """
ex:todo a st:State , ls:List ; st:of ex:todo ; st:counts ls:pending ;
  ls:item ex:a , ex:b , ex:c .
ex:a ls:status ls:open . ex:b ls:status ls:done . ex:c ls:status ls:open .
"""


def _engine(root: Path) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    shutil.copytree(EXAMPLES / "state", root / "layers" / "state")
    shutil.copytree(EXAMPLES / "list", root / "layers" / "list")
    (root / "model.ttl").write_text(PFX, encoding="utf-8")
    (root / "sheet.ttl").write_text(SHEET, encoding="utf-8")
    return Engine(Project.load(root, persist=False), approver=lambda _c: True)


def _tool(eng: Engine, name: str):
    return next((t for t in eng.tools if str(t.iri).endswith(name)), None)


def _spec(eng: Engine) -> str:
    g = Graph()
    keys = {ST.of, ST.counts, ST.cycle, LS.pending}
    for s, p, o in eng.view:
        if p in keys or (p == RDF.type and o == ST.State):
            g.add((s, p, o))
    return " ".join(g.serialize(format="turtle").split())


def _count(eng: Engine) -> int:
    tally = _tool(eng, "tally")
    old = {t for t in eng.sheet if t[1] in (ST_COUNT, ST_INDEX)}
    if old:
        eng.edit(remove=old)
    got = eng.run_tool(tally, [_spec(eng)])
    if got:
        eng.edit(add=got)
    eng.refresh()
    return int(eng.sheet.value(EX.todo, ST_COUNT))


# --- the pack is a composition --------------------------------------------------------------------

def test_the_pack_ships_no_tool_and_requires_the_count(tmp_path):
    eng = _engine(tmp_path)
    requires = set(eng.model.objects(URIRef("urn:lr:package:list"), LR.requires))
    assert {ST_COUNT, ST.State} <= requires                    # it needs `state`'s places
    model = Graph().parse(EXAMPLES / "list" / "model.ttl", format="turtle")
    assert not list(model.subjects(RDF.type, LR.Tool))         # and ships no tool of its own


def test_the_rule_marks_open_items_pending_on_their_list(tmp_path):
    eng = _engine(tmp_path)
    pending = set(eng.view.subjects(LS.pending, EX.todo))
    assert pending == {EX.a, EX.c}                             # ex:b is done


# --- the count is state's, and follows the rule ---------------------------------------------------

def test_the_count_is_the_number_of_open_items(tmp_path):
    eng = _engine(tmp_path)
    assert _count(eng) == 2                                    # ex:a and ex:c are open


def test_finishing_an_item_leaves_the_count(tmp_path):
    eng = _engine(tmp_path)
    eng.edit(remove={(EX.a, LS.status, LS.open)}, add={(EX.a, LS.status, LS.done)})
    eng.refresh()
    assert _count(eng) == 1
