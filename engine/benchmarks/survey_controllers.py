"""Survey: at what level could each controller be scored, and where does a tick's time go?

    .venv/Scripts/python benchmarks/survey_controllers.py [static] [folder] [goal] [rubik]   (default: all)

static: for every (controller, operation) pair in the examples, the level its score
        needs (since D36 controllers read only the current state and GRAPH lr:action):
        - gated:     a mandatory `lr:this lr:operation X` excludes the operation (constant);
        - operation: the same for every candidate of the operation;
        - params:    depends on the parameters (lr:binds).
        (Before D36 there were also "delta" and "state" levels; see D34 for what they found.)

dynamic (folder, goal, rubik): ms per tick by phase, candidates built and controller
        calls per tick. (Before D34 this also simulated "tiers": a cheap first round of
        controllers; see D34 for what it found.)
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


import loopingrules.controllers as controllers
import loopingrules.operations as operations
from rdflib import URIRef
from loopingrules.store import prologue
from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.readsets import LEVELS, controller_shape, level
from loopingrules.tools.shell import ShellTool

import bench_scaling as bs

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"

# --- static analysis: readsets.controller_shape / level -------------------------------

def classify(eng: Engine) -> dict:
    """{(controller IRI, operation IRI): level} for the engine's active controllers."""
    prefixes = prologue(eng.model, eng.sheet)
    out = {}
    for c in eng.controllers:
        shape = controller_shape(prefixes + c.query)
        for op in eng.operations:
            out[(c.iri, op.iri)] = level(shape, op)
    return out


def project_copy(base: str, packs: tuple = ()) -> Path:
    d = Path(tempfile.mkdtemp()) / base
    shutil.copytree(EXAMPLES / base, d, ignore=shutil.ignore_patterns(".lr", "*.py", "app", "node_modules"))
    for pack in packs:
        shutil.copytree(EXAMPLES / pack, d / "layers" / pack, ignore=shutil.ignore_patterns("app", "node_modules", "*.py"))
    return d


STATIC = [("folder-scan", ()), ("folder-scan", ("big-folders",)), ("folder-scan-goal", ()),
          ("tutorial", ()), ("rubik", ("rubik-solver",)), ("rubik", ("rubik-show",))]


def static() -> None:
    print("static: (controller, operation) pairs by the cheapest level their score needs")
    for base, packs in STATIC:
        eng = Engine(Project.load(project_copy(base, packs), persist=False))
        cls = classify(eng)
        n_ctl, n_op = len(eng.controllers), len(eng.operations)
        print(f"\n  {base}{' + ' + ', '.join(packs) if packs else ''}: {n_ctl} controllers x {n_op} operations")
        total = Counter(cls.values())
        print("    pairs: " + ", ".join(f"{lv} {total[lv]}" for lv in LEVELS))
        for c in eng.controllers:
            row = Counter(cls[(c.iri, op.iri)] for op in eng.operations)
            print(f"    {c.name[:44]:44} " + " ".join(f"{lv}={row[lv]}" for lv in LEVELS if row[lv]))


# --- dynamic -----------------------------------------------------------------------

class Survey:
    def __init__(self, eng: Engine):
        self.eng = eng
        self.cls = classify(eng)
        self.ticks = 0
        self.cands = 0
        self.calls = Counter()  # level -> controller calls
        self.zero = Counter()   # level -> calls that scored 0
        self._apps: list = []
        survey = self
        orig_begin, orig_cands, orig_pick = Engine._begin, Engine._candidates, Engine.pick

        def begin(self_):  # a tick starts: collect the candidates it builds (D34: lazily)
            survey._apps = []
            return orig_begin(self_)

        def cands(self_, op):  # since D36: matched, not built
            apps = orig_cands(self_, op)
            survey._apps += apps
            return apps

        def pick(self_):
            best = orig_pick(self_)
            survey.after_pick(best)
            return best
        Engine._begin, Engine._candidates, Engine.pick = begin, cands, pick
        orig_decide = Engine.decide

        def decide(self_):
            best, report = orig_decide(self_)
            survey.after_pick(best)
            return best, report
        Engine.decide = decide
        self._orig_decide = orig_decide
        self._restore = (orig_begin, orig_cands, orig_pick)
        import loopingrules.engine as em
        self._orig_score, self._orig_tick_score = controllers.Controller.score, em._Tick.score
        self._current_op = None
        self.built = 0
        import loopingrules.operations as ops
        orig_build = ops.build

        def build(app, *a, **kw):
            survey.built += not app.built
            return orig_build(app, *a, **kw)
        ops.build = em.build = build
        self._orig_build = orig_build

        def tick_score(tick, app, *rest):  # remember whose candidate is being scored
            survey._current_op = app.operation.iri
            return survey._orig_tick_score(tick, app, *rest)

        def score(c, state, view, prefixes):
            v = survey._orig_score(c, state, view, prefixes)
            lv = survey.cls.get((c.iri, survey._current_op), "?")
            survey.calls[lv] += 1
            survey.zero[lv] += v == 0
            return v
        controllers.Controller.score, em._Tick.score = score, tick_score

    def restore(self):
        import loopingrules.engine as em
        Engine._begin, Engine._candidates, Engine.pick = self._restore
        Engine.decide = self._orig_decide
        controllers.Controller.score = self._orig_score
        import loopingrules.operations as ops
        ops.build = em.build = self._orig_build
        em._Tick.score = self._orig_tick_score

    def after_pick(self, best) -> None:
        if best is None:
            return
        self.ticks += 1
        self.cands += len(self._apps)  # candidates built: since D34, only for operations reached


