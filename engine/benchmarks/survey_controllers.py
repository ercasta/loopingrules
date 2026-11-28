"""Survey: at what level could each controller be scored, and where does a tick's time go?

    .venv/Scripts/python benchmarks/survey_controllers.py [static] [folder] [goal] [rubik]   (default: all)

static: for every (controller, operation) pair in the examples, the cheapest level its
        score could be computed at, from what the controller reads and what the
        operation can write:
        - gated:     a mandatory `lr:this lr:operation X` excludes the operation (constant);
        - operation: the same for every candidate of the operation (reads lr:before, the
                     knowledge, or state the operation never writes);
        - params:    depends on the parameters (lr:binds) and the current state;
        - delta:     reads lr:inserted / lr:deleted for keys the operation writes;
        - state:     reads the resulting state for keys the operation writes.
        Conservative: anything unclear counts as the more expensive level.

dynamic (folder, goal, rubik): ms per tick by phase, candidates and controller calls per
        tick, and what "tiers" would do: rank first by the cheap part of the score
        (gated + operation + params controllers), keep the best, then add the rest.
        Reports how many candidates survive the first round and whether the winner
        would be the same as with today's sums.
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

from rdflib import URIRef, Variable
from rdflib.paths import Path as RPath
from rdflib.plugins.sparql.parserutils import CompValue

import loopingrules.controllers as controllers
import loopingrules.operations as operations
from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.readsets import ALL, pattern_reads
from loopingrules.store import prepared, prologue
from loopingrules.tools.shell import ShellTool
from loopingrules.vocab import LR

import bench_scaling as bs

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
LEVELS = ["gated", "operation", "params", "delta", "state"]
CHEAP = {"gated", "operation", "params"}

# --- static analysis -----------------------------------------------------------------

_OPTIONALISH = {"LeftJoin", "Union", "Minus", "AggregateJoin", "Group", "Filter"}


def _key(p, o):
    if isinstance(p, RPath) or not isinstance(p, URIRef):
        return ALL
    if p == URIRef("http://www.w3.org/1999/02/22-rdf-syntax-ns#type") and isinstance(o, URIRef):
        return (p, o)
    return p


def _patterns(node, ctx: str, mandatory: bool, out: list, values: dict) -> None:
    """Collect (context, mandatory, s, p, o) for every triple pattern; VALUES into `values`."""
    if isinstance(node, CompValue):
        name = node.name
        if name == "Graph":
            t = node.get("term")
            sub = {LR.before: "before", LR.inserted: "inserted", LR.deleted: "deleted",
                   LR.action: "action"}.get(t, "var" if isinstance(t, Variable) else "state")
            _patterns(node.get("p"), sub, mandatory, out, values)
            return
        if name in ("values", "ToMultiSet"):
            for row in node.get("res") or []:
                if isinstance(row, dict):
                    for k, v in row.items():
                        values.setdefault(k, set()).add(v)
        for t in node.get("triples") or [] if isinstance(node.get("triples"), list) else []:
            if isinstance(t, (list, tuple)) and len(t) == 3:
                out.append((ctx, mandatory, *t))
        if name == "Filter":  # the pattern stays mandatory; the expression (EXISTS) doesn't
            _patterns(node.get("p"), ctx, mandatory, out, values)
            _patterns(node.get("expr"), ctx, False, out, values)
            for k, v in vars(node).items():
                if k != "name":
                    _patterns(v, ctx, False, out, values)
            return
        if name == "LeftJoin":
            _patterns(node.get("p1"), ctx, mandatory, out, values)
            _patterns(node.get("p2"), ctx, False, out, values)
            _patterns(node.get("expr"), ctx, False, out, values)
            return
        sub = mandatory and name not in _OPTIONALISH
        for k, v in node.items():
            if k != "triples":
                _patterns(v, ctx, sub, out, values)
        for k, v in vars(node).items():
            if k != "name":
                _patterns(v, ctx, False, out, values)
    elif isinstance(node, dict):
        for v in node.values():
            _patterns(v, ctx, mandatory, out, values)
    elif isinstance(node, (list, tuple, set, frozenset)):
        for v in node:
            _patterns(v, ctx, mandatory, out, values)


def controller_shape(query: str) -> dict:
    out: list = []
    values: dict = {}
    _patterns(prepared(query).algebra, "state", True, out, values)
    gate = None  # the operations a mandatory lr:this lr:operation allows, None: any
    for ctx, mand, s, p, o in out:
        if ctx == "action" and mand and s == LR.this and p == LR.operation:
            ops = {o} if isinstance(o, URIRef) else values.get(o)
            if ops:
                gate = set(ops) if gate is None else gate & set(ops)
    reads = {c: {_key(p, o) for ctx, _, s, p, o in out if ctx == c}
             for c in ("state", "before", "inserted", "deleted", "action", "var")}
    binds = any(ctx == "action" and p == LR.binds for ctx, _, s, p, o in out)
    return {"gate": gate, "reads": reads, "binds": binds}


def op_writes(op, prefixes: str) -> frozenset:
    keys = set()
    for tpl in [op.delete, op.insert] + [x for st in op.steps for x in (st.delete, st.insert)]:
        keys |= pattern_reads(tpl, prefixes)
    return frozenset(keys)


def _hits(read: set, writes: frozenset) -> bool:
    return bool(read) and (ALL in read or ALL in writes or not read.isdisjoint(writes))


def level(shape: dict, op, writes: frozenset) -> str:
    if shape["gate"] is not None and op.iri not in shape["gate"]:
        return "gated"
    r = shape["reads"]
    if r["var"] or _hits(r["state"], writes):
        return "state"
    if _hits(r["inserted"] | r["deleted"], writes):
        return "delta"
    if shape["binds"]:
        return "params"
    return "operation"


def classify(eng: Engine) -> dict:
    """{(controller IRI, operation IRI): level} for the engine's active controllers."""
    prefixes = prologue(eng.model, eng.sheet)
    writes = {op.iri: op_writes(op, prefixes) for op in eng.operations}
    out = {}
    for c in eng.controllers:
        shape = controller_shape(prefixes + c.query)
        for op in eng.operations:
            out[(c.iri, op.iri)] = level(shape, op, writes[op.iri])
    return out


