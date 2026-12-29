"""bench_fit -- the weight fit, emitted as considerations (doc/notes/domino.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_fit.py --check

Tier 2 of the learning loop: *the rule is the skeleton, the weights are the deviation*. The repo
already fits the weights end to end (`learn_recovery.py`: named features as data, a conditional-logit
fit, the artifact emitted back as the engine's own score functions). This bench emits that artifact as
an **action proposer** instead of controllers, now that a consideration can carry a **value**
(`lr:value`, an expression over what its pattern binds).

The level it fits is the *candidate* preference: among the trains of a trip, which one. That is where
a numeric value is needed (price, changes, hours late) -- the operation level (which operation to head
for) is the miner's boolean territory (`bench_miner`). Together they are Tier 2 in the action-proposer
world.

  1. the episodes: real `train-trip` contexts, the operator's chosen train per context;
  2. the fit: `learn_recovery.Learner` fits the candidate weights (price, changes, late);
  3. the draft: the weights emitted onto `lr:consideration [ lr:value ... ; lr:weight ... ]`;
  4. the check: the engine's *own* tick reproduces the operator's train on held-out contexts;
  5. the control: fitted on shuffled choices, the engine recovers nothing.

Falsifier, in ``--check``: the draft does not load; the engine's tick does not beat chance; or the
shuffled-choice control is recovered.
"""

from __future__ import annotations

import random
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from rdflib import Graph

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(HERE))

import learn_recovery as lr  # noqa: E402  (the real substrate, the operator, the learner)
from loopingrules.actions import load_action_proposers  # noqa: E402
from loopingrules.store import prologue  # noqa: E402

T = lr.T
USED = ("price", "changes", "late")  # the candidate features that carry a value

# The consideration's own bindings: the train's numbers, and the `ldiff` the `late` feature needs.
CAND_BIND = ("?train a train:Train ; train:forTrip ?trip ; train:price ?price ; "
             "train:changes ?changes ; train:arrives ?arrives . "
             "OPTIONAL { ?trip train:arriveBy ?by } " + " ".join(lr.CAND_PRE))

# The anchor: a `train:choose` candidate -- an in-budget train of a trip with no choice yet.
ANCHOR = """?train a train:Train ; train:forTrip ?trip ; train:from ?from ; train:to ?to ; train:date ?date .
?trip train:from ?from ; train:to ?to ; train:date ?date ; train:budget ?b .
?train train:price ?price .
FILTER(?price <= ?b)
FILTER NOT EXISTS { ?trip train:chosen ?any }"""


@dataclass
class Episode:
    """One context, its agent-eligible candidates, their features, and the operator's choice."""

    ctx: object
    apps: list
    feats: dict
    target: object  # the Application the operator (P_real's argmin) would pick


def episodes(eng, ctxs) -> list[Episode]:
    out = []
    for ctx in ctxs:
        lr.seed_context(eng, ctx)
        try:
            apps = lr.eligible(eng, eng.applications())
            feats = lr.features_of(eng, prologue(eng.model, eng.sheet), apps)
            out.append(Episode(ctx, apps, feats, lr.real_argmin(ctx, apps)))
        finally:
            eng.undo()
    return out


def rows(eps: list[Episode], rng: random.Random | None = None) -> list:
    """The learner's input: (operations, feature vectors, chosen index). `rng` shuffles the choice
    (the control: the features stay, the label is noise)."""
    out = []
    for e in eps:
        y = e.apps.index(e.target) if rng is None else rng.randrange(len(e.apps))
        out.append(([a.operation.iri for a in e.apps], [e.feats[a.id] for a in e.apps], y))
    return out


def emit(cand_w: list[float]) -> str:
    """The fitted candidate weights, as an `lr:ActionProposer`'s considerations."""
    w = {f.name: cand_w[i] for i, f in enumerate(lr.CAND_FEATURES)}
    cons = [f'  lr:consideration [ lr:pattern """{CAND_BIND}""" ; '
            f'lr:value """{f.expr}""" ; lr:weight {w[f.name]:.6g} ] ;'
            for f in lr.CAND_FEATURES if f.name in USED]
    return "\n".join([
        "@prefix lr: <https://loopingrules.org/ns#> .",
        "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .",
        "@prefix train: <https://example.org/train#> .",
        "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .",
        "@prefix mined: <https://example.org/mined#> .", "",
        "# the fitted candidate preference (learn_recovery's Learner) as considerations:",
        "#   choose the train that minimises  w_price*price + w_changes*changes + w_late*hours late.",
        'mined:chooseFitted a lr:ActionProposer ; rdfs:label "choose (fitted candidate weights)" ;',
        "  lr:priority lr:Normal ;",
        "  lr:threshold -1 ;  # always propose the best candidate; the score only ranks",
        *cons,
        "  lr:combine lr:Sum ;",
        '  lr:params "train" ;',
        f'  lr:where """{ANCHOR}""" ;',
        '  lr:insert """?trip train:chosen ?train""" .',
    ])


