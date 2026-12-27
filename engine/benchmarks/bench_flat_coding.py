"""Rung 1 of the marker MVP (`doc/notes/mvp_code_markers.md`): is the *flat* action space
of a coding task big enough to justify staging at all?

    .venv/Scripts/python benchmarks/bench_flat_coding.py [sizes...]   (default: the ladder below)

The question rung 1 must answer, before any marker or learner exists: for a coding task,
how many `(operation x binding)` applications are there -- and how does that count grow with
the code? If the flat support is small, the whole marker idea is unmotivated; if it grows
super-linearly, flat scoring is exactly the wall `doc/notes/policy_engine.md` §1.8 describes.

What it deliberately does **not** do: no tools, no real Python, no learning. The code is a
synthetic graph *shaped like* what `pyast` emits (modules, functions, params, constants,
names, call sites, and -- importantly -- two file roles, `src` and `test`, so calibration
*scopes* exist). The editing operations are real `lr:Operation`s that propose
`edit:ChangeRequest`s; the engine enumerates the support. The count is what matters, and the
engine's matcher produces exactly the `(operation x binding)` set a real model would.

Four editing operations, chosen to expose the fan-out structure:

    setConst      consts   x values        (C x V)
    rename        names    x new names     (N x M)
    relinkCall    call     x functions     (K x F)   -- relational, within a module
    moveSymbol    symbols  x modules       (S x M)   -- relational, across modules

`relinkCall` and `moveSymbol` are the ones that make the space *combinatorial*: a decision
between two entities (`code_manipulation.md`, `policy_engine.md` §1.10). The `test`/`src`
roles are where a flat scorer would have to trade off different preferences -- the calibration
interference rung 4 must beat.

Reported per size: the support size and its breakdown by operation, the time to enumerate and
score it (the flat path, `applications()`), and the lazy path (`pick()`), plus growth
exponents (slope of log-log: 1 linear, 2 quadratic).
"""

from __future__ import annotations

import math
import shutil
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

from loopingrules.engine import Engine
from loopingrules.project import Project

# --- the vocabulary ----------------------------------------------------------

PFX = """@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix lr:   <https://loopingrules.org/ns#> .
@prefix code: <https://example.org/code#> .
@prefix edit: <https://example.org/edit#> .
@prefix effx: <https://example.org/effx#> .
"""

VALUES = [360, 365, 366, 100, 30, 12, 1]                      # candidate replacement constants
NEW_NAMES = ["principal", "amount", "total", "value", "result", "rate"]  # candidate names

# The model: four editing operations, each proposing a change request. No lr:params, so an
# application is one per bound variable tuple (the whole (site x argument) product).
MODEL = PFX + """
edit:setConst a lr:Operation ; rdfs:label "set a constant" ;
  lr:where \"\"\" ?c a code:Const ; code:inFunction ?f .
                ?pool a edit:ValuePool ; edit:member ?v .
                FILTER NOT EXISTS { ?cr edit:on ?c } \"\"\" ;
  lr:insert \"\"\" [] a edit:ChangeRequest ; edit:kind edit:SetValue ; edit:on ?c ; edit:value ?v . \"\"\" .

edit:rename a lr:Operation ; rdfs:label "rename a name" ;
  lr:where \"\"\" ?n a code:Name ; code:inFunction ?f .
                ?pool a edit:NamePool ; edit:member ?nn .
                FILTER NOT EXISTS { ?cr edit:on ?n } \"\"\" ;
  lr:insert \"\"\" [] a edit:ChangeRequest ; edit:kind edit:Rename ; edit:on ?n ; edit:value ?nn . \"\"\" .

edit:relinkCall a lr:Operation ; rdfs:label "relink a call" ;
  lr:where \"\"\" ?call a code:Call ; code:inFunction ?f . ?f code:inModule ?m .
                ?g a code:Function ; code:inModule ?m .
                FILTER NOT EXISTS { ?cr edit:on ?call } \"\"\" ;
  lr:insert \"\"\" [] a edit:ChangeRequest ; edit:kind edit:Relink ; edit:on ?call ; edit:target ?g . \"\"\" .

edit:moveSymbol a lr:Operation ; rdfs:label "move a symbol to a module" ;
  lr:where \"\"\" ?s a code:Symbol . ?m a code:Module .
                FILTER NOT EXISTS { ?cr edit:on ?s } \"\"\" ;
  lr:insert \"\"\" [] a edit:ChangeRequest ; edit:kind edit:Move ; edit:on ?s ; edit:target ?m . \"\"\" .

# A single flat scorer (one operation controller, one candidate controller): rung 1 scores
# everything with these. They read every candidate, which is the cost being measured.
edit:flatOps a lr:OperationController ; rdfs:label "flat: score operations" ;
  lr:query \"\"\"SELECT (1 AS ?score) WHERE { GRAPH lr:action { lr:this lr:operation ?op } }\"\"\" .
edit:flatCands a lr:Controller ; rdfs:label "flat: score candidates" ;
  lr:query \"\"\"SELECT (1 AS ?score) WHERE {
     GRAPH lr:action { lr:this lr:operation ?op ; lr:binds ?b . ?b lr:var ?k ; lr:value ?v } }\"\"\" .
"""


