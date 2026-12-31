"""bench_state -- the `state` pack: a place that holds one value, its aggregate **in process**, and turn
re-expressed on it.

    engine/.venv/Scripts/python engine/benchmarks/bench_state.py --check

The **first core machine** of the tower (doc/notes/waists.md): a **library pack** that owns the
vocabulary of a *state* -- a place that holds one value over a run -- plus the two halves the machine
needs and the rule language cannot give one of:

  - an **algorithm judge** (`st:tallies`) for the **aggregate**: how many events have applied, and where
    that count sits in the declared cycle. A `COUNT` is exactly what a composable rule cannot express
    (doc/notes/rule_triples.md section 5), so it is code -- and here the code runs **in process, during
    derive** (`lr:algorithm`, D59), with **no subprocess and no sheet write** (doc/notes/algorithm_tools.md
    section 4: the substrate). The event place is **fixed** (`st:event`), so the judge's read slice is
    exact -- a *named* event predicate would read everything (D57);
  - a `when / then` **rule** (`st:current`) for the **reasoning**: read the position, take the cycle step
    there, derive the value. The arithmetic is the code's and the selection stays visible in the rule --
    **declare the rule/tool boundary**.

The pack **provides the places** -- `st:State`, `st:count`, `st:index`, `st:value` -- and requires
nothing; a domain supplies its subject, its events and its cycle as data. So it composes by
**place-sharing**, and the *substrate* (an external `lr:Tool`, an in-process algorithm judge) is a thing
behind the places -- swap it and no consumer changes.

The bar is **subsumption**: re-express `turn` (the alternation a game reads) on the state machine and
prove the shipping games -- tic-tac-toe and four-in-a-row -- play **identically**, step for step, with the
same `tn:turnOf`/`tn:turns` at every tick.

Falsifiers, in `--check`:
  F1  the pack's aggregate is not a declared algorithm judge (or the vocabulary is not provided).
  F2  the judge is not inert until approved, or -- approved -- does not derive the count and position.
  F3  the rule does not select the value from the cycle (no `st:value`, or the wrong one).
  F4  **state does not subsume turn**: a shipping game plays differently with turn on the state machine.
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
from loopingrules.project import Project  # noqa: E402
from loopingrules.trust import TrustStore  # noqa: E402
from loopingrules.vocab import LR  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
STATE = EXAMPLES / "state"
TURN = EXAMPLES / "turn"
TTT = EXAMPLES / "tic-tac-toe"
C4 = EXAMPLES / "four-in-a-row"

ST = Namespace("https://loopingrules.org/state#")
TN = Namespace("https://loopingrules.org/turn#")
EX = Namespace("urn:ex:")
ST_COUNT = ST["count"]
ST_INDEX = ST["index"]

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix st: <https://loopingrules.org/state#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix ex: <urn:ex:> .\n')

# A domain of our own: a job that moves through three phases (a 3-cycle, so it is not only parity). The
# events are a **fixed** place (`st:event`), so the tally's read slice is exact.
SHEET = PFX + """
ex:phase a st:State ; st:of ex:job ;
  st:cycle [ st:at 0 ; st:holds ex:solid ] ,
            [ st:at 1 ; st:holds ex:liquid ] ,
            [ st:at 2 ; st:holds ex:gas ] .
ex:phase st:event ex:s1 , ex:s2 .
"""
STACK = PFX + """
ex:gaseous a lr:Judge ; rdfs:label "the job is in its gas phase" ; rl:law rl:Judge ;
  rl:when ( [ rl:s rl:v:s ; rl:p st:value ; rl:o ex:gas ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:s ; rl:p ex:gaseous ; rl:o true ] ] ) .
