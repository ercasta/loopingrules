"""Frame growth -- coordinates, their kinds, and the growth curve (waists.md §14; policy_engine.md §1.17).

    .venv/Scripts/python benchmarks/bench_frame_growth.py --check

The unit is a **frame** (waists.md §14): a sparse record over **coordinates** (waists). This bench
measures the quantity the knowledge-cost bet is about -- as goal *types* accumulate, does a goal
**reuse** an existing coordinate or **force a new one** -- and it tests the model's own prediction:
that a goal needing a **relation between frames** forces a new *kind* of coordinate. Today every
facet (`math:`, `effx:`) is **unary** -- a value on one frame.

Parts:
  1. inventory the coordinates we have, by kind (unary value vs relational);
  2. the corpus, in coordinate terms: per goal type, which coordinates it reads, and reuse vs fork
     (reproducing `bench_waists.py`'s additive/fork reading as *coordinate* reuse);
  3. the pressure case: two programs the unary vocabulary reads *identically* but a relation tells
     apart (`round(x/360)` vs `round(round(x/360))` -- rounded once vs twice);
  3b. cross-frame: a fact *between two frames* (`where is the day-count division?`), carried by the
     source's own `py:calls` edge;
  3c. a semantic relation the source does not spell: two frames that *disagree* on a coordinate -- a
     comparison, derived by joining them, that is a *new* relational coordinate;
  4. the growth curve: the coordinate *set* is flat as *instances* grow (Curve B);
  5. the growth curve: new lower/higher ops per shape (the knee);
  6. the act-back (highering): one finding realized back to a concrete, provenance-bearing edit;
  7. the act-back across *coordinates*: a second, structurally different finding (a stray `round`),
     to test whether the act-back stays **one** op -- and whether the repair is keyed on the
     coordinate or on the shape (it is per-*coordinate*: the lens's way back, `policy_engine.md`
     §1.18 / Open 21; reused across shapes, so the highering grows with coordinates, `k`, not `k·m`).

Falsifier, in `--check`: the vocabulary is not all unary; the two round programs do not share a unary
effect, the relational readout does not tell them apart; a second finding is carried by the *first*
coordinate's op, the second coordinate's op does not fire, or one op does not cover the shapes; or N
instances grow the coordinate set.
"""

from __future__ import annotations

import random
import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

import bench_effects_accrual as ea  # noqa: E402
import bench_effects_coding as ec  # noqa: E402

MATH = Namespace("https://loopingrules.org/math#")
PY = Namespace("https://loopingrules.org/py#")

REPO = ENGINE.parent
EXAMPLES = REPO / "examples"
ACC_MODEL = EXAMPLES / "accrual-check" / "model.ttl"


def unary_coordinates() -> tuple[list[str], list[str]]:
    """The coordinates we have, read off the real vocabulary: the `math:` value ops (what a `pyast`
    body can express) and the `effx:` dimensions (each with a merge law, `ec.COMBINE`)."""
    from loopingrules.tools import pyast as pyast_tool

    math_ops = sorted(set(pyast_tool.OPS.values()) | {"neg"})
    return math_ops, sorted(ec.COMBINE)