def chosen_of(app):
    for _s, p, o in app.inserts:
        if p == T.chosen:
            return o
    return None


def replay(eng, eps: list[Episode], props) -> float:
    """The end-to-end check: the engine's own tick over the emitted proposer, on held-out contexts."""
    eng.action_proposers = list(props)
    right = 0
    for e in eps:
        lr.seed_context(eng, e.ctx)
        try:
            win, _report = eng.decide_actions()
            pick = chosen_of(win) if win is not None else None
        finally:
            eng.undo()
        right += pick == e.target.bindings.get("train")
    return right / len(eps)


def chance(eps: list[Episode]) -> float:
    return sum(1.0 / len(e.apps) for e in eps) / len(eps)


PRICE = len(lr.OP_FEATURES) + next(i for i, f in enumerate(lr.CAND_FEATURES) if f.name == "price")
INBUDGET = len(lr.OP_FEATURES) + next(i for i, f in enumerate(lr.CAND_FEATURES) if f.name == "inbudget")


def cheapest(eps: list[Episode]) -> float:
    """A naive baseline on the same support: always take the cheapest in-budget train."""
    right = 0
    for e in eps:
        cands = [a for a in e.apps if a.operation.iri == lr.CHOOSE and e.feats[a.id][INBUDGET] > 0.5]
        if not cands:
            continue
        pick = min(cands, key=lambda a: e.feats[a.id][PRICE])
        right += pick.bindings.get("train") == e.target.bindings.get("train")
    return right / len(eps)


def run() -> bool:
    work = Path(tempfile.mkdtemp())
    try:
        eng = lr.load_engine(work)
        ctxs = lr.generate(7, 60)
        train_ctx, test_ctx = ctxs[:40], ctxs[40:]
        print("Part 1 -- the episodes: a real operator, the chosen train per context\n")
        train_eps, test_eps = episodes(eng, train_ctx), episodes(eng, test_ctx)
        test_choose = [e for e in test_eps if e.target.operation.iri == lr.CHOOSE]
        print(f"    {len(train_eps)} training + {len(test_eps)} held-out contexts; "
              f"{len(test_choose)} of them have an in-budget train to choose")
        print(f"    -> each episode is 'state at a waypoint -> the train taken': {bool(train_eps)}\n")

        print("Part 2 -- the fit: the candidate weights (learn_recovery.Learner)\n")
        weights = lr.learn_rows(rows(train_eps))
        cand = weights[len(lr.OP_FEATURES):]
        recovered = {f.name: cand[i] for i, f in enumerate(lr.CAND_FEATURES) if f.name in USED}
        print(f"    fitted candidate weights: { {k: round(v, 4) for k, v in recovered.items()} }")
        print(f"    (the known objective penalises price, changes and lateness -- a fit recovers their "
              f"*directions*, up to the scale softmax leaves free)\n")

        print("Part 3 -- the draft loads: the weights emitted onto considerations\n")
        ttl = emit(cand)
        loaded = load_action_proposers(Graph().parse(data=ttl, format="turtle"))
        print(f"    action proposers the engine loads: {len(loaded)}")
        print(f"    considerations (value=feature, weight=fitted): "
              f"{[c.value for c in loaded[0].considerations]}")
        print(f"    -> the fit is ordinary RDF the engine reads: {len(loaded) == 1}\n")

        print("Part 4 -- the check: the engine's own tick reproduces the operator's train\n")
        rep = replay(eng, test_choose, loaded)
        ch, cheap = chance(test_choose), cheapest(test_choose)
        print(f"    engine replay agreement: {rep:4.2f}   (chance {ch:4.2f}, always-cheapest "
              f"{cheap:4.2f})")
        print(f"    -> the engine's selection over the emitted considerations reproduces the choice: "
              f"{rep > 0.9 and rep >= cheap}\n")

        print("Part 5 -- the control: fitted on shuffled choices, nothing is recovered\n")
        shuffled_w = lr.learn_rows(rows(train_eps, random.Random(1)))
        ctrl = load_action_proposers(Graph().parse(data=emit(shuffled_w[len(lr.OP_FEATURES):]),
                                                    format="turtle"))
        held2 = replay(eng, test_choose, ctrl)
        print(f"    shuffled-choice agreement: {held2:4.2f}")
        print(f"    -> the fit is not a tautology (the control recovers nothing): {held2 < 0.6}\n")

        ok = len(loaded) == 1 and rep > 0.9 and rep >= cheap and held2 < 0.6
        print("PASS: the fitted candidate weights are emitted as considerations carrying a *value*, "
              "the engine's\nown tick reproduces the operator's train, and a shuffled-choice fit "
              "recovers nothing."
              if ok else "FAIL: the reading does not hold.")
        return ok
    finally:
        shutil.rmtree(work, ignore_errors=True)


def check() -> int:
    print("bench_fit -- the weight fit, emitted as considerations (domino.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
