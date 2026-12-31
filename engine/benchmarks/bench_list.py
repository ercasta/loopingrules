"""bench_list -- the `list` pack: a composition, not a second counter.

    engine/.venv/Scripts/python engine/benchmarks/bench_list.py --check

A **list** is a collection whose items have a *status* (open / done). Its aggregate -- *how many are
still open* -- is **not computed here**: it is the `state` pack's **count** (`st:count`), read by
**place-sharing** (doc/notes/state.md). So the `list` pack ships its vocabulary and **one `when / then`
rule** (an open item is *pending on* its list, the place the count reads) and **no tool at all** -- the
second core machine is composed *on* the first, not built beside it (project M+N, doc/notes/patterns.md).

This is the **second consumer of the count** the `state` note deferred: `list` *requires* `st:count`
from `state`, and the count place earns its rent. (Extracting "how many" into a shared pack of its own is
then a pure move -- the place is already declared; nothing here depends on the mechanism.)

Falsifiers, in `--check`:
  F1  the pack is not a composition: it ships a tool of its own, or does not require the count place.
  F2  the rule does not mark open items pending on their list.
  F3  the count is wrong (it is not the number of open items, by `state`'s tool unchanged).
  F4  a done item does not leave the count.
  F5  the count is not `state`'s place (a second counter crept in).
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, URIRef  # noqa: E402

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules.engine import Engine  # noqa: E402
from loopingrules.package import manifests  # noqa: E402
from loopingrules.project import Project  # noqa: E402
from loopingrules.vocab import LR  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
STATE = EXAMPLES / "state"
LIST = EXAMPLES / "list"

LS = Namespace("https://loopingrules.org/list#")
ST = Namespace("https://loopingrules.org/state#")
EX = Namespace("urn:ex:")
ST_COUNT = URIRef(str(ST) + "count")
ST_INDEX = URIRef(str(ST) + "index")

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix ls: <https://loopingrules.org/list#> . @prefix st: <https://loopingrules.org/state#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix ex: <urn:ex:> .\n')

# A list that *is* a state: it holds one value -- how many of its items are still open -- so it declares
# the state's subject (`st:of`, itself) and the place its count reads (`st:counts`, the pending items).
SHEET = PFX + """
ex:todo a st:State , ls:List ; st:of ex:todo ; st:counts ls:pending ;
  ls:item ex:a , ex:b , ex:c .
ex:a ls:status ls:open . ex:b ls:status ls:done . ex:c ls:status ls:open .
"""


def _app(root: Path) -> Engine:
    shutil.copytree(STATE, root / "layers" / "state")
    shutil.copytree(LIST, root / "layers" / "list")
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


def _count(eng: Engine, tally) -> int:
    """Run `state`'s tool over the current view and return the list's count."""
    old = {t for t in eng.sheet if t[1] in (ST_COUNT, ST_INDEX)}
    if old:
        eng.edit(remove=old)
    got = eng.run_tool(tally, [_spec(eng)])
    if got:
        eng.edit(add=got)
    eng.refresh()
    return int(eng.sheet.value(EX.todo, ST_COUNT))


def run() -> bool:
    ok = True
    with tempfile.TemporaryDirectory() as d:
        root = Path(d) / "app"
        eng = _app(root)
        tally = _tool(eng, "tally")                  # `state`'s tool -- the only counter here

        print("The `list` pack: a composition -- its count is `state`'s, shared by place.\n")
        print("Part 1 -- the pack: a vocabulary, one rule, and no tool of its own [F1]\n")
        list_model = Graph().parse(LIST / "model.ttl", format="turtle")
        list_tools = list(list_model.subjects(RDF.type, LR.Tool))
        manifest = next(m for m in manifests(root) if m.title == "list")
        requires = set(eng.model.objects(URIRef("urn:lr:package:list"), LR.requires))
        composed = (not list_tools and not manifest.may_run and {ST_COUNT, ST.State} <= requires)
        print(f"    the `list` pack ships {len(list_tools)} tools, {len(manifest.may_run)} may-run commands")
        print(f"    it **requires** the count place from `state`: {ST_COUNT in requires}")
        print(f"    -> a composition, not a second counter [F1]: {composed}\n")
        ok = ok and composed

        print("Part 2 -- the rule: an open item is pending on its list [F2]\n")
        pending = sorted(str(s).rsplit(":", 1)[-1] for s in eng.view.subjects(LS.pending, EX.todo))
        print(f"    ex:a (open) and ex:c (open) are pending; ex:b (done) is not: {pending}")
        print(f"    -> the rule marks the open items, and only them [F2]: {pending == ['a', 'c']}\n")
        ok = ok and pending == ["a", "c"]

        print("Part 3 -- the count is `state`'s, unchanged [F3, F5]\n")
        first = _count(eng, tally)
        print(f"    two of three items are open -> st:count {first}, computed by `state`'s tool")
        print(f"    -> the list reads the count place; no second counter [F3, F5]: {first == 2}\n")
        ok = ok and first == 2

        print("Part 4 -- finishing an item leaves the count [F4]\n")
        eng.edit(remove={(EX.a, LS.status, LS.open)}, add={(EX.a, LS.status, LS.done)})
        eng.refresh()
        second = _count(eng, tally)
        print(f"    ex:a is done -> ex:a is no longer pending; st:count {second}")
        print(f"    -> the count follows the rule's selection [F4]: {second == 1}\n")
        ok = ok and second == 1

        print("The ledger\n")
        print("    the `list` pack is the **second consumer of the count**: it provides its own words and\n"
              "    the place its count reads (`ls:pending`), and *requires* `st:count` from `state`. The\n"
              "    aggregate is shared, not re-implemented -- composition by place-sharing, M+N.\n")

    print("PASS: the list is composed on state's count, and the count follows the rule"
          if ok else "FAIL: the list did not compose on state's count.")
    if ok:
        print("  -- one counter in the system; a list only says which items are still open.")
    return ok


def check() -> int:
    print("bench_list -- the list pack, composed on state's count (doc/notes/state.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