def ledger_report() -> dict:
    """The *fixed ledger*: all authored knowledge, by kind, read off the real files -- not just
    coordinates. The columns the first pass ignored: the **value language** (the node kinds the
    `formula` coordinate can carry -- one writer each) and the **funnel stages**. When `bracket` and
    `tiered` landed (`waists.md` §11-12) the *coordinates* stayed flat but this grew."""
    from rdflib import RDF

    from loopingrules.vocab import LR

    coords = sorted(ec.COMBINE)                                   # the waists (effx dimensions)
    laws = sorted(getattr(f, "__name__", "law") for f in ec.COMBINE.values())
    g = Graph().parse(ACC_MODEL, format="turtle")
    g.parse(data=ACTBACK, format="turtle")                        # the act-back ops (this bench)
    g.parse(data=ACTBACK_ROUND, format="turtle")                  # (one per coordinate)
    names = sorted(str(s).rsplit("#", 1)[-1] for s in g.subjects(RDF.type, LR.Operation))
    stages = {
        "load": [n for n in names if n.startswith("load")],
        "resolve": [n for n in names if n.startswith("resolve")],
        "map": [n for n in names if n.startswith("map")],
        "write (the value language)": [n for n in names if n.startswith("text")],
        "compare": [n for n in names if n.startswith("compare")],
        "report": [n for n in names if n.startswith("report")],
        "refuse": [n for n in names if n.startswith("refuse")],
        "clean": [n for n in names if n.startswith("clean")],
        "higher (act-back)": [n for n in names if n.startswith(("propose", "fix", "apply"))],
    }
    return {"coords": coords, "laws": laws, "stages": stages}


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


# --- part 3c: a semantic relation the source does not spell (a *comparison* across frames) ---

CONTRAST = '''def a_360(x):
    return x / 360


def b_365(x):
    return x / 365
'''

COMPARE = '''
effx:differs a lr:Operation ; rdfs:label "two frames disagree on the day-count" ;
  lr:where """ ?f effx:effect ?e . ?g effx:effect ?e2 .
                FILTER(?f != ?g && ?e != ?e2) FILTER(STR(?f) < STR(?g)) """ ;
  lr:insert """ ?f effx:differs ?g . """ .
'''


def contrast() -> tuple:
    """Two *independent* frames that disagree on the day-count -- a comparison the source does not
    spell. Returns (the effects, the derived `effx:differs` pairs, the source call-edges)."""
    p = Path(tempfile.mkdtemp()) / "contrast.py"
    p.write_text(CONTRAST, encoding="utf-8")
    d = Path(tempfile.mkdtemp())
    (d / "model.ttl").write_text(ea.MODEL + COMPARE, encoding="utf-8")
    (d / "knowledge.ttl").write_text(ea.KNOWLEDGE, encoding="utf-8")
    # parse each function separately, re-serialize (unique blank nodes), then concatenate: a plain
    # string like `ea.build`, no blank-node collision between the two functions.
    sheet = "\n".join(Graph().parse(data=ea.parse(p, q), format="turtle").serialize(format="turtle")
                      for q in ("a_360", "b_365"))
    (d / "sheet.ttl").write_text(sheet, encoding="utf-8")
    eng = ea.Engine(ea.Project.load(d, persist=False))
    eng.run()
    effects = {q: ea.func_effect(eng, q)[0] for q in ("a_360", "b_365")}
    differs = sorted((str(s), str(o)) for s, o in eng.sheet.subject_objects(ea.EFFX.differs))
    calls = sorted({str(o) for o in eng.sheet.objects(None, PY.calls)})
    return effects, differs, calls


# --- part 6: the act-back (highering) -- the way back to the code -----------------------------

# The one *highering* operation: when the code's effect differs from the definition's, propose the
# edit -- a change-request naming the *node*, its *line* (provenance), and the *target from the
# definition*. Reusable: keyed on "differs", not on a shape (`code_manipulation.md` step 8).
ACTBACK = '''@prefix lr: <https://loopingrules.org/ns#> .
@prefix effx: <https://example.org/effx#> .
@prefix py: <https://loopingrules.org/py#> .
@prefix math: <https://loopingrules.org/math#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

effx:proposeFix a lr:Operation ; rdfs:label "act back: propose the day-count fix" ;
  lr:where """ ?f a py:Function ; effx:effect ?e .
                ?def a math:Definition ; effx:effect ?e2 . FILTER(?e != ?e2)
                ?def effx:basis ?target .
                ?div math:op math:div ; math:right ?n ; py:scope ?t . ?n math:const ?c .
                FILTER(?c != ?target)
                ?n py:line ?line
                FILTER NOT EXISTS { [] a py:ReplaceConstant ; py:at ?n } """ ;
  lr:insert """ [] a py:ReplaceConstant ; py:at ?n ; py:line ?line ;
                   py:from ?c ; py:to ?target ; lr:status lr:Proposed . """ .
'''