"""


def local(term) -> str:
    return str(term).rsplit("#", 1)[-1] if term is not None else None


def _app(root: Path) -> Engine:
    """An app with the `state` layer, its code approved (D59), a sheet, and a second machine stacking."""
    shutil.copytree(STATE, root / "layers" / "state")
    (root / "model.ttl").write_text(STACK, encoding="utf-8")
    (root / "sheet.ttl").write_text(SHEET, encoding="utf-8")
    eng = Engine(Project.load(root, persist=False), approver=lambda _c: True,
                 trust=TrustStore(root, root / "trust.ttl"))
    return eng


def _judge(eng: Engine, name: str):
    return next((j for j in eng.judges if str(j.iri).endswith(name)), None)


# --- the turn re-expression, with the landing that puts a move on the state's event place -------------

def _state_turn_model() -> str:
    """`turn`, re-expressed on the state machine: a **landing** (a move -> the state's `st:event`) plus
    the two judges that publish the **same places** (`tn:turns`, `tn:turnOf`) from `st:count` /
    `st:value`. Everything else in the pack (the move shape, the resolver) is unchanged."""
    src = (TURN / "model.ttl").read_text(encoding="utf-8")
    head = """@prefix lr:   <https://loopingrules.org/ns#> .
@prefix tn:   <https://loopingrules.org/turn#> .
@prefix st:   <https://loopingrules.org/state#> .
@prefix rl:   <https://loopingrules.org/rl#> .
@prefix rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix req:  <https://loopingrules.org/request#> .
@prefix sh:   <http://www.w3.org/ns/shacl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

# turn, re-expressed on the `state` machine. A move is *landed* onto the state's event place -- the thin
# join a domain contributes (the state pack supplies the machine, not the material).
tn:landsEvents a lr:Judge ; rdfs:label "land: a move -> the state's event" ; rl:law rl:Judge ;
  rl:when ( [ rl:s rl:v:s ; rl:p st:of   ; rl:o rl:v:g ]
            [ rl:s rl:v:m ; rl:p tn:game ; rl:o rl:v:g ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:s ; rl:p st:event ; rl:o rl:v:m ] ] ) .

# the same two places, produced differently: `st:count` and `st:value` instead of a SPARQL count.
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


def _states_for(eng: Engine) -> Graph:
    """One state per round: the cycle is the players in the order they play (the one who starts, then
    the rest), the state is *about* the game (`st:of`), and the move judge lands the events."""
    g = Graph()
    for game in sorted(set(eng.sheet.subjects(TN.startWith, None)), key=str):
        starter = eng.sheet.value(game, TN.startWith)
        cycle = [starter] + [p for p in eng.sheet.objects(game, TN.player) if p != starter]
        state = URIRef(f"urn:state:{local(game)}")
        g.add((state, RDF.type, ST.State))
        g.add((state, ST.of, game))
        for i, v in enumerate(cycle):
            el = URIRef(f"urn:state:{local(game)}/{i}")
            g.add((el, ST.at, Literal(i)))
            g.add((el, ST.holds, v))
            g.add((state, ST.cycle, el))
    return g


def _play(eng: Engine, snapshots: list, limit: int = 400) -> tuple:
    """Play to rest, snapshotting the `tn:turnOf` map before each decision (so the two runs are compared
    on the *same* derived turn). No driver: the aggregate is derived **during** the tick (the algorithm
    judge), so nothing is staged between ticks. Records `(game, proposer, cell, mover)`."""
    seq = []
    for _ in range(limit):
        snapshots.append({local(g): local(p) for g, p in eng.view.subject_objects(TN.turnOf)})
        result = eng.step()
        if result.status != "applied":
            return seq, result.status
        record = next((r for r in result.report.records if r.status == "chosen"), None)
        if record is None:
            return seq, result.status
        b = record.bindings
        seq.append((local(b.get("g")), record.proposer, local(b.get("cell")), local(b.get("p"))))
    return seq, "limit"


def _subsumes(app: Path, root: Path) -> tuple:
    """Re-express turn on the state machine in a copy of `app` and play it; return
    `(identical, ship_seq, state_seq)`, where `identical` compares the moves *and* the turn facts."""
    ship_turns = []
    ship_seq, _ = _play(Engine(Project.load(app, persist=False), approver=lambda _c: True), ship_turns)
    shutil.copytree(app, root)
    shutil.rmtree(root / "layers" / "grid" / "__pycache__", ignore_errors=True)
    (root / "layers" / "turn" / "model.ttl").write_text(_state_turn_model(), encoding="utf-8")
    shutil.copytree(STATE, root / "layers" / "state")
    eng = Engine(Project.load(root, persist=False), approver=lambda _c: True,
                 trust=TrustStore(root, root / "trust.ttl"))
    eng.edit(add=set(_states_for(eng)))
    eng.trust_algorithms()                               # D59: the pack's code, approved
    state_turns = []
    state_seq, _ = _play(eng, state_turns)
    return (ship_seq == state_seq and ship_turns == state_turns), ship_seq, state_seq


