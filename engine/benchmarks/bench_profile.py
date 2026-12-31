"""bench_profile -- where a run's time goes: the judge queries, the engine, the substrate.

    engine/.venv/Scripts/python engine/benchmarks/bench_profile.py --check

The probe behind the *"should we build a custom engine?"* question, and the **meter** for the
performance pass ([`doc/handoff.md`](../../doc/handoff.md), PERF FIRST). It runs a **shipping app**
and measures two ways:

  - **by phase** (primary): an explicit timer around the engine's own steps -- the judge queries
    (`Engine._construct`: a native CONSTRUCT on the mirror, or rdflib), the scoring (a proposer's
    considerations), the SHACL validation, matching and effects. The phases do not nest, so their
    sum is the run's accountable time and the remainder is everything else;
  - **by module** (secondary): `cProfile`'s self time by module -- `rdflib`, `pyparsing`,
    `pyoxigraph`, the engine's Python. **Read this one carefully**: pyoxigraph evaluates a query
    *lazily*, when its result is iterated, and cProfile cannot attribute the iteration of a C-level
    result -- so the native query time lands in the engine's `mirror.construct` frame and the
    module split **overstates the engine and understates the native matcher**. The phase meter
    measures the same work honestly.

The reading (2026-12-31, revised by the performance pass):

  - **the wall is the judge queries.** Four-in-a-row: 1.48 s of a 2.05 s run (72%) -- and it is
    **four judges**: *a line all one player's* ~13 ms a tick, *cells you may drop into* ~10 ms,
    *cells where the rival wins* ~4.5 ms, *cells where the mover wins* ~4.3 ms. Tic-tac-toe is
    only 0.06 s of 0.28 s (22%), and there the cost is spread (the scoring ~24%, the validation
    ~15%): a small board makes the queries cheap and the per-tick overheads visible;
  - *inside* a judge the time is the native **query evaluation** itself, not the term conversion
    (measured: iterating one judge's result 12.07 ms, `construct` -- evaluation + conversion --
    12.17 ms);
  - why the queries cost what they do: pyoxigraph pays for a `FILTER NOT EXISTS` whose body
    **joins through a variable it introduces** -- `?b gd:cell ?below . ?below gd:x ?x` enumerates
    every cell per outer row -- while a body that constrains only bound variables is nearly free
    (measured on one mid-game mirror: 12 ms with that body, 0.7 ms with the 2-pattern body
    replaced by one). So the lever is **fewer / cheaper judge queries per tick**: an incremental
    (Rete-style) match over the derived layer, or a model whose negation operand stays small --
    *not* a custom engine;
  - `rdflib` is down to ~14% on four-in-a-row (it was ~46% before the pass): the term/namespace
    layer is the *custom store/engine* case, and it is now **small**; `pyoxigraph`'s own share as
    a *store* stays ~0%.

Falsifiers, in `--check`:
  F1  the app did not play to rest (nothing measured).
  F2  **the judge queries are not the wall**: on the larger app they are < 25% of the run (then
      "make the judge queries cheaper" is not the reading, and this meter needs another phase).
  F3  the **store** is the wall: pyoxigraph >= 10% of the module self time (then "not the store" is
      false).
"""

from __future__ import annotations

import collections
import cProfile
import pstats
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules import engine as engine_mod  # noqa: E402
from loopingrules import operations as operations_mod  # noqa: E402
from loopingrules.actions import ActionProposer  # noqa: E402
from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
APPS = ("tic-tac-toe", "four-in-a-row")

# The phases: (label, object, method). None of them nests inside another, so the sum is the run's
# accountable time. `Engine.refresh` (the derive) reads the judge queries and the validation, so
# counting it too would double-count them. `match` / `build` are wrapped **where the engine calls
# them** (`loopingrules.engine`'s own names), not in `operations`.
PHASES = (
    ("the judge queries", Engine, "_construct"),
    ("the scoring", ActionProposer, "breakdown"),
    ("the SHACL validation", Engine, "validate_change"),
    ("matching", engine_mod, "match"),
    ("effects", engine_mod, "build"),
)


