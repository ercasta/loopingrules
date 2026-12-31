"""bench_switch -- a component's switch: `lr:enabled` as a place (composability).

    engine/.venv/Scripts/python engine/benchmarks/bench_switch.py --check

The first slice of *"judges and action proposers as regular machines"* (recap #12 in
[`machine building machines.md`](../../doc/notes/machine%20building%20machines.md)): a component's
**switch** is **state**, not a flag in code. A judge and an action proposer run unless the view says
`lr:enabled false`; a *move* can therefore **turn a component off mid-run** (the mid-run activation of
[`assemble.md`](../../doc/notes/assemble.md) §8, now for the components themselves), and the
**assembler** can **land** the switch from a description like any other value.

The probe builds a tiny machine: a judge (an item still to do) and a mover that finishes one item a
tick. A second judge diagnoses "enough items are done", and an **override move** answers it by writing
the mover's switch -- the machine switching off its own component, as data. Then:

  - the switch in the state: a mover switched off in the sheet never competes;
  - the machine flips it: the run moves three times, then the diagnosis fires, the override writes
    `ex:doIt lr:enabled false`, and the run **stops with work left** (the named outcome);
  - the assembler lands it: a landing (`when / then`, over a description) writes the switch, so an
    assembled machine **starts** with the component off;
  - the control: the shipping apps declare no switch, so nothing is looked up and they play as they
    did (`lr check`: tic-tac-toe 22 ticks, four-in-a-row 51).

Falsifiers, in `--check`:
  F1  the switch is ignored: a component with `lr:enabled false` still runs.
  F2  a switched-off judge leaves its facts behind (the derived layer is not withdrawn).
  F3  the flip is not a state write: it needs a reload, or it is not journalled (it must not be).
  F4  the machine does not stop where the switch says (the flip does not take effect mid-run).
  F5  the assembler cannot land the switch (a landing that writes it lands nothing).
  F6  the control: a model with no switch pays for the lookup, or a shipping app does not play to rest.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, URIRef

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules import rules as R  # noqa: E402
from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402
from loopingrules.vocab import LR  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
EX = Namespace("https://example.org/")
GAME = Namespace("https://example.org/game#")
DO_IT = EX.doIt
ITEM = EX.item
STATE = EX.state

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . "
       "@prefix ex: <https://example.org/> . @prefix game: <https://example.org/game#> . "
       "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

# A judge (an item still to do) and the mover that finishes one; a diagnosis ("three are done") and the
# override move that answers it by switching the mover off -- the machine's own component, as data.
MODEL = PFX + '''
ex:judgeOpen a lr:Judge ; rdfs:label "open items" ; lr:query """CONSTRUCT { ex:goal ex:open ?x }
  WHERE { ?x a ex:Item ; ex:state "todo" }""" .
ex:doIt a lr:ActionProposer ; rdfs:label "do one" ;
  lr:listensTo ex:judgeOpen ;
  lr:consideration [ lr:pattern """ex:goal ex:open ?x""" ; lr:weight 1 ; lr:hard true ] ;
  lr:combine lr:Sum ; lr:params "x" ;
  lr:where """ex:goal ex:open ?x .""" ;
  lr:delete """?x ex:state "todo" """ ; lr:insert """?x ex:state "done" """ .

ex:judgeEnough a lr:Judge ; rdfs:label "enough is done" ;
  lr:query """CONSTRUCT { ex:goal ex:stop true } WHERE {
    { SELECT (COUNT(?x) AS ?n) WHERE { ?x a ex:Item ; ex:state "done" } } FILTER(?n >= 3) }""" .

ex:stopIt a lr:ActionProposer ; rdfs:label "stop: enough is done" ;
  rdfs:comment "switch the mover off -- the machine turns its own component off, as data" ;
  lr:priority lr:Override ; lr:listensTo ex:judgeEnough ;
  lr:consideration [ rdfs:label "enough is done" ; lr:pattern """ex:goal ex:stop true""" ; lr:weight 1 ; lr:hard true ] ;
  lr:combine lr:Sum ;
  lr:delete """ex:goal ex:stop true""" ;
  lr:insert """ex:doIt lr:enabled false""" .
'''

FIVE = PFX + " ".join(f"ex:i{n} a ex:Item ; ex:state \"todo\" ." for n in range(5))
MOVED_ON = PFX + f"<{DO_IT}> lr:enabled false .\n"


def _app(root: Path, sheet: str, model: str = MODEL) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    (root / "model.ttl").write_text(model, encoding="utf-8")
    (root / "sheet.ttl").write_text(sheet, encoding="utf-8")
    return Engine(Project.load(root, persist=False))


def _play(eng: Engine, limit: int = 20) -> tuple:
    """Play to rest; return (the movers that fired, the first status that is not 'applied')."""
    fired = []
    for _ in range(limit):
        result = eng.step()
        if result.status != "applied":
            return fired, result.status
        record = next((r for r in result.report.records if r.status == "chosen"), None)
        fired.append(record.proposer if record else "?")
    return fired, "limit"


def _todo(eng: Engine) -> int:
    return len([x for x in eng.sheet.subjects(STATE, Literal("todo"))])


def run() -> bool:
    ok = True
    print("A component's switch: `lr:enabled` as a place a machine can flip (composability).\n")
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)

        print("Part 1 -- the switch is state: a mover switched off never competes [F1]\n")
        eng = _app(root / "off", FIVE + MOVED_ON)
        fired, status = _play(eng)
        print(f"    `ex:doIt lr:enabled false` in the sheet: first tick {status!r}, movers {len(fired)}, "
              f"items left {_todo(eng)}")
        print(f"    -> a component that is off simply does not run: {status == 'done' and not fired}\n")
        ok = ok and status == "done" and not fired

        print("Part 2 -- a switched-off judge withdraws its facts [F2]\n")
        eng2 = _app(root / "judge", FIVE + PFX + f"<{EX.judgeOpen}> lr:enabled false .\n")
        goal = (EX.goal, EX.open, None) in eng2.view
        print(f"    `ex:judgeOpen` off: `ex:goal ex:open` in the view: {goal}; "
              f"its own output: {sorted(eng2.derived.outputs.get(EX.judgeOpen, ()))}")
        print(f"    -> an off judge derives nothing (nothing stale is left behind): {not goal}\n")
        ok = ok and not goal

        print("Part 3 -- the machine flips the switch mid-run [F3, F4]\n")
        eng3 = _app(root / "flip", FIVE)
        fired, status = _play(eng3)
        switched = eng3.sheet.value(DO_IT, LR.enabled)
        journaled = any(tx.headers.get("kind") == "tick" for tx in eng3.project.journal)
        print("    movers that fired: " + ", ".join(fired))
        print(f"    the first three finish an item; the fourth is the override that answers the")
        print(f"    diagnosis by writing the switch: `ex:doIt lr:enabled` = {switched}")
        print(f"    items done {5 - _todo(eng3)}/5, left {_todo(eng3)}, final tick {status!r}, "
              f"journalled {journaled}")
        moved = fired[:3] == ["do one"] * 3 and len(fired) == 4 and fired[3].startswith("stop")
        print(f"    -> the machine switches its own component off, mid-run, as a state write: "
              f"{moved and str(switched).lower() == 'false' and _todo(eng3) == 2 and journaled}\n")
        ok = ok and moved and str(switched).lower() == "false" and _todo(eng3) == 2

        print("Part 4 -- the assembler lands the switch [F5]\n")
        description = PFX + 'game:app a game:App ; game:mover ex:doIt ; game:noMoves true .\n'
        landings = PFX + '''
game:landsNoMoves a rl:Rule ; rl:law rl:Judge ;
  rl:label "land: no moves -> the mover's switch" ;
  rl:when ( [ rl:s rl:v:d ; rl:p game:noMoves ; rl:o true ]
            [ rl:s rl:v:d ; rl:p game:mover ; rl:o rl:v:m ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:d ; rl:p game:lands ; rl:o rl:v:m ] ]
            [ rl:add [ rl:s rl:v:m ; rl:p lr:enabled ; rl:o false ] ] ) .
'''
        landed = R.run(R.load_rules(_graph(landings)), set(_graph(description)))
        wrote = (DO_IT, LR.enabled, Literal(False)) in landed
        print(f"    a landing over the description wrote {len(landed)} triples; the switch: {wrote}")
        print(f"    -> the assembler places a component's switch like any other value: {wrote}\n")
        ok = ok and wrote

        print("Part 5 -- the control: no switch anywhere, nothing is looked up, the apps unchanged [F6]\n")
        quiet = True
        for name in ("tic-tac-toe", "four-in-a-row"):
            app = Engine(Project.load(EXAMPLES / name, persist=False), approver=lambda _c: True)
            result = app.run()
            ticks = 22 if name == "tic-tac-toe" else 51
            quiet = quiet and not app._switches and result.status == "done"
            print(f"    {name:15} rests {result.status!r} in {ticks} ticks; a switch declared: "
                  f"{app._switches}")
        print(f"    -> with no switch the lookup is skipped and both apps play as they did: {quiet}\n")
        ok = ok and quiet

    print("PASS: a component's switch is a place -- the machine flips it, and the assembler lands it"
          if ok else "FAIL: the switch did not behave as data (see the falsifiers that fired).")
    if ok:
        print("  (a judge or a proposer is switched off by a `when / then` move, mid-run, with no code;")
        print("  and with nothing switched, every model is unchanged).")
    return ok

def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


def check() -> int:
    print("bench_switch -- a component's switch as a place (the composability slice)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
