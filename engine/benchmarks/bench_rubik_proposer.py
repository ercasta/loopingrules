"""Benchmark (D35): the Rubik solve by the planning pack vs. by an external proposer.

    .venv/Scripts/python benchmarks/bench_rubik_proposer.py [seeds...]   (default seed: 3)

For each seed: a 25-move scramble, then
- `planning`: [] a rk:Solve, the planning pack following the beginner method (D31);
- `proposer`: [] a rs:Solve, the rubik-solver pack: its proposer reads the cube without
  SPARQL and proposes each move; the engine checks it (where, guards, effects, SHACL).
Both follow the same method. Reports ticks, turns, total time and ms/tick, and for the
proposer where a tick's time goes. Nothing touches the disk.
"""

from __future__ import annotations

import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

import loopingrules.engine as em
from loopingrules.engine import Engine
from loopingrules.project import Project

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
sys.path.insert(0, str(EXAMPLES / "rubik-solver"))
from proposer import IRI, Solver  # noqa: E402

MOVES = [f + s for f in "UDFBRL" for s in ("", "i", "2")]
spent: Counter = Counter()


def timed(name, fn):
    def wrapper(*a, **kw):
        t = time.perf_counter()
        try:
            return fn(*a, **kw)
        finally:
            spent[name] += time.perf_counter() - t
    return wrapper


def instrument() -> None:
    Engine._begin = timed("begin (change, mirror)", Engine._begin)
    Engine._pick = timed("built-in proposer", Engine._pick)
    Engine._consult = timed("solver", Engine._consult)
    em.application_for = timed("check: where + effects", em.application_for)
    em._Tick.check = timed("check: ensures + SHACL", em._Tick.check)
    Engine.apply = timed("apply + journal", Engine.apply)


def scrambled(seed: int, packs: tuple = (), proposers: dict | None = None) -> Engine:
    d = Path(tempfile.mkdtemp()) / "rubik"
    shutil.copytree(EXAMPLES / "rubik", d, ignore=shutil.ignore_patterns(".lr", "*.py", "__pycache__"))
    for pack in packs:
        shutil.copytree(EXAMPLES / pack, d / "layers" / pack, ignore=shutil.ignore_patterns("*.py", "__pycache__"))
    eng = Engine(Project.load(d, persist=False), proposers=proposers)
    rng = random.Random(seed)
    eng.post("[] a rk:Scramble ; rk:moves ( " + " ".join("mv:" + rng.choice(MOVES) for _ in range(25)) + " ) .")
    eng.run()
    return eng


def solve(eng: Engine, command: str) -> tuple[int, float, int, bool]:
    turns0 = int(next(eng.sheet.objects(None, eng.sheet.namespace_manager.expand_curie("rk:turns"))))
    eng.post(command)
    spent.clear()
    t, n = time.perf_counter(), 0
    while True:
        r = eng.step()
        if r.report and r.report.errors:
            print("   ", r.report.errors)
        if r.status != "applied":
            break
        n += 1
    dt = time.perf_counter() - t
    turns = int(next(eng.sheet.objects(None, eng.sheet.namespace_manager.expand_curie("rk:turns")))) - turns0
    rk = "https://example.org/rubik#"
    from rdflib import URIRef
    solved = all((p, URIRef(rk + "colour"), c) in eng.sheet
                 for f, c in eng.view.subject_objects(URIRef(rk + "homeColour"))
                 for p in eng.view.subjects(URIRef(rk + "face"), f)
                 if (p, URIRef("http://www.w3.org/1999/02/22-rdf-syntax-ns#type"), URIRef(rk + "Position")) in eng.view)
    return n, dt, turns, solved


def main() -> None:
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.environ["PYTHONHASHSEED"] = "0"
        sys.exit(subprocess.call([sys.executable, *sys.argv]))
    seeds = [int(a) for a in sys.argv[1:]] or [3]
    instrument()
    for seed in seeds:
        print(f"seed {seed}:")
        n, dt, turns, ok = solve(scrambled(seed), "[] a rk:Solve .")
        print(f"  planning  {n:4} ticks  {turns:4} turns  {dt:6.2f} s  {1000 * dt / n:5.1f} ms/tick  solved: {ok}")
        solver = Solver()
        n, dt, turns, ok = solve(scrambled(seed, ("rubik-solver",), {IRI: solver}), "[] a rs:Solve .")
        print(f"  proposer  {n:4} ticks  {turns:4} turns  {dt:6.2f} s  {1000 * dt / n:5.1f} ms/tick  solved: {ok}"
              f"  (planned {solver.plans}x)")
        print("    ms/tick: " + ", ".join(f"{k} {1000 * v / n:.1f}" for k, v in spent.most_common()))


if __name__ == "__main__":
    main()
