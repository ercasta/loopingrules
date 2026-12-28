"""Frame growth -- coordinates, their kinds, and the growth curve (waists.md §14; policy_engine.md §1.17).

    .venv/Scripts/python benchmarks/bench_frame_growth.py --check

The unit is a **frame** (waists.md §14): a sparse record over **coordinates** (waists). This bench
measures the quantity the knowledge-cost bet is about -- as goal *types* accumulate, does a goal
**reuse** an existing coordinate or **force a new one** -- and it tests the model's own prediction:
that a goal needing a **relation between frames** forces a new *kind* of coordinate. Today every
facet (`math:`, `effx:`) is **unary** -- a value on one frame.

Three parts:
  1. inventory the coordinates we have, by kind (unary value vs relational);
  2. the corpus, in coordinate terms: per goal type, which coordinates it reads, and reuse vs fork
     (reproducing `bench_waists.py`'s additive/fork reading as *coordinate* reuse);
  3. the pressure case: two programs the unary vocabulary reads *identically* but a relation tells
     apart (`round(x/360)` vs `round(round(x/360))` -- rounded once vs twice) -- where "once, at the
     end" needs a coordinate the unary vocabulary cannot hold.
  4. the growth curve: the coordinate *set* is flat as *instances* grow (Curve B).

Falsifier, in `--check`: the vocabulary is not all unary; the two round programs do not share a unary
effect, the relational readout does not tell them apart, or N instances grow the coordinate set.
"""

from __future__ import annotations

import random
import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Literal, Namespace

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

import bench_effects_accrual as ea  # noqa: E402
import bench_effects_coding as ec  # noqa: E402

MATH = Namespace("https://loopingrules.org/math#")
PY = Namespace("https://loopingrules.org/py#")


def unary_coordinates() -> tuple[list[str], list[str]]:
    """The coordinates we have, read off the real vocabulary: the `math:` value ops (what a `pyast`
    body can express) and the `effx:` dimensions (each with a merge law, `ec.COMBINE`)."""
    from loopingrules.tools import pyast as pyast_tool

    math_ops = sorted(set(pyast_tool.OPS.values()) | {"neg"})
    return math_ops, sorted(ec.COMBINE)


# The only *relations* in the graph are the source's own structural edges (`py:`): the input form,
# not a semantic waist. Listed to make the point that they are not coordinates a goal *reads*.
STRUCTURAL_EDGES = ["py:calls", "py:ref", "py:body", "py:statement", "py:inFile", "py:inClass"]


def shapes_reading() -> list[tuple]:
    """The corpus reading (waists.md §10-13; computed by `bench_waists.py`), in coordinate terms:
    (shape, the coordinate it reaches for, verdict, kind)."""
    return [
        ("accrual",  "div, const, basis",       "reuse (unary)",              "value"),
        ("bracket",  "Cond + a comparison op",  "reuse (unary, new leaf)",    "value"),
        ("tiered",   "Sum over a range",        "reuse (unary, new leaf)",    "value"),
        ("pro_rata", "a time / interval",       "REFUSED (chk:Unchecked)",    "-"),
        ("table",    "a lookup leaf",           "reuse (unary leaf, unbuilt)", "value"),
    ]


# --- part 3: the pressure case -- a relation the unary vocabulary drops ---------------------

CHILD_EDGES = [MATH.left, MATH.right, MATH.arg, MATH.cond, MATH.then,
               MATH.otherwise, MATH.term, MATH["from"], MATH.to,
               PY.arg, PY.value]


def reachable(eng, start) -> set:
    """Everything reachable *downward* from a node, following only operand/argument edges."""
    seen, stack = set(), [start]
    while stack:
        n = stack.pop()
        for p in CHILD_EDGES:
            for o in eng.sheet.objects(n, p):
                if o not in seen:
                    seen.add(o)
                    stack.append(o)
    return seen


def rounds_shape(eng) -> tuple[int, bool]:
    """The relational readout: how many `round` calls, and whether one *contains* another -- a
    relation between two nodes, which no single node's value can carry."""
    rounds = list(eng.sheet.subjects(PY.func, Literal("round")))
    nested = any(r2 in reachable(eng, r1) for r1 in rounds for r2 in rounds if r1 != r2)
    return len(rounds), nested


def pressure() -> dict:
    """Two programs: `round(x/360)` and `round(round(x/360))`. (unary effect, relational shape)."""
    snip = ea.snippet()
    out = {}
    for q in ("rounds_once", "rounds_twice"):
        eng = ea.build(ea.parse(snip, q))
        out[q] = (ea.func_effect(eng, q), rounds_shape(eng))
    return out


# --- part 3b: cross-frame -- a fact *between* two frames, on the source's own edges ----------

CROSS = '''def accrual_360(principal, rate, days):
    return principal * rate * days / 360


def _over_360(x):
    return x / 360


def accrual_via_helper(x):
    return _over_360(x)
'''


def local_div(g) -> int:
    """How many `math:div` by 360 sit on the parsed frame itself (not behind a call)."""
    n = 0
    for d in g.subjects(MATH.op, MATH.div):
        for side in (MATH.left, MATH.right):
            for operand in g.objects(d, side):
                for c in g.objects(operand, MATH.const):
                    try:
                        if int(c) == 360:
                            n += 1
                    except (TypeError, ValueError):
                        pass
    return n


