"""bench_configure -- rung 1 of the repair ladder: change a **value** (doc/notes/assemble.md §3.6, §8).

    engine/.venv/Scripts/python engine/benchmarks/bench_configure.py --check

Where rung 0 damps a *state* fact and rung 2 lands a *piece*, rung 1 changes a **configuration value** --
one of the values the packs declare (`lr:configures`) with a default (`lr:default`), the same surface the
assembler's *configure* step emits. It adds **no machine**: a judge diagnoses that the value is wrong, an
**override move** changes it, and because the machine *reads* the value, its behaviour changes. A
state write, journaled.

Falsifiers, in `--check`:
  F1  the value is not a configuration (not `lr:configures` / `lr:default`), or the machine does not read
      it (changing it changes nothing).
  F2  the diagnosis does not fire, or the change is not agency (not an override move).
  F3  the change is not a **state write** (the model moved), or it is not journaled.
  F4  the value is decoration: the decision does not change; or the run is not silent without a diagnosis.

Finding (2026-12-31) -- two things a mid-run configure must know:
  - the engine keeps only the **effective** change (an insert already in the view, or a delete not in it,
    is dropped), so a move that writes `remove X ; add X` **deletes** X: a rule that rewrites its own
    value must guard it (`?old != new`), or it is not idempotent;
  - the **manifest** properties (`lr:Package`, `lr:configures`) live in the *files*, not the loaded model
    graph, so a reader of the configure surface reads the sources (`assemble.config_of`).
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Namespace  # noqa: E402

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules import assemble  # noqa: E402
from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402

EX = Namespace("urn:ex:")
MN = Namespace("urn:mn:")

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix ex: <urn:ex:> . @prefix mn: <urn:mn:> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n')

# The pack declares a **configuration surface** (the same `lr:configures` / `lr:default` the assembler's
# configure step reads); the machine reads the value; ONE override move changes it on a diagnosis.
MODEL = PFX + '''
<urn:mn:pack> a lr:Package ; lr:configures mn:pace .
mn:pace lr:default 1 .

mn:effective a lr:Judge ; rdfs:label "the effective pace" ;
  lr:query """CONSTRUCT { ?m ex:effective ?v } WHERE { ?m mn:pace ?v }""" .

mn:diagnose a lr:Judge ; rdfs:label "the pace should rise" ;
  lr:query """CONSTRUCT { ?m mn:adjust true } WHERE { ?m ex:load ex:high }""" .

mn:work a lr:ActionProposer ; rdfs:label "work" ; rl:law rl:Action ;
  rl:when ( [ rl:s rl:v:m ; rl:p mn:pace ; rl:o rl:v:v ] ) ;
  rl:consideration [ rdfs:label "the configured pace" ;
                     rl:when ( [ rl:s rl:v:m ; rl:p mn:pace ; rl:o rl:v:v ] ) ;
                     rl:weight 1 ; rl:value rl:v:v ] ;
  rl:combine rl:Sum ; rl:priority rl:Normal ; rl:params "m" ;
  rl:then ( [ rl:add [ rl:s rl:v:m ; rl:p ex:workDone ; rl:o true ] ] ) .

mn:configure a lr:ActionProposer ; rdfs:label "configure: raise the pace" ; rl:law rl:Action ;
  rl:when ( [ rl:s rl:v:m ; rl:p mn:adjust ; rl:o true ]
            [ rl:s rl:v:m ; rl:p mn:pace   ; rl:o rl:v:old ]
            [ rl:s rl:v:old ; rl:op rl:ne ; rl:o 3 ] ) ;
  rl:consideration [ rl:when ( [ rl:s rl:v:m ; rl:p mn:adjust ; rl:o true ] ) ; rl:weight 1 ] ;
  rl:combine rl:Sum ; rl:priority rl:Override ; rl:params "m" ;
  rl:then ( [ rl:remove [ rl:s rl:v:m ; rl:p mn:pace ; rl:o rl:v:old ] ]
            [ rl:add    [ rl:s rl:v:m ; rl:p mn:pace ; rl:o 3 ] ] ) .
'''

SHEET = PFX + "ex:m mn:pace 0 ; ex:load ex:high ."
QUIET = PFX + "ex:m mn:pace 0 ."                 # no `ex:load ex:high`: no diagnosis


def _engine(root: Path, sheet: str) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    (root / "model.ttl").write_text(MODEL, encoding="utf-8")
    (root / "sheet.ttl").write_text(sheet, encoding="utf-8")
    return Engine(Project.load(root, persist=False))


def _drive(eng: Engine, cap: int = 12) -> tuple:
    """Step to rest: the chosen proposers, and the resting status."""
    seq = []
    for _ in range(cap):
        app, report = eng.decide_actions()
        if app is None:
            return seq, "done"
        chosen = next((r for r in report.records if r.status == "chosen"), None)
        seq.append(chosen.proposer if chosen else "?")
        eng.apply(app)
        eng.refresh()
    return seq, "limit"


def _pace(eng: Engine):
    o = eng.sheet.value(EX.m, MN.pace)
    return None if o is None else str(o)


def run() -> bool:
    ok = True
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        eng = _engine(root / "app", SHEET)

        print("Configure: a diagnosis changes a VALUE, and the machine's behaviour follows (rung 1).\n")
        print("Part 1 -- the value is a declared configuration surface [F1]\n")
        model_graph = Graph()
        model_graph.parse(root / "app" / "model.ttl", format="turtle")
        defaults, asks = assemble.config_of(model_graph)
        surface = sorted((str(n).rsplit(":", 1)[-1], str(v)) for n, _p, v in defaults)
        print(f"    the configure surface (lr:configures + lr:default): {surface}")
        print(f"    the machine's current value: `ex:m mn:pace` = {_pace(eng)}")
        print(f"    -> the value is a configuration, the same surface the configure step emits [F1]: "
              f"{surface == [('pace', '1')] and _pace(eng) == '0'}\n")
        ok = ok and surface == [("pace", "1")] and _pace(eng) == "0"

        print("Part 2 -- the machine reads it: at pace 0 the work move is silent [F1, F4]\n")
        eng.refresh()
        eff0 = eng.view.value(EX.m, EX.effective)
        app, report = eng.decide_actions()
        work = next((r for r in report.records if r.proposer == "work"), None)
        print(f"    derived `ex:effective` = {eff0};  the work move's score = "
              f"{round(work.score, 3) if work else '-'} (not above the floor)")
        print(f"    the winner this tick is the override configure (work does not fire)...")
        reads = eff0 is not None and str(eff0) == "0" and (work is None or work.score == 0.0)
        print(f"    -> the value is load-bearing: at 0, nothing is done [F1]: {reads}\n")
        ok = ok and reads

        print("Part 3 -- the diagnosis fires; the override move changes the value [F2, F3]\n")
        adjust = (EX.m, MN.adjust, None) in eng.view
        model_before, journal_before = set(eng.model), len(eng.project.journal)
        app, report = eng.decide_actions()
        chosen = next((r for r in report.records if r.status == "chosen"), None)
        configure = next(p for p in eng.action_proposers if p.name == "configure: raise the pace")
        eng.apply(app)
        eng.refresh()
        eff3 = eng.view.value(EX.m, EX.effective)
        model_same = set(eng.model) == model_before
        journaled = len(eng.project.journal) > journal_before
        print(f"    the diagnosis `ex:m mn:adjust` = {adjust};  winner: {chosen.proposer if chosen else '-'} "
              f"(override {configure.priority == 'override'}, is_rule {configure.is_rule})")
        print(f"    the value changed 0 -> {_pace(eng)};  derived effective = {eff3}")
        print(f"    the model is unchanged: {model_same};  journaled: {journaled}")
        print(f"    -> agency changes the value, a journaled state write [F2, F3]: "
              f"{adjust and configure.priority == 'override' and _pace(eng) == '3' and model_same and journaled}\n")
        ok = ok and adjust and configure.priority == "override" and _pace(eng) == "3" and model_same and journaled

        print("Part 4 -- the decision changes: the machine now works, then rests [F4]\n")
        seq, rested = _drive(eng)
        worked = (EX.m, EX.workDone, None) in eng.sheet
        print(f"    after the change, the chosen moves: {seq} (status {rested!r})")
        print(f"    `ex:workDone` set: {worked}")
        print(f"    -> the configured value changes the decision, and the run terminates [F4]: "
              f"{worked and rested == 'done'}\n")
        ok = ok and worked and rested == "done"

        print("Part 5 -- no diagnosis, no change (most runs stay silent) [F4]\n")
        quiet = _engine(root / "quiet", QUIET)
        qseq, qrested = _drive(quiet)
        quiet_kept = _pace(quiet) == "0" and qseq == [] and qrested == "done"
        print(f"    with no `ex:load ex:high`: chosen moves {qseq}, pace {_pace(quiet)}, rests {qrested!r}")
        print(f"    -> without a diagnosis the value is left alone: the run is silent [F4]: {quiet_kept}\n")
        ok = ok and quiet_kept

        print("The ledger\n")
        print("    rung 1 is *configure*: a judge diagnoses that a **value** is wrong, an override move")
        print("    changes it, and -- because the machine reads the value -- the behaviour follows. No new")
        print("    machine, no new piece: one value, written as a journaled state change, and silent when")
        print("    nothing is wrong. The repair ladder's cheap rungs (0 and 1) and its assembler rung (2)")
        print("    are now all built on the same shape: a judge diagnoses, a move decides, a write commits.\n")

    print("PASS: a diagnosis changes a configuration value, the behaviour follows, and silence is the norm"
          if ok else "FAIL: the configure rung did not read, change, or matter.")
    if ok:
        print("  -- rung 1 needs no new machine: one value, changed by agency, journaled.")
    return ok


def check() -> int:
    print("bench_configure -- rung 1: change a value, and the machine follows (assemble.md §3.6, §8)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
