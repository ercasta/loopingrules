"""bench_assemble -- the assembler's first slice: a description lands into a machine (doc/notes/assemble.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_assemble.py --check

The pipeline is **prompt -> description -> machine** (doc/notes/assemble.md §4). The middle step is the
one that does not exist yet: a **description** (a machine's *requirements*, filled in) has **no
consumer** -- nothing lands it into a machine. This probe builds the smallest consumer there is: **one
landing** -- a `when / then` rule that turns one requirement of the description into one piece of the
machine -- and then **runs** the assembled machine and compares it to the shipping app.

The worked case is the real **tic-tac-toe** (the m,n,k packs turn / grid / game). Its `game` pack
requires an app to supply exactly one thing no pack can guess: **`gm:playable`** -- which cells a
player may take next (doc/notes/mnk.md). The shipping app *writes* that judge by hand. Here the
description *names the requirement* (`game:move [ a game:PlaceOnEmpty ]`) and a landing **lands** the
judge; the same board, players and packs are reused byte for byte.

Claim, written before the numbers: a description alone is **not** a machine; one landing turns a
requirement into a piece; the assembled machine **runs** and plays the **same game** as the authored
app; and the piece is an **ordinary role class** (`lr:Judge`) -- the assembler adds no class.

Falsifiers, in `--check`:
  F1  the intermediate runs by itself: a description with no landing already proposes actions -- it
      must not (it is not a machine).
  F2  the landing is a file-merge: the piece must be *produced by the rule* over the description, and
      it is *selected by the description* -- a description naming another move lands nothing (F5).
  F3  the assembled machine does not run (no moves) or does not finish.
  F4  the assembled machine plays *differently* from the authored app (the sequences must be equal).
  F5  the control: `game:PlaceOnTop` (not `PlaceOnEmpty`) lands nothing -> the assembled model has no
      playable judge -> nothing plays.
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Namespace, RDF, RDFS

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules import rules as R  # noqa: E402
from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
TTT = EXAMPLES / "tic-tac-toe"

LR = Namespace("https://loopingrules.org/ns#")
GM = Namespace("https://loopingrules.org/game#")
GD = Namespace("https://loopingrules.org/grid#")
TN = Namespace("https://loopingrules.org/turn#")
GAME = Namespace("https://example.org/game#")
TT = Namespace("https://example.org/ttt#")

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

# --- the intermediate: a description (requirements, filled in) ----------------------------------

DESCRIPTION = PFX + '''
game:ttt a game:GameDescription ; rdfs:label "tic-tac-toe" ;
  game:board ttt:board ;
  game:move  game:placeOnEmpty .
game:placeOnEmpty a game:PlaceOnEmpty .
'''

# F5's control: a requirement no landing knows -> nothing is landed.
DESCRIPTION_OTHER = DESCRIPTION.replace("game:PlaceOnEmpty", "game:PlaceOnTop")

# --- the assembler: one landing (the `game` pack's builder) -------------------------------------

LANDINGS = PFX + '''
game:landsPlaceOnEmpty a rl:Rule ; rl:law rl:Judge ;
  rl:label "land: placing on an empty cell -> the playable judge" ;
  rl:when ( [ rl:s rl:v:d ; rl:p game:move ; rl:o rl:v:m ]
            [ rl:s rl:v:m ; rl:p rdf:type ; rl:o game:PlaceOnEmpty ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:d ; rl:p game:lands ; rl:o gm:playable ] ]
            [ rl:add [ rl:s gm:playable ; rl:p rdf:type ; rl:o lr:Judge ] ]
            [ rl:add [ rl:s gm:playable ; rl:p rdfs:label ;
                       rl:o "cells a live game may play" ] ]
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
'''

# --- the sheet: one game, the two players (the same data the shipping app uses) -----------------

SHEET = PFX + '''
ttt:alice a tn:Player ; rdfs:label "Alice" ;
  gm:caution 1 ; gm:likes ttt:c_0_0 , ttt:c_2_2 .
ttt:bob   a tn:Player ; rdfs:label "Bob" ;
  gm:caution 0 ; gm:likes ttt:c_1_1 .
ttt:g a gm:Game ; gm:board ttt:board ; tn:player ttt:alice , ttt:bob ; tn:startWith ttt:alice .
'''


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


def _land(description: str) -> set:
    """The assembly: match the landings over the **description** and apply their edits. Returns the
    new triples -- the machine's rules, *produced* by the landings (not copied from an app)."""
    return R.run(R.load_rules(_graph(LANDINGS)), set(_graph(description)))


def _model_ttl(triples: set) -> str:
    g = Graph()
    for t in triples:
        g.add(t)
    for prefix, ns in (("lr", LR), ("gm", GM), ("gd", GD), ("tn", TN),
                       ("rdf", RDF), ("rdfs", RDFS), ("game", GAME)):
        g.bind(prefix, ns)
    return g.serialize(format="turtle")


