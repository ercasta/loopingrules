"""bench_boolean -- boolean algebra over predicates (doc/notes/boolean.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_boolean.py --check

A domain declares a `bool:And` / `bool:Or` / `bool:Not` expression over **predicates**; the engine
compiles it into a judge writing `?s <expr> true` when it holds. This probe runs the pack on the real
**tic-tac-toe** example (`ttt:live = not over`, `ttt:open = live and has a playable cell`) and checks
the three operators on a truth table inline.

Falsifiers, in `--check`:
  1. the algebra is wrong: `and` / `or` / `not` do not match their truth table;
  2. on tic-tac-toe the booleans are not derived, or a finished game is still `ttt:live`;
  3. a model with no expression compiles a boolean judge (it must be inert).
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from rdflib import Literal, Namespace, RDF

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402

APPS = HERE.parents[1] / "examples"
TTT = APPS / "tic-tac-toe"
C4DIR = APPS / "four-in-a-row"
TT = Namespace("https://example.org/ttt#")
C4 = Namespace("https://example.org/c4#")
GM = Namespace("https://loopingrules.org/game#")
EX = Namespace("https://example.org/")

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/> . "
       "@prefix bool: <https://loopingrules.org/bool#> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

INLINE = '''
ex:T a rdfs:Class .
ex:both a bool:And ; bool:operand ex:f1 , ex:f2 .
ex:either a bool:Or ; bool:operand ex:f1 , ex:f2 .
ex:neither a bool:Not ; bool:subject ex:T ; bool:operand ex:f1 .
'''
INLINE_SHEET = PFX + '''
ex:x a ex:T ; ex:f1 true ; ex:f2 true .
ex:y a ex:T ; ex:f1 true .
ex:z a ex:T .
'''

NO_EXPR = "ex:T a rdfs:Class ."

# The ladder composes: an operand named generally (ex:general) is reached by a specific predicate
# (ex:specific) through subsumption -- the two packs work together.
LADDER = '''
ex:T a rdfs:Class .
ex:anyFlag a bool:Or ; bool:operand ex:general , ex:other .
ex:specific rdfs:subPropertyOf ex:general .
'''
LADDER_SHEET = PFX + "ex:s a ex:T ; ex:specific true ."


def make(root: Path, model: str, sheet: str) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    (root / "model.ttl").write_text(PFX + model)
    (root / "sheet.ttl").write_text(sheet)
    return Engine(Project.load(root, persist=False))


def flags(eng: Engine, pred) -> set:
    return set(eng.derived.graph.subjects(pred, Literal(True)))


def n_boolean(eng: Engine) -> int:
    return len([d for d in eng.judges if str(d.iri).startswith("urn:lr:boolean")])


def run() -> bool:
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)

        # 1. the three operators, on a truth table
        eng = make(root / "alg", INLINE, INLINE_SHEET)
        both, either, neither = flags(eng, EX.both), flags(eng, EX.either), flags(eng, EX.neither)
        alg_ok = (both == {EX.x} and either == {EX.x, EX.y} and neither == {EX.z})
        print(f"  algebra: and -> {sorted(str(s).split('#')[-1] for s in both)}, "
              f"or -> {sorted(str(s).split('#')[-1] for s in either)}, "
              f"not -> {sorted(str(s).split('#')[-1] for s in neither)}")
        print(f"           {'correct' if alg_ok else 'WRONG (a truth table is off)'}")

        # control: no expressions -> no boolean judge, nothing derived
        ctl = make(root / "ctl", NO_EXPR, INLINE_SHEET)
        ctl_ok = n_boolean(ctl) == 0 and not flags(ctl, EX.both)
        print(f"  control: no expression -> {'inert (correct)' if ctl_ok else 'derived (wrong)'}")

        # 1b. the two packs compose: a specific predicate reaches a general operand (subsumption)
        lad = make(root / "lad", LADDER, LADDER_SHEET)
        ladder_ok = flags(lad, EX.anyFlag) == {EX.s}
        print(f"  ladder:  or over ex:general, reached by ex:specific (subPropertyOf): "
              f"{'correct' if ladder_ok else 'WRONG'}")

        # 2. on the tic-tac-toe example: live/open at the start, and finished games drop them
        ttt = Engine(Project.load(TTT, persist=False))
        games = set(ttt.sheet.subjects(RDF.type, GM.Game))
        live0, open0 = flags(ttt, TT.live), flags(ttt, TT.open)
        ttt.run(max_ticks=300)
        over = flags(ttt, GM.over)
        live1, open1 = flags(ttt, TT.live), flags(ttt, TT.open)
        ttt_ok = (live0 == games and open0 == games           # every game starts live and open
                  and live1 == games - over                   # a finished game is not live
                  and open1 <= live1 and over)                # open needs live; some game finished
        print(f"  tic-tac-toe: {len(games)} games; live at start {len(live0)}, open at start {len(open0)}; "
              f"after the run: over {len(over)}, live {len(live1)}, open {len(open1)}")
        print(f"               {'correct' if ttt_ok else 'WRONG (live/open not as expected)'}")

        # 3. the second consumer: four-in-a-row reuses the same pack with its own words
        c4 = Engine(Project.load(C4DIR, persist=False))
        c4_games = set(c4.sheet.subjects(RDF.type, GM.Game))
        c4_live0 = flags(c4, C4.live)
        c4.run(max_ticks=400)
        c4_ok = c4_live0 == c4_games and flags(c4, C4.live) == c4_games - flags(c4, GM.over)
        print(f"  reuse:   four-in-a-row reuses the pack byte for byte (live at start {len(c4_live0)}/"
              f"{len(c4_games)}): {'correct' if c4_ok else 'WRONG'}")

        ok = alg_ok and ctl_ok and ladder_ok and ttt_ok and c4_ok
        print()
        if ok:
            print("PASS: boolean algebra over predicates -- and/or/not match their truth table, the\n"
                  "  pack derives ttt:live / ttt:open on the real tic-tac-toe example (a finished game\n"
                  "  is no longer live), and a model with no expression is unchanged.")
        else:
            print("FAIL: the boolean algebra did not hold.")
        return ok


def check() -> int:
    print("bench_boolean -- boolean algebra over predicates (boolean.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