def _timed(obj, name, tally: collections.Counter):
    """Wrap obj.name so every call adds its wall time to tally[name]."""
    orig = getattr(obj, name)

    def inner(*args, **kw):
        t0 = time.perf_counter()
        try:
            return orig(*args, **kw)
        finally:
            tally[name] += time.perf_counter() - t0

    setattr(obj, name, inner)


def _category(file: str) -> str:
    if "rdflib" in file:
        return "rdflib"
    if "pyparsing" in file:
        return "pyparsing"
    if "pyoxigraph" in file:
        return "pyoxigraph (the store)"
    if "loopingrules" in file:
        return "the engine (see the note: a native query's time is charged here)"
    return "python / other"


def _run(app: Path, tally: collections.Counter) -> tuple:
    """(status, the phases of the **fastest** run, that run's wall seconds)."""
    best = None
    for _ in range(3):
        eng = Engine(Project.load(app, persist=False), approver=lambda _c: True)
        tally.clear()  # the load's own derive is not part of the run's wall
        t0 = time.perf_counter()
        result = eng.run()
        wall = time.perf_counter() - t0
        if best is None or wall < best[0]:
            best = (wall, result.status, tally.copy())
    wall, status, phases = best
    return status, phases, wall


def _shares(app: Path) -> tuple:
    """(status, {module: share of self time}, total self time) for one app's run, under cProfile."""
    eng = Engine(Project.load(app, persist=False), approver=lambda _c: True)
    profile = cProfile.Profile()
    profile.enable()
    result = eng.run()
    profile.disable()
    totals: collections.Counter = collections.Counter()
    total = 0.0
    for func, (_cc, _nc, tt, _ct, _callers) in pstats.Stats(profile).stats.items():
        totals[_category(func[0])] += tt
        total += tt
    return result.status, {k: v / total for k, v in totals.items()}, total


def run() -> bool:
    tally: collections.Counter = collections.Counter()
    for obj, name in {(obj, name) for _label, obj, name in PHASES}:
        _timed(obj, name, tally)

    ok = True
    print("Where a run's time goes: the judge queries first, then the engine, then the substrate.\n")
    for app in APPS:
        status, phases, wall = _run(EXAMPLES / app, tally)
        print(f"{app}: {status}, {wall:.3f}s (best of three)")
        named = sum(phases.values())
        for label, obj, name in PHASES:
            share = phases[name] / wall if wall else 0.0
            print(f"    {label:24s} {phases[name]:6.3f}s  {share * 100:5.1f}%")
        print(f"    {'everything else':24s} {wall - named:6.3f}s  {(wall - named) / wall * 100:5.1f}%")
        _, shares, _ = _shares(EXAMPLES / app)
        print("  by module (cProfile self time -- see the note above):")
        for module, share in sorted(shares.items(), key=lambda kv: -kv[1]):
            print(f"    {module:24s} {share * 100:5.1f}%")
        queries = phases["_construct"] / wall if wall else 0.0
        store = sum(v for k, v in shares.items() if "store" in k)
        rests = status == "done"
        queries_are_the_wall = queries > 0.25
        not_store = store < 0.10
        print(f"    -> played to rest {rests};  the judge queries are the wall (>25% on the "
              f"larger app): {queries_are_the_wall};  the store is small (<10%): {not_store}\n")
        ok = ok and rests and not_store
        # F1: a run that did not rest, F2: the larger app's queries are not the wall,
        # F3: the store dominates -- each falsifies the reading
        if app == APPS[-1]:
            ok = ok and queries_are_the_wall

    print("PASS: the judge queries are the wall -- fewer / cheaper native queries per tick is the"
          if ok else "FAIL: the profile did not match the reading.")
    if ok:
        print("  lever (an incremental match, or a model whose negation operand stays small);")
        print("  the rdflib term layer is now small, and a custom engine is second.")
    return ok


def check() -> int:
    print("bench_profile -- where a run's time goes (the performance pass, measured)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
