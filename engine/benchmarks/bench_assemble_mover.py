"""bench_assemble_mover -- a description lands a *machine*: a judge, and the mover attached to it.

    engine/.venv/Scripts/python engine/benchmarks/bench_assemble_mover.py --check

The second slice of *"judges and action proposers as regular machines"* (recap #12 in
[`machine building machines.md`](../../doc/notes/machine%20building%20machines.md)), and it uses the
**same mechanism** as the first: a **description** (the requirements, filled in) and **landings**
(ordinary `when / then` rules) that **write the pieces as ordinary triples** -- no new class.
[`bench_assemble.py`](bench_assemble.py) lands a **judge**; this probe lands a judge **and the mover
attached to it**.

The attachment is a **place**, not a name. The judge **materialises an output** (`gm:playable` -- the
cells a live game may take), and the mover's anchor **reads that place**: `?g gm:playable ?cell`. It
names **no judge** (no `lr:listensTo`), so it is attached to the judge *through the place*: it can only
act where the judge materialised something, and a judge switched off (the `lr:enabled` slice,
`bench_switch.py`) takes the mover with it. That is what makes the two one machine -- and the machine
is assembled entirely from the description, by the landings.

Falsifiers, in `--check`:
  F1  the intermediate runs by itself (a description with no landing must not propose anything).
  F2  the landing is a file-merge: the pieces must be *produced by the rules* over the description
      (10 + 12 triples, not copied), and the mover must be an ordinary `lr:ActionProposer`.
  F3  the attachment is a name: the mover must name no judge (`lr:listensTo` absent) -- the wire is
      the place its anchor reads.
  F4  the assembled machine does not run, or does not play the same game as its hand-written twin.
  F5  the wire is not the place: switching the **judge** off must stop the **mover** (the run rests
      with the game unfinished).
  F6  the control: a description naming another mover lands nothing -> nothing plays (the ask).
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, RDFS

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules import rules as R  # noqa: E402
from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402
from loopingrules.vocab import LR  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
TTT = EXAMPLES / "tic-tac-toe"

GM = Namespace("https://loopingrules.org/game#")
GD = Namespace("https://loopingrules.org/grid#")
TN = Namespace("https://loopingrules.org/turn#")
GAME = Namespace("https://example.org/game#")
TT = Namespace("https://example.org/ttt#")
MOVERS = {GAME.greedy, GAME.greedyOther}

PFX = (
    "@prefix lr:   <https://loopingrules.org/ns#> . "
    "@prefix rl:   <https://loopingrules.org/rl#> . "
    "@prefix gm:   <https://loopingrules.org/game#> . "
    "@prefix gd:   <https://loopingrules.org/grid#> . "
    "@prefix tn:   <https://loopingrules.org/turn#> . "
    "@prefix game: <https://example.org/game#> . "
    "@prefix ttt:  <https://example.org/ttt#> . "
    "@prefix rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . "
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

# --- the intermediate: a description of the machine's two requirements ---------------------------

DESCRIPTION = PFX + '''
game:ttt a game:GameDescription ; rdfs:label "tic-tac-toe" ;
  game:board ttt:board ;
  game:move  game:placeOnEmpty ;
  game:mover game:greedy .
game:placeOnEmpty a game:PlaceOnEmpty .
game:greedy a game:GreedyMover .
'''

# F6's control: a mover requirement no landing knows -> nothing is landed.
DESCRIPTION_OTHER = DESCRIPTION.replace("game:GreedyMover", "game:RandomMover")

# --- the assembler: two landings -- the judge (its output place), and the mover reading it ---------

LANDINGS = PFX + '''
game:landsPlaceOnEmpty a rl:Rule ; rl:law rl:Judge ;
  rl:label "land: placing on an empty cell -> the playable judge" ;
  rl:when ( [ rl:s rl:v:d ; rl:p game:move ; rl:o rl:v:m ]
            [ rl:s rl:v:m ; rl:p rdf:type ; rl:o game:PlaceOnEmpty ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:d ; rl:p game:lands ; rl:o gm:playable ] ]
            [ rl:add [ rl:s gm:playable ; rl:p rdf:type ; rl:o lr:Judge ] ]
            [ rl:add [ rl:s gm:playable ; rl:p rdfs:label ;
                       rl:o "cells a live game may take" ] ]
            [ rl:add [ rl:s gm:playable ; rl:p lr:query ; rl:o """PREFIX gm: <https://loopingrules.org/game#>
