"""bench_actions -- the first slice of the action proposer (doc/notes/domino.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_actions.py --check

A **judge** is a derivation (D38): it writes facts. An **action proposer** reads the judges it
listens to and proposes a small, scored change; the engine takes the **highest bucket** that has an
applicable action, the best score within it. This slice proves the loading and the scoring,
*alongside* the current engine, on the **real** substrate (`bench_effects_accrual`: real `loans.py`
via `pyast`, the real definition, and `bench_judge`'s judge).

Parts:
  1. the vocabulary loads: judges (derivations) and action proposers, kept apart;
  2. the score is the combine of the considerations, squeezed to 0..1;
  3. activation: a proposer is awake when a judge it listens to fired;
  4. selection: the best of the normal bucket wins, and its change is the fix;
  5. priority: an lr:Override loop breaker preempts a *higher-scoring* lr:Normal fix.

Falsifier, in `--check`: a proposer loads as a judge or vice versa; the score is not the combine of
the considerations; a dormant proposer (its judge silent) is still considered; selection ignores the
bucket or the score; the override proposer does not preempt; the winner's change is not the fix.
"""

from __future__ import annotations

import sys
from pathlib import Path

from rdflib import RDF, Graph

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

import bench_effects_accrual as ea  # noqa: E402
import bench_judge as bj  # noqa: E402
from loopingrules.actions import (Candidate, OVERRIDE, _combine, _squeeze, bucket_thresholds,  # noqa: E402
                                  load_action_proposers, select)
from loopingrules.mirror import RdflibMatcher  # noqa: E402
from loopingrules.operations import build, empty, match  # noqa: E402
from loopingrules.store import prologue  # noqa: E402
from loopingrules.vocab import LR  # noqa: E402

EFFX = ea.EFFX

# --- the action proposers ----------------------------------------------------------------
PROPOSERS = bj.HEADER + '''
# A normal fix: read the delta the judge wrote, propose the small change (a change-request),
# scored by its considerations (+0.6 the delta is on the basis, +0.3 the target is known).
effx:fixBasis a lr:ActionProposer ; rdfs:label "fix: the day-count (scored)" ;
  lr:listensTo effx:judgeBasis ;
  lr:priority lr:Normal ;
  lr:consideration [ lr:pattern "?f effx:delta ?d . ?d effx:on effx:basis" ; lr:weight 0.6 ] ;
  lr:consideration [ lr:pattern "?d effx:target ?t ; effx:got ?g" ; lr:weight 0.3 ; lr:hard true ] ;
  lr:combine lr:Sum ;
  lr:where """ ?f effx:delta ?d .
                ?d effx:on effx:basis ; effx:target ?to ; effx:got ?from .
                ?div math:op math:div ; math:right ?n ; py:scope ?s .
                ?n math:const ?from ; py:line ?line .
                FILTER NOT EXISTS { [] a py:ReplaceConstant ; py:at ?n } """ ;
  lr:params "d" ;
  lr:insert """ [] a py:ReplaceConstant ; py:at ?n ; py:line ?line ; py:from ?from ; py:to ?to ;
                   lr:status lr:Proposed . """ .

# An override loop breaker: it exists only to get out of trouble, and must not be outbid.
# Its score is deliberately low (0.1) -- the bucket, not the score, is why it wins.
effx:loopBreaker a lr:ActionProposer ; rdfs:label "loop breaker (override)" ;
  lr:listensTo effx:judgeBasis ;
  lr:priority lr:Override ;
  lr:consideration [ lr:pattern "?f effx:delta ?d" ; lr:weight 0.1 ] ;
  lr:combine lr:Sum ;
  lr:where """ ?f effx:delta ?d . FILTER NOT EXISTS { ?f effx:damped true } """ ;
  lr:params "f" ;
  lr:insert """ ?f effx:damped true """ .

# A dormant proposer: it listens to the rounding judge, which does not fire on this frame,
# so it is never awake (even though its anchor would match nothing anyway).
effx:fixRounding a lr:ActionProposer ; rdfs:label "fix: the rounding (dormant here)" ;
  lr:listensTo effx:judgeRounding ;
  lr:priority lr:Normal ;
  lr:consideration [ lr:pattern "?f effx:delta ?d . ?d effx:on effx:rounding" ; lr:weight 1.0 ] ;
  lr:combine lr:Sum ;
  lr:where """ ?f effx:delta ?d . ?d effx:on effx:rounding .
               ?n a py:Call ; py:func "round" ; py:line ?line . """ ;
  lr:params "d" ;
  lr:insert """ [] a py:UnwrapCall ; py:at ?n ; py:line ?line ; lr:status lr:Proposed . """ .
'''


