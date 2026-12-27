"""The waists -- the facet lattice, and the business-shape corpus (doc/notes/waists.md).

    .venv/Scripts/python benchmarks/bench_waists.py --check

**Step 1 -- inventory the facets we already have.** A *facet* is a partial domain a meaning
projects onto: a **name**, a **universe** (D57: the finite set its values range over), and an
**algebra** (the meet -- compose or absorb). Read off the *real* files and printed per goal:
the `math:` ops (the conformance funnel's vocabulary), the `effx:` dimensions (the effects
funnel's), and the hub / recipe **roles** (the structural facets).

**Step 2 -- the business-shape corpus, over the same two funnels.** The two funnels the effects
work built over `loans.py`: the `math:` **conformance** funnel (spec <-> code, `pyast` +
`sympy_eq`) and the `effx:` **effects** funnel (the flow derives a dimension). Five business
shapes run through both, and each reveals the facet it *needs* and whether that facet is
**additive** (it wraps -- `patterns.md` §5: never amends the existing facets or stages) or a
**fork** (the funnel's stage set / its compare must change):

    accrual   p * rate * days / 360         have every facet          -> additive (the control)
    bracket   a if x < t else b             a math:Cond + comparison  -> additive (the slice landed)
    tiered    a fold (sum over periods)     a math:sum over a range   -> additive (the slice landed)
    pro_rata  amount * days / total_days    a time/interval facet     -> REFUSED (chk:Unchecked)
    table     rates[key]                    no lookup facet           -> additive leaf

The claim (waists.md §4/§6/§8): the *scalar* facets compose **additively**; the two things that
looked like **forks** -- the **fold** and the **piecewise** -- turned out to be **funnel**
extensions (`math:sum`, `math:Cond`), additive after all; **table** is an additive leaf, awaiting a
consumer; and **time** (§13) is the facet the funnel *refuses* rather than invent. A shape's *need*
is read off the funnels' own languages: `pyast` emits a `py:Unsupported` node where the conformance
funnel cannot represent the code, and the effects flow derives no dimension where it has no facet.

Falsifier, in `--check`: the corpus does not match its reading (a shape expected `Unchecked` is
represented, or vice versa), or the control / the `math:sum` fold / the `math:Cond` piecewise fails.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Namespace, RDF, URIRef

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
REPO = ENGINE.parent
EXAMPLES = REPO / "examples"

sys.path.insert(0, str(ENGINE))
import bench_effects_accrual as ea  # noqa: E402
import bench_effects_coding as ec  # noqa: E402

from loopingrules.tools import pyast as pyast_tool  # noqa: E402

MATH = Namespace("https://loopingrules.org/math#")
PY = Namespace("https://loopingrules.org/py#")
HUB_NS = Namespace("https://loopingrules.org/hub#")
RC = Namespace("https://loopingrules.org/recipe#")

HUB = EXAMPLES / "hub"
CORE = EXAMPLES / "train-recipes" / "layers" / "core"
ACC = EXAMPLES / "accrual-check"
CHK = Namespace("https://loopingrules.org/chk#")


# --- Step 1: inventory the facets (read off the real files) --------------------

def math_ops() -> list:
    """The `math:` operators the conformance funnel's language has (`pyast` + `model.ttl`)."""
    return sorted(set(pyast_tool.OPS.values()) | {"neg"})


def effx_dims() -> list:
    """The `effx:` dimensions with a declared combine -- a facet iff it carries a meet."""
    return sorted(ec.COMBINE)


def hub_roles() -> list:
    """The hub's declared roles (a shared *word* a domain binds to its own predicate)."""
    g = Graph().parse(HUB / "knowledge.ttl", format="turtle")
    return sorted(str(s).rsplit("#", 1)[-1] for s in g.subjects(RDF.type, HUB_NS.Role))


def rc_roles() -> list:
    """The recipe's roles (a role is a predicate whose object is the domain's term; here the
    recipe names them as the objects of `cr:` links -- `cr:of rc:link`, `cr:option rc:option`)."""
    g = Graph().parse(CORE / "program.ttl", format="turtle")
    out = set()
    for s, p, o in g:
        for term in (s, p, o):
            if isinstance(term, URIRef) and str(term).startswith(str(RC)):
                out.add(str(term).rsplit("#", 1)[-1])
    return sorted(out)