def _app(root: Path, *, sheet: str, model: str | None = None) -> Engine:
    """A copy of the shipping tic-tac-toe (its layers and knowledge reused byte for byte), with this
    sheet -- and, when given, this assembled model replacing the app's hand-written one."""
    shutil.copytree(TTT, root)
    shutil.rmtree(root / ".pytest_cache", ignore_errors=True)
    (root / "sheet.ttl").write_text(sheet, encoding="utf-8")
    if model is not None:
        (root / "model.ttl").write_text(model, encoding="utf-8")
    return Engine(Project.load(root, persist=False))


def _bare(root: Path, *, sheet: str, model: str) -> Engine:
    """An engine with a model and a sheet and **no packs** -- the description alone."""
    root.mkdir(parents=True, exist_ok=True)
    (root / "model.ttl").write_text(model, encoding="utf-8")
    (root / "sheet.ttl").write_text(sheet, encoding="utf-8")
    return Engine(Project.load(root, persist=False))


def _play(eng: Engine, limit: int = 40) -> list:
    """Play to rest; return the sequence of moves: (proposer, cell, player)."""
    seq = []
    for _ in range(limit):
        result = eng.step()
        if result.status != "applied":
            return seq, result.status
        record = next((r for r in result.report.records if r.status == "chosen"), None)
        if record is None:
            return seq, result.status
        b = record.bindings
        seq.append((record.proposer, str(b.get("cell")), str(b.get("p"))))
    return seq, "limit"


def _short(iri) -> str:
    return str(iri).rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def run() -> bool:
    ok = True
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)

        print("Part 1 -- the intermediate is not a machine (the description alone does nothing)\n")
        bare = _bare(root / "bare", sheet=SHEET, model=DESCRIPTION)
        seq0, status0 = _play(bare)
        print(f"    a model that is only the description, on a real game sheet")
        print(f"    first tick {status0!r}, moves played {len(seq0)}")
        print(f"    -> a description has no consumer, so nothing runs: {status0 == 'done' and not seq0}\n")
        ok = ok and status0 == "done" and not seq0

        print("Part 2 -- one landing turns a requirement into a piece\n")
        landed = _land(DESCRIPTION)
        judges = {s for s, p, o in landed if p == RDF.type and o == LR.Judge}
        query = next((o for s, p, o in landed if s == GM.playable and p == LR.query), None)
        chained = (GAME.ttt, GAME.lands, GM.playable) in landed
        print(f"    the landing matched `game:move game:placeOnEmpty` and added {len(landed)} triples")
        print(f"    the piece is an ordinary `lr:Judge` ({len(judges)} of them; no new class): {bool(judges)}")
        print(f"    `game:ttt game:lands gm:playable`: {chained}")
        print(f"    its query:\n        {str(query).strip().splitlines()[0]} ...")
        print(f"    -> one requirement landed one piece: {bool(judges) and chained and query is not None}\n")
        ok = ok and bool(judges) and chained and query is not None

        print("Part 3 -- the assembled machine runs\n")
        model = _model_ttl(landed)
        asm = _app(root / "asm", sheet=SHEET, model=model)
        seq, status = _play(asm)
        cells = sorted({c for _n, c, _p in seq})
        print(f"    the assembled model is `gm:playable` alone; the packs (turn / grid / game) are reused")
        print(f"    moves played: {len(seq)}   final tick {status!r}   distinct cells {len(cells)}")
        for name, cell, player in seq:
            print(f"      {name:9} {_short(cell):7} by {_short(player)}")
        played = len(seq) >= 5 and status in ("done", "stopped")
        print(f"    -> the assembled machine plays a game to its end: {played}\n")
        ok = ok and played

        print("Part 4 -- it plays the same game as the authored app\n")
        auth = _app(root / "auth", sheet=SHEET)
        seq_a, _status_a = _play(auth)
        same = seq == seq_a
        print(f"    authored app moves: {len(seq_a)}   assembled: {len(seq)}   identical: {same}")
        print(f"    -> the landing reproduces the app's hand-written judge: {same}\n")
        ok = ok and same

        print("Part 5 -- the control: the description selects the landing\n")
        other = _model_ttl(_land(DESCRIPTION_OTHER))
        landed_other = len(_land(DESCRIPTION_OTHER))
        asm2 = _app(root / "other", sheet=SHEET, model=other)
        seq2, status2 = _play(asm2)
        print(f"    a description naming `game:PlaceOnTop`: {landed_other} triples landed, "
              f"first tick {status2!r}, moves {len(seq2)}")
        print(f"    -> nothing lands, so nothing plays (the rule is selected by the description): "
              f"{landed_other == 0 and status2 == 'done' and not seq2}\n")
        ok = ok and landed_other == 0 and status2 == "done" and not seq2

        print("PASS: a description is not a machine; one landing turns its requirement into an ordinary"
              if ok else "FAIL: the description did not land into a machine that runs.")
        if ok:
            print("  judge; the assembled machine plays the same game as the authored app (the packs reused")
            print("  byte for byte); and the rule is selected by the description, not merged from a file.")
        return ok


def check() -> int:
    print("bench_assemble -- a description lands into a machine (doc/notes/assemble.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
