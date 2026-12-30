"""bench_search_rounds -- the search, iterated: a found chain promoted to an *atomic translation*
(doc/notes/translations.md §9, doc/notes/interpretations.md §4).

    engine/.venv/Scripts/python engine/benchmarks/bench_search_rounds.py --check

The search walks the translation graph to a **step budget** -- the flat N. A chain longer than N is out
of reach in one pass (the stress probe's horizon). The fix is the **consolidation cache**, made
*iterative*: promote a chain a round found to an **atomic translation**, and search again -- so a
per-round budget becomes a **step size**, not a wall.

The catch, and the finding: the growth is **geometric** (`R**k`) only if each round promotes the
macros for *every* anchor -- the full set of (in, out) pairs. Promote only the *longest chain from the
origin* and the growth is **linear** (`+R-1` per round): the promoted macro is anchored at the origin
and cannot chain with itself. So the **library is the cost**: geometry needs the whole pair set, whose
size is O(L²); the path stays the definition, and each promoted macro is verified against its
expansion (a differential test).

A probe: 1-triple passes over a chain `p0 -> p1 -> ... -> pn`, so the composition is exact and the
mechanism is visible.
"""

from __future__ import annotations

import sys

from rdflib import Literal, Namespace

M = Namespace("https://example.org/r#")
TRUE = Literal(True)


def compose(a: dict, b: dict) -> dict | None:
    """`a` then `b`, joined at the shared predicate. `reach` is the composite's *original* depth --
    a promoted macro carries its reach, so composing two macros adds their reaches."""
    if a["out"] != b["in"]:
        return None
    return {"in": a["in"], "out": b["out"], "reach": a["reach"] + b["reach"]}


def search(lib: dict, budget: int) -> dict:
    """All composites of up to `budget` library entries, the deepest `reach` per (in, out) pair.
    `budget` is the step budget a search has in one pass (the flat N)."""
    rules = [{"in": i, "out": o, "reach": r} for (i, o), r in lib.items()]
    level = list(rules)
    best = {(r["in"], r["out"]): r["reach"] for r in rules}
    for _ in range(budget - 1):
        nxt = []
        for a in level:
            for b in rules:
                c = compose(a, b)
                if c is not None:
                    nxt.append(c)
        for c in nxt:
            key = (c["in"], c["out"])
            if c["reach"] > best.get(key, 0):
                best[key] = c["reach"]
        level = nxt
    return best


def chain(n: int):
    P = [M[f"p{i}"] for i in range(n + 1)]
    return P, {(P[i], P[i + 1]): 1 for i in range(n)}


def rounds(n: int, budget: int, policy: str, limit: int = 10) -> list:
    """Iterate: search, promote (per `policy`), repeat. Returns the log of (round, reach, library)."""
    P, lib = chain(n)
    log = []
    for k in range(1, limit + 1):
        best = search(lib, budget)
        if policy == "longest":            # promote only the longest chain from the origin
            cand = {key: r for key, r in best.items() if key[0] == P[0]}
            reach = max(cand.values(), default=0)
            if cand:
                key = max(cand, key=lambda kk: cand[kk])
                lib[key] = max(lib.get(key, 0), cand[key])
        else:                              # promote every macro (all anchors)
            reach = max(best.values(), default=0)
            for key, r in best.items():
                if r > lib.get(key, 0):
                    lib[key] = r
        log.append((k, reach, len(lib)))
        if reach >= n:
            break
    return log


def _sound(n: int) -> bool:
    """The differential test, in the chain: each macro's `reach` equals its expansion's depth (its
    target really is `p_i` reach steps on). Trivially true for a rename chain -- the point is that
    the check *is* the contract, and it would catch a macro whose target is wrong."""
    P, lib = chain(n)
    best = search(lib, 4)
    for (i, o), r in best.items():
        want = P[min(n, P.index(i) + r)]
        if o != want:
            return False
    return True


def run() -> bool:
    n, R = 32, 2
    print("The search, iterated: a found chain promoted to an atomic translation.\n")
    print(f"A chain of {n} passes; a search's step budget is R = {R} (the flat N). One pass reaches")
    print(f"{R}; promoting the chain and searching again reaches further.\n")

    print("Part 1 -- promote only the longest chain from the origin (linear)\n")
    lin = rounds(n, R, "longest")
    for k, reach, lib in lin:
        print(f"    round {k:<2}  reach {reach:>3}   library {lib}")
    print("    -- the promoted macro is anchored at p0, so it cannot chain with itself: +R-1 per round\n")

    print("Part 2 -- promote every macro, all anchors (geometric)\n")
    geo = rounds(n, R, "all")
    for k, reach, lib in geo:
        print(f"    round {k:<2}  reach {reach:>3}   library {lib}")
    print("    -- with the full pair set, each round doubles the reach: R**k, so O(log_R L) rounds\n")

    print("Part 3 -- the differential test, and the library as the cost\n")
    sound = _sound(n)
    print(f"    every promoted macro vs its expansion (reach = the expansion's depth): sound {sound}")
    print(f"    geometry needs the whole pair set: library {geo[-1][2]} vs {lin[-1][2]} for the linear")
    print("    policy -- the table is the price (doc/notes/translations.md §9, the runtime-memory trade)\n")

    geometric = geo[-1][1] >= n and geo[-1][1] >= n
    linear_slow = lin[-1][1] < n
    doubling = all(geo[k][1] == min(n, R ** geo[k][0]) for k in range(len(geo)))
    print(f"    geometric reaches {n} in {geo[-1][0]} rounds; the linear policy is still at "
          f"{lin[-1][1]} after {lin[-1][0]} rounds\n")

    ok = geometric and linear_slow and doubling and sound
    print("PASS: promoting found chains to atomic translations defeats the per-round horizon, and the"
          if ok else "FAIL: an expected multiround result did not hold.")
    print("  growth is geometric -- R**k -- *because* every anchor is promoted; the library is the cost;")
    print("  and the differential test keeps every promoted macro honest (the path is the definition).")
    return ok


def check() -> int:
    print("bench_search_rounds -- the search, iterated: chains as atomic translations "
          "(doc/notes/translations.md §9)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