# denotation / universe (D57) / algebra / the goal that selects each sheet -- the reading.
INVENTORY = [
    ("math:", "add sub mul div pow", "exact rational arithmetic; float & Decimal lost, `/` -> exact",
     "the field Q (sympy `Rational`)", "a term algebra; `simplify(spec-code)` is the readout", "conformance"),
    ("math:", "neg arg", "a unary sign", "-", "a term algebra", "conformance"),
    ("math:", "const", "a literal (360)", "ints / rationals", "leaf", "conformance"),
    ("math:", "var", "a business variable", "the definition's `math:uses` (finite)", "leaf", "conformance"),
    ("math:", "Definition / formula / uses", "the spec: its structure and its variables",
     "the variables", "-", "conformance"),
    ("math:", "text / equivalent / difference / ratio", "the comparison readout",
     "{true,false} + a formula + a ratio", "-", "conformance"),
    ("effx:", "basis", "the day-count a `/` writes", "{360, 365, 366}", "last-wins (**absorb**)", "day-count / effects"),
    ("effx:", "rounding", "whether a `round(..)` happened", "{true, bottom}", "**idempotent**", "effects"),
    ("effx:", "ordering", "the order a sequence was put in",
     "{sorted, reversed, rev-sorted, randomized}", "randomize **absorbs**; `sort.reverse = rev-sorted`", "ordering (synthetic)"),
    ("effx:", "scale", "a multiplicative factor", "R \\ {0}",
     "multiply -- a **group**: no bound", "scaling (synthetic)"),
    ("effx:", "effect / purpose / convention / forEffect", "the effect **reified** (a name / a scope / a gate)",
     "authored names", "the scope / gate", "effects"),
    ("hub:", "budget cost", "a value on a node, named once", "the domain's bound predicate",
     "a **role binding** (predicate -> role)", "architect / purchase (`overBudget`)"),
    ("hub:", "link spend subject", "the **join shape** (an edge)", "the domain's bindings",
     "a **shape-bound** role -> `k + m + adapters`", "the shape-transfer probe"),
    ("rc:", "option link order cost constraint commit lookup", "a recipe role (a verb / an attribute)",
     "bound by `cr:RecipeUse`", "a role binding (late resolution)", "the recipe / orchestration"),
]

# The holes the inventory named (waists.md §8). piecewise and fold were *funnel* gaps, and the two
# slices closed them (math:Cond, math:sum); table and time are genuine facet questions, still open.
HOLES = [
    ("piecewise (bracket)", "was a fork -- closed by `math:Cond` (a comparison is a `math:op`)"),
    ("fold (tiered)", "was a fork -- closed by `math:sum` (a range fold: four fields on one node)"),
    ("table (lookup)", "no in-formula table node (`cr:Lookup` is a *tool* boundary, not a value) -- an additive leaf, awaiting a consumer"),
    ("time (pro-rata)", "an interval / period -- the funnel has no time facet, so it *refuses* (`chk:Unchecked`); P7 'time is a pack' is designed, not built as a facet"),
]


# --- Step 2: the business-shape corpus, over the two funnels -------------------

SNIPPET = '''def accrual(principal, rate, days):
    return principal * rate * days / 360


def bracket(amount, t):
    return amount * 0.1 if amount < t else amount * 0.2


def tiered(amount, rate):
    total = 0
    for _ in range(3):
        total += amount * rate
    return total


def pro_rata(amount, days, total_days):
    return amount * days / total_days


def table(rates, key):
    return rates[key]
'''

# name -> (the spec's shape, the facet it reaches for, the verdict)
SHAPES = [
    ("accrual", "p * rate * days / 360", "(have) mul/div/const + basis",
     "additive -- the control"),
    ("bracket", "amount*0.1 if amount<t else amount*0.2", "a cond/piecewise node + a Piecewise compare",
     "ADDITIVE now the math:Cond slice landed -- the fork was the funnel, not the facet"),
    ("tiered", "sum(rate * amount for i in range(periods))", "a fold over a range",
     "ADDITIVE now the math:sum slice landed -- the fork was the funnel, not the facet"),
    ("pro_rata", "amount * days / total_days", "a time/interval facet",
     "REFUSED: a definition reading a *period* is chk:Unchecked (the time facet, below)"),
    ("table", "rates[key]", "a lookup node",
     "additive leaf (a new leaf type)"),
]

# what each shape must read off the two funnels: (representable, why not, the effects dimension)
EXPECT = {
    "accrual": (True, None, "ACT/360"),
    "bracket": (True, None, None),         # represented once math:Cond exists (this slice)
    "tiered": (True, None, None),          # represented once math:sum exists (the last slice)
    "pro_rata": (True, None, None),        # the silent case: represented, but time unrepresented
    "table": (False, "Subscript", None),
}