# A consideration that carries a *value*: its contribution is `weight * (got - target)`, so the
# gap's magnitude reaches the score -- the bridge the learner's numeric expressions need (domino.md).
VALUED = bj.HEADER + '''
effx:weightByGap a lr:ActionProposer ; rdfs:label "weighted by the gap (valued)" ;
  lr:listensTo effx:judgeBasis ;
  lr:consideration [ lr:pattern "?d effx:on effx:basis ; effx:target ?t ; effx:got ?g" ;
                     lr:value "?g - ?t" ; lr:weight 0.1 ] ;
  lr:combine lr:Sum ;
  lr:where """ ?f effx:delta ?d . ?d effx:on effx:basis ; effx:target ?t ; effx:got ?g .
                FILTER NOT EXISTS { ?d effx:addressed true } """ ;
  lr:params "d" ;
  lr:insert """ ?d effx:addressed true """ .
'''


def awake(proposer, engine) -> bool:
    """A proposer is awake when a judge it listens to fired (wrote anything)."""
    if not proposer.listens_to:
        return True
    return any(engine.derived.outputs.get(j) for j in proposer.listens_to)


def candidates(engine, proposers, prefixes, matcher) -> list[Candidate]:
    """Every applicable, scored action of the awake proposers."""
    out = []
    for p in proposers:
        if not awake(p, engine):
            continue
        for app in match(engine.view, p.operation, engine.model, matcher):
            build(app, engine.view, engine.model, matcher)
            if not app.valid or empty(app):
                continue
            out.append(Candidate(p, app, p.score(engine.view, app.bindings, prefixes)))
    return out


def _fixes(app) -> bool:
    return any(t[1] == RDF.type and str(t[2]).endswith("ReplaceConstant") for t in app.inserts)


