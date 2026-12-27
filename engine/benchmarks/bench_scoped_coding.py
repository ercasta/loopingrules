"""Rung 2 of the marker MVP (`doc/notes/mvp_code_markers.md` §4): **scoping**, without staging or
learning.

Rung 1 (`bench_flat_coding.py`) showed the flat action space is real and combinatorial, and
that scoring all of it is ruinous. Rung 2 asks the next question: does *scoping* -- gating the
considerations by a condition that depends on the context -- fix what flat cannot?

The scope key is the module's **effect** (`policy_engine.md` §1.13): every module causes an effect
on a `purpose` dimension -- a test module `effx:Verifies`, a source module `effx:Provides` -- and it
is the *effect*, not the raw `code:role`, that the score keys on. (The effects map is the scope
vocabulary now; the `purpose` effect is a stand-in for a *derived* one, which
`bench_effects_scope.py` builds on the real substrate.)

Two things are measured, and only one of them improves:

1. **Calibration** -- does scoping let a scorer hold a preference that *differs by scope*? The
   stand-in is natural: **`Verifies` code uses short names, `Provides` code uses descriptive
   names**. So the *direction* of the `name length` consideration flips between scopes. A flat
   linear scorer (one weight on length) can only pick the shortest *or* the longest everywhere; a
   scoped one picks per effect. This is computed by brute force (a one-parameter score), so it is
   deterministic and needs no learner -- the fit is exact, not approximated.

2. **Tractability** -- does scoping shrink the support? **No.** Scoping gates the *scorer*
   (`policy_engine.md` §1.9-1.10: a scope activates a set of considerations); it does not remove
   candidates. The support is the same as rung 1's. So scoping alone cannot recover
   tractability -- that needs *pruning*, which staging (markers) does by binding an operand
   (`policy_engine.md` §1.10).

So rung 2 isolates the *scoping* link and shows its ceiling: it recovers calibration **when the
scope key is authorable** (here the effect), and does **not** recover tractability. The two ways it
can fall short -- the scope key is not authorable, and the support is not pruned -- are exactly
what markers (rung 3) and learning (rung 4) must supply.
"""

from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # import the rung-1 model
import bench_flat_coding as r1  # noqa: E402

from rdflib import Namespace  # noqa: E402

CODE = Namespace("https://example.org/code#")
EFFX = Namespace("https://example.org/effx#")

# The effects: the two scopes. A `Verifies` module wants short names, a `Provides` module long.
VERIFIES, PROVIDES = "Verifies", "Provides"


def decisions(eng):
    """The `rename` candidates grouped by the name being renamed. Each group is
    `(effect, [(value, length), ...])` -- one decision: which new name to choose."""
    eff = {}

    def effect_of(name_node):
        if name_node not in eff:
            f = eng.sheet.value(name_node, CODE.inFunction)
            m = eng.sheet.value(f, CODE.inModule)
            eff[name_node] = str(eng.sheet.value(m, EFFX.purpose)).rsplit("#", 1)[-1]
        return eff[name_node]

    groups = defaultdict(list)
    effect_by_name = {}
    for a in eng.applications():
        if not str(a.operation.iri).endswith("rename"):
            continue
        name, new = a.bindings["n"], str(a.bindings["nn"])
        groups[name].append((new, len(new)))
        effect_by_name[name] = effect_of(name)
    return [(effect_by_name[n], cands) for n, cands in groups.items()]


def intended(effect, cands):
    """The winner the stand-in user wants: the shortest name under `Verifies`, the longest under
    `Provides`.

    (`Verifies` and `Provides` are the two effects (scopes). No score can hold this if its weight
    on length cannot depend on the scope: the *direction* flips.)"""
    lengths = [x for _, x in cands]
    target = min(lengths) if effect == VERIFIES else max(lengths)
    return {v for v, x in cands if x == target}


def agreement(dec, score):
    """How often the argmax of `score(value, effect)` lands on an intended name."""
    hits = 0
    for effect, cands in dec:
        pick = max(cands, key=lambda vx: (score(vx[1], effect), -len(vx[0])))
        hits += pick[0] in intended(effect, cands)
    return hits / len(dec)


def run(eng, dec):
    flat = max(agreement(dec, lambda x, e: w * x) for w in (-1.0, 1.0))
    grid = (-2.0, -1.0, -0.5, 0.5, 1.0, 2.0)
    scoped = max(agreement(dec, lambda x, e: (w_provides if e == PROVIDES else w_verifies) * x)
                 for w_provides in grid for w_verifies in grid)
    return flat, scoped


def check() -> int:
    eng = r1.build(8, 4)
    support = len(eng.applications())
    dec = decisions(eng)
    flat, scoped = run(eng, dec)
    ok = flat < 0.6 and scoped > 0.95 and support == 2688
    print(f"  support {support} (unchanged); flat {flat:.2f}; scoped {scoped:.2f}  "
          f"{'ok' if ok else 'UNEXPECTED'}")
    print("PASS: the effect recovers calibration (flat cannot, effect-scoped can); tractability is "
          "unchanged." if ok else "FAIL")
    return 0 if ok else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    eng = r1.build(8, 4)  # 8 modules (4 Provides, 4 Verifies) x 4 functions
    support = len(eng.applications())
    dec = decisions(eng)
    n_prov = sum(1 for effect, _ in dec if effect == PROVIDES)
    print("Rung 2: scoping by the effect (no staging, no learning).")
    print(f"support: {support} applications (unchanged from rung 1 -- scoping is on the scorer)")
    print(f"decisions: {len(dec)} ({n_prov} Provides, {len(dec) - n_prov} Verifies); "
          "scope key = the module's effect (`effx:purpose`), from the effects map\n")

    flat, scoped = run(eng, dec)
    rnd = sum(1.0 / len(c) for _, c in dec) / len(dec)

    print(f"  {'policy':<34} {'agreement':>9}   (chance {rnd:.2f})")
    print(f"  {'flat (one weight on length)':<34} {flat:>9.2f}")
    print(f"  {'effect-scoped (weight by purpose)':<34} {scoped:>9.2f}")
    print()
    print("verdict: scoping recovers *calibration* -- a flat scorer cannot prefer short names under")
    print("`Verifies` and long names under `Provides`, an effect-scoped one can. It does *not*")
    print("recover *tractability*: the support is unchanged. So scoping wins on one axis only; the")
    print("effect must be authorable (or derived), and the space must be pruned by something else")
    print("(staging, rung 3).")
    print("\n(The stand-in is a *designed* full interference -- every decision flips by scope -- so")
    print("flat is exactly 0.50. A real corpus has partial interference, so flat lands somewhere")
    print("between chance and 0.50..1.0; the *direction* is the point, not the magnitude.)")


if __name__ == "__main__":
    main()
