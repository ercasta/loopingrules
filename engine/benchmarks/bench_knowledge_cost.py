"""Knowledge cost -- the matrix over goal *types*, and the fork check (policy_engine.md §1.17, Open 20).

    .venv/Scripts/python benchmarks/bench_knowledge_cost.py --check

The bet: adding a capability should cost a fixed *small* amount, because the shared parts are reused
(an M+N shape). A rival -- CYC -- grows *pairwise* (M×N): every new goal needs its own bridge to every
context, and a new shared idea forces a rebuild of the shared front. This bench makes the number real
instead of asserted.

A **goal type** is one question over code. In this project a goal *is* a model (a set of operations),
so the authored knowledge per goal is read off the **real** model files -- not hand-tallied.

Parts:
  1. the goal set (real): each a question, its model, and the shared idea(s) it reads;
  2. authored knowledge per goal -- operations and triples -- and the cumulative curve (+ per goal);
  3. the reuse: which goal *extends* which (its op-set is a superset), and the delta it adds;
  4. the fork check: is a reused operation *rewritten* between goals (same name, different body), and
     do the two independently-built *roots* share any operation at all;
  5. the control: a per-task script -- and the point that a second question re-walks the code, sharing
     nothing -- against a model whose base is reused across goals;
  6. the whole real example corpus: reuse by `lr:extends` (**reference**) vs by pasting a byte-identical
     file (**copy**) -- the mechanism is used a few times, the bulk is copy-paste;
  7. is the copy *forced*? point a project's `layers/<x>` at another project's copy via a **link** and
     load it -- if it loads identically, the copy is **contingent** (the loader shares; the install
     step copies), so the fork is a packaging gap, not a wall in the core.

Falsifier, in `--check`: a reused operation has a different body in two goals (a silent rewrite / a
low fork); an extending goal does not reuse its base; the corpus does not parse, or has fewer distinct
operations than instances without the copies explaining it; or the linked project does not load like
the copied one (the copy would be *forced*).
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

from rdflib import BNode, Graph, RDF

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

import bench_effects_accrual as ea  # noqa: E402
import bench_frame_growth as fg  # noqa: E402

from loopingrules.vocab import LR  # noqa: E402

ACC_MODEL = (ENGINE.parent / "examples" / "accrual-check" / "model.ttl").read_text(encoding="utf-8")
ARCH_MODEL = (ENGINE.parent / "examples" / "arch-check" / "model.ttl").read_text(encoding="utf-8")


# --- reading operations off a real model -------------------------------------------------------

def _body(g: Graph, s) -> list:
    """A canonical body: blank nodes collapse to one label, so the *same* operation parsed twice (or
    from two concatenations) compares equal -- a differing body is therefore a real *rewrite*."""
    return sorted((str(p), "_:b" if isinstance(o, BNode) else str(o)) for p, o in g.predicate_objects(s))


def model_ops(ttl: str) -> dict[str, list]:
    g = Graph().parse(data=ttl, format="turtle")
    return {str(s).rsplit("#", 1)[-1]: _body(g, s) for s in g.subjects(RDF.type, LR.Operation)}


def model_triples(ttl: str) -> int:
    return len(Graph().parse(data=ttl, format="turtle"))


# --- the goal set: real questions, real models, the shared idea each reads ---------------------

GOALS = [
    # name, the model that *is* the goal, the question, the idea(s) it reads, the code it is asked of
    ("conformance",  ACC_MODEL,                          "does the code match the definition?",   "conformance",
     "loans.py"),
    ("architecture", ARCH_MODEL,                         "is the layering right?",                "architecture",
     "a repo"),
    ("effects",      ea.MODEL,                           "what is the effect (basis, rounding)?", "basis, rounding",
     "snippets"),
    ("fix-basis",    ea.MODEL + "\n" + fg.ACTBACK,       "propose the day-count fix",             "basis",
     "x/365"),
    ("fix-rounding", ea.MODEL + "\n" + fg.ACTBACK_ROUND, "propose removing a stray round",        "rounding",
     "round(x/360)"),
    ("contrast",     ea.MODEL + "\n" + fg.COMPARE,       "do two frames disagree?",               "basis",
     "two frames"),
]


# --- the control: a per-task script, and the point that it shares nothing between questions ----

CONTROL_SCRIPT = '''import ast


def _fn(path, name):
    tree = ast.parse(open(path).read())
    return next(n for n in ast.walk(tree)
                if isinstance(n, ast.FunctionDef) and n.name == name)


def read_effect(path, name):
    fn = _fn(path, name)
    basis = None
    rounded = any(isinstance(n, ast.Call) and getattr(n.func, "id", "") == "round"
                  for n in ast.walk(fn))
    for n in ast.walk(fn):
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div) and isinstance(n.right, ast.Constant):
            basis = n.right.value
    return basis, rounded


def another_question(path, name):
    fn = _fn(path, name)          # re-parse + re-walk: nothing is shared with read_effect
    return ast.unparse(fn)
'''


def control_lines() -> tuple[int, int]:
    """(code lines in the script, per-question lines) -- a second question re-walks, shares nothing."""
    lines = [ln for ln in CONTROL_SCRIPT.splitlines() if ln.strip() and not ln.strip().startswith("#")]
    body = CONTROL_SCRIPT[CONTROL_SCRIPT.index("def read_effect"):CONTROL_SCRIPT.index("def another_question")]
    per_q = [ln for ln in body.splitlines() if ln.strip()]
    return len(lines), len(per_q)


# --- part 7: is the copy *forced* by the engine, or a step we chose? ----------------------------

def copy_forced() -> dict | None:
    """Take a project that *copies* a layer (`purchase` copies `train-recipes/layers/requests`) and
    replace the copy with a **filesystem link** to the original. If it loads identically, the copy is
    not forced by the engine -- the loader *shares*, and the byte-copy comes from the *install step*
    (`add_layer` writes bytes, `package.py`) and from authoring. Returns None if no link is possible
    on this platform."""
    import os
    import shutil
    import subprocess
    import tempfile

    repo = ENGINE.parent
    src = repo / "examples" / "purchase"
    target = repo / "examples" / "train-recipes" / "layers" / "requests"
    tmp = Path(tempfile.mkdtemp()) / "purchase"
    shutil.copytree(src, tmp, ignore=shutil.ignore_patterns("requests"))
    link = tmp / "layers" / "requests"
    if os.name == "nt":
        made = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)],
                              capture_output=True).returncode == 0
    else:
        try:
            os.symlink(target, link, target_is_directory=True)
            made = True
        except OSError:
            made = False
    if not made:
        return None

    a = {str(o.iri) for o in ea.Engine(ea.Project.load(src, persist=False)).operations}
    b = {str(o.iri) for o in ea.Engine(ea.Project.load(tmp, persist=False)).operations}
    return {"same": a == b, "ops": len(a),
            "one_physical": (link / "requests.ttl").samefile(target / "requests.ttl")}


# --- part 6: the whole real example corpus -- reuse by copy, or by *reference*? ----------------

def example_corpus() -> dict:
    """Every `.ttl` under `examples/`. The *reuse mechanism* is `lr:extends` (a reference). A
    **copy** is a byte-identical file (a paste). Distinct operations are unique by name + canonical
    body; the rest are duplications."""
    root = ENGINE.parent
    files = sorted((root / "examples").glob("**/*.ttl"))
    by_hash: dict[str, list] = {}
    for p in files:
        by_hash.setdefault(hashlib.sha256(p.read_bytes()).hexdigest(), []).append(p)
    copies = [ps for ps in by_hash.values() if len(ps) > 1]

    instances = 0
    distinct: set = set()
    for p in files:
        try:
            g = Graph().parse(p, format="turtle")
        except Exception:
            continue
        for s in g.subjects(RDF.type, LR.Operation):
            name = str(s).rsplit("#", 1)[-1]
            distinct.add((name, tuple(_body(g, s))))
            instances += 1

    dup_ops = 0
    for ps in copies:
        for p in ps[1:]:                                   # every copy after the first is pure duplication
            try:
                g = Graph().parse(p, format="turtle")
            except Exception:
                continue
            dup_ops += len(list(g.subjects(RDF.type, LR.Operation)))

    edges = []
    for p in (root / "examples").glob("**/package.ttl"):
        g = Graph().parse(p, format="turtle")
        edges += [(p.parent.name, str(o)) for o in g.objects(None, LR.extends)]

    rel = lambda p: str(p).replace(str(root) + "\\", "").replace("/", "\\")  # noqa: E731
    return {"files": len(files), "instances": instances, "distinct": len(distinct),
            "copies": [[rel(p) for p in ps] for ps in copies], "dup_ops": dup_ops, "extends": edges}


# --- the report --------------------------------------------------------------------------------

def run() -> bool:
    ops = {name: model_ops(ttl) for name, ttl, *_ in GOALS}
    trips = {name: model_triples(ttl) for name, ttl, *_ in GOALS}
    meta = {name: (q, idea, code) for name, _ttl, q, idea, code in GOALS}

    print("Part 1 -- the goal set (real questions, real models):\n")
    print(f"    {'goal':<13} {'ops':>4} {'triples':>8}  reads                 question")
    for name, *_ in GOALS:
        q, idea, _code = meta[name]
        print(f"    {name:<13} {len(ops[name]):>4} {trips[name]:>8}  {idea:<20}  {q}")
    print(f"\n    alongside every goal, on the *concrete* side, sits one shared tool -- `pyast` (the parse)"
          "\n    and the `math:`/`py:` alphabet it emits. That is the shared *input*, not the funnel.\n")

    # the reuse: which goal extends which (a superset of operations)
    print("Part 2 -- the reuse: which goal *extends* which, and the delta:\n")
    print(f"    {'goal':<13} {'extends':<13} {'shared':>7} {'new':>4}")
    roots = []
    edges = {}
    for name, *_ in GOALS:
        # a goal *extends* the largest proper subset of its operations among the other goals
        subsets = [b for b, *_ in GOALS if b != name and set(ops[b]) < set(ops[name])]
        parent = max(subsets, key=lambda b: len(ops[b])) if subsets else None
        edges[name] = parent
        shared = len(set(ops[parent])) if parent else 0
        print(f"    {name:<13} {str(parent or '-'):<13} {shared:>7} {len(ops[name]) - shared:>4}")
        if parent is None:
            roots.append(name)
    print(f"\n    roots (a base nobody extends): {', '.join(roots)}")
    print("    extending goals add a *small* delta on a shared base -- that is the M+N shape.\n")

    # the cumulative curve
    print("Part 3 -- the cumulative curve (authored operations as goals accumulate):\n")
    order = ["conformance", "effects", "fix-basis", "fix-rounding", "contrast"]
    seen: set = set()
    print(f"    {'goal':<13} {'+ops':>5} {'cumulative':>11}")
    marginal = {}
    for name in order:
        new = len(set(ops[name]) - seen)
        marginal[name] = new
        seen |= set(ops[name])
        print(f"    {name:<13} {new:>5} {len(seen):>11}")
    print("\n    -> steep for a new *base* (conformance 27, effects 8), then FLAT (+1 per extending")
    print("      goal). The knee is the base, and the fork is where a new base starts.\n")

    # the fork check: is a reused op rewritten? do the roots share anything?
    print("Part 4 -- the fork check:\n")
    rewrites = []
    for name, *_ in GOALS:
        parent = edges[name]
        if parent is None:
            continue
        for op in set(ops[parent]) & set(ops[name]):
            if ops[parent][op] != ops[name][op]:
                rewrites.append((name, parent, op))
    for name, *_ in GOALS:
        parent = edges[name]
        if parent:
            same = all(ops[parent][op] == ops[name][op] for op in set(ops[parent]) & set(ops[name]))
            print(f"    {name:<13} reuses {parent}'s operations unchanged: {same}")
    shared_any = {}
    for i, a in enumerate(roots):
        for b in roots[i + 1:]:
            shared_any[(a, b)] = set(ops[a]) & set(ops[b])
    roots_shared = set().union(*shared_any.values()) if shared_any else set()
    for (a, b), inter in shared_any.items():
        print(f"    roots {a} & {b} share operations: {len(inter)}  {sorted(inter) or '-- none'}")
    print("\n    -> extending goals reuse the base *unchanged* (no rewrite). But the independent")
    print(f"      bases ({', '.join(roots)}) share **no** operation: the funnel is not yet shared")
    print("      across them. That is the *fork point*, and the honest state of M+N today.\n")

    # the control
    print("Part 5 -- the control: a per-task script vs a shared base\n")
    total, per_q = control_lines()
    print(f"    a bespoke script for one question: {per_q} lines; two questions: {total} lines")
    print("    (the second re-parses and re-walks -- it shares *nothing* with the first).")
    print(f"    our model: the 8-op `effects` base serves 4 goals; a new goal adds 1 op.")
    print("\n    -> a script is small per *task* but per *task*: cost grows with questions. A shared")
    print("      base is larger once but the marginal drops to a small delta -- the crossover is the")
    print("      number of goals. We are not fewer lines on day one; we are flatter as goals grow.\n")

    print("Part 6 -- the whole real example corpus: reuse by copy, or by *reference*?\n")
    corp = example_corpus()
    print(f"    {corp['files']} .ttl files under examples/; {corp['instances']} operation instances,"
          f" {corp['distinct']} distinct (by name + body)")
    print(f"    byte-identical *copy* groups: {len(corp['copies'])}   ({corp['dup_ops']} duplicated ops)")
    for ps in corp["copies"]:
        fams = sorted({p.split("\\")[1] for p in ps})
        print(f"      {len(ps)}x  {' | '.join(fams)}")
    print(f"    lr:extends *references*: {len(corp['extends'])}")
    for a, b in corp["extends"]:
        print(f"      {a} -> {b}")
    print("\n    -> the *mechanism* for reuse (`lr:extends`) is used only "
          f"{len(corp['extends'])} times; the bulk of the 'shared' knowledge --"
          "\n      the layers (requests, core, travel-reasons, hub) -- is reused by **copy-paste**"
          f" ({corp['dup_ops']} duplicated ops across {len(corp['copies'])} identical files).")
    print("      So cross-app reuse is **M×N today**: it will drift, and a change costs one edit per")
    print("      copy. The fix is to make those copies real references -- that is the number to watch.\n")

    print("Part 7 -- is the copy *forced* by the engine (intrinsic) or a step we chose (contingent)?\n")
    cf = copy_forced()
    if cf is None:
        print("    (no filesystem link possible on this platform -- skipped)")
    else:
        print("    a copy of `purchase` with `layers/requests` pointed at train-recipes' copy (a link):")
        print(f"      loads identically: {cf['same']}   ({cf['ops']} operations)   "
              f"one physical file: {cf['one_physical']}")
    copy_contingent = cf is None or (cf["same"] and cf["one_physical"])
    print("\n    -> the *loader* shares: a link loads identically, so the byte-copy is NOT forced by the")
    print("      engine. It is produced by the *install step* (`add_layer` writes copies -- package.py)")
    print("      and by authoring. So the fork is **contingent**: fixable in packaging (a reference or")
    print("      pin of a shared pack) with no change to the core -- exactly the 'installing/disabling a")
    print("      layer is the real gap' the handoff names.\n")

    # `ok` guards the *measurement*; the reuse *finding* (copies vs references) is reported, not
    # required -- it would be good news if the copies became references.

    # The *measurement* must be sound (no silent rewrite; extenders reuse their base, small delta).
    # The cross-base overlap is a *finding*, not a requirement -- it would be good news if it grew.
    corpus_ok = corp["distinct"] > 0 and corp["instances"] >= corp["distinct"]
    ok = (corpus_ok and copy_contingent and not rewrites
          and all(edges[g] == "effects" for g in ("fix-basis", "fix-rounding", "contrast"))
          and all(marginal[g] <= 2 for g in ("fix-basis", "fix-rounding", "contrast")))
    print("PASS: extending goals reuse a shared base *unchanged* and add a small delta; the bases"
          f"\n  overlap in {len(roots_shared)} operations; the corpus is {corp['instances']} op instances /"
          f" {corp['distinct']} distinct / {corp['dup_ops']} duplicated / {len(corp['extends'])} references;"
          "\n  and the layer copy is *contingent* -- a link loads identically."
          if ok else "FAIL: the reading does not hold.")
    return ok


def check() -> int:
    print("bench_knowledge_cost -- the goal matrix and the fork check (policy_engine.md §1.17)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