def run() -> bool:
    # The tick now drives the action proposers (domino.md), so *prepare* the board first: run the
    # ordinary analysis operations with the action proposers set aside, then read them on the state
    # that has the facts the judge needs. (Without this the fix would already be applied by the run.)
    eng = bj.load(ea.MODEL + bj.JUDGE + PROPOSERS, ea.parse(ea.LOANS, "Loan._daily_rate"))
    props = eng.action_proposers  # loaded by the engine, from the project's own model
    eng.action_proposers = []  # let the ordinary operations build the facts first (they coexist)
    eng.run()
    eng.action_proposers = props
    by_name = {p.name: p for p in props}
    prefixes = prologue(eng.model, eng.sheet)
    matcher = RdflibMatcher(eng.view)
    thresholds = bucket_thresholds(eng.model)

    print("Part 1 -- the vocabulary loads: judges (derivations) and action proposers, apart\n")
    judges = sorted(str(s).rsplit("#", 1)[-1] for s in eng.model.subjects(RDF.type, LR.Derivation))
    print(f"    judges (derivations): {', '.join(judges)}")
    print(f"    action proposers:     {', '.join(sorted(by_name))}")
    aps = sorted(set(eng.model.subjects(RDF.type, LR.ActionProposer)))
    not_ops = not any((s, RDF.type, LR.Operation) in eng.model for s in aps)
    not_judges = not any((s, RDF.type, LR.Derivation) in eng.model for s in aps)
    apart = len(props) == 3 and len(aps) == 3 and not_ops and not_judges
    print(f"    -> the engine loads them as action proposers, not as operations or judges: {apart}\n")

    print("Part 2 -- the score is the combine of the considerations, then the squeeze\n")
    fix = by_name["fix: the day-count (scored)"]
    frames = [a for a in match(eng.view, fix.operation, eng.model, matcher)]
    build(frames[0], eng.view, eng.model, matcher) if frames else None
    contrib = fix.contributions(eng.view, frames[0].bindings, prefixes) if frames else []
    score = fix.score(eng.view, frames[0].bindings, prefixes) if frames else 0.0
    menu = {k: round(_combine(k, [0.6, 0.3]), 3) for k in ("sum", "avg", "product", "min", "max")}
    print(f"    the day-count fix, on the real frame: contributions {contrib} -> raw 0.9 -> score {score:.4f}")
    print(f"    the combine menu on [0.6, 0.3]: {menu}")
    print(f"    the squeeze 0.9 -> {_squeeze(0.9):.4f} (monotone, 0 at rest)")
    print(f"    -> the score is the squeeze of the combine of the considerations: "
          f"{contrib == [0.6, 0.3] and abs(score - _squeeze(0.9)) < 1e-9}\n")

    print("Part 3 -- activation: awake only when a judge it listens to fired\n")
    awake_fix = awake(fix, eng)
    awake_round = awake(by_name["fix: the rounding (dormant here)"], eng)
    fired_basis = bool(eng.derived.outputs.get(EFFX.judgeBasis))
    fired_round = bool(eng.derived.outputs.get(EFFX.judgeRounding))
    print(f"    judgeBasis fired: {fired_basis}   judgeRounding fired: {fired_round}")
    print(f"    fixBasis awake: {awake_fix}   fixRounding awake: {awake_round}")
    print(f"    -> a proposer is woken by a judge that fired: {awake_fix and not awake_round}\n")

    print("Part 4 -- selection: the best of the normal bucket wins, and its change is the fix\n")
    normal = candidates(eng, [fix], prefixes, matcher)
    win = select(normal, thresholds)
    print(f"    candidates: {[(c.proposer.name, round(c.score, 2)) for c in normal]}")
    print(f"    winner: {win.proposer.name if win else None}   change is the fix: "
          f"{_fixes(win.application) if win else False}")
    print(f"    -> the best normal action wins and proposes the fix: "
          f"{win is not None and win.proposer is fix and _fixes(win.application)}\n")

    print("Part 5 -- priority: an lr:Override loop breaker preempts a higher-scoring fix\n")
    both = candidates(eng, props, prefixes, matcher)
    scores = {c.proposer.name: round(c.score, 2) for c in both}
    win2 = select(both, thresholds)
    print(f"    applicable: {scores}")
    print(f"    the fix scores {scores.get(fix.name)}; the loop breaker scores "
          f"{scores.get('loop breaker (override)')}")
    print(f"    winner: {win2.proposer.name if win2 else None}")
    preempts = (win2 is not None and win2.proposer.priority == OVERRIDE
                and scores.get(fix.name, 0) > win2.score)
    print(f"    -> the override bucket wins on priority, not on score: {preempts}\n")

    print("Part 6 -- a consideration carries a value (the gap to numeric expressions)\n")
    valued = load_action_proposers(Graph().parse(data=VALUED, format="turtle"))[0]
    vf = [a for a in match(eng.view, valued.operation, eng.model, matcher)]
    build(vf[0], eng.view, eng.model, matcher) if vf else None
    vcontrib = valued.contributions(eng.view, vf[0].bindings, prefixes) if vf else []
    vscore = valued.score(eng.view, vf[0].bindings, prefixes) if vf else 0.0
    gap = 365 - 360
    print(f"    the delta's gap is {gap} (got 365 - target 360)")
    print("    a boolean consideration contributes its weight (0.1) whatever the gap")
    print(f"    the valued one (`?g - ?t`, weight 0.1) contributes {vcontrib} -> score {vscore:.4f}")
    print(f"    -> the value flows into the score: {vcontrib == [0.1 * gap] and vscore > 0}\n")

    ok = (apart and contrib == [0.6, 0.3] and abs(score - _squeeze(0.9)) < 1e-9
          and awake_fix and not awake_round and win is not None and win.proposer is fix
          and _fixes(win.application) and preempts
          and vcontrib == [0.1 * gap])
    print("PASS: a judge fires and wakes the proposers that listen to it; the score is the squeeze of "
          "the combine of the\n  considerations; a consideration can carry a *value*; the best normal "
          "action wins and proposes the fix;\n  and an override loop breaker preempts it on priority."
          if ok else "FAIL: the reading does not hold.")
    return ok


def check() -> int:
    print("bench_actions -- the action proposer, first slice: loading and scoring (domino.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