def gen_sheet(modules: int, funcs: int, consts: int = 4, names: int = 4, calls: int = 2,
              params: int = 2) -> str:
    """A synthetic code model: `modules` modules (alternating src/test), each `funcs`
    functions with `consts` constants, `names` name references and `calls` call sites."""
    out = [PFX]
    out.append("edit:values a edit:ValuePool ; edit:member " +
               " , ".join(str(v) for v in VALUES) + " .\n")
    out.append("edit:names a edit:NamePool ; edit:member " +
               " , ".join(f'"{n}"' for n in NEW_NAMES) + " .\n")
    for mi in range(modules):
        m = f"code:m{mi}"
        role = "test" if mi % 2 else "src"
        purpose = "Verifies" if role == "test" else "Provides"   # the effect the module causes
        out.append(f'{m} a code:Module ; code:role "{role}" ; effx:purpose effx:{purpose} .\n')
        for fi in range(funcs):
            f = f"code:m{mi}_f{fi}"
            out.append(f"{f} a code:Function , code:Symbol ; code:inModule {m} .\n")
            for pi in range(params):
                out.append(f"{f}_p{pi} a code:Param , code:Symbol ; code:of {f} .\n")
            for ci in range(consts):
                out.append(f"{f}_c{ci} a code:Const ; code:inFunction {f} ; code:value {365 + ci} .\n")
            for ni in range(names):
                out.append(f'{f}_n{ni} a code:Name ; code:inFunction {f} ; code:id "x{ni}" .\n')
            for ki in range(calls):
                out.append(f"{f}_k{ki} a code:Call ; code:inFunction {f} .\n")
    return "".join(out)


def build(modules: int, funcs: int) -> Engine:
    d = Path(tempfile.mkdtemp())
    (d / "model.ttl").write_text(MODEL, encoding="utf-8")
    (d / "sheet.ttl").write_text(gen_sheet(modules, funcs), encoding="utf-8")
    return Engine(Project.load(d, persist=False))


# --- measurement -------------------------------------------------------------

def measure(eng: Engine) -> tuple[int, Counter, float, float]:
    """(support size, breakdown, ms to enumerate+score all (flat), ms for one lazy pick)."""
    t = time.perf_counter()
    apps = eng.applications()
    flat_ms = 1000 * (time.perf_counter() - t)
    t = time.perf_counter()
    eng.pick()
    pick_ms = 1000 * (time.perf_counter() - t)
    return len(apps), Counter(str(a.operation.iri).rsplit("#", 1)[-1] for a in apps), flat_ms, pick_ms


def slope(xs, ys) -> float:
    pts = [(math.log(x), math.log(max(y, 0.01))) for x, y in zip(xs, ys)]
    mx = sum(p[0] for p in pts) / len(pts)
    my = sum(p[1] for p in pts) / len(pts)
    num = sum((x - mx) * (y - my) for x, y in pts)
    den = sum((x - mx) ** 2 for x, _ in pts)
    return num / den if den else float("nan")


