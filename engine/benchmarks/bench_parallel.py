"""bench_parallel -- is a tick's native work worth running in threads? (measured: no, not yet)

    engine/.venv/Scripts/python engine/benchmarks/bench_parallel.py --check

The probe behind the **parallel native computation** half of the tick-based engine
([`circuit.md`](../../doc/notes/circuit.md) §7). The premise looked strong: a judge's CONSTRUCT
runs on the **pyoxigraph** mirror, in Rust, and pyoxigraph **releases the GIL** while it queries --
measured at scale, `bench_gil.py`: a 200 000-triple store, 4 threads, **x3.5** (where rdflib is
x0.8, the GIL back). One **edge** fires every enabled component at once, so one edge is a batch of
independent native queries. Why not run them together?

Because of the *grain*. This probe takes the judge queries of one tick of a shipping app and runs
them three ways: one after the other (what the engine does), in a 4-thread pool, and -- the batch
the engine could actually fire -- the judges of one **dependency level** alone (*a judge comes after
those it reads*, so the judges of one level do not read one another). The reading:

  - a tick is **8 queries of very uneven size** -- four that cost 4-13 ms and four that cost a
    fraction of one -- so the batch's floor is the **longest query**, not the sum over threads;
  - the pool wins **~1.4x** on the whole tick -- real (the GIL is released) but small -- and it
    **loses on a single level** (the widest level is four cheap queries: the pool's own cost is
    larger than what it parallelizes);
  - `bench_gil.py`'s x3.5 does **not** transfer: it is a store of seconds-a-query, where the Rust
    work dominates; a tick's queries are milliseconds, where the Python around them (the pool, the
    conversion into rdflib terms) dominates.

So the parallel batch is **not the lever** at this grain; the lever stays what the performance pass
found -- **fewer / cheaper native judge queries per tick** (an incremental match, or a model whose
negation operand stays small, [`handoff.md`](../../doc/handoff.md)). The tick-based transition is a
**semantic** one (the clock fires every enabled component; a pick holds a decision; a call is a
synchronization point), and this probe says it should not be sold as a throughput win.

Falsifiers, in `--check` (each makes the reading false):
  F1  the app did not play to rest (nothing captured).
  F2  **the batch is worth it**: the pool wins **>= 2x** on the whole tick (then parallel native
      computation *is* a throughput lever here, and the clock should batch its edge).
  F3  **a level is worth it**: the widest level's pooled time is **>= 1.5x** faster than its
      sequential time (then the engine should fire a level in a pool).
  F4  **the pool lies**: the pooled triples differ from the sequential ones (then batching is not
      even safe, and this probe measures the wrong thing).
"""

from __future__ import annotations

import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402
from loopingrules.readsets import affected  # noqa: E402
from loopingrules.store import prepared  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
APP = "four-in-a-row"
THREADS = 4
TICKS = 12  # play into the middle game: the judges' queries are most expensive there

_captured: dict = {}


def _capture(self, text: str) -> set:
    """Run one judge's CONSTRUCT as the engine does, remembering the query it ran."""
    if self.mirror and self.mirror.synced:
        out = self.mirror.construct(text)
        if out is not None:
            _captured["queries"].append(text)
            return out
    return set(self.view.query(prepared(text)).graph)


def _raw(mirror, text: str) -> list:
    """The native evaluation alone: iterating the store's lazy result is where the Rust runs."""
    return list(mirror.store.query(text))


def _pooled_raw(mirror, queries: list) -> list:
    """Every query evaluated in the pool (the GIL is released), the raw terms kept per query."""
    with ThreadPoolExecutor(THREADS) as pool:
        return list(pool.map(lambda text: _raw(mirror, text), queries))


def _convert(mirror, raw: list) -> set:
    """The results as rdflib terms, on the calling thread: this is what must stay sequential (it
    touches the shared term maps), and it is what a deterministic edge order applies."""
    out = set()
    for rows in raw:
        for row in rows:
            out.add((mirror._from(row.subject), mirror._from(row.predicate), mirror._from(row.object)))
    return out


def _sequential(mirror, queries: list) -> set:
    out = set()
    for text in queries:
        out |= mirror.construct(text)
    return out


def _best(fn, n: int = 5) -> float:
    """The best of `n` runs, in milliseconds."""
    fn()
    best = float("inf")
    for _ in range(n):
        t0 = time.perf_counter()
        fn()
        best = min(best, time.perf_counter() - t0)
    return best * 1000