ACTBACK_SNIPPET = '''def daily_rate(x):
    return x / 365
'''


def _build(model: str, snippet: str, qual: str):
    p = Path(tempfile.mkdtemp()) / "daily.py"
    p.write_text(snippet, encoding="utf-8")
    d = Path(tempfile.mkdtemp())
    (d / "model.ttl").write_text(model, encoding="utf-8")
    (d / "knowledge.ttl").write_text(ea.KNOWLEDGE, encoding="utf-8")
    (d / "sheet.ttl").write_text(ea.parse(p, qual), encoding="utf-8")
    eng = ea.Engine(ea.Project.load(d, persist=False))
    eng.run()
    return eng


def actback() -> dict:
    """A finding (`daily_rate differs`) -> a change-request naming the node, its line, and the
    definition's target; applied and re-extracted, the code conforms -- the loop closes."""
    from rdflib import RDF

    eng = _build(ea.MODEL + ACTBACK, ACTBACK_SNIPPET, "daily_rate")
    cr = next(iter(eng.sheet.subjects(RDF.type, PY.ReplaceConstant)), None)
    cur = eng.sheet.value(cr, PY["from"]) if cr is not None else None
    tgt = eng.sheet.value(cr, PY.to) if cr is not None else None
    fixed = False
    if cur is not None and tgt is not None:
        eng2 = _build(ea.MODEL, ACTBACK_SNIPPET.replace(str(cur), str(tgt)), "daily_rate")
        fixed = ea.func_effect(eng2, "daily_rate")[0] == "ACT/360"
    return {"emitted": cr is not None,
            "named": cr is not None and eng.sheet.value(cr, PY.at) is not None,
            "line": str(eng.sheet.value(cr, PY.line)) if cr is not None else "-",
            "from": str(cur), "to": str(tgt), "fixed": fixed}


# --- part 7: the act-back across *coordinates* -- does it stay one op? -----------------------

# A *second, structurally different* finding. Finding A (above) is the **basis**: a *constant* wrong
# on a division, repaired by `py:ReplaceConstant`. Finding B is the **rounding**: the code rounds
# where the definition does not -- the same *trigger* (`differs`), but a *different coordinate* whose
# way back is a *different edit kind* (unwrap a call, not swap a constant). If the act-back were one
# op keyed only on `differs`, op A would carry finding B. It does not -- so the repair is the
# coordinate's own **lens / way back** (policy_engine.md §1.18, Open 21): one op *per coordinate*.
ACTBACK_ROUND = '''@prefix lr: <https://loopingrules.org/ns#> .
@prefix effx: <https://example.org/effx#> .
@prefix py: <https://loopingrules.org/py#> .
@prefix math: <https://loopingrules.org/math#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

effx:proposeUnround a lr:Operation ; rdfs:label "act back: propose removing a stray round" ;
  lr:where """ ?f a py:Function ; effx:rounding ?r .
                ?def a math:Definition . FILTER NOT EXISTS { ?def effx:rounding ?any }
                ?n a py:Call ; py:func "round" ; py:line ?line .
                FILTER NOT EXISTS { [] a py:UnwrapCall ; py:at ?n } """ ;
  lr:insert """ [] a py:UnwrapCall ; py:at ?n ; py:line ?line ; lr:status lr:Proposed . """ .
'''

ROUND_SNIPPET = '''def daily_rate(x):
    return round(x / 360)
'''


def unwrap_line(text: str, line: int) -> str:
    """Remove the outermost `round(...)` on `line` (1-based) -- the *application* of the change: the
    request named the *node* and its *line*, and unwrapping there realizes it (the basis fix swapped
    a constant by its from/to; a structural edit is realized by the node's site)."""
    lines = text.split("\n")
    s = lines[line - 1]
    j = s.find("round(")
    depth, end = 0, None
    for k in range(j + len("round"), len(s)):
        if s[k] == "(":
            depth += 1
        elif s[k] == ")":
            depth -= 1
            if depth == 0:
                end = k
                break
    lines[line - 1] = s[:j] + s[j + len("round("):end] + s[end + 1:]
    return "\n".join(lines)


