"""bench_state -- the `state` pack: a place that holds one value, and turn re-expressed on it.

    engine/.venv/Scripts/python engine/benchmarks/bench_state.py --check

The **first core machine** of the tower (doc/notes/waists.md, the core machines): a **library pack**
that owns the vocabulary of a *state* -- a place that holds one value over a run, about some subject --
plus the two halves the machine needs and the rule language cannot give one of:

  - a pure **tool** (`st:tally`) for the **aggregate**: how many events have applied, and where that
    count sits in the declared cycle. A `COUNT` is exactly what a composable rule cannot express
    (doc/notes/rule_triples.md section 5), so it is a tool -- and `lr:pure`, so a search may run it and
    roll it back (doc/notes/algorithm_tools.md section 10, the `math` pack's pattern);
  - a `when / then` **rule** (`st:current`) for the **reasoning**: read the position, take the cycle
    step there, derive the value. The arithmetic is the tool's and the selection stays visible in the
    rule -- **declare the rule/tool boundary**, do not let a tool hide the reasoning.

The pack **provides the places** -- `st:State`, `st:count`, `st:index`, `st:value` -- and requires
nothing; a domain supplies its subject, its events and its cycle as data. So it composes by
**place-sharing**, and the implementation could be swapped (a tool now, an in-sheet counter later)
without any consumer seeing a difference -- that is the point of declaring places, not mechanisms.

The bar is **subsumption**: re-express `turn` (the alternation a game reads) on the state machine and
prove the shipping games -- tic-tac-toe and four-in-a-row -- play **identically**, step for step, with
the same `tn:turnOf`/`tn:turns` at every tick. If a game played differently, state did not subsume turn.

Falsifiers, in `--check`:
  F1  the pack's tool is not read as a declared, **pure** tool, or the vocabulary is not provided.
  F2  the tool does not compute the aggregate (the count / the position is wrong).
  F3  the rule does not select the value from the cycle (no `st:value`, or the wrong one).
  F4  **state does not subsume turn**: a shipping game plays differently with turn on the state machine.
  F5  the tool hides the reasoning: it writes `st:value` itself, instead of leaving the selection to the
      rule (the tool/tool boundary broke).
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
from loopingrules.package import declared, manifests  # noqa: E402
from loopingrules.project import Project  # noqa: E402
from loopingrules.tools import state_tally  # noqa: E402
from loopingrules.vocab import LR  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
STATE = EXAMPLES / "state"
TURN = EXAMPLES / "turn"
TTT = EXAMPLES / "tic-tac-toe"
C4 = EXAMPLES / "four-in-a-row"

ST = Namespace("https://loopingrules.org/state#")
TN = Namespace("https://loopingrules.org/turn#")
EX = Namespace("urn:ex:")
# `count` and `index` collide with `str` methods, so name them explicitly (as the tools do).
ST_COUNT = URIRef(str(ST) + "count")
ST_INDEX = URIRef(str(ST) + "index")

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix st: <https://loopingrules.org/state#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix ex: <urn:ex:> .\n')

# A domain of our own: a job that moves through three phases (a 3-cycle, so it is not only parity),
# two events applied, and a second machine that reads `st:value` (F3, and a place another pack shares).
SHEET = PFX + """
ex:phase a st:State ; st:of ex:job ; st:counts ex:step ;
  st:cycle [ st:at 0 ; st:holds ex:solid ] ,
            [ st:at 1 ; st:holds ex:liquid ] ,
            [ st:at 2 ; st:holds ex:gas ] .
ex:step1 ex:step ex:job . ex:step2 ex:step ex:job .
"""
STACK = PFX + """
ex:gaseous a lr:Judge ; rdfs:label "the job is in its gas phase" ; rl:law rl:Judge ;
  rl:when ( [ rl:s rl:v:s ; rl:p st:value ; rl:o ex:gas ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:s ; rl:p ex:gaseous ; rl:o true ] ] ) .
