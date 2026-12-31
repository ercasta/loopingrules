"""bench_midrun -- the assembler, reached *during a run* (doc/notes/assemble.md §8).

    engine/.venv/Scripts/python engine/benchmarks/bench_midrun.py --check

Assembly is not confined to the beginning. The assembler is a **pack**, so a run can reach for it, and
in the engine's own roles that is three steps, none of them new:

  1. a **judge diagnoses** -- here, a scoring description whose shared `math:` expression is missing;
  2. an **override action proposer** fires on it -- the *repair* move (the override bucket);
  3. the move **commits** the landing -- a coarse, irreversible act, **journaled** and checked.

The three things that keep it honest, and that this probe tests:

  - **agency is a move, not a judge** (policy_engine.md §1.19): the decision to build is a *move* --
    scored, and so **declinable**;
  - the **commit is a state write, not a model edit** (assemble.md §8, after the data-only correction):
    the move lands *data*; the model is unchanged, and the act is journaled;
  - **termination is real**: the diagnosis **clears**, so the run rests.

Falsifiers, in `--check`:
  F1  the diagnosis does not fire (nothing would repair), or a judge competes (agency is a move).
  F2  the repair is not a **move** (no candidate, or the wrong bucket), or the commit is not journaled.
  F3  the commit changes the **model** (it should be a state write: no definition, no version change).
  F4  the repair does not clear the diagnosis (the run would loop), or a missing material lands anyway.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from rdflib import Namespace, RDF  # noqa: E402

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402

M = Namespace("https://loopingrules.org/math#")
SC = Namespace("urn:sc:")
MN = Namespace("urn:mn:")

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix math: <https://loopingrules.org/math#> . @prefix sc: <urn:sc:> . '
       '@prefix mn: <urn:mn:> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n')

# The model: a diagnostic judge, a judge for the repaired state, and ONE override move that lands the
# shared accrual expression. The move is the *same data* a build-time landing would write -- it is a
# `when / then` rule, read as a move because the engine runs it on the tick.
MODEL = PFX + '''
mn:diagnose a lr:Judge ; rdfs:label "the scoring has no expression yet" ;
  lr:query """CONSTRUCT { ?m mn:missing true } WHERE {
      ?m a sc:Scoring . FILTER NOT EXISTS { ?m math:op ?any } }""" .

mn:expressed a lr:Judge ; rdfs:label "the scoring has its expression" ;
  lr:query """CONSTRUCT { ?m mn:ready true } WHERE { ?m a sc:Scoring ; math:op ?any }""" .

mn:assemble a lr:ActionProposer ; rdfs:label "land the scoring expression" ;
  rl:law rl:Action ;
  rl:when ( [ rl:s rl:v:m ; rl:p mn:missing ; rl:o true ]
            [ rl:s rl:v:m ; rl:p sc:principal ; rl:o rl:v:p ]
            [ rl:s rl:v:m ; rl:p sc:rate      ; rl:o rl:v:r ]
            [ rl:s rl:v:m ; rl:p sc:days      ; rl:o rl:v:d ]
            [ rl:s rl:v:p ; rl:p sc:name ; rl:o rl:v:pn ]
            [ rl:s rl:v:r ; rl:p sc:name ; rl:o rl:v:rn ]
            [ rl:s rl:v:d ; rl:p sc:name ; rl:o rl:v:dn ] ) ;
  rl:consideration [ rdfs:label "the requirement is real" ;
                     rl:when ( [ rl:s rl:v:m ; rl:p mn:missing ; rl:o true ] ) ;
                     rl:weight 1 ] ;
  rl:combine rl:Sum ; rl:priority rl:Override ; rl:params "m" ;
  rl:then ( [ rl:add [ rl:s rl:v:m  ; rl:p math:op    ; rl:o math:div ] ]
            [ rl:add [ rl:s rl:v:m  ; rl:p math:left  ; rl:o mn:m2 ] ]
            [ rl:add [ rl:s rl:v:m  ; rl:p math:right ; rl:o mn:m3 ] ]
            [ rl:add [ rl:s mn:m2   ; rl:p math:op    ; rl:o math:mul ] ]
            [ rl:add [ rl:s mn:m2   ; rl:p math:left  ; rl:o mn:m1 ] ]
            [ rl:add [ rl:s mn:m2   ; rl:p math:right ; rl:o rl:v:d ] ]
            [ rl:add [ rl:s mn:m1   ; rl:p math:op    ; rl:o math:mul ] ]
            [ rl:add [ rl:s mn:m1   ; rl:p math:left  ; rl:o rl:v:p ] ]
            [ rl:add [ rl:s mn:m1   ; rl:p math:right ; rl:o rl:v:r ] ]
            [ rl:add [ rl:s mn:m3   ; rl:p math:const ; rl:o 360 ] ]
            [ rl:add [ rl:s rl:v:p  ; rl:p math:name  ; rl:o rl:v:pn ] ]
            [ rl:add [ rl:s rl:v:r  ; rl:p math:name  ; rl:o rl:v:rn ] ]
            [ rl:add [ rl:s rl:v:d  ; rl:p math:name  ; rl:o rl:v:dn ] ] ) .
'''

SHEET = PFX + '''
sc:score a sc:Scoring ;
  sc:principal sc:p ; sc:rate sc:r ; sc:days sc:d .
sc:p a sc:Term ; sc:name "principal" .
sc:r a sc:Term ; sc:name "rate" .
sc:d a sc:Term ; sc:name "days" .
'''
# the control: a description whose material is incomplete (no `sc:days`), so nothing should assemble
SHEET_ASK = PFX + '''
sc:score a sc:Scoring ;
  sc:principal sc:p ; sc:rate sc:r .
sc:p a sc:Term ; sc:name "principal" .
sc:r a sc:Term ; sc:name "rate" .
'''


def _engine(root: Path, sheet: str) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    (root / "model.ttl").write_text(MODEL, encoding="utf-8")
    (root / "sheet.ttl").write_text(sheet, encoding="utf-8")
    return Engine(Project.load(root, persist=False))


def run() -> bool:
    ok = True
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        eng = _engine(root / "app", SHEET)
        eng.refresh()

        print("The assembler, reached during a run: a judge diagnoses, a move repairs (assemble.md §8).\n")
        print("Part 1 -- a judge diagnoses the unmet requirement [F1]\n")
        missing = (SC.score, MN.missing, None) in eng.view
        ready = (SC.score, MN.ready, None) in eng.view
        judges = [j.name for j in eng.judges]
        moves = [p.name for p in eng.action_proposers]
        print(f"    derived: `sc:score mn:missing` = {missing};  `sc:score mn:ready` = {ready}")
        print(f"    the judges: {judges}")
        print(f"    the moves (action proposers): {moves}")
        print(f"    -> a judge diagnoses, and it does not compete (agency is a move, not a judge) [F1]: "
              f"{missing and not ready and bool(judges) and bool(moves)}\n")
        ok = ok and missing and not ready

        print("Part 2 -- the repair competes as an override move [F2]\n")
        app, report = eng.decide_actions(record=True)
        move = eng.action_proposers[0]
        chosen = next((r for r in report.records if r.status == "chosen"), None)
        candidates = [(r.proposer, round(r.score, 3), r.status) for r in report.records]
        reasons = [(lbl, round(v, 3)) for lbl, v in (chosen.reasons if chosen else ())]
        bucket = move.priority
        print(f"    candidates (move, score, fate): {candidates}")
        print(f"    winner: {move.name}   bucket: {bucket}   score: "
              f"{round(chosen.score, 3) if chosen else '-'}")
        print(f"    why: {reasons}   (the explanation)")
        is_override = app is not None and bucket == "override" and move.is_rule
        print(f"    -> the repair is a scored `when / then` move in the Override bucket [F2]: {is_override}\n")
        ok = ok and is_override

        print("Part 3 -- the commit is a journaled state write, not a model edit [F2, F3]\n")
        model_before, journal_before = set(eng.model), len(eng.project.journal)
        eng.apply(app)
        eng.refresh()
        model_same = set(eng.model) == model_before
        journaled = len(eng.project.journal) > journal_before
        landed = (SC.score, M.op, M.div) in eng.sheet
        cleared = (SC.score, MN.missing, None) not in eng.view
        now_ready = (SC.score, MN.ready, None) in eng.view
        print(f"    applied and journaled: {journaled};  the model is unchanged (no definition): {model_same}")
        print(f"    the shared expression is on the sheet (`sc:score math:op math:div`): {landed}")
        print(f"    the diagnosis clears, the machine is expressed: missing gone {cleared}, "
              f"ready {now_ready}")
        print(f"    -> a state write, journaled, that lands data and clears the diagnosis [F2, F3]: "
              f"{journaled and model_same and landed and cleared and now_ready}\n")
        ok = ok and journaled and model_same and landed and cleared and now_ready

        print("Part 4 -- the ask: nothing assembles silently [F4]\n")
        ask = _engine(root / "ask", SHEET_ASK)
        ask.refresh()
        app_ask, report_ask = ask.decide_actions()
        still_missing = (SC.score, MN.missing, None) in ask.view
        rests = app_ask is None and not (SC.score, M.op, None) in ask.sheet
        print(f"    a description missing its material (no `sc:days`): candidates "
              f"{[(r.proposer, r.status) for r in report_ask.records]}")
        print(f"    the diagnosis stands ({still_missing}) and nothing landed ({rests})")
        print(f"    -> no material, no repair: the run rests on the ask [F4]: {still_missing and rests}\n")
        ok = ok and still_missing and rests

        print("The ledger\n")
        print("    the assembler is a *pack*, so a run reaches for it: a judge diagnoses, an override")
        print("    move decides (scored, declinable), and the write commits as a journaled state write --")
        print("    data only, so the model and its version are untouched and the run replays from")
        print("    seed + journal. The diagnosis clears, so the repair terminates. This is rung 2 of the")
        print("    repair ladder; rungs 0 (the loop breaker) and 1 (configure) are the cheaper ones.\n")

    print("PASS: the assembler is reached during a run -- a judge diagnoses, a move repairs, a state"
          if ok else "FAIL: the mid-run activation did not diagnose, compete, commit, or clear.")
    if ok:
        print("  write commits it. The act is agency: a scored move, journaled, and declinable.")
    return ok


def check() -> int:
    print("bench_midrun -- the assembler reached during a run (doc/notes/assemble.md §8)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