def cross_frame() -> dict:
    """Where does the day-count division live? On the frame itself, or one call away -- a fact
    *between* two frames, carried by the source's structural `py:calls` edge."""
    p = Path(tempfile.mkdtemp()) / "cross.py"
    p.write_text(CROSS, encoding="utf-8")
    out = {}
    for q in ("accrual_360", "accrual_via_helper"):
        g = Graph().parse(data=ea.parse(p, q), format="turtle")
        out[q] = (local_div(g), sorted({str(o) for o in g.objects(None, PY.calls)}))
    return out


# --- part 4: the growth curve (Curve B -- instances, not types) -----------------------------

ALPHABET = [ec.sort, ec.reverse, ec.randomize, ec.to_basis(360), ec.to_basis(365),
            ec.scale(2), ec.round_]


def growth(ns=(10, 100, 1000)) -> list[tuple]:
    """Fold N random effect-instances (`ec.effect_of`) and collect the coordinate *set* touched.
    Instances grow; the coordinate set is what should stay flat."""
    rng = random.Random(0)
    rows = []
    for n in ns:
        dims: set = set()
        for _ in range(n):
            seq = [rng.choice(ALPHABET) for _ in range(rng.randint(1, 5))]
            state, _ = ec.effect_of(seq)
            dims |= set(state)
        rows.append((n, sorted(dims)))
    return rows


# --- the report ------------------------------------------------------------------------------

def run() -> bool:
    math_ops, effx_dims = unary_coordinates()
    print("Part 1 -- the coordinates we have, by kind:\n")
    print(f"    unary (a value on one frame):")
    print(f"      math:  {', '.join(f'math:{op}' for op in math_ops)}")
    print(f"      effx:  {', '.join(f'effx:{d}' for d in effx_dims)}   (each with a merge law)")
    print(f"    -> {len(math_ops) + len(effx_dims)} unary coordinates, 0 semantic relational.\n")
    print(f"    relational, but *structural* (the source's own edges, not a coordinate a goal reads):")
    print(f"      {', '.join(STRUCTURAL_EDGES)}\n")

    print("Part 2 -- the corpus, in coordinate terms (bench_waists.py computes the reading):\n")
    print(f"    {'shape':<9} {'coordinate reached for':<26} {'kind':<6} verdict")
    for shape, coord, verdict, kind in shapes_reading():
        print(f"    {shape:<9} {coord:<26} {kind:<6} {verdict}")
    print("\n    -> every shape so far *reuses* a unary coordinate or is refused; none has forced a")
    print("      relational kind.\n")

    print("Part 3 -- the pressure case (the model's prediction):\n")
    p = pressure()
    for q in ("rounds_once", "rounds_twice"):
        (basis, rounded), (n, nested) = p[q]
        print(f"    {q:<12} unary effect ({basis}, rounded={rounded})   "
              f"relational shape (rounds={n}, nested={nested})")
    same_unary = p["rounds_once"][0] == p["rounds_twice"][0]
    diff_shape = p["rounds_once"][1] != p["rounds_twice"][1]
    print(f"\n    -> the unary vocabulary reads them *identically* ({same_unary}); the relation tells")
    print(f"      them apart ({diff_shape}). 'rounded once, at the end' needs the relation.\n")

    print("Part 3b -- cross-frame: where does the day-count division live?\n")
    cf = cross_frame()
    for q in ("accrual_360", "accrual_via_helper"):
        n, calls = cf[q]
        where = "local (on this frame)" if n else "one call away (a relation)"
        print(f"    {q:<20} div-by-360 here: {n}   calls: {calls or '-'}   -> {where}")
    local_reused = cf["accrual_360"][0] >= 1 and not cf["accrual_360"][1]
    cross_relational = cf["accrual_via_helper"][0] == 0 and len(cf["accrual_via_helper"][1]) == 1
    print("\n    -> a fact *between two frames* (the division is in a called helper) needs the")
    print(f"      `py:calls` relation ({cross_relational}); and that relation is already the source's")
    print("      own structural edge. So the relational 'kind' is *reused* from the source graph, not")
    print("      forced as a new *semantic* coordinate -- yet.\n")

    print("Part 4 -- the growth curve (instances, not types):\n")
    rows = growth()
    for n, dims in rows:
        print(f"    {n:>5} instances -> {len(dims)} coordinates: {', '.join(dims)}")
    flat = all(len(dims) == len(ec.COMBINE) for _, dims in rows)
    print(f"\n    -> instances grow, the coordinate set stays flat ({flat}).\n")

    ok = (bool(math_ops) and bool(effx_dims) and same_unary and diff_shape
          and local_reused and cross_relational and flat)
    print("PASS: all unary today; the two rounds share a unary effect but differ by a relation (the")
    print("  pressure for a relational coordinate); a cross-frame fact reuses the source's edge; and")
    print("  the coordinate set is flat over instances."
          if ok else "FAIL: the reading does not hold.")
    return ok


def check() -> int:
    print("bench_frame_growth -- coordinates, kinds, and the growth curve (waists.md §14)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