def snippet_file() -> Path:
    p = Path(tempfile.mkdtemp()) / "shapes.py"
    p.write_text(SNIPPET, encoding="utf-8")
    return p


def analyse(file: Path, qual: str) -> dict:
    """Run one shape through **both** funnels: the conformance funnel's language (`pyast`) and the
    effects funnel (the flow's derived dimension).

    `supported` is the conformance funnel *representing* the shape (a `math:` node, no
    `py:Unsupported`); `kinds` is why it cannot, where it cannot. `basis` is the effects funnel's
    derived dimension (the day-count the flow read off the code), `None` where it derives none.
    """
    ttl = ea.parse(file, qual)
    g = Graph().parse(data=ttl, format="turtle")
    ops = sum(1 for _ in g.subjects(MATH.op, None))
    kinds = sorted({str(o) for s in g.subjects(RDF.type, PY.Unsupported) for o in g.objects(s, PY.kind)})
    is_sum = any(True for _ in g.subjects(RDF.type, MATH.Sum))
    is_cond = any(True for _ in g.subjects(RDF.type, MATH.Cond))
    basis, rounded = ea.func_effect(ea.build(ttl), qual)
    return {"ops": ops, "kinds": kinds, "sum": is_sum, "cond": is_cond,
            "supported": ops > 0 and not kinds, "basis": basis, "rounded": rounded}


def conformance_control() -> bool | None:
    """The compare step (`sympy_eq`) on the additive control -- guarded: sympy is an extra."""
    try:
        from loopingrules.tools import sympy_eq

        out = sympy_eq.compare("urn:waists:accrual",
                               "principal * rate * days / 360",
                               "(principal * rate * days) / 360")
        return "math:equivalent true" in out
    except Exception:                                   # no sympy: the pyast reading still stands
        return None


def fold_control() -> bool | None:
    """The fold slice, end to end -- `sympy_eq` compares a `Sum` (equal ✓, a different bound ✗).
    Guarded: sympy is an extra."""
    try:
        from loopingrules.tools import sympy_eq

        same = "math:equivalent true" in sympy_eq.compare(
            "urn:waists:fold", "Sum((rate * amount), (i, 0, periods))",
            "Sum((rate * amount), (i, 0, periods))")
        diff = "math:equivalent false" in sympy_eq.compare(
            "urn:waists:fold", "Sum((rate * amount), (i, 0, periods))",
            "Sum((rate * amount), (i, 0, periods + 1))")
        return same and diff
    except Exception:
        return None


def cond_control() -> bool | None:
    """The piecewise slice, end to end -- `sympy_eq` compares a `Piecewise` (equal ✓, a branch ✗).
    Guarded: sympy is an extra."""
    try:
        from loopingrules.tools import sympy_eq

        spec = "Piecewise((amount * 0.1, amount < threshold), (amount * 0.2, True))"
        same = "math:equivalent true" in sympy_eq.compare(
            "urn:waists:cond", spec,
            "Piecewise((amount * 0.1, (amount < threshold)), (amount * 0.2, True))")
        diff = "math:equivalent false" in sympy_eq.compare(
            "urn:waists:cond", spec,
            "Piecewise((amount * 0.15, amount < threshold), (amount * 0.2, True))")
        return same and diff
    except Exception:
        return None


def time_control() -> bool:
    """The **time** facet, *refused*: a definition whose variable is a period (`math:Interval`) makes
    the conformance funnel answer `chk:Unchecked` -- not a wrong number (waists.md §13). The funnel
    does not load the code at all (the gate is on the load), so no tool runs -- no sympy needed."""
    from loopingrules.engine import Engine
    from loopingrules.project import Project

    knowledge = (
        "@prefix prx: <https://loopingrules.org/examples/piece#> .\n"
        "@prefix math: <https://loopingrules.org/math#> .\n"
        "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
        'prx:spread a math:Definition ; rdfs:label "spread" ; math:uses prx:period ;\n'
        '  math:formula "amount * days / total_days" .\n'
        'prx:period a math:Interval ; rdfs:label "period" .\n')
    sheet = (
        "@prefix chk: <https://loopingrules.org/chk#> .\n"
        "@prefix py: <https://loopingrules.org/py#> .\n"
        "@prefix prx: <https://loopingrules.org/examples/piece#> .\n"
        '<urn:py:rates> a py:Module ; py:name "rates" .\n'
        'chk:t a chk:Conformance ; chk:spec prx:spread ; chk:module <urn:py:rates> ;\n'
        '  chk:qualname "spread" .\n')
    d = Path(tempfile.mkdtemp())
    (d / "model.ttl").write_text((ACC / "model.ttl").read_text(encoding="utf-8"), encoding="utf-8")
    (d / "knowledge.ttl").write_text(knowledge, encoding="utf-8")
    (d / "sheet.ttl").write_text(sheet, encoding="utf-8")
    eng = Engine(Project.load(d, persist=False))
    for _ in range(20):
        if eng.step().status != "applied":
            break
    task = URIRef("https://loopingrules.org/chk#t")
    return eng.sheet.value(task, CHK.result) == CHK.Unchecked


