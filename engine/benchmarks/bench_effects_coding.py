"""The effects map -- the synthetic algebra (`doc/notes/policy_engine.md` §1.13, P11, Open 16).

    .venv/Scripts/python benchmarks/bench_effects_coding.py --check

The **effects map** as authored data and its **flow composition**, with **interference a number**.
A **dimension** is a *port* (P6); an **effect** writes one. Composing a sequence joins on
dimensions; two effects on the same dimension **interfere** -- *constructive* (they compose to a
richer effect) or *destructive* (one **absorbs** the other). Reproduces the note's example
(`sort -> reverse -> randomize`, all acting on *ordering*) and a domain pair (the day-count
**basis**), and *counts* the interference.

The **scope** half -- that an effect is the key a scorer scopes by -- now lives where it belongs,
in the ladder itself: rung 2 (`bench_scoped_coding.py`) is scoped by a module's **effect**
(`effx:purpose`), and `bench_effects_scope.py` does it on the real substrate. This bench is the
*algebra* alone (authored, no engine).

Falsifier, in `--check`: the flow does not reproduce the note's interference.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass


# --- the authored effects map ------------------------------------------------

@dataclass(frozen=True)
class Effect:
    """A causing fragment (an operation) and the value it writes on a dimension."""
    op: str
    dim: str
    value: str


# The causing fragments, per dimension -- the note's "library of effects" (P11).
sort = Effect("sort", "ordering", "sorted")
reverse = Effect("reverse", "ordering", "reversed")
randomize = Effect("randomize", "ordering", "randomized")


def to_basis(v: int) -> Effect:
    return Effect(f"/{v}", "basis", str(v))


def scale(k: float) -> Effect:
    return Effect(f"*{k:g}", "scale", f"{k:g}")


round_ = Effect("round", "rounding", "rounded")


# The combine rule per dimension: (current, new) -> the resulting value, or None to mean the
# new effect *absorbs* the current one (destructive interference). Authored data (P11).
def _ordering(cur: str, new: str) -> str:
    if cur == "randomized" or new == "randomized":   # randomize erases any established order,
        return "randomized"                          # before or after (absorbing either way)
    if cur == "sorted" and new == "reversed":
        return "rev-sorted"                 # constructive: sort then reverse still a sort
    return new


def _basis(cur: str, new: str) -> str:
    return new                              # the last declared basis wins (absorb)


def _rounding(cur: str, new: str) -> str:
    return new


def _scale(cur: str, new: str) -> str:
    return f"{float(cur) * float(new):g}"   # factors compose (constructive; 2 then 3 is 6)


COMBINE = {"ordering": _ordering, "basis": _basis, "rounding": _rounding, "scale": _scale}

# The authored names of a composed state -- a canonical lexicalization (P11 / Open 1:
# the "short man" that may be named a "dwarf"; here "sort then reverse" is "reverse sort").
NAMES = {
    (("ordering", "sorted"),): "sorted",
    (("ordering", "reversed"),): "reversed",
    (("ordering", "rev-sorted"),): "reverse sort",
    (("ordering", "randomized"),): "randomized",
}


def effect_of(seq) -> tuple[dict, list]:
    """Flow: fold a sequence of effects, joining on the dimension. Returns (state, trace),
    where state is `{dimension: value}` and trace is each step's `(op, value)`."""
    state: dict = {}
    trace: list = []
    for e in seq:
        cur = state.get(e.dim)
        state[e.dim] = e.value if cur is None else COMBINE[e.dim](cur, e.value)
        trace.append((e.op, state[e.dim]))
    return state, trace


def name_of(state: dict) -> str:
    """The authored name of a composed state (an exact composite name, else per-dimension)."""
    key = tuple(sorted(state.items()))
    if key in NAMES:
        return NAMES[key]
    parts = []
    if "ordering" in state:
        parts.append(NAMES.get((("ordering", state["ordering"]),), state["ordering"]))
    if "basis" in state:
        parts.append(f"ACT/{state['basis']}")
    if state.get("scale", "1") != "1":
        parts.append(f"scaled x{state['scale']}")
    if "rounding" in state:
        parts.append(state["rounding"])
    return " ".join(parts) or "identity"


def interferers(seq) -> int:
    """How many pairs of ops in the sequence write the same dimension -- i.e. interfere."""
    dims = [e.dim for e in seq]
    return sum(1 for i in range(len(dims)) for j in range(i + 1, len(dims)) if dims[i] == dims[j])


# --- checks -------------------------------------------------------------------

CASES = [
    ([sort, reverse], "reverse sort"),
    ([sort, reverse, randomize], "randomized"),
    ([sort, randomize, reverse], "randomized"),      # order does not save it
    ([to_basis(360), to_basis(365)], "ACT/365"),      # absorb: the last basis wins
    ([scale(2), scale(3)], "scaled x6"),              # constructive
    ([round_, scale(2)], "scaled x2 rounded"),
]


def check() -> int:
    ok = True
    for seq, want in CASES:
        state, _ = effect_of(seq)
        got = name_of(state)
        same = got == want
        print(f"  {' -> '.join(e.op for e in seq):<36} => {got!r:<20} "
              f"{'ok' if same else 'MISMATCH want ' + repr(want)}")
        ok = ok and same
    n_same = interferers([sort, reverse, randomize])
    n_indep = interferers([sort, to_basis(365)])
    print(f"  interference (pairs sharing a dimension): [sort,reverse,randomize]={n_same}, "
          f"[sort,/365]={n_indep}")
    ok = ok and n_same == 3 and n_indep == 0
    print("PASS: the map reproduces the note's interference (compose vs absorb)." if ok else "FAIL")
    return 0 if ok else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    print("The effects map (policy_engine.md §1.13): authored dimensions, flow, interference.\n")
    print("a sequence of effects -> a named effect:")
    for seq, _ in CASES:
        state, _ = effect_of(seq)
        print(f"  {' -> '.join(e.op for e in seq):<36} => {name_of(state)!r}")
    print(f"\n  interference is a number: [sort,reverse,randomize] share the *ordering* dimension "
          f"{interferers([sort, reverse, randomize])} times -> randomize absorbs;")
    print(f"  [sort,/365] share a dimension {interferers([sort, to_basis(365)])} times -> "
          f"independent, so they compose.")
    print("\nverdict: composition joins on dimensions; interference resolves by an authored rule")
    print("(compose or absorb). The scope half is now the ladder's: rung 2 is scoped by an effect")
    print("(`bench_scoped_coding.py`), and the real substrate is `bench_effects_accrual.py` /\n"
          "`bench_effects_scope.py`.")


if __name__ == "__main__":
    main()
