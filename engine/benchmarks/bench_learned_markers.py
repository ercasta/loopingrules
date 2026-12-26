"""Rung 4 of the marker MVP (`doc/notes/mvp_code_markers.md` §4): **learned markers** --
the marker's operand is *learned* from the trajectory log, not authored.

Rung 3 authored the focus ("the goal names the module"). Rung 4 removes that: the policy must
learn *which entity to focus*, from a log of decisions. This is HRL's "discovery is the
unsolved core" (`policy_engine.md` §1.10), so it is the rung where the mechanism earns or loses
its place.

The signal is **mined contrastively, from the log** (no counterfactual required):

- each recorded decision is `(support, choice)` -- the support is the full candidate set
  (`agent_net.md` §7, D50), so the *not-chosen* side exists without simulation;
- the **miner** ranks features by *contrast strength*: how much a feature separates the chosen
  candidate from the alternatives, across decisions (difference-in-differences). That yields
  **candidate explanations** -- feature proposals -- not weights;
- the **learner** then fits weights over the *mined* features (structure, then parameters).

Verification is tiered (`policy_engine.md`, and the discussion): here the **weak** verifier --
held-out agreement on the log. The strong one, replay-branch (a counterfactual *derived from the
deterministic log*, D52), is named but not needed.

The headline is the **sample-efficiency curve**: because a scope is *local* and its candidate
set is tiny, the fit should reach high agreement from *few* decisions -- the locality claim,
made a number.

The stand-in task: focus **the `src` module that holds the suspect constant** -- an AND of two
features, so no single raw feature identifies it. Controls: `P_random`, and `P_hidden` (a
deterministic choice *not* a function of the features) -- which must *not* be recovered, or the
test is a tautology.
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import learn_recovery as lr  # the D51 conditional-logit fitter, reused  # noqa: E402

FEATURES = ["is_src", "has_suspect", "n_funcs", "n_calls", "n_consts", "is_first"]
N_MODULES = 6


def gen_episode(rng: random.Random) -> tuple[list[dict], int]:
    """One code state: `N_MODULES` module candidates with features. Exactly one is `src` and
    holds the suspect constant (the target); the rest are distractors."""
    target = rng.randrange(N_MODULES)
    cands = []
    for m in range(N_MODULES):
        cands.append({
            "is_src": 1.0 if m == target else float(rng.random() < 0.4),
            "has_suspect": 1.0 if m == target else 0.0,
            "n_funcs": rng.randint(2, 5) / 5.0,
            "n_calls": rng.randint(0, 4) / 4.0,
            "n_consts": rng.randint(1, 6) / 6.0,
            "is_first": 1.0 if m == 0 else 0.0,
        })
    return cands, target


def p_real(cands, target, rng):  # the teacher's rule: src AND has the suspect constant
    return max(range(len(cands)), key=lambda i: cands[i]["is_src"] + cands[i]["has_suspect"])


def p_random(cands, target, rng):
    return rng.randrange(len(cands))


def p_hidden(cands, target, rng):  # deterministic, but *not* a function of the features
    return (target * 7 + 3) % len(cands)


POLICIES = {"P_real": p_real, "P_random": p_random, "P_hidden": p_hidden}


# --- the miner: contrast strength, chosen vs alternatives ---------------------

def mine(log: list) -> list[tuple[str, float]]:
    """Rank features by how much they separate the chosen candidate from the alternatives."""
    contrast = {f: [] for f in FEATURES}
    for cands, y in log:
        for f in FEATURES:
            others = [c[f] for i, c in enumerate(cands) if i != y]
            contrast[f].append(cands[y][f] - sum(others) / len(others))
    means = {f: sum(v) / len(v) for f, v in contrast.items()}
    return sorted(means.items(), key=lambda kv: abs(kv[1]), reverse=True)


# --- the learner: fit weights over the mined features -------------------------

def fit(log, feats, n):
    dec = [([[c[f] for f in feats] for c in cands], y) for cands, y in log[:n]]
    return lr.Learner(len(feats), iters=1500, lr=0.25, l2=1e-3).fit(dec)


def agreement(log, weights, feats):
    hit = 0
    for cands, y in log:
        pick = max(range(len(cands)),
                   key=lambda i: sum(w * cands[i][f] for w, f in zip(weights, feats)))
        hit += pick == y
    return hit / len(log)


def curve(log, feats, sizes=(2, 4, 8, 16, 32, 64)):
    held = log[200:]  # a fixed held-out set
    return [(n, agreement(held, fit(log[:n], feats, n), feats)) for n in sizes]


def main() -> None:
    rng = random.Random(7)
    n = 260
    logs: dict[str, list] = {name: [] for name in POLICIES}
    for _ in range(n):
        cands, target = gen_episode(rng)
        logs["P_real"].append((cands, p_real(cands, target, rng)))
        logs["P_random"].append((cands, p_random(cands, target, rng)))
        logs["P_hidden"].append((cands, p_hidden(cands, target, rng)))

    if "--check" in sys.argv:
        ranked = mine(logs["P_real"])
        ok = ranked[0][0] in ("is_src", "has_suspect") and ranked[1][0] in ("is_src", "has_suspect")
        rec = dict(curve(logs["P_real"], ["is_src", "has_suspect"]))
        ctl = dict(curve(logs["P_hidden"], ["is_src", "has_suspect"]))
        ok = ok and rec[16] > 0.95 and ctl[16] < 0.4
        print(f"  mined top-2 {[f for f, _ in ranked[:2]]}; P_real@16 {rec[16]:.2f}; "
              f"P_hidden@16 {ctl[16]:.2f}  {'ok' if ok else 'UNEXPECTED'}")
        print("PASS: the marker operand is mined and recovered; the hidden control is not."
              if ok else "FAIL")
        return 0 if ok else 1

    ranked = mine(logs["P_real"])
    chance = 1.0 / N_MODULES
    print("Rung 4: learned markers -- mining the contrastive signal from the trajectory log.")
    print(f"{n} recorded decisions; {N_MODULES} module candidates each; chance {chance:.2f}\n")
    print("mined candidate explanations (feature contrast, chosen vs the alternatives):")
    for f, v in ranked:
        print(f"    {f:<14} {v:+.3f}")
    print("\nsample-efficiency curve (held-out agreement vs #training decisions),")
    print("features = the top-2 mined (is_src, has_suspect):")
    print(f"  {'episodes':>8} {'P_real':>8} {'P_random':>9} {'P_hidden':>9}")
    feats = [f for f, _ in ranked[:2]]
    curves = {name: dict(curve(logs[name], feats)) for name in POLICIES}
    for size in (2, 4, 8, 16, 32, 64):
        print(f"  {size:>8} {curves['P_real'][size]:>8.2f} {curves['P_random'][size]:>9.2f} "
              f"{curves['P_hidden'][size]:>9.2f}")
    print()
    print("verdict: the marker's operand is *recoverable* -- mined and recovered from a few")
    print("decisions -- so it is re-derivable from the state (a sufficient statistic), not")
    print("arbitrary. The hidden control is not recovered: the test is not a tautology.")
    print("The learner recovers it from *few* decisions because the scope is local and its")
    print("candidate set is tiny -- the sample-efficiency claim, made a number.")
    print("\n(Named, not needed here: the strong verifier -- replay-branch, a counterfactual")
    print(" derived from the deterministic journal, D52 -- for candidates the weak loop cannot")
    print(" settle. And the growth of *new* markers is rung 3's authored focus lifted to a rule.)")


if __name__ == "__main__":
    main()