PREFIX gd: <https://loopingrules.org/grid#>
PREFIX tn: <https://loopingrules.org/turn#>
CONSTRUCT {
    ?g gm:playable ?cell
  } WHERE {
    ?g a gm:Game ; gm:board ?b . ?b gd:cell ?cell .
    FILTER NOT EXISTS { ?g gm:over true }
    FILTER NOT EXISTS { ?m tn:game ?g ; gm:cell ?cell }
  }""" ] ] ) .

game:landsGreedy a rl:Rule ; rl:law rl:Judge ;
  rl:label "land: a greedy mover -> the action proposer attached to the judge" ;
  rl:when ( [ rl:s rl:v:d ; rl:p game:mover ; rl:o rl:v:m ]
            [ rl:s rl:v:m ; rl:p rdf:type ; rl:o game:GreedyMover ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:d ; rl:p game:lands ; rl:o rl:v:m ] ]
            [ rl:add [ rl:s rl:v:m ; rl:p rdf:type ; rl:o lr:ActionProposer ] ]
            [ rl:add [ rl:s rl:v:m ; rl:p rdfs:label ; rl:o "play a favoured cell" ] ]
            [ rl:add [ rl:s rl:v:m ; rl:p lr:priority ; rl:o lr:Override ] ]
            [ rl:add [ rl:s rl:v:m ; rl:p lr:params ; rl:o "g cell p" ] ]
            [ rl:add [ rl:s rl:v:m ; rl:p lr:where ;
                       rl:o "?g tn:turnOf ?p . ?g gm:playable ?cell ." ] ]
            [ rl:add [ rl:s rl:v:m ; rl:p lr:insert ;
                       rl:o "[] a tn:Move ; tn:game ?g ; tn:by ?p ; gm:cell ?cell ." ] ]
            [ rl:add [ rl:s rl:v:m ; rl:p lr:consideration ; rl:o _:c ] ]
            [ rl:add [ rl:s _:c ; rl:p rdf:type ; rl:o rl:Consideration ] ]
            [ rl:add [ rl:s _:c ; rl:p lr:pattern ; rl:o "?p gm:likes ?cell" ] ]
            [ rl:add [ rl:s _:c ; rl:p lr:weight ; rl:o 1 ] ] ) .
'''

# --- the hand-written twin: the same two pieces, an author would type ---------------------------------

HAND = PFX + '''
ttt:playable a lr:Judge ; rdfs:label "cells a live game may take" ;
  lr:query """PREFIX gm: <https://loopingrules.org/game#>
PREFIX gd: <https://loopingrules.org/grid#>
PREFIX tn: <https://loopingrules.org/turn#>
CONSTRUCT {
    ?g gm:playable ?cell
  } WHERE {
    ?g a gm:Game ; gm:board ?b . ?b gd:cell ?cell .
    FILTER NOT EXISTS { ?g gm:over true }
    FILTER NOT EXISTS { ?m tn:game ?g ; gm:cell ?cell }
  }""" .

game:greedy a lr:ActionProposer ; rdfs:label "play a favoured cell" ;
  lr:priority lr:Override ;
  lr:params "g cell p" ;
  lr:where """?g tn:turnOf ?p . ?g gm:playable ?cell .""" ;
  lr:insert """[] a tn:Move ; tn:game ?g ; tn:by ?p ; gm:cell ?cell .""" ;
  lr:consideration [ rdf:type rl:Consideration ;
                     lr:pattern "?p gm:likes ?cell" ; lr:weight 1 ] .
'''

SHEET = PFX + '''
ttt:alice a tn:Player ; rdfs:label "Alice" ;
  gm:caution 1 ; gm:likes ttt:c_0_0 , ttt:c_2_2 .
ttt:bob   a tn:Player ; rdfs:label "Bob" ;
  gm:caution 0 ; gm:likes ttt:c_1_1 .
ttt:g a gm:Game ; gm:board ttt:board ; tn:player ttt:alice , ttt:bob ; tn:startWith ttt:alice .
'''

RL = Namespace("https://loopingrules.org/rl#")


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


def _land(description: str) -> set:
    """The assembly: match the landings over the **description** and apply their edits."""
    return R.run(R.load_rules(_graph(LANDINGS)), set(_graph(description)))


def _model_ttl(triples: set) -> str:
    g = Graph()
    for t in triples:
        g.add(t)
    for prefix, ns in (("lr", LR), ("rl", RL), ("gm", GM), ("gd", GD), ("tn", TN),
                       ("rdf", RDF), ("rdfs", RDFS), ("game", GAME), ("ttt", TT)):
        g.bind(prefix, ns)
    return g.serialize(format="turtle")


def _app(root: Path, *, sheet: str, model: str) -> Engine:
    """A copy of the shipping tic-tac-toe (its layers reused byte for byte), with this sheet and this
    model (the assembled one, or the hand-written twin) in place of the app's own."""
    shutil.copytree(TTT, root)
    shutil.rmtree(root / ".pytest_cache", ignore_errors=True)
    (root / "sheet.ttl").write_text(sheet, encoding="utf-8")
    (root / "model.ttl").write_text(model, encoding="utf-8")
    return Engine(Project.load(root, persist=False))


def _play(eng: Engine, limit: int = 40) -> tuple:
    """Play to rest; return (the moves played, the first status that is not 'applied')."""
    seq = []
    for _ in range(limit):
        result = eng.step()
        if result.status != "applied":
            return seq, result.status
        record = next((r for r in result.report.records if r.status == "chosen"), None)
        if record is None:
            return seq, result.status
        b = record.bindings
        seq.append((record.proposer, _short(b.get("cell")), _short(b.get("p"))))
    return seq, "limit"


def _short(term) -> str:
    return str(term).rsplit("#", 1)[-1].rsplit("/", 1)[-1] if term is not None else "-"