def expected(modules: int, funcs: int, consts: int = 4, names: int = 4, calls: int = 2,
             params: int = 2) -> dict:
    """The closed form: one application per (site x argument). The engine must reproduce it."""
    return {
        "setConst": modules * funcs * consts * len(VALUES),          # const x value
        "rename": modules * funcs * names * len(NEW_NAMES),          # name x new name
        "relinkCall": modules * funcs * funcs * calls,               # call x function, in a module
        "moveSymbol": modules * modules * funcs * (1 + params),      # symbol x module
    }


def check() -> int:
    """Regression target: the engine enumerates exactly the (operation x binding) product."""
    ok = True
    for modules, funcs in [(1, 4), (1, 8), (2, 4), (4, 4)]:
        got = Counter(str(a.operation.iri).rsplit("#", 1)[-1] for a in build(modules, funcs).applications())
        want = expected(modules, funcs)
        same = {k: got.get(k, 0) for k in want} == want
        print(f"  {modules} modules x {funcs} functions: engine {sum(got.values())} "
              f"== formula {sum(want.values())}  {'ok' if same else 'MISMATCH ' + str(dict(got))}")
        ok = ok and same
    print("PASS: the engine enumerates exactly the (operation x binding) product." if ok else "FAIL")
    return 0 if ok else 1


# Two ladders, one axis at a time, so the quadratic terms are not hidden by a linear one:
# scaling functions (M=1) makes `relinkCall` quadratic; scaling modules (F=4) makes
# `moveSymbol` quadratic.
F_LADDER = [(1, 4), (1, 8), (1, 16), (1, 32)]
M_LADDER = [(1, 4), (2, 4), (4, 4), (8, 4), (16, 4)]
OPS = ["setConst", "rename", "relinkCall", "moveSymbol"]


def ladder(name: str, sizes, xlabel: str) -> list:
    print(f"\n{name} (by {xlabel})")
    print(f"{'M':>3} {'F':>3} {xlabel[:6]:>6} {'support':>8} "
          + " ".join(f"{o[:8]:>9}" for o in OPS) + f" {'flat ms':>8} {'pick ms':>8} {'x':>7}")
    rows = []
    for modules, funcs in sizes:
        eng = build(modules, funcs)
        n, breakdown, flat_ms, pick_ms = measure(eng)
        x = modules * funcs
        rows.append((x, n, [breakdown.get(o, 0) for o in OPS], flat_ms, pick_ms))
        print(f"{modules:>3} {funcs:>3} {x:>6} {n:>8} "
              + " ".join(f"{breakdown.get(o, 0):>9}" for o in OPS)
              + f" {flat_ms:>8.1f} {pick_ms:>8.1f} {flat_ms / max(pick_ms, 0.01):>6.0f}x")
    xs = [r[0] for r in rows]
    print("  growth (log-log slope; 1 linear, 2 quadratic):")
    print("    support   " + f"{slope(xs, [r[1] for r in rows]):>5.2f}      "
          + " ".join(f"{o[:8]:>9}" for o in OPS))
    print("    " + " " * 14 + f"{'':>8}      "
          + " ".join(f"{slope(xs, [r[2][i] for r in rows]):>9.2f}" for i in range(len(OPS))))
    print("    flat ms   " + f"{slope(xs, [r[3] for r in rows]):>5.2f}"
          + f"      pick ms {slope(xs, [r[4] for r in rows]):>5.2f}")
    return rows


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    print("Rung 1: the flat (operation x binding) action space of a coding task.")
    frows = ladder("scaling functions", F_LADDER, "funcs")
    ladder("scaling modules", M_LADDER, "funcs")
    x, n, _, flat, pick = frows[-1]
    print(f"\nverdict: at {x} functions the flat support is {n} applications; "
          f"enumerating + scoring all takes {flat:.0f} ms, the lazy pick {pick:.1f} ms "
          f"({flat / max(pick, 0.01):.0f}x).")
    print("Flat scoring is O(support); the lazy pick is O(operations + the winner's candidates).")


if __name__ == "__main__":
    main()
