"""bench_shape_language -- a "translation language" (a small shape-edit algebra), and the shape wall
checked by a closure + a sample application (doc/notes/interpretations.md, shape_surface.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_shape_language.py --check

The point. "Edit distance" only *means* something given a **fixed alphabet** of edits, each with a
cost and a fidelity -- otherwise "one edit" could be "rewrite the whole shape" and the distance is
vacuous. That alphabet is a **waist**: a shape-transformation algebra. This probe instantiates two of
its kinds --

    swap       rename a predicate                     cost 0   exact     (the subPropertyOf hint)
    collapse   move a value up a link (drop a node)   cost 1   lossy
    interpose  introduce a node (reify)               cost 1   invented  (collapse's inverse)

-- on the canonical **shape wall**: `hub:overBudget`, a rule that needs `budget` and `spend` on the
**same node**. `architect` carries both on one node (0 edits); `purchase` carries the spend on the
chosen quote (1 collapse). A **closure over the declarations** finds the path and its total cost (the
edit distance) -- and the **engine**, on a sample graph, confirms the rule fires. No composite
translation is ever computed: the answer is a **path of declared pieces**, applied and dropped.

Two controls, the falsifiers:

  * **unreachable** -- no declared edit reaches it: the closure says *no*, and the engine honestly
    stalls. Closures find only what is *declared*.
  * **arrangement trap** -- the *predicates* are reachable, but the value sits on the wrong node: the
    closure (predicate-level) says *yes*, the sample application says *no*. That is exactly why the
    closure is paired with "apply it to a sample graph".

Read it with doc/notes/shape_surface.md §5 ("an adapter is a shape ... checkable, hence a lint"),
doc/notes/hubs.md §5 (the shape wall), doc/notes/translations.md §9 (the compile), and
doc/notes/rule_ir.md §3 (why each edit must be F0--F2 to compose).
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Literal, Namespace

from loopingrules.engine import Engine
from loopingrules.project import Project

HUB = Namespace("urn:shape:hub:")
AR = Namespace("urn:shape:ar:")
BUY = Namespace("urn:shape:buy:")
CTL = Namespace("urn:shape:ctl:")
TRAP = Namespace("urn:shape:trap:")

# --- the translation language: the edit kinds, each with a cost and a fidelity ------------------
KINDS = [
    ("swap", 0, "exact"),      # rename a predicate -- the subPropertyOf hint (lossless, always on)
    ("collapse", 1, "lossy"),  # move a value up a link -- drop a node (purchase's spend)
    ("interpose", 1, "invented"),  # introduce a node (reify) -- collapse's inverse
]
COST = {kind: cost for kind, cost, _ in KINDS}

# --- instances: a swap is a declared hint (rdfs:subPropertyOf, lossless, always on) -------------
SWAPS = [
    (AR.budget, HUB.budget), (AR.totalCost, HUB.spend),
    (BUY.budget, HUB.budget),
    (CTL.budget, HUB.budget),
    (TRAP.budget, HUB.budget), (TRAP.amount, HUB.spend),
]

# --- instances: a collapse is a declared translation (lossy, cost 1) ---------------------------
COLLAPSES = [{
    "iri": BUY.purchaseSpend,
    "label": "the chosen quote's total is the request's spend",
    "inputs": {BUY.chosen, BUY.total},
    "output": HUB.spend,
    "query": "CONSTRUCT { ?r hub:spend ?v } WHERE { ?r buy:chosen ?q . ?q buy:total ?v }",
}]

TARGET = {HUB.budget, HUB.spend}   # the canonical shape the rule reads

PACKAGE = """
@prefix lr:      <https://loopingrules.org/ns#> .
@prefix dcterms: <http://purl.org/dc/terms/> .
<urn:lr:package:probe> a lr:Package ; dcterms:title "probe" ; lr:version "0.1.0" .
"""

PREFIXES = (
    "@prefix lr:   <https://loopingrules.org/ns#> . "
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
    "@prefix hub:  <urn:shape:hub:> . @prefix ar: <urn:shape:ar:> . "
    "@prefix buy:  <urn:shape:buy:> . @prefix ctl: <urn:shape:ctl:> . "
    "@prefix trap: <urn:shape:trap:> .\n")

# The rule: the canonical shape -- budget and spend on the same node, spend > budget.
JUDGE = ('hub:judgeOverBudget a lr:Judge ; rdfs:label "over budget" ;\n'
         '  lr:query "CONSTRUCT { ?t hub:overBudget true } WHERE { '
         '?t hub:budget ?b . ?t hub:spend ?s . FILTER(?s > ?b) }" .')


def _model() -> str:
    """The declared model: the rule, the swap hints, and the collapse instances."""
    lines = [PREFIXES, JUDGE]
    for sub, sup in SWAPS:
        lines.append(f"<{sub}> rdfs:subPropertyOf <{sup}> .")
    for c in COLLAPSES:
        lines.append(f'<{c["iri"]}> a lr:Translation ; rdfs:label "{c["label"]}" ; '
                     f'lr:query "{c["query"]}" .')
    lines.append("lr:translations lr:depth 3 .")
    return "\n".join(lines) + "\n"


def _project(root: Path, model: str, sheet: str) -> Project:
    root.mkdir(parents=True, exist_ok=True)
    (root / "package.ttl").write_text(PACKAGE, encoding="utf-8")
    (root / "model.ttl").write_text(model, encoding="utf-8")
    (root / "sheet.ttl").write_text(PREFIXES + sheet, encoding="utf-8")
    return Project.load(root, persist=False)


def _preds(sheet: str) -> set:
    g = Graph()
    g.parse(data=PREFIXES + sheet, format="turtle")
    return {p for _, p, _ in g}


def closure(preds: set, target: set):
    """The *declaration* check: from a domain's predicates, can we reach the rule's shape using the
    declared edits? A monotone fixpoint over predicate keys -- cheap, no sheet, no run. Returns
    (the path, the total cost -- the edit distance) when the target is reached, else (None, None).

    Coarse by construction: it keys on *predicates*, not on which node carries them -- so a
    predicate can be "reachable" while the *arrangement* is wrong (the trap). That is why it is
    paired with the sample application, not trusted alone."""
    have, used = set(preds), []
    progress = True
    while progress:
        progress = False
        for sub, sup in SWAPS:                       # cost 0
            if sub in have and sup not in have:
                have.add(sup)
                used.append(("swap", sub, sup))
                progress = True
        for c in COLLAPSES:                          # cost 1
            if c["inputs"] <= have and c["output"] not in have:
                have.add(c["output"])
                used.append(("collapse", c["iri"], None))
                progress = True
    if target <= have:
        return used, sum(COST[k] for k, *_ in used)
    return None, None


def _path(used) -> str:
    if not used:
        return "--"
    return " + ".join(f"{k}:{str(a).rsplit(':', 1)[-1]}" for k, a, _ in used)


# name, sheet, a one-line note
DOMAINS = [
    ("architect", "ar:Design ar:budget 100 ; ar:totalCost 130 .",
     "budget and spend on one node -- the shape already fits"),
    ("purchase", "buy:Request buy:budget 100 ; buy:chosen buy:q1 . buy:q1 buy:total 130 .",
     "spend on the chosen quote -- one collapse"),
    ("unreachable", "ctl:Thing ctl:budget 100 ; ctl:amount 130 .",
     "no declared edit reaches it -- the honest refusal"),
    ("trap", "trap:Thing trap:budget 100 ; trap:owner trap:Owner . trap:Owner trap:amount 130 .",
     "the predicates are reachable, the arrangement is not"),
]


def run() -> bool:
    ok = True
    print("Part 0 -- the translation language (a small shape-edit algebra)\n")
    for kind, cost, fid in KINDS:
        print(f"    {kind:<10} cost {cost}  fidelity {fid}")
    print(f"    the language is fixed ({len(KINDS)} kinds); a domain adds *instances*, not kinds")
    print(f"    instances on this wall: {len(SWAPS)} swaps + {len(COLLAPSES)} collapse(s)\n")

    print("Part 1 -- the shape wall: does each domain's shape reach the rule's shape?\n")
    print(f"    {'domain':<12} {'closure (declarations)':<40} {'engine (sample graph)':<22} verdict")
    results = {}
    with tempfile.TemporaryDirectory() as d:
        model = _model()
        for name, sheet, _note in DOMAINS:
            eng = Engine(_project(Path(d) / name, model, sheet))
            before = set(eng.sheet)
            path, cost = closure(_preds(sheet), TARGET)
            goal = lambda v: any(True for _ in v.triples((None, HUB.overBudget, None)))  # noqa: E731
            found = eng.search(goal, max_depth=4)
            steps = len(found.steps) if found else None
            unchanged = set(eng.sheet) == before
            no_composite = len(eng.translations) == len(COLLAPSES)
            cstr = _path(path) if path is not None else "-- (no path)"
            estr = f"{steps} reading(s)" if found else "-- (stall)"
            verdict = f"fires (cost {cost})" if found else "refuse (honest stall)"
            print(f"    {name:<12} {cstr:<40} {estr:<22} {verdict}")
            results[name] = {"closure": path, "cost": cost, "found": found, "steps": steps,
                             "unchanged": unchanged, "no_composite": no_composite}

    arch, pur = results["architect"], results["purchase"]
    unr, trap = results["unreachable"], results["trap"]

    print("\n    architect: 0 edits -- the swap hints alone put budget and spend on one node")
    print("    purchase:  1 collapse -- the declared translation moves the quote's total up to the")
    print("               request; the closure finds it, and the engine confirms it fires\n")

    print("Part 2 -- the sample application (the composite is never built)\n")
    print("    in every case the sheet is byte-for-byte unchanged and no new translation exists:")
    print(f"    sheet unchanged: {all(r['unchanged'] for r in results.values())}; "
          f"translations still {len(COLLAPSES)} (the declared collapse) -- the answer is a *path* of")
    print("    declared pieces, applied and dropped, never a synthesized 'resulting transformation'\n")

    print("Part 3 -- the falsifiers\n")
    print(f"    unreachable: closure {_path(unr['closure']) if unr['closure'] is not None else '-- (no path)'}"
          f"  ->  engine {'-- (stall)' if not unr['found'] else 'FIRES (wrong!)'}")
    print("      a closure finds only *declared* edits; there is none, so the honest outcome is a stall")
    print(f"    trap:        closure {_path(trap['closure'])} (cost {trap['cost']})  ->  "
          f"engine {'-- (stall)' if not trap['found'] else 'FIRES (wrong!)'}")
    print("      the *predicates* are reachable, but the value landed on the wrong node -- the coarse")
    print("      closure is fooled, the sample application is not. That is why the closure is paired\n"
          "      with 'apply it to a sample graph': it checks the arrangement the keys do not\n")

    print("Part 4 -- the ledger\n")
    print(f"    language (kinds): {len(KINDS)}   instances (this wall): {len(SWAPS) + len(COLLAPSES)}"
          f"   domains: {len(DOMAINS)}")
    print("    a *bespoke* full translation per domain would be %d; here each domain is a sequence of"
          % len(DOMAINS))
    print("    shared kinds -- a new domain adds instances, a new kind serves every domain\n")

    ok = ok and arch["found"] is not None and arch["steps"] == 0
    ok = ok and pur["found"] is not None and pur["steps"] == 1 and pur["cost"] == 1
    ok = ok and unr["closure"] is None and unr["found"] is None
    ok = ok and trap["closure"] is not None and trap["found"] is None   # the closure is fooled
    ok = ok and all(r["unchanged"] and r["no_composite"] for r in results.values())

    print("PASS: a small fixed edit alphabet; the closure finds the adaptation from the declarations,"
          if ok else "FAIL: an expected firing, refusal or unchanged sheet did not hold.")
    print("  the engine confirms it on a sample graph, no composite translation is built, and the two")
    print("  controls (unreachable, arrangement trap) do exactly what they should.")
    return ok


def check() -> int:
    print("bench_shape_language -- a shape-edit language, and the wall by closure + sample "
          "(doc/notes/shape_surface.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
