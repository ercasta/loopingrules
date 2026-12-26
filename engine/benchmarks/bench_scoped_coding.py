"""Rung 2 of the marker MVP (`doc/notes/mvp_code_markers.md` §4): **authored-gate scoping**,
without staging or learning.

Rung 1 (`bench_flat_coding.py`) showed the flat action space is real and combinatorial, and
that scoring all of it is ruinous. Rung 2 asks the next question: does *scoping* -- gating the
considerations by an **authored** condition (here the module's `code:role`, `src` or `test`) --
fix what flat cannot?

Two things are measured, and only one of them improves:

1. **Calibration** -- does scoping let a scorer hold a preference that *differs by scope*? The
   stand-in is natural: **test code uses short names, source code uses descriptive names**. So
   the *direction* of the `name length` consideration flips between scopes. A flat linear
   scorer (one weight on length) can only pick the shortest *or* the longest everywhere; a
   scoped one picks per role. This is computed by brute force (a one-parameter score), so it is
   deterministic and needs no learner -- the fit is exact, not approximated.

2. **Tractability** -- does scoping shrink the support? **No.** Scoping gates the *scorer*
   (`policy_engine.md` §1.9-1.10: a scope activates a set of considerations); it does not remove
   candidates. The support is the same as rung 1's. So scoping alone cannot recover
   tractability -- that needs *pruning*, which staging (markers) does by binding an operand
   (`policy_engine.md` §1.10).

So rung 2 isolates the *scoping* link and shows its ceiling: it recovers calibration **when the
scope key is authorable** (here `role`), and does **not** recover tractability. The two ways it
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

# The stand-in preference: the desirability of the `name length` feature flips by scope.
SHORT = 1  # a penalty/gain per unit of length, per scope
LONG = -1


def decisions(eng):
    """The `rename` candidates grouped by the name being renamed. Each group is
    `(role, [(value, length), ...])` -- one decision: which new name to choose."""
    role = {}

    def role_of(name_node):
        if name_node not in role:
            f = eng.sheet.value(name_node, CODE.inFunction)
            m = eng.sheet.value(f, CODE.inModule)
            role[name_node] = str(eng.sheet.value(m, CODE.role))
        return role[name_node]

    groups = defaultdict(list)
    role_by_name = {}
    for a in eng.applications():
        if not str(a.operation.iri).endswith("rename"):
            continue
        name, new = a.bindings["n"], str(a.bindings["nn"])
        groups[name].append((new, len(new)))
        role_by_name[name] = role_of(name)
    return [(role_by_name[n], cands) for n, cands in groups.items()]


def intended(role, cands):
    """The winner the stand-in user wants: the shortest name in `test`, the longest in `src`.

    (`test` and `src` are the two authored scopes. No score can hold this if its weight on
    length cannot depend on the scope: the *direction* flips.)"""
    lengths = [x for _, x in cands]
    target = min(lengths) if role == "test" else max(lengths)
    return {v for v, x in cands if x == target}


def agreement(dec, score):
    """How often the argmax of `score(value, role)` lands on an intended name."""
    hits = 0
    for role, cands in dec:
        pick = max(cands, key=lambda vx: (score(vx[1], role), -len(vx[0])))
        hits += pick[0] in intended(role, cands)
    return hits / len(dec)


def run(eng, dec):
    flat = max(agreement(dec, lambda x, r: w * x) for w in (-1.0, 1.0))
    grid = (-2.0, -1.0, -0.5, 0.5, 1.0, 2.0)
    scoped = max(agreement(dec, lambda x, r: (w_src if r == "src" else w_test) * x)
                 for w_src in grid for w_test in grid)
    return flat, scoped


def check() -> int:
    eng = r1.build(8, 4)
    support = len(eng.applications())
    dec = decisions(eng)
    flat, scoped = run(eng, dec)
    ok = flat < 0.6 and scoped > 0.95 and support == 2688
    print(f"  support {support} (unchanged); flat {flat:.2f}; scoped {scoped:.2f}  "
          f"{'ok' if ok else 'UNEXPECTED'}")
    print("PASS: scoping recovers calibration (flat cannot, scoped can); tractability is unchanged."
          if ok else "FAIL")
    return 0 if ok else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    eng = r1.build(8, 4)  # 8 modules (4 src, 4 test) x 4 functions
    support = len(eng.applications())
    dec = decisions(eng)
    n_src = sum(1 for role, _ in dec if role == "src")
    print("Rung 2: authored-gate scoping (no staging, no learning).")
    print(f"support: {support} applications (unchanged from rung 1 -- scoping is on the scorer)")
    print(f"decisions: {len(dec)} ({n_src} src, {len(dec) - n_src} test); "
          "scope key = module role, authored\n")

    flat, scoped = run(eng, dec)
    rnd = sum(1.0 / len(c) for _, c in dec) / len(dec)

    print(f"  {'policy':<34} {'agreement':>9}   (chance {rnd:.2f})")
    print(f"  {'flat (one weight on length)':<34} {flat:>9.2f}")
    print(f"  {'scoped (weight by authored role)':<34} {scoped:>9.2f}")
    print()
    print("verdict: scoping recovers *calibration* -- a flat scorer cannot prefer short names in")
    print("test and long names in src, a scoped one can. It does *not* recover *tractability*: the")
    print("support is unchanged. So authored scoping wins on one axis only; the scope key must be")
    print("authored, and the space must be pruned by something else (staging, rung 3).")
    print("\n(The stand-in is a *designed* full interference -- every decision flips by scope -- so")
    print("flat is exactly 0.50. A real corpus has partial interference, so flat lands somewhere")
    print("between chance and 0.50..1.0; the *direction* is the point, not the magnitude.)")


if __name__ == "__main__":
    main()
