"""bench_profile -- where a run's time goes: the substrate, the engine, the store.

    engine/.venv/Scripts/python engine/benchmarks/bench_profile.py --check

The probe behind the *"should we build a custom engine?"* question. It runs a **shipping app** under
`cProfile` and adds up the **self time by module**: `rdflib` (its term / namespace / graph layer),
`pyparsing` (SPARQL parsing), `pyoxigraph` (the **store**, which the mirror is built on), and the
engine's own Python. Profiling inflates call-heavy code, so read the **shares**, not the wall-clock.

The finding (measured, both apps):

  - the cost is the **substrate** -- `rdflib`'s term/namespace churn (~40%) and the engine's own Python
    (15-40%) -- **not the store**: `pyoxigraph` is ~0%. So *"the store is the wall"* is false, and a
    custom **store** would buy little;
  - **SPARQL parsing** (`pyparsing`) is real but smaller (3-13%): it is removable **without a new
    engine**, by matching rules directly (the `when / then` surface, `rules.py`) instead of rendering an
    `lr:query` and calling `graph.query` -- the last of the SPARQL removal already begun
    (`doc/notes/rule_triples.md`);
  - what is left is `rdflib`'s **term/namespace layer** -- removable only by **leaving `rdflib`** (the
    "custom engine" case), keeping `rdflib` at the boundary (Turtle I/O, SHACL).

So the number says: **finish the SPARQL removal and grow the mirror (incremental derive) first**; a
custom engine is the case for the *term/store layer*, and it is real (~40%) but second.

Falsifiers, in `--check`:
  F1  the app did not play to rest (nothing profiled).
  F2  the **store** is the wall: `pyoxigraph` >= 10% (then "not the store" is false).
  F3  the **substrate** is small: `rdflib` + `pyparsing` < 20% on some app (then "it is the substrate"
      is false).
"""

from __future__ import annotations

import collections
import cProfile
import pstats
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
APPS = ("tic-tac-toe", "four-in-a-row")


def _category(file: str) -> str:
    if "rdflib" in file:
        return "rdflib"
    if "pyparsing" in file:
        return "pyparsing"
    if "pyoxigraph" in file:
        return "pyoxigraph (the store)"
    if "loopingrules" in file:
        return "the engine"
    return "python / other"


def _shares(app: Path) -> tuple:
    """(the run's status, {module: share of self time}, total self time) for one app's run."""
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
    ok = True
    print("Where a run's time goes: the substrate, the engine, the store (by self time).\n")
    for app in APPS:
        status, shares, total = _shares(EXAMPLES / app)
        print(f"{app}: {status}, {total:.3f}s self time")
        for module, share in sorted(shares.items(), key=lambda kv: -kv[1]):
            print(f"    {module:22s} {share * 100:5.1f}%")
        store = sum(v for k, v in shares.items() if "store" in k)
        substrate = shares.get("rdflib", 0.0) + shares.get("pyparsing", 0.0)
        rests = status == "done"
        not_store = store < 0.10
        is_substrate = substrate > 0.20
        print(f"    -> played to rest {rests};  the store is small (<10%): {not_store};  "
              f"the substrate (rdflib + pyparsing) is large (>20%): {is_substrate}\n")
        ok = ok and rests and not_store and is_substrate
        # a run that did not rest, a store that dominates, or a substrate that is small falsifies the reading

    print("PASS: the substrate dominates, the store does not -- finish the SPARQL removal and grow the"
          if ok else "FAIL: the profile did not match the reading.")
    if ok:
        print("  mirror first; a custom engine is the case for the rdflib term/store layer, and it is")
        print("  real but second. (Profiling inflates call-heavy code: read the shares, not the clock.)")
    return ok


def check() -> int:
    print("bench_profile -- where a run's time goes (the custom-engine question, measured)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