"""


def local(term) -> str:
    return str(term).rsplit("#", 1)[-1] if term is not None else None


def _graph(files) -> Graph:
    g = Graph()
    for f in files:
        g.parse(f, format="turtle")
    return g


def _app(root: Path) -> Engine:
    shutil.copytree(STATE, root / "layers" / "state")
    (root / "model.ttl").write_text(STACK, encoding="utf-8")
    (root / "sheet.ttl").write_text(SHEET, encoding="utf-8")
    return Engine(Project.load(root, persist=False), approver=lambda _c: True)


def _tool(eng: Engine, name: str):
    return next((t for t in eng.tools if str(t.iri).endswith(name)), None)


def _formula() -> str:
    """The state and its events as one line of Turtle for the tool's `'{}'` (no quote, no newline)."""
    return ("<urn:ex:phase> a st:State ; st:of <urn:ex:job> ; st:counts <urn:ex:step> ; "
            "st:cycle <urn:ex:e0> , <urn:ex:e1> , <urn:ex:e2> . "
            "<urn:ex:e0> st:at 0 ; st:holds <urn:ex:solid> . "
            "<urn:ex:e1> st:at 1 ; st:holds <urn:ex:liquid> . "
            "<urn:ex:e2> st:at 2 ; st:holds <urn:ex:gas> . "
            "<urn:ex:step1> <urn:ex:step> <urn:ex:job> . <urn:ex:step2> <urn:ex:step> <urn:ex:job> .")


# --- the turn re-expression, and the driver that keeps the tally current ---------------------------

def _state_turn_model() -> str:
    """`turn`'s two judges, re-expressed on the state machine: the **same places** (`tn:turns`,
    `tn:turnOf`), produced differently -- read `st:count` / `st:value` instead of counting and doing
    parity in SPARQL. Everything else in the pack (the move shape, the resolver) is unchanged."""
    src = (TURN / "model.ttl").read_text(encoding="utf-8")
    head = """@prefix lr:   <https://loopingrules.org/ns#> .
@prefix tn:   <https://loopingrules.org/turn#> .
@prefix st:   <https://loopingrules.org/state#> .
@prefix rl:   <https://loopingrules.org/rl#> .
@prefix rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix req:  <https://loopingrules.org/request#> .
@prefix sh:   <http://www.w3.org/ns/shacl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

# turn, re-expressed on the `state` machine: the same two places, produced differently.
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
    the rest), the events are the moves (`tn:game`). The subject, the events and the cycle are the
    domain's data -- the state pack supplies the machine, not the material."""
    g = Graph()
    for game in sorted(set(eng.sheet.subjects(TN.startWith, None)), key=str):
        starter = eng.sheet.value(game, TN.startWith)
        cycle = [starter] + [p for p in eng.sheet.objects(game, TN.player) if p != starter]
        state = URIRef(f"urn:state:{local(game)}")
        g.add((state, RDF.type, ST.State))
        g.add((state, ST.of, game))
        g.add((state, ST.counts, TN.game))
        for i, v in enumerate(cycle):
            el = URIRef(f"urn:state:{local(game)}/{i}")
            g.add((el, ST.at, Literal(i)))
            g.add((el, ST.holds, v))
            g.add((state, ST.cycle, el))
    return g


def _recount(eng: Engine) -> None:
    """Keep the tally current before a tick: run the pack's tool and commit its places. The tool is
    **pure**, and run committed it writes back, exactly as a tool may (doc/notes/algorithm_tools.md
    section 10). It is called **in process** here -- the *same* code the `lr:Tool` spawns, without the
    shell and a fresh interpreter (section 4: the ~0.9 s spawn, which a per-tick call cannot afford). The
    pack's *declaration* (`lr:Tool` / `lr:mayRun`) is still checked in Part 1, and the engine's
    `run_tool` is exercised in Part 2, so nothing about the tool being *declared* is lost. The spec graph
    is built directly (no Turtle text) -- only the tool's own output is round-tripped, as it is a tool."""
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