def project_copy(base: str, packs: tuple = ()) -> Path:
    d = Path(tempfile.mkdtemp()) / base
    shutil.copytree(EXAMPLES / base, d, ignore=shutil.ignore_patterns(".lr", "*.py", "app", "node_modules"))
    for pack in packs:
        shutil.copytree(EXAMPLES / pack, d / "layers" / pack, ignore=shutil.ignore_patterns("app", "node_modules", "*.py"))
    return d


STATIC = [("folder-scan", ()), ("folder-scan", ("big-folders",)), ("folder-scan-goal", ()),
          ("tutorial", ()), ("rubik", ()), ("rubik", ("rubik-show",))]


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
        self.survivors = 0
        self.same = 0
        self.top_ties = 0
        self.calls = Counter()  # level -> controller calls
        self.zero = Counter()   # level -> calls that scored 0
        self._apps: list = []
        survey = self
        orig_enum, orig_pick = Engine._enumerate, Engine.pick

        def enum(self_):
            apps = orig_enum(self_)
            survey._apps = apps
            return apps

        def pick(self_):
            best = orig_pick(self_)
            survey.after_pick(best)
            return best
        Engine._enumerate, Engine.pick = enum, pick
        self._restore = (orig_enum, orig_pick)
        import loopingrules.engine as em
        self._orig_score, self._orig_tick_score = controllers.Controller.score, em._Tick.score
        self._current_op = None

        def tick_score(tick, app, state):  # remember whose candidate is being scored
            survey._current_op = app.operation.iri
            return survey._orig_tick_score(tick, app, state)

        def score(c, state, view, prefixes):
            v = survey._orig_score(c, state, view, prefixes)
            lv = survey.cls.get((c.iri, survey._current_op), "?")
            survey.calls[lv] += 1
            survey.zero[lv] += v == 0
            return v
        controllers.Controller.score, em._Tick.score = score, tick_score

    def restore(self):
        import loopingrules.engine as em
        Engine._enumerate, Engine.pick = self._restore
        controllers.Controller.score = self._orig_score
        em._Tick.score = self._orig_tick_score

    def after_pick(self, best) -> None:
        apps = [a for a in self._apps if a.valid and a.scores]
        if not apps or best is None:
            return
        self.ticks += 1
        self.cands += len(apps)
        by_name = {c.name: c.iri for c in self.eng.controllers}

        def cheap(a):
            return sum(v for n, v in a.scores.items() if self.cls[(by_name[n], a.operation.iri)] in CHEAP)
        top = max(cheap(a) for a in apps)
        surv = [a for a in apps if cheap(a) == top]
        self.survivors += len(surv)
        best_total = max(a.total for a in apps)
        self.top_ties += sum(1 for a in apps if a.total == best_total)
        self.same += any(a.id == best.id for a in surv)


def phase_instrument() -> None:
    bs.instrument()
    operations._effects = bs.timed("effects", operations._effects)
    Engine._enumerate = bs.timed("reuse", Engine._enumerate)


PHASES = ["match", "steps", "effects", "reuse", "score", "shacl", "sync", "other"]


def report(name: str, survey: Survey, ticks: int, seconds: float) -> None:
    t = max(ticks, 1)
    print(f"\n  {name}: {ticks} ticks, {1000 * seconds / t:.1f} ms/tick")
    print("    ms/tick: " + ", ".join(f"{p} {1000 * bs.spent.get(p, 0) / t:.1f}" for p in PHASES))
    s = survey
    n = max(s.ticks, 1)
    print(f"    candidates/tick {s.cands / n:.1f}; tied at the top {s.top_ties / n:.1f}; "
          f"survive a cheap first round {s.survivors / n:.1f}; "
          f"winner among them {s.same}/{s.ticks}")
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
    eng = Engine(Project.load(project_copy("rubik"), persist=False))
    rng = random.Random(seed)
    moves = [rng.choice([f + s for f in "UDFBRL" for s in ("", "i", "2")]) for _ in range(25)]
    eng.post("[] a rk:Scramble ; rk:moves ( " + " ".join("mv:" + m for m in moves) + " ) .")
    eng.run()
    eng.post("[] a rk:Solve .")
    survey = Survey(eng)
    bs.spent.clear()
    t, k = time.perf_counter(), 0
    while eng.step().status == "applied":
        k += 1
    report(f"rubik solve (seed {seed})", survey, k, time.perf_counter() - t)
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