def _per_query(mirror, queries: list) -> list:
    """Each query's own sequential cost, in milliseconds (the unevenness the batch starts from)."""
    return [_best(lambda text=text: mirror.construct(text), n=3) for text in queries]


def _levels(engine) -> list:
    """The judges' dependency levels: a judge sits one level after everything it reads
    (`engine.judges` is already in that order -- D38 -- so one pass is enough)."""
    judges = list(engine.judges)
    level: dict = {}
    for d in judges:
        below = [level[j.iri] for j in judges if j.iri in level and affected(d.reads, j.writes)]
        level[d.iri] = 1 + max(below, default=-1)
    out: list = []
    for d in judges:
        while len(out) <= level[d.iri]:
            out.append([])
        out[level[d.iri]].append(d)
    return out


def run() -> bool:
    app = EXAMPLES / APP
    eng = Engine(Project.load(app, persist=False), approver=lambda _c: True)
    orig = Engine._construct
    Engine._construct = _capture
    try:
        for _ in range(TICKS):
            _captured["queries"] = []  # the *last* tick's set: the mirror matches it
            if eng.step().status != "applied":
                break
    finally:
        Engine._construct = orig
    queries = _captured.get("queries", [])
    mirror = eng.mirror

    print("Is a tick's native work worth threads? (the parallel half of the tick-based engine)\n")
    print(f"{app}: {TICKS} ticks played; the last tick ran {len(queries)} judge queries against a "
          f"mirror of {len(list(mirror.store))}\ntriples. They are timed on the mirror as it then "
          f"stands (they read the same shapes).\n")

    per = _per_query(mirror, queries)
    seq = _best(lambda: _sequential(mirror, queries))
    pooled = _best(lambda: _convert(mirror, _pooled_raw(mirror, queries)))
    same = _sequential(mirror, queries) == _convert(mirror, _pooled_raw(mirror, queries))

    print("Part 1 -- a tick's queries: few, and very unevenly sized [F2]\n")
    print(f"    per query, sequentially: {', '.join(f'{t:.2f}' for t in sorted(per, reverse=True))} ms")
    print(f"    the longest query is the batch's floor: {max(per):.2f} ms of the {seq:.2f} ms tick")
    print(f"    sequentially {seq:7.2f} ms   |   in {THREADS} threads {pooled:7.2f} ms   "
          f"({seq / pooled:4.2f}x)")
    print(f"    the pooled triples are the sequential ones: {same}")
    print(f"    -> the pool wins <2x, as a shortcut against the longest query, not a divide by "
          f"{THREADS}: {seq / pooled < 2.0 and same}\n")

    levels = _levels(eng)
    widest = max(levels, key=len)
    print("Part 2 -- the batch the clock could actually fire: one dependency level [F3, F4]\n")
    print(f"    levels (a judge after those it reads): {[len(l) for l in levels]}")
    texts = []
    for d in widest:
        got = [t for t in queries if d.query and t.endswith(d.query)]
        if got:
            texts.append(got[0])
    level_seq = _best(lambda: _sequential(mirror, texts)) if texts else 0.0
    level_pool = (_best(lambda: _convert(mirror, _pooled_raw(mirror, texts))) if texts else 0.0)
    print(f"    the widest level: {len(widest)} judges ({len(texts)} of them ran this tick)")
    if texts:
        print(f"    that level: {level_seq:6.2f} ms sequential, {level_pool:6.2f} ms in "
              f"{THREADS} threads ({level_seq / level_pool:4.2f}x)")
    print(f"    -> a level is not worth a pool (its own cost is not beaten by {1.5}x): "
          f"{not texts or level_seq / level_pool < 1.5}\n")

    ok = bool(queries) and same and seq / pooled < 2.0 and (not texts or level_seq / level_pool < 1.5)
    print("PASS: a tick's native work is too small and too uneven to batch in threads -- the clock"
          if ok else "FAIL: the batch is worth it after all (a falsifier fired) -- batch the edge.")
    if ok:
        print("  is a *semantic* move (one edge, every enabled component, a pick, a call); the")
        print("  throughput lever stays fewer / cheaper native judge queries per tick.")
    return ok


def check() -> int:
    print("bench_parallel -- one edge as a batch of native queries (measured, on this machine)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