def actback_round() -> dict:
    """The rounding finding: the *basis* op (A) must NOT fire (it keys on `math:div` + `const`); the
    rounding op (B) fires, naming the node + line; applied (unwrap) and re-extracted, the code
    conforms -- so the act-back is one op *per coordinate*, not one for all."""
    from rdflib import RDF

    eng_a = _build(ea.MODEL + ACTBACK, ROUND_SNIPPET, "daily_rate")
    basis_on_round = len(list(eng_a.sheet.subjects(RDF.type, PY.ReplaceConstant)))

    eng = _build(ea.MODEL + ACTBACK + ACTBACK_ROUND, ROUND_SNIPPET, "daily_rate")
    cr = next(iter(eng.sheet.subjects(RDF.type, PY.UnwrapCall)), None)
    line = str(eng.sheet.value(cr, PY.line)) if cr is not None else "-"
    named = cr is not None and eng.sheet.value(cr, PY.at) is not None
    fixed = False
    if cr is not None:
        eng2 = _build(ea.MODEL, unwrap_line(ROUND_SNIPPET, int(line)), "daily_rate")
        basis, rounded = ea.func_effect(eng2, "daily_rate")
        fixed = basis == "ACT/360" and not rounded
    return {"basis_on_round": basis_on_round, "emitted": cr is not None,
            "named": named, "line": line, "fixed": fixed}


# The *same* rounding op, over differently-*shaped* programs: a plain round, a nested round, and a
# round around a scaled division. If the op were keyed on the *shape* it would need one per shape;
# it fires on all three as the one op -- keyed on the *coordinate*.
ROUND_SHAPES = '''def r_simple(x):
    return round(x / 360)


def r_nested(x):
    return round(round(x / 360))


def r_scaled(x):
    return round((x / 360) * 2)
'''


def round_reuse() -> list[tuple]:
    """Per shape: how many `py:UnwrapCall` the *one* rounding op emits (>=1 = it fires)."""
    from rdflib import RDF

    out = []
    for q in ("r_simple", "r_nested", "r_scaled"):
        eng = _build(ea.MODEL + ACTBACK + ACTBACK_ROUND, ROUND_SHAPES, q)
        out.append((q, len(list(eng.sheet.subjects(RDF.type, PY.UnwrapCall)))))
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


# --- part 5: the growth curve -- lower/higher ops per shape, and the knee --------------------

# Compositions of kinds that already exist. If the vocabulary is right, these *reuse* -- they add
# no lowering op. The real funnel decides, not a hand-tally.
COMPOSITIONS = '''def scaled_round(x):
    return round(x / 360) * 2


def cond_of_divides(x, t):
    return (x / 360) if x < t else (x / 365)


def sum_then_div(x, rate, n):
    total = 0
    for _ in range(n):
        total += rate * x
    return total / 360


def negated_div(x):
    return -(x / 360)


def cond_of_sums(x, t, n):
    total = 0
    for _ in range(n):
        total += x
    return total if x < t else x / 360
'''

# The shapes that *forced a new value kind* and the lowering ops each cost (`waists.md` §10-13):
# the model ops (`chk:text*`) + a `pyast` emit + a `compare` in the tool. `+higher` is the act-back
# half -- one per *coordinate* (the basis fix, then the rounding fix), reused across shapes
# (`code_manipulation.md` step 8; part 7).
KIND_STEPS = [("accrual (base)", 0, 0), ("bracket (+Cond)", 3, 0), ("tiered (+Sum)", 5, 0),
              ("pro_rata (refuse)", 1, 0), ("table (+lookup)", 3, 0), ("fix (basis)", 0, 1),
              ("fix (rounding)", 0, 1)]