def run() -> bool:
    ok = True
    with tempfile.TemporaryDirectory() as d:
        root = Path(d) / "app"
        eng = _app(root)

        print("The `state` pack: a place that holds one value; its aggregate **in process**, per tick.\n")
        print("Part 1 -- the pack: the places and the algorithm judge [F1]\n")
        judge = _judge(eng, "tallies")
        provides = set(eng.model.objects(URIRef("urn:lr:package:state"), LR.provides))
        declared = (judge is not None and judge.algorithm and judge.code.endswith("state_tally.py#tally")
                    and {ST.State, ST_COUNT, ST_INDEX, ST.value} <= provides)
        print(f"    the aggregate judge: {judge.name if judge else '-'}; "
              f"lr:algorithm {'yes' if judge and judge.algorithm else 'no'}; "
              f"derives {sorted(str(p).rsplit('#', 1)[-1] for p in (judge.writes if judge else ()))}")
        print(f"    provides st:State / st:count / st:index / st:value: {ST.State in provides}")
        print(f"    -> a vocabulary and an in-process algorithm judge [F1]: {declared}\n")
        ok = ok and declared

        print("Part 2 -- the judge: inert until approved, then the aggregate -- no subprocess [F2]\n")
        inert = bool(eng.algorithm_notes()) and not list(eng.derived.graph.triples((EX.phase, ST_COUNT, None)))
        approved = eng.trust_algorithms()
        count = eng.view.value(EX.phase, ST_COUNT)
        index = eng.view.value(EX.phase, ST_INDEX)
        print(f"    before approval: {eng.algorithm_notes().get(judge.iri, '')[:44]}... nothing derived: {inert}")
        print(f"    approved {Path(approved[0]).name if approved else '-'}; two events on a three-step "
              f"cycle -> st:count {count} ; st:index {index}")
        print(f"    -> the aggregate is code the user approves, run in process [F2]: "
              f"{inert and int(count) == 2 and int(index) == 2}\n")
        ok = ok and inert and int(count) == 2 and int(index) == 2

        print("Part 3 -- the rule: the position selects the value [F3]\n")
        selected = eng.view.value(EX.phase, ST.value)
        stacked = (EX.phase, EX.gaseous, Literal(True)) in eng.view
        print(f"    the position is 2, so the rule derives st:value {local(selected)}; "
              f"a second machine reads it (ex:gaseous {stacked})")
        print(f"    -> the rule selected the value, and a domain stacks on `st:value` [F3]: "
              f"{selected == EX.gas and stacked}\n")
        ok = ok and selected == EX.gas and stacked

        print("Part 4 -- the bar: turn re-expressed on state; the shipping games play identically [F4]\n")
        for app, title in ((TTT, "tic-tac-toe"), (C4, "four-in-a-row")):
            same, ship_seq, state_seq = _subsumes(app, Path(d) / f"sub-{title}")
            print(f"    {title}: shipping {len(ship_seq)} steps, state {len(state_seq)} steps, "
                  f"moves {ship_seq == state_seq}")
            print(f"      turn facts identical at every tick, and every move the same: {same}")
            ok = ok and same and bool(ship_seq)

        print("The ledger\n")
        print("    the `state` pack owns the vocabulary and an **in-process algorithm judge** for the\n"
              "    aggregate -- the same places as an external `lr:Tool`, run on the tick with no\n"
              "    subprocess and no sheet write. A domain lands its events on `st:event` and reads\n"
              "    `st:value` or `st:count`; and turn, re-expressed on it, plays both games exactly.\n")

    print("PASS: the state pack derives the aggregate in process, selects the value, and subsumes turn"
          if ok else "FAIL: the state pack did not derive, select, or subsume turn.")
    if ok:
        print("  -- the places are the pack's; the material is the domain's; the substrate is the swap.")
    return ok


def check() -> int:
    print("bench_state -- the state pack, an in-process aggregate, and the turn it subsumes\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