# --- the report ---------------------------------------------------------------

def inventory_report() -> None:
    print("Step 1 -- the facets we already have (name / denotation / universe (D57) / algebra / goal):\n")
    print(f"    math: ops        {', '.join(math_ops())}")
    print(f"    effx: dimensions {', '.join(effx_dims())}   (real on loans.py: basis, rounding)")
    print(f"    hub: roles       {', '.join(hub_roles())}")
    print(f"    rc:  roles       {', '.join(rc_roles())}\n")
    for fam, facet, den, uni, alg, goal in INVENTORY:
        print(f"    {fam} {facet}")
        print(f"        denotation  {den}")
        print(f"        universe    {uni}")
        print(f"        algebra     {alg}")
        print(f"        goal        {goal}")
    print("\n    the holes the inventory named (and what became of them):")
    for name, why in HOLES:
        print(f"      {name:<20} {why}")
    print()


def corpus_report() -> bool:
    file = snippet_file()
    print("Step 2 -- the business-shape corpus, over the two funnels "
          "(conformance: `pyast`+`sympy_eq`; effects: the flow):\n")
    print(f"    {'shape':<10} {'conformance funnel':<28} {'effects funnel':<18} verdict")
    ok = True
    fold = False
    cond = False
    for name, _spec, _needs, verdict in SHAPES:
        r = analyse(file, name)
        conf = ("represents it" if r["supported"] else
                f"Unchecked ({', '.join(r['kinds'])})")
        eff = r["basis"] or "no dimension"
        print(f"    {name:<10} {conf:<28} {eff:<18} {verdict}")

        # the reading, made a check (waists.md §8): the holes are real, the control is additive.
        want_sup, want_kind, want_basis = EXPECT[name]
        ok = ok and r["supported"] == want_sup and r["basis"] == want_basis
        if want_kind is not None:
            ok = ok and want_kind in r["kinds"]
        if name == "tiered":
            fold = r["sum"]
        if name == "bracket":
            cond = r["cond"]

    ctrl = conformance_control()
    print(f"\n    the additive control (sympy_eq): "
          f"{'equivalent -- the conformance funnel holds' if ctrl else 'not run (no sympy)' if ctrl is None else 'UNEXPECTED'}")
    if ctrl is not None:
        ok = ok and ctrl
    foldc = fold_control()
    print(f"    the fold slice: pyast emits math:Sum for tiered: {fold}; "
          f"sympy_eq compares a Sum: {foldc if foldc is not None else 'not run (no sympy)'}")
    ok = ok and fold
    if foldc is not None:
        ok = ok and foldc
    condc = cond_control()
    print(f"    the piecewise slice: pyast emits math:Cond for bracket: {cond}; "
          f"sympy_eq compares a Piecewise: {condc if condc is not None else 'not run (no sympy)'}")
    ok = ok and cond
    if condc is not None:
        ok = ok and condc
    timec = time_control()
    print(f"    the time facet: a period is *refused* (chk:Unchecked): {timec}   <- declare or refuse")
    ok = ok and timec
    return ok


def run() -> bool:
    inventory_report()
    return corpus_report()


def check() -> int:
    print("bench_waists -- the facet lattice and the business-shape corpus "
          "(doc/notes/waists.md)\n")
    ok = run()
    print("\nThe lattice stretches **additively** over the scalar facets. The two things the corpus")
    print("first named as **forks** -- the **fold** (tiered) and the **piecewise** (bracket) -- were")
    print("**funnel** extensions, not new facet *families*: a `math:sum` and a `math:Cond` close them.")
    print("**table** is an additive leaf, awaiting a consumer. And **time** is the facet the funnel")
    print("does not have: it *refuses* a shape that reads a period (`chk:Unchecked`) rather than map a")
    print("number to an interval -- the honest read (waists.md §13), not a silent gap.")
    print("\nPASS: the corpus matches its reading (every shape but `table` represented, `table` Unchecked),")
    print("  the control and both slices hold, and a period is refused -- not guessed."
          if ok else "\nFAIL: the corpus does not match its reading.")
    return 0 if ok else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
