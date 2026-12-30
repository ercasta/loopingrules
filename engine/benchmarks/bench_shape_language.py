"""bench_shape_language -- a "translation language" (a small shape-edit algebra) on ONE vocabulary,
the shape wall checked by a closure + a sample application (doc/notes/shape_surface.md,
doc/notes/interpretations.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_shape_language.py --check

Two ideas, together.

1. **One vocabulary.** Every concept -- a class-like thing and a token/predicate alike -- is a single
   node kind, `a vocab:Vocabulary`; there is no "class vocabulary" beside a "token vocabulary", and
   *usage is position*, not kind. One relation refines them: `vocab:refines`. The compile below turns
   each edge into entailment judges: the **type side** fires where the node is used as a type
   (`?x a Y` from `?x a X`), the **property side** where it is used as a predicate (`?x Y ?y` from
   `?x X ?y`). The entailment is thus **position-determined**, and because each judge is
   *constant-predicate*, every read set stays bounded -- no `ALL` (D57). Emitting both sides needs no
   usage scan; whichever side the position does not use is inert.

2. **A translation language.** "Edit distance" only *means* something given a **fixed alphabet** of
   edits, each with a cost and a fidelity -- a waist. Two of its kinds are instantiated on the
   canonical **shape wall** (`hub:overBudget`, which needs `budget` and `spend` on the same node):

       swap       refine a vocabulary node (the vocab:refines hint)   cost 0   exact
       collapse   move a value up a link (drop a node)                cost 1   lossy
       interpose  introduce a node (reify)                            cost 1   invented

   `architect` fits with swaps alone (0 edits); `purchase` needs one `collapse`. A **closure over the
   declarations** finds the path and its cost; the **engine**, on a sample graph, confirms the rule
   fires. No composite translation is built: the answer is a *path* of declared pieces, applied and
   dropped.

   The distance is **what we found**, not a proven minimum -- a cheap, deterministic fixpoint whose
   cost is an upper bound, validated by the sample. Two controls: an **unreachable** domain refuses;
   an **arrangement trap** (the predicates are reachable, the value is on the wrong node) fools the
   coarse closure but not the sample -- which is why the closure is paired with "apply it to a sample
   graph".

Read it with doc/notes/shape_surface.md §5, doc/notes/hubs.md §5, doc/notes/waists.md §3 (the
facet/feature/port/signature unification) and §14, and doc/notes/readsets.md (D57).
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF

from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.readsets import ALL, reads

VOCAB = Namespace("urn:vocab:")
HUB = Namespace("urn:shape:hub:")
AR = Namespace("urn:shape:ar:")
BUY = Namespace("urn:shape:buy:")
CTL = Namespace("urn:shape:ctl:")
TRAP = Namespace("urn:shape:trap:")
EX = Namespace("urn:shape:ex:")

PACKAGE = """
@prefix lr:      <https://loopingrules.org/ns#> .
@prefix dcterms: <http://purl.org/dc/terms/> .
<urn:lr:package:probe> a lr:Package ; dcterms:title "probe" ; lr:version "0.1.0" .
"""

PREFIXES = (
    "@prefix lr:    <https://loopingrules.org/ns#> . "
    "@prefix rdfs:  <http://www.w3.org/2000/01/rdf-schema#> . "
    "@prefix vocab: <urn:vocab:> . @prefix hub: <urn:shape:hub:> . "
    "@prefix ar:    <urn:shape:ar:> . @prefix buy: <urn:shape:buy:> . "
    "@prefix ctl:   <urn:shape:ctl:> . @prefix trap: <urn:shape:trap:> . "
    "@prefix ex:    <urn:shape:ex:> .\n")

# --- the translation language: the edit kinds, each with a cost and a fidelity ------------------
KINDS = [("swap", 0, "exact"), ("collapse", 1, "lossy"), ("interpose", 1, "invented")]
COST = {kind: cost for kind, cost, _ in KINDS}

# --- the one vocabulary: every concept is a vocab:Vocabulary; one relation refines them ----------
# the refinement edges (instances of `swap`): the domain's words refine the pack's
REFINES = [
    (AR.Design, HUB.Thing), (AR.budget, HUB.budget), (AR.totalCost, HUB.spend),
    (BUY.Request, HUB.Thing), (BUY.budget, HUB.budget),
    (CTL.Thing, HUB.Thing), (CTL.budget, HUB.budget),
    (TRAP.Thing, HUB.Thing), (TRAP.budget, HUB.budget), (TRAP.amount, HUB.spend),
]

# the edit (a collapse) instances: move a value up a link
COLLAPSES = [{
    "iri": BUY.purchaseSpend,
    "label": "the chosen quote's total is the request's spend",
    "inputs": {BUY.chosen, BUY.total},
    "output": HUB.spend,
    "query": "CONSTRUCT { ?r hub:spend ?v } WHERE { ?r buy:chosen ?q . ?q buy:total ?v }",
}]

TARGET = {HUB.Thing, HUB.budget, HUB.spend}   # the canonical shape the rule reads

# the model bodies: the vocabulary, the one relation, the rule, the edit
_CONCEPTS = [AR.Design, AR.budget, AR.totalCost, BUY.Request, BUY.budget, BUY.chosen, BUY.total,
             CTL.Thing, CTL.budget, CTL.amount, TRAP.Thing, TRAP.budget, TRAP.owner, TRAP.amount,
             HUB.Thing, HUB.budget, HUB.spend]

RULE = ('hub:judgeOverBudget a lr:Judge ; rdfs:label "over budget" ;\n'
        '  lr:query "CONSTRUCT { ?t hub:overBudget true } WHERE { '
        '?t a hub:Thing . ?t hub:budget ?b . ?t hub:spend ?s . FILTER(?s > ?b) }" .')


def _entailment_judges() -> list:
    """Compile `vocab:refines` -> one judge per side. The entailment is **position-determined**:
    the type side fires where the node is used as a type, the property side where it is used as a
    predicate -- the other is inert. Emitting both needs no usage scan, and every judge is
    constant-predicate, so every read set is bounded (no ALL, D57)."""
    out = []
    n = 0
    for sub, sup in REFINES:
        n += 1
        out.append((f"urn:vocab:refines:{n}", f"CONSTRUCT {{ ?x a <{sup}> }} WHERE {{ ?x a <{sub}> }}"))
        n += 1
        out.append((f"urn:vocab:refines:{n}", f"CONSTRUCT {{ ?x <{sup}> ?y }} WHERE {{ ?x <{sub}> ?y }}"))
    return out


def _model() -> str:
    lines = [PREFIXES]
    lines += [f"<{c}> a vocab:Vocabulary ." for c in _CONCEPTS]
    lines += [f"<{sub}> vocab:refines <{sup}> ." for sub, sup in REFINES]
    lines += [f'<{iri}> a lr:Judge ; lr:query "{q}" .' for iri, q in _entailment_judges()]
    lines.append(RULE)
    for c in COLLAPSES:
        lines.append(f'<{c["iri"]}> a lr:Translation ; rdfs:label "{c["label"]}" ; lr:query "{c["query"]}" .')
    lines.append("lr:translations lr:depth 3 .")
    return "\n".join(lines) + "\n"


def _project(root: Path, model: str, sheet: str) -> Project:
    root.mkdir(parents=True, exist_ok=True)
    (root / "package.ttl").write_text(PACKAGE, encoding="utf-8")
    (root / "model.ttl").write_text(model, encoding="utf-8")
    (root / "sheet.ttl").write_text(PREFIXES + sheet, encoding="utf-8")
    return Project.load(root, persist=False)


def _concepts(sheet: str) -> set:
    """The vocabulary nodes a domain *uses* -- its type(s) and its predicates (usage, not kind)."""
    g = Graph()
    g.parse(data=PREFIXES + sheet, format="turtle")
    types = {o for _, _, o in g.triples((None, RDF.type, None))}
    preds = {p for _, p, _ in g}
    return (types | preds) - {RDF.type, VOCAB.Vocabulary}


def closure(have: set, target: set):
    """The *declaration* check: from a domain's vocabulary, can we reach the rule's shape using the
    declared refinements (cost 0) and collapses (cost 1)? A monotone, deterministic fixpoint -- cheap,
    no sheet, no run. Returns (the path, the total cost) when the target is reached, else (None, None).

    The cost is **what we found**, not a proven minimum -- an upper bound, validated by the sample.
    Coarse by construction: it keys on *nodes*, not on which carries them, so a node can be
    "reachable" while the *arrangement* is wrong (the trap)."""
    have, used = set(have), []
    progress = True
    while progress:
        progress = False
        for sub, sup in REFINES:
            if sub in have and sup not in have:
                have.add(sup)
                used.append(("swap", sub, sup))
                progress = True
        for c in COLLAPSES:
            if c["inputs"] <= have and c["output"] not in have:
                have.add(c["output"])
                used.append(("collapse", c["iri"], None))
                progress = True
    if target <= have:
        return used, sum(COST[k] for k, *_ in used)
    return None, None


def _path(used) -> str:
    return " + ".join(f"{k}:{str(a).rsplit(':', 1)[-1]}" for k, a, _ in used) if used else "--"


DOMAINS = [
    ("architect", "ex:a a ar:Design ; ar:budget 100 ; ar:totalCost 130 .",
     "budget and spend on one node -- swaps alone"),
    ("purchase", "ex:r a buy:Request ; buy:budget 100 ; buy:chosen ex:q1 . ex:q1 buy:total 130 .",
     "spend on the chosen quote -- one collapse"),
    ("unreachable", "ex:c a ctl:Thing ; ctl:budget 100 ; ctl:amount 130 .",
     "no declared edit reaches it -- the honest refusal"),
    ("trap", "ex:t a trap:Thing ; trap:budget 100 ; trap:owner ex:o . ex:o trap:amount 130 .",
     "the nodes are reachable, the arrangement is not"),
]


def _readset(q: str) -> str:
    parts = []
    for k in sorted(reads(q), key=str):
        if isinstance(k, tuple):
            parts.append(f"type:{str(k[1]).rsplit(':', 1)[-1]}")
        else:
            parts.append(str(k).rsplit(":", 1)[-1])
    return "{" + ", ".join(parts) + "}"


def run() -> bool:
    ok = True
    judges = _entailment_judges()

    print("Part 0 -- one vocabulary: a single node kind, a single relation\n")
    print("    every concept is  a vocab:Vocabulary  --  a class-like node and a token alike:")
    print("      ar:Design a vocab:Vocabulary .   ar:budget a vocab:Vocabulary .")
    print("    no 'class vocabulary' beside a 'token vocabulary'; usage is position, not kind, and")
    print("    one relation refines them:  ar:Design vocab:refines hub:Thing .\n")
    print(f"    the language: {len(KINDS)} edit kinds; the vocabulary: 1 class + 1 relation;")
    print(f"    the compile: refines -> {len(judges)} entailment judges "
          f"({len(REFINES)} edges x 2 sides)\n")

    print("Part 1 -- the compile: position-determined, and D57 stays bounded\n")
    print("    each refines edge emits both sides; whichever position the node is *used* in fires,")
    print("    the other is inert -- and every judge is constant-predicate (a finite read set):")
    for iri, q in judges[:4]:
        where = q.split("WHERE", 1)[1].strip()
        print(f"      {where:<48} reads {_readset(q)}")
    print(f"    ... all {len(judges)} judges are constant-predicate -- none reads ALL (D57)\n")

    print("Part 2 -- the shape wall on the single vocabulary (closure + sample)\n")
    print(f"    {'domain':<12} {'closure (declarations)':<52} {'engine (sample graph)':<20} verdict")
    results = {}
    with tempfile.TemporaryDirectory() as d:
        model = _model()
        for name, sheet, _note in DOMAINS:
            eng = Engine(_project(Path(d) / name, model, sheet))
            before = set(eng.sheet)
            path, cost = closure(_concepts(sheet), TARGET)
            goal = lambda v: any(True for _ in v.triples((None, HUB.overBudget, None)))  # noqa: E731
            found = eng.search(goal, max_depth=4)
            steps = len(found.steps) if found else None
            cstr = _path(path) if path is not None else "-- (no path)"
            estr = f"{steps} reading(s)" if found else "-- (stall)"
            verdict = f"fires (cost {cost})" if found else "refuse (honest stall)"
            print(f"    {name:<12} {cstr:<52} {estr:<20} {verdict}")
            results[name] = {"closure": path, "cost": cost, "found": found, "steps": steps,
                             "unchanged": set(eng.sheet) == before,
                             "no_composite": len(eng.translations) == len(COLLAPSES)}

    arch, pur = results["architect"], results["purchase"]
    unr, trap = results["unreachable"], results["trap"]
    print("\n    architect: 0 edits -- the refinements alone put budget and spend on one hub:Thing")
    print("    purchase:  1 collapse -- the declared translation moves the quote's total up to the")
    print("               request; the closure finds it, and the engine confirms it fires\n")

    print("Part 3 -- the sample application (the composite is never built)\n")
    print(f"    sheet unchanged: {all(r['unchanged'] for r in results.values())}; "
          f"translations still {len(COLLAPSES)} -- the answer is a *path* of declared pieces,")
    print("    applied and dropped, never a synthesized 'resulting transformation'\n")

    print("Part 4 -- the falsifiers\n")
    print(f"    unreachable: closure {_path(unr['closure']) if unr['closure'] is not None else '-- (no path)'}"
          f"  ->  engine {'-- (stall)' if not unr['found'] else 'FIRES (wrong!)'}")
    print("      a closure finds only *declared* edits; there is none, so the honest outcome is a stall")
    print(f"    trap:        closure {_path(trap['closure'])} (cost {trap['cost']})  ->  "
          f"engine {'-- (stall)' if not trap['found'] else 'FIRES (wrong!)'}")
    print("      the *nodes* are reachable, but the value landed on the wrong node -- the coarse")
    print("      closure is fooled, the sample application is not\n")

    print("Part 5 -- the ledger\n")
    print(f"    one vocabulary (1 node kind, 1 relation); {len(KINDS)} edit kinds; "
          f"{len(REFINES)} refinements + {len(COLLAPSES)} collapse(s) as instances")
    print("    a new domain adds instances, not kinds; one closure and one edit language serve")
    print("    every domain, and a class-like and a token refinement are the *same* kind\n")

    ok = ok and arch["found"] is not None and arch["steps"] == 0
    ok = ok and pur["found"] is not None and pur["steps"] == 1 and pur["cost"] == 1
    ok = ok and unr["closure"] is None and unr["found"] is None
    ok = ok and trap["closure"] is not None and trap["found"] is None   # the closure is fooled
    ok = ok and all(r["unchanged"] and r["no_composite"] for r in results.values())
    ok = ok and all(ALL not in reads(q) for _iri, q in judges)          # D57: every judge is bounded

    print("PASS: one vocabulary (a single node kind, a single relation) carries the shape wall; the"
          if ok else "FAIL: an expected firing, refusal, bounded read set or unchanged sheet did not hold.")
    print("  compile is position-determined and D57-bounded; a small edit alphabet lets the closure")
    print("  find the adaptation from the declarations; the engine confirms it on a sample graph; and")
    print("  the two controls (unreachable, arrangement trap) do exactly what they should.")
    return ok


def check() -> int:
    print("bench_shape_language -- a shape-edit language on ONE vocabulary, the wall by closure + "
          "sample (doc/notes/shape_surface.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
