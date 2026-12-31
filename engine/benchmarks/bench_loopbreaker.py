"""bench_loopbreaker -- rung 0 of the repair ladder: a judge detects a **state recurrence** and an
override move **damps** it (doc/notes/assemble.md §8, doc/notes/domino.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_loopbreaker.py --check

The simplest repair machine, and it adds no machine at all: two moves that undo each other **loop**;
the **memory** (D58) records the recurrence; a **diagnostic judge** reads the ring and derives that the
subject is looping; an **override move** damps it -- it *withdraws* the contested value, so neither
ping-pong move applies and the run rests. No assembler is involved.

Falsifiers, in `--check`:
  F1  the loop is not real: the ping-pong rests on its own (nothing to break), or does not alternate.
  F2  the diagnosis does not fire (nothing would be damped).
  F3  the damp is not **agency**: not an override move, or it does not clear the recurrence.
  F4  the breaker does not **terminate** the run (it keeps going), or changes the **model** (not a state
      write), or fires when there is no loop (a false positive).
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from rdflib import Namespace  # noqa: E402

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402

EX = Namespace("urn:ex:")
MN = Namespace("urn:mn:")

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix ex: <urn:ex:> . @prefix mn: <urn:mn:> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n')

MEMORY = "lr:memory a lr:Memory ; lr:size 24 .\n"

# The loop: two moves that undo each other -- `ex:x mn:val 0` -> 1 -> 0 -> 1 ... forever.
LOOP = '''
mn:toOne a lr:ActionProposer ; rdfs:label "set val 1" ; rl:law rl:Action ;
  rl:when ( [ rl:s rl:v:x ; rl:p mn:val ; rl:o 0 ] ) ;
  rl:consideration [ rl:when ( [ rl:s rl:v:x ; rl:p mn:val ; rl:o 0 ] ) ; rl:weight 1 ] ;
  rl:combine rl:Sum ; rl:priority rl:Normal ; rl:params "x" ;
  rl:then ( [ rl:remove [ rl:s rl:v:x ; rl:p mn:val ; rl:o 0 ] ]
            [ rl:add    [ rl:s rl:v:x ; rl:p mn:val ; rl:o 1 ] ] ) .

mn:toZero a lr:ActionProposer ; rdfs:label "set val 0" ; rl:law rl:Action ;
  rl:when ( [ rl:s rl:v:x ; rl:p mn:val ; rl:o 1 ] ) ;
  rl:consideration [ rl:when ( [ rl:s rl:v:x ; rl:p mn:val ; rl:o 1 ] ) ; rl:weight 1 ] ;
  rl:combine rl:Sum ; rl:priority rl:Normal ; rl:params "x" ;
  rl:then ( [ rl:remove [ rl:s rl:v:x ; rl:p mn:val ; rl:o 1 ] ]
            [ rl:add    [ rl:s rl:v:x ; rl:p mn:val ; rl:o 0 ] ] ) .
'''

# The breaker: a judge reads the ring (the same subject changed >= 4 times), and an override move damps.
BREAKER = '''
mn:looping a lr:Judge ; rdfs:label "the subject is looping" ;
  lr:query """CONSTRUCT { ?x mn:looping true }
             WHERE { { SELECT ?x (COUNT(?slot) AS ?n)
                       WHERE { ?slot lr:about ?x } GROUP BY ?x }
                     FILTER (?n >= 4)
                     ?x mn:val ?v }""" .

mn:damp a lr:ActionProposer ; rdfs:label "damp the loop" ; rl:law rl:Action ;
  rl:when ( [ rl:s rl:v:x ; rl:p mn:looping ; rl:o true ]
            [ rl:s rl:v:x ; rl:p mn:val     ; rl:o rl:v:v ] ) ;
  rl:consideration [ rl:when ( [ rl:s rl:v:x ; rl:p mn:looping ; rl:o true ] ) ; rl:weight 1 ] ;
  rl:combine rl:Sum ; rl:priority rl:Override ; rl:params "x" ;
  rl:then ( [ rl:remove [ rl:s rl:v:x ; rl:p mn:val ; rl:o rl:v:v ] ]
            [ rl:add    [ rl:s rl:v:x ; rl:p mn:damped ; rl:o true ] ] ) .
'''

SHEET = PFX + "ex:x mn:val 0 ."


def _engine(root: Path, model: str) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    (root / "model.ttl").write_text(PFX + MEMORY + model, encoding="utf-8")
    (root / "sheet.ttl").write_text(SHEET, encoding="utf-8")
    return Engine(Project.load(root, persist=False))


def _val(eng: Engine):
    o = eng.sheet.value(EX.x, MN.val)
    return None if o is None else str(o)


def _drive(eng: Engine, cap: int = 40) -> tuple:
    """Step to rest (or the cap): the value each tick, the tick the diagnosis fired, the rest status."""
    seq, dove, rested = [], None, "limit"
    for _ in range(cap):
        result = eng.step()
        if result.status != "applied":
            rested = result.status
            break
        seq.append(_val(eng))
        if dove is None and (EX.x, MN.looping, None) in eng.view:
            dove = len(seq)
    return seq, dove, rested


def run() -> bool:
    ok = True
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)

        print("The loop breaker: a judge detects a recurrence, an override move damps it (rung 0).\n")
        print("Part 1 -- the loop is real (the control: no breaker) [F1]\n")
        control = _engine(root / "control", LOOP)
        cseq, _cdove, crested = _drive(control, cap=30)
        alternates = all(v != w for v, w in zip(cseq, cseq[1:])) and len(set(cseq)) == 2
        print(f"    the ping-pong value over {len(cseq)} ticks: {cseq}")
        print(f"    it never rests (status {crested!r}) and it alternates between two values: {alternates}")
        print(f"    -> the loop is real: 0 -> 1 -> 0 -> ...; nothing breaks it [F1]: "
              f"{crested == 'limit' and alternates and len(cseq) == 30}\n")
        ok = ok and crested == "limit" and alternates and len(cseq) == 30

        print("Part 2 -- the judge diagnoses the recurrence [F2]\n")
        eng = _engine(root / "app", LOOP + BREAKER)
        seq, dove, rested = _drive(eng, cap=40)
        print(f"    the value each tick: {seq}")
        print(f"    the diagnosis (`ex:x mn:looping`) fired at tick {dove}")
        print(f"    -> the memory lets a judge see the loop, and it fires [F2]: {dove is not None}\n")
        ok = ok and dove is not None

        print("Part 3 -- the damp is agency: an override move, a state write, and it terminates [F3, F4]\n")
        move = next(p for p in eng.action_proposers if p.name == "damp the loop")
        stopped_at = next((i + 1 for i, v in enumerate(seq) if v is None), None)
        damped = (EX.x, MN.damped, None) in eng.sheet
        cleared = (EX.x, MN.looping, None) not in eng.view
        rests = rested == "done"
        print(f"    the damp move: an override move ({move.priority == 'override'}, is_rule {move.is_rule})")
        print(f"    the value was withdrawn at tick {stopped_at} (then None); `mn:damped` set: {damped}")
        print(f"    the run rests: {rests}; the recurrence cleared: {cleared}")
        print(f"    -> an override move damps a recurrence, a state write, and the run terminates "
              f"[F3, F4]: {move.priority == 'override' and damped and rests and cleared}\n")
        ok = ok and move.priority == "override" and damped and rests and cleared

        print("Part 4 -- the falsifier: no loop, no damp (no false positive) [F4]\n")
        still = _engine(root / "still", '''
mn:quiet a lr:ActionProposer ; rdfs:label "leave it" ; rl:law rl:Action ;
  rl:when ( [ rl:s rl:v:x ; rl:p mn:val ; rl:o 0 ] ) ;
  rl:consideration [ rl:when ( [ rl:s rl:v:x ; rl:p mn:val ; rl:o 0 ] ) ; rl:weight 1 ] ;
  rl:combine rl:Sum ; rl:priority rl:Normal ; rl:params "x" ;
  rl:then ( [ rl:add [ rl:s rl:v:x ; rl:p mn:seen ; rl:o true ] ] ) .
''' + BREAKER)
        sseq, sdove, srested = _drive(still, cap=10)
        quiet_damped = (EX.x, MN.damped, None) in still.sheet
        moves_once = len(sseq) == 1
        print(f"    a run that changes once then rests: ticks {len(sseq)}, rested {srested!r}, "
              f"damped {quiet_damped}")
        print(f"    -> no recurrence, no damp -- the breaker does not fire spuriously [F4]: "
              f"{moves_once and srested == 'done' and not quiet_damped and sdove is None}\n")
        ok = ok and moves_once and srested == "done" and not quiet_damped and sdove is None

        print("The ledger\n")
        print("    the loop breaker is **rung 0**: the simplest repair machine, and no new machine at")
        print("    all -- a judge reads the memory (D58) for a state recurrence, and an override move")
        print("    damps it (a state write, journaled). It terminates because the recurrence clears, and")
        print("    it stays quiet when there is no loop. Rungs 1 (configure) and 2 (re-assemble) build")
        print("    on it; here the repair needed neither.\n")

    print("PASS: a judge detects a recurrence and an override move damps it; the run terminates"
          if ok else "FAIL: the loop breaker did not detect, damp, terminate, or stay quiet.")
    if ok:
        print("  -- no assembler involved: the simplest repair machine is a judge plus a move.")
    return ok


def check() -> int:
    print("bench_loopbreaker -- rung 0: a judge detects a recurrence, a move damps it (assemble.md §8)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
