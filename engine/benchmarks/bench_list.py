"""bench_list -- the `list` pack: a composition, not a second counter.

    engine/.venv/Scripts/python engine/benchmarks/bench_list.py --check

A **list** is a collection whose items have a *status* (open / done). Its aggregate -- *how many are
still open* -- is **not computed here**: it is the `state` pack's **count** (`st:count`), read by
**place-sharing** (doc/notes/state.md). So the `list` pack ships its vocabulary and **one `when / then`
rule** (an open item is *landed* as an event of its list, `st:event` -- the place the count reads) and
**no tool at all** -- the second core machine is composed *on* the first, not built beside it (M+N,
doc/notes/patterns.md).

This is the **second consumer of the count** the `state` note deferred: `list` *requires* `st:count` from
`state`, and the count place earns its rent.

Falsifiers, in `--check`:
  F1  the pack is not a composition: it ships a tool of its own, or does not require the count place.
  F2  the rule does not land the open items as the list's events.
  F3  the count is wrong (it is not the number of open items, by `state`'s judge).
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
from loopingrules.trust import TrustStore  # noqa: E402
from loopingrules.vocab import LR  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
STATE = EXAMPLES / "state"
LIST = EXAMPLES / "list"

LS = Namespace("https://loopingrules.org/list#")
ST = Namespace("https://loopingrules.org/state#")
EX = Namespace("urn:ex:")
ST_COUNT = ST["count"]

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix ls: <https://loopingrules.org/list#> . @prefix st: <https://loopingrules.org/state#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix ex: <urn:ex:> .\n')

# A list that *is* a state: it holds one value -- how many of its items are still open -- and its rule
# lands the open items on the state's event place (`st:event`), so the state machine counts them.
SHEET = PFX + """
ex:todo a st:State , ls:List ; ls:item ex:a , ex:b , ex:c .
ex:a ls:status ls:open . ex:b ls:status ls:done . ex:c ls:status ls:open .
"""


def _app(root: Path) -> Engine:
    shutil.copytree(STATE, root / "layers" / "state")
    shutil.copytree(LIST, root / "layers" / "list")
    (root / "model.ttl").write_text(PFX, encoding="utf-8")
    (root / "sheet.ttl").write_text(SHEET, encoding="utf-8")
    eng = Engine(Project.load(root, persist=False), approver=lambda _c: True,
                 trust=TrustStore(root, root / "trust.ttl"))
    eng.trust_algorithms()                 # D59: `state`'s code, approved
    return eng


def _count(eng: Engine) -> int:
    """The list's open count -- derived by `state`'s algorithm judge, during the tick. No driver."""
    eng.refresh()
    return int(eng.view.value(EX.todo, ST_COUNT))


def run() -> bool:
    ok = True
    with tempfile.TemporaryDirectory() as d:
        root = Path(d) / "app"
        eng = _app(root)

        print("The `list` pack: a composition -- its count is `state`'s, shared by place.\n")
        print("Part 1 -- the pack: a vocabulary, one rule, and no tool of its own [F1]\n")
        list_model = Graph().parse(LIST / "model.ttl", format="turtle")
        list_tools = list(list_model.subjects(RDF.type, LR.Tool))
        manifest = next(m for m in manifests(root) if m.title == "list")
        requires = set(eng.model.objects(URIRef("urn:lr:package:list"), LR.requires))
        composed = (not list_tools and not manifest.may_run
                    and {ST.State, ST.event, ST_COUNT} <= requires)
        needs_the_state = {ST.State, ST.event, ST_COUNT} <= requires
        print(f"    the `list` pack ships {len(list_tools)} tools, {len(manifest.may_run)} may-run commands")
        print(f"    it **requires** the state's places (state, event, count): {needs_the_state}")
        print(f"    -> a composition, not a second counter [F1]: {composed}\n")
        ok = ok and composed

        print("Part 2 -- the rule: an open item is an event of its list [F2]\n")
        events = sorted(str(o).rsplit(":", 1)[-1] for o in eng.view.objects(EX.todo, ST.event))
        print(f"    ex:a (open) and ex:c (open) are landed as events; ex:b (done) is not: {events}")
        print(f"    -> the rule lands the open items, and only them [F2]: {events == ['a', 'c']}\n")
        ok = ok and events == ["a", "c"]

        print("Part 3 -- the count is `state`'s, in process [F3, F5]\n")
        first = _count(eng)
        print(f"    two of three items are open -> st:count {first}, derived by `state`'s judge")
        print(f"    -> the list reads the count place; no second counter [F3, F5]: {first == 2}\n")
        ok = ok and first == 2

        print("Part 4 -- finishing an item leaves the count [F4]\n")
        eng.edit(remove={(EX.a, LS.status, LS.open)}, add={(EX.a, LS.status, LS.done)})
        eng.refresh()
        second = _count(eng)
        print(f"    ex:a is done -> ex:a is no longer an event; st:count {second}")
        print(f"    -> the count follows the rule's selection [F4]: {second == 1}\n")
        ok = ok and second == 1

        print("The ledger\n")
        print("    the `list` pack is the **second consumer of the count**: it provides its own words and\n"
              "    **lands** its open items on the state's event place (`st:event`), and *requires*\n"
              "    `st:count` from `state`. The aggregate is shared, not re-implemented -- M+N.\n")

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