def _play(eng: Engine, keep_tally: bool, snapshots: list, limit: int = 400) -> tuple:
    """Play to rest. `keep_tally` keeps the state tally current before each tick (the shipping app does
    not need it). `snapshots` collects the `tn:turnOf` map at every tick, before the decision -- so the
    two runs are compared on the *same* derived turn. Records each decision as
    `(game, proposer, cell, mover)`."""
    seq = []
    for _ in range(limit):
        if keep_tally:
            _recount(eng)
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
    `(identical, ship_seq, state_seq)`, where `identical` compares the moves *and* the turn facts at
    every tick."""
    ship_turns = []
    ship_seq, _ = _play(Engine(Project.load(app, persist=False), approver=lambda _c: True),
                        False, ship_turns)
    shutil.copytree(app, root)
    shutil.rmtree(root / "layers" / "grid" / "__pycache__", ignore_errors=True)
    (root / "layers" / "turn" / "model.ttl").write_text(_state_turn_model(), encoding="utf-8")
    shutil.copytree(STATE, root / "layers" / "state")
    eng = Engine(Project.load(root, persist=False), approver=lambda _c: True)
    eng.edit(add=set(_states_for(eng)))
    state_turns = []
    state_seq, _ = _play(eng, True, state_turns)
    return (ship_seq == state_seq and ship_turns == state_turns), ship_seq, state_seq


def run() -> bool:
    ok = True
    with tempfile.TemporaryDirectory() as d:
        root = Path(d) / "app"
        eng = _app(root)

        print("The `state` pack: a place that holds one value; a tool for the aggregate, a rule for the\n"
              "reasoning; and turn re-expressed on it.\n")
        print("Part 1 -- the pack: the places, the pure tool, and the declared command [F1]\n")
        tool = _tool(eng, "tally")
        package = URIRef("urn:lr:package:state")
        provides = set(eng.model.objects(package, LR.provides))
        # a pack that ships a tool must **declare** its command (`lr:mayRun`), so a composite may run it
        declares = bool(tool) and declared(manifests(root), tool.render(["x"])) is True
        pack_ok = (tool is not None and tool.pure and tool.format == LR.Turtle
                   and "state_tally" in tool.command
                   and {ST.State, ST_COUNT, ST_INDEX, ST.value} <= provides and declares)
        print(f"    tool {tool.label if tool else '-'}  pure {tool.pure if tool else '-'}  "
              f"command {tool.command if tool else '-'}")
        print(f"    provides st:State / st:count / st:index / st:value: {ST.State in provides}")
        print(f"    the pack **declares** its command (`lr:mayRun`), so a composite may run it: {declares}")
        print(f"    -> a vocabulary, a pure tool, and a declared command [F1]: {pack_ok}\n")
        ok = ok and pack_ok

        print("Part 2 -- the tool: the aggregate and the position, speculatively [F2]\n")
        before = set(eng.sheet)
        got = eng.run_tool(tool, [_formula()])
        count = next((o for s, p, o in got if s == EX.phase and p == ST_COUNT), None)
        index = next((o for s, p, o in got if s == EX.phase and p == ST_INDEX), None)
        quiet = set(eng.sheet) == before
        values_kept = any(p == ST.value for _s, p, _o in got)
        print("    two events applied on a three-step cycle: solid -> liquid -> gas")
        print(f"    the tool writes st:count {count} ; st:index {index} (2 mod 3), nothing else")
        print(f"    the sheet is untouched (speculative) [F2]: {quiet};  it keeps no st:value [F5]: "
              f"{not values_kept}")
        print(f"    -> the aggregate is the tool's and the reasoning is not [F2, F5]: "
              f"{int(count) == 2 and int(index) == 2 and quiet and not values_kept}\n")
        ok = ok and int(count) == 2 and int(index) == 2 and quiet and not values_kept

        print("Part 3 -- the rule: the position selects the value [F3]\n")
        eng.edit(add={(EX.phase, ST_INDEX, Literal(2))})
        eng.refresh()
        selected = next((o for s, p, o in eng.view if s == EX.phase and p == ST.value), None)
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
        print("    the `state` pack owns the vocabulary and one **pure tool**; a domain says its\n"
              "    subject, its events and its cycle, and reads `st:value` or `st:count`. The tool\n"
              "    gives the arithmetic, the rule decides the value -- the boundary is declared, so\n"
              "    the arithmetic could be swapped for an in-sheet counter with no consumer's\n"
              "    difference. And turn, re-expressed on it, plays both games exactly.\n")

    print("PASS: the state pack computes the aggregate, selects the value, and subsumes turn"
          if ok else "FAIL: the state pack did not read, compute, select, or subsume turn.")
    if ok:
        print("  -- the places are the pack's; the material is the domain's; the tool is pure.")
    return ok


def check() -> int:
    print("bench_state -- the state pack and the turn it subsumes (waists.md, rule_triples.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