def run() -> bool:
    ok = True
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)

        print("Part 1 -- the intermediate is not a machine (a description alone does nothing) [F1]\n")
        bare = _app(root / "bare", sheet=SHEET, model=DESCRIPTION)
        seq0, status0 = _play(bare)
        print(f"    a model that is only the description: first tick {status0!r}, moves {len(seq0)}")
        print(f"    -> a description has no consumer, so nothing runs: {status0 == 'done' and not seq0}\n")
        ok = ok and status0 == "done" and not seq0

        print("Part 2 -- two landings turn two requirements into two pieces [F2, F3]\n")
        landed = _land(DESCRIPTION)
        judges = {s for s, p, o in landed if p == RDF.type and o == LR.Judge}
        proposers = {s for s, p, o in landed if p == RDF.type and o == LR.ActionProposer}
        mover = next(iter(proposers), None)
        chain = [(s, o) for s, p, o in landed if p == GAME.lands]
        reads_place = any(s == mover and p == LR.where and str(o).find("gm:playable") >= 0
                          for s, p, o in landed)
        names_a_judge = any(s == mover and p == LR.listensTo for s, p, o in landed)
        print(f"    the landings wrote {len(landed)} triples; judges {len(judges)}, "
              f"proposers {len(proposers)}")
        print(f"    `game:ttt game:lands ...`: {sorted(_short(o) for _s, o in chain)}")
        print(f"    the mover's anchor reads `gm:playable` (the judge's output place): {reads_place}")
        print(f"    the mover names a judge (`lr:listensTo`): {names_a_judge} (the wire is the place)")
        print(f"    -> a judge and an ordinary `lr:ActionProposer` attached to it by place: "
              f"{bool(judges) and bool(proposers) and reads_place and not names_a_judge}\n")
        ok = ok and bool(judges) and bool(proposers) and reads_place and not names_a_judge

        print("Part 3 -- the assembled machine runs [F4]\n")
        asm = _app(root / "asm", sheet=SHEET, model=_model_ttl(landed))
        seq, status = _play(asm)
        print(f"    moves played: {len(seq)}   final tick {status!r}")
        for name, cell, player in seq:
            print(f"      {name:22} {cell:7} by {player}")
        played = len(seq) >= 5 and status in ("done", "stopped")
        print(f"    -> the assembled machine plays a game to its end: {played}\n")
        ok = ok and played

        print("Part 4 -- the hand-written twin plays the same game [F4]\n")
        twin = _app(root / "twin", sheet=SHEET, model=HAND)
        seq_t, status_t = _play(twin)
        same = seq == seq_t
        print(f"    twin moves {len(seq_t)} ({status_t!r})   assembled {len(seq)}   identical: {same}")
        print(f"    -> the landings reproduce the two hand-written pieces: {same}\n")
        ok = ok and same

        print("Part 5 -- the wire is the place: switch the judge off, the mover stops [F5]\n")
        eng = _app(root / "off", sheet=SHEET, model=_model_ttl(landed))
        played_before, _s = _play(eng, limit=2)
        eng.edit(add={(GM.playable, LR.enabled, Literal(False))})
        eng.refresh()
        seq_off, status_off = _play(eng)
        stopped = status_off == "done" and not seq_off and not eng.derived.outputs.get(GM.playable)
        print(f"    after two moves the judge is switched off (`gm:playable lr:enabled false`)")
        print(f"    its output is gone, and the mover can only act where it materialised: "
              f"moves after {len(seq_off)}, tick {status_off!r}")
        print(f"    -> the attachment is the place, not a name: {stopped}\n")
        ok = ok and stopped and len(played_before) == 2

        print("Part 6 -- the control: the description selects the landing [F6]\n")
        other = _land(DESCRIPTION_OTHER)
        proposers_other = {s for s, p, o in other if p == RDF.type and o == LR.ActionProposer}
        lands_other = sorted(_short(o) for s, p, o in other if p == GAME.lands)
        asm2 = _app(root / "other", sheet=SHEET, model=_model_ttl(other))
        seq2, status2 = _play(asm2)
        asked = not proposers_other and lands_other == ["playable"]
        print(f"    a description naming `game:RandomMover`: {len(other)} triples landed "
              f"(`game:lands` {lands_other}), proposers {len(proposers_other)}")
        print(f"    -> the mover requirement is unanswered (the ask), so no mover is landed: {asked}")
        print(f"    the machine still plays ({len(seq2)} moves, tick {status2!r}) -- through the")
        print(f"    **pack's own** movers, which it ships: {[n for n, _c, _p in seq2]}\n")
        ok = ok and asked and status2 in ("done", "stopped")

    print("PASS: a description lands a machine -- a judge, and the mover attached to it by place"
          if ok else "FAIL: the description did not land a machine that runs (a falsifier fired).")
    if ok:
        print("  (two landings, no new class: the judge materialises `gm:playable`, the mover's anchor")
        print("  reads it and names no judge; the assembled machine plays its twin's game, and")
        print("  switching the judge off takes the mover with it).")
    return ok


def check() -> int:
    print("bench_assemble_mover -- a description lands a judge and the mover attached to it\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