def phase_instrument() -> None:
    bs.instrument()
    operations._effects = bs.timed("effects", operations._effects)
    Engine._begin = bs.timed("reuse", Engine._begin)
    Engine._candidates = bs.timed("reuse", Engine._candidates)
    Engine._build = bs.timed("build", Engine._build)


PHASES = ["match", "steps", "effects", "build", "reuse", "score", "shacl", "sync", "other"]


def report(name: str, survey: Survey, ticks: int, seconds: float) -> None:
    t = max(ticks, 1)
    print(f"\n  {name}: {ticks} ticks, {1000 * seconds / t:.1f} ms/tick")
    print("    ms/tick: " + ", ".join(f"{p} {1000 * bs.spent.get(p, 0) / t:.1f}" for p in PHASES))
    s = survey
    n = max(s.ticks, 1)
    print(f"    candidates matched per tick {s.cands / n:.1f}, built {survey.built / n:.1f}")
    calls = sum(s.calls.values())
    print(f"    controller calls/tick {calls / n:.1f}: " + ", ".join(
        f"{lv} {s.calls[lv] / n:.1f} ({s.zero[lv]} zero)" for lv in LEVELS + ['?'] if s.calls[lv]))


def fake_shell(n_files: int):
    files = [f"f{i}.txt" if i % 2 else f"f{i}.md" for i in range(n_files)]

    def run(cmd):
        if cmd.startswith("ls"):
            return 0, "".join(f + "\n" for f in files), ""
        return 0, "3\n", ""
    return ShellTool(executor=run)


def dyn_folder(base: str, n_files: int, max_ticks: int) -> None:
    eng = Engine(Project.load(project_copy(base), persist=False),
                 shell=fake_shell(n_files), approver=lambda c: True)
    if base == "folder-scan-goal":  # nothing happens without a goal
        ex = "https://example.org/folderscan#"
        eng.edit(add=[(URIRef(ex + "g1"), URIRef("http://www.w3.org/1999/02/22-rdf-syntax-ns#type"),
                       URIRef(ex + "CountLinesGoal")),
                      (URIRef(ex + "g1"), URIRef(ex + "folder"), URIRef(ex + "target"))])
    survey = Survey(eng)
    bs.spent.clear()
    t, k = time.perf_counter(), 0
    while k < max_ticks and eng.step().status == "applied":
        k += 1
    report(f"{base}, {n_files} files", survey, k, time.perf_counter() - t)
    survey.restore()


def dyn_rubik(seed: int = 3) -> None:
    sys.path.insert(0, str(EXAMPLES / "rubik-solver"))
    from proposer import IRI, Solver
    eng = Engine(Project.load(project_copy("rubik", ("rubik-solver",)), persist=False), proposers={IRI: Solver()})
    rng = random.Random(seed)
    moves = [rng.choice([f + s for f in "UDFBRL" for s in ("", "i", "2")]) for _ in range(25)]
    eng.post("[] a rk:Scramble ; rk:moves ( " + " ".join("mv:" + m for m in moves) + " ) .")
    eng.run()
    eng.post("[] a rs:Solve .")
    survey = Survey(eng)
    bs.spent.clear()
    t, k = time.perf_counter(), 0
    while eng.step().status == "applied":
        k += 1
    report(f"rubik solve by the solver proposer (seed {seed})", survey, k, time.perf_counter() - t)
    survey.restore()


def main() -> None:
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.environ["PYTHONHASHSEED"] = "0"
        sys.exit(subprocess.call([sys.executable, *sys.argv]))
    args = sys.argv[1:] or ["static", "folder", "goal", "rubik"]
    if "static" in args:
        static()
    if any(a in args for a in ("folder", "goal", "rubik")):
        phase_instrument()
        print("\ndynamic:")
    if "folder" in args:
        dyn_folder("folder-scan", 100, 120)
    if "goal" in args:
        dyn_folder("folder-scan-goal", 30, 200)
    if "rubik" in args:
        dyn_rubik()


if __name__ == "__main__":
    main()