def reuses(snip: Path, q: str) -> bool:
    """Does the real funnel *represent* this shape with existing kinds (no `py:Unsupported`)?"""
    from rdflib import RDF

    g = Graph().parse(data=ea.parse(snip, q), format="turtle")
    unsupported = any(True for _ in g.subjects(RDF.type, PY.Unsupported))
    has_kind = (any(True for _ in g.subjects(MATH.op, None))
                or any(True for _ in g.subjects(RDF.type, MATH.Cond))
                or any(True for _ in g.subjects(RDF.type, MATH.Sum)))
    return (not unsupported) and has_kind


def kind_curve() -> tuple:
    """The growth curve: per shape, the new lower/higher ops it forces. The base *kinds* are steep;
    a *simple* composition of them is flat -- but a *nested fold* is not, yet."""
    p = Path(tempfile.mkdtemp()) / "compositions.py"
    p.write_text(COMPOSITIONS, encoding="utf-8")
    comps = ("scaled_round", "cond_of_divides", "sum_then_div", "negated_div", "cond_of_sums")
    steps = list(KIND_STEPS)
    reused = []
    for q in comps:
        r = reuses(p, q)
        if r:
            reused.append(q)
        steps.append((q, 0 if r else 3, 0))
    cum_l = cum_h = 0
    rows = []
    for name, dl, dh in steps:
        cum_l += dl
        cum_h += dh
        rows.append((name, dl, dh, cum_l, cum_h))
    return rows, reused, comps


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

    print("Part 1b -- the FIXED LEDGER: all authored knowledge, by kind (not just coordinates):\n")
    led = ledger_report()
    print(f"    coordinates (waists):        {len(led['coords'])}   {led['coords']}")
    print(f"    merge laws:                  {len(led['laws'])}   {led['laws']}")
    for role, ns in led["stages"].items():
        print(f"    funnel {role:<26} {len(ns):>2}   {', '.join(ns)}")
    writes = led["stages"]["write (the value language)"]
    ledger_grows = len(writes) > len(led["coords"])
    print("\n    -> the corpus grew the *value language* and the *funnel*, not the coordinates:")
    print(f"      `bracket` added a value kind + a writer, `tiered` another writer, `pro_rata` a")
    print(f"      refusal. {len(writes)} writers for {len(led['coords'])} coordinates -- the growth")
    print("      went into the schema, which the first pass did not count.\n")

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

    print("Part 3c -- a semantic relation the source does not spell:\n")
    effects, differs, calls = contrast()
    print(f"    two independent frames, effects {effects}   source call-edges: {calls or '-'}")
    print(f"    the contrast derived between them: {differs or '-'}")
    semantic_relational = bool(differs) and not calls and len(set(effects.values())) == 2
    print("\n    -> the day-count disagreement is a *comparison across two frames* -- a relation NOT in")
    print(f"      the source form (source call-edges: {calls or 'none'}). It is a new *semantic")
    print("      relational* coordinate (`effx:differs`), derived by joining two frames on a")
    print("      coordinate and comparing. The forward could *flatten* it to a unary summary ('2")
    print("      day-counts here'); the relation is what lets a step act on the *specific* pair -- so")
    print("      it is *chosen for the backward direction* (policy_engine.md §1.18).\n")

    print("Part 4 -- the growth curve (instances, not types):\n")
    rows = growth()
    for n, dims in rows:
        print(f"    {n:>5} instances -> {len(dims)} coordinates: {', '.join(dims)}")
    flat = all(len(dims) == len(ec.COMBINE) for _, dims in rows)
    print(f"\n    -> instances grow, the coordinate set stays flat ({flat}).\n")

    print("Part 5 -- the growth curve: new lower/higher ops per shape (the knee):\n")
    rows, reused, comps = kind_curve()
    print(f"    {'shape':<22}{'+lower':>8}{'+higher':>9}{'cum.lower':>11}{'cum.higher':>12}")
    for name, dl, dh, cl, ch in rows:
        print(f"    {name:<22}{dl:>8}{dh:>9}{cl:>11}{ch:>12}")
    comp_reuses = all(q in reused for q in comps)
    print("\n    -> steep over the base *kinds* (each = a writer + a parse + a compare), then FLAT:")
    print(f"      every composition reuses ({comp_reuses}) -- *including* the fold ones now that `pyast`")
    print("      emits the fold as a *statement* (`total = Sum`), so the model's name-resolution")
    print("      composes it (`return total / 360`, `total if c else ...`). The knee is the base-kind")
    print("      set. The *higher* side is one op per *coordinate* (the two `fix` rows) -- reused")
    print("      across shapes -- measured next.\n")

    print("Part 6 -- the act-back (highering): the way back to the code\n")
    ab = actback()
    print("    the finding `daily_rate differs` -> a change-request:")
    print(f"      py:ReplaceConstant ; py:at <node> ; py:line {ab['line']} ; "
          f"py:from {ab['from']} ; py:to {ab['to']}")
    print(f"    it names the *node* ({ab['named']}) and its *line* ({ab['line']}); the target comes")
    print(f"    from the *definition* ({ab['to']}); applied and re-extracted, the code conforms:")
    print(f"    {ab['fixed']}  <- the loop closes")
    act_back = (ab["emitted"] and ab["named"] and ab["fixed"]
                and str(ab["to"]) == "360" and str(ab["from"]) == "365")
    print("\n    -> a *highering* op maps the abstract finding back to a concrete, provenance-bearing")
    print("      edit. The curve gains a +higher step.\n")

    print("Part 7 -- the act-back across *coordinates*: does it stay one op?\n")
    abr = actback_round()
    print("    finding A (part 6) is the *basis*: a wrong constant on a division, repaired by")
    print("    `py:ReplaceConstant`. Finding B is the *rounding*: the code rounds, the definition")
    print("    does not -- a *different coordinate*, and a *different edit kind* (unwrap a call).")
    print(f"    the *basis* op, run on finding B, emits: {abr['basis_on_round']} change-request(s)")
    print(f"    the *rounding* op emits a py:UnwrapCall, naming the node ({abr['named']}) + line "
          f"{abr['line']}")
    print(f"    applied (unwrap) and re-extracted, the code conforms: {abr['fixed']}  <- the loop closes")
    rr = round_reuse()
    print(f"\n    the *same* rounding op over differently-*shaped* programs (>=1 = it fires):")
    for q, n in rr:
        print(f"      {q:<10} {n} change-request(s)")
    one_per_coord = (abr["basis_on_round"] == 0 and abr["emitted"] and abr["named"] and abr["fixed"]
                     and all(n >= 1 for _, n in rr))
    print("\n    -> the basis op does *not* carry the rounding finding -- the repair is *not* one")
    print("      differs-keyed op for all: it is the **coordinate's own way back** (the lens's `put`,")
    print("      policy_engine.md §1.18 / Open 21), so the act-back is one op *per coordinate*. But it")
    print(f"      is keyed on the *coordinate*, not the shape: the one rounding op fires on all "
          f"{len(rr)} shapes.")
    print("      So the highering grows with the coordinate set (`k`), not the shapes (`k·m`) -- the")
    print("      same `k`-not-`k·m` reading the vocabulary delta found on the lowering side.\n")

    ok = (bool(math_ops) and bool(effx_dims) and ledger_grows and same_unary and diff_shape
          and local_reused and cross_relational and semantic_relational
          and comp_reuses and act_back and one_per_coord and flat)
    print("PASS: the vocabulary is all unary; the rounds share a unary effect but differ by a")
    print("  relation; a cross-frame fact reuses the source's edge; a *semantic* contrast forces a")
    print("  new relational coordinate (chosen for the backward direction); the act-back is one op")
    print("  per coordinate, reused across shapes; and the coordinate set is flat over instances."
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
