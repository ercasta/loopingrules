"""bench_shape_stress -- push the shape language + the one-vocabulary closure (doc/notes/shape_surface.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_shape_stress.py --check

The toy `bench_shape_language.py` showed the wall on four hand-made domains. This **stresses** it:

1. **Does the cheap declaration check predict the engine?** A family of domains on three
   arrangements of the same wall -- the value on the *same* node (0 swaps), one *link* away (1
   collapse), or off-axis on a *different* node. The closure keys on nodes, not on *where* they sit,
   so it should over-accept exactly on the off-axis class: that is the **false-positive rate** of the
   coarse check, and the reason the sample application is required.

2. **What does scale cost?** The `vocab:refines` compile emits **both sides** per edge (position is
   read at runtime, not compiled), so N refinements become 2N judges. How does the engine's derive
   scale with N -- and does every read set stay bounded (D57, no `ALL`)?

3. **How far does a chain reach?** The load-time derive is *ordered* (D38, each judge after those it
   reads); the search's derive is a fixpoint with a **round count**. A refinement chain of length L
   probes both -- and finds the search's horizon.

4. **Robustness:** a refinement *cycle* terminates; a *punned* node (used as a type and a predicate)
   gets both entailments.

Read it with doc/notes/shape_surface.md §5, doc/notes/interpretations.md (the search), doc/notes/judges.md
(D38), doc/notes/readsets.md (D57).
"""

from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, URIRef

from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.readsets import ALL, reads

VOCAB = Namespace("urn:vocab:")
HUB = Namespace("urn:shape:hub:")
STRESS = Namespace("urn:stress:")
CHAIN = Namespace("urn:chain:")

PACKAGE = """
@prefix lr:      <https://loopingrules.org/ns#> .
@prefix dcterms: <http://purl.org/dc/terms/> .
<urn:lr:package:probe> a lr:Package ; dcterms:title "probe" ; lr:version "0.1.0" .
"""

PREFIXES = ("@prefix lr: <https://loopingrules.org/ns#> . "
            "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
            "@prefix vocab: <urn:vocab:> . @prefix hub: <urn:shape:hub:> .\n")

# SPARQL prefixes, for reading a judge's read set from its query text alone
SPARQL_PFX = ("PREFIX lr: <https://loopingrules.org/ns#> "
              "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#> "
              "PREFIX vocab: <urn:vocab:> PREFIX hub: <urn:shape:hub:>\n")

# the canonical rule: a hub:Thing with a budget and a spend (needs a type-facing and two slots)
RULE = ('hub:judgeOverBudget a lr:Judge ; rdfs:label "over budget" ;\n'
        '  lr:query "CONSTRUCT { ?t hub:overBudget true } WHERE { '
        '?t a hub:Thing . ?t hub:budget ?b . ?t hub:spend ?s . FILTER(?s > ?b) }" .')

TARGET = {HUB.Thing, HUB.budget, HUB.spend}


def _project(root: Path, model: str, sheet: str) -> Project:
    root.mkdir(parents=True, exist_ok=True)
    (root / "package.ttl").write_text(PACKAGE, encoding="utf-8")
    (root / "model.ttl").write_text(PREFIXES + model, encoding="utf-8")
    (root / "sheet.ttl").write_text(PREFIXES + sheet, encoding="utf-8")
    return Project.load(root, persist=False)


def _judges(refs: list, jid: str) -> list:
    """The `vocab:refines` compile: one judge per side, position-determined at runtime."""
    out = []
    for n, (sub, sup) in enumerate(refs, 1):
        out.append(f'<{jid}{n}a> a lr:Judge ; lr:query "CONSTRUCT {{ ?x a <{sup}> }} WHERE {{ ?x a <{sub}> }}" .')
        out.append(f'<{jid}{n}b> a lr:Judge ; lr:query "CONSTRUCT {{ ?x <{sup}> ?y }} WHERE {{ ?x <{sub}> ?y }}" .')
    return out


def _declared(concepts, refs) -> list:
    lines = [f"<{c}> a vocab:Vocabulary ." for c in concepts]
    lines += [f"<{sub}> vocab:refines <{sup}> ." for sub, sup in refs]
    return lines


def close(have, refs, collapses, target):
    """The declaration closure: reach `target` from `have` by refinements (cost 0) and collapses
    (cost 1). Coarse -- it keys on *nodes*, not on the arrangement -- so it over-accepts."""
    have, used = set(have), []
    progress = True
    while progress:
        progress = False
        for sub, sup in refs:
            if sub in have and sup not in have:
                have.add(sup); used.append("swap"); progress = True
        for c in collapses:
            if {c["link"], c["total"]} <= have and c["output"] not in have:
                have.add(c["output"]); used.append("collapse"); progress = True
    if target <= have:
        return used, used.count("collapse")
    return None, None


# --- part 1: the family -----------------------------------------------------------------------

def _domain(i: int) -> dict:
    d = Namespace(f"urn:stress:d{i}:")
    arrang = i % 3
    if arrang == 0:   # the value on the same node: swaps alone
        refs = [(d.T, HUB.Thing), (d.budget, HUB.budget), (d.cost, HUB.spend)]
        collapses, have = [], {d.T, d.budget, d.cost}
        sheet = f"<{d.inst}> a <{d.T}> ; <{d.budget}> 100 ; <{d.cost}> 130 ."
    elif arrang == 1:  # the value one link away: a collapse
        refs = [(d.T, HUB.Thing), (d.budget, HUB.budget)]
        collapses = [{"link": d.link, "total": d.total, "output": HUB.spend}]
        have = {d.T, d.budget, d.link, d.total}
        sheet = (f"<{d.inst}> a <{d.T}> ; <{d.budget}> 100 ; <{d.link}> <{d.c}> . "
                 f"<{d.c}> <{d.total}> 130 .")
    else:             # the value off-axis (a different node): the coarse closure is fooled
        refs = [(d.T, HUB.Thing), (d.budget, HUB.budget), (d.amount, HUB.spend)]
        collapses, have = [], {d.T, d.budget, d.owner, d.amount}
        sheet = (f"<{d.inst}> a <{d.T}> ; <{d.budget}> 100 ; <{d.owner}> <{d.o}> . "
                 f"<{d.o}> <{d.amount}> 130 .")
    return {"i": i, "arrang": arrang, "refs": refs, "collapses": collapses, "have": have,
            "sheet": sheet, "inst": d.inst}


def _domain_model(dom: dict) -> str:
    refs, col = dom["refs"], dom["collapses"]
    lines = _declared(dom["have"] | {HUB.Thing, HUB.budget, HUB.spend}, refs)
    lines += _judges(refs, "urn:stress:j")
    lines.append(RULE)
    for n, c in enumerate(col, 1):
        lines.append(f'<urn:stress:col{n}> a lr:Translation ; lr:query '
                     f'"CONSTRUCT {{ ?r <{c["output"]}> ?v }} WHERE {{ '
                     f'?r <{c["link"]}> ?q . ?q <{c["total"]}> ?v }}" .')
    lines.append("lr:translations lr:depth 3 .")
    return "\n".join(lines) + "\n"


def part1(m: int) -> dict:
    print("Part 1 -- does the cheap declaration check predict the engine?\n")
    print("    three arrangements of the same wall: same-node (0), one-link (1 collapse),")
    print("    off-axis (the value on a different node). The closure keys on *nodes*, so it")
    print("    should over-accept exactly off-axis.\n")
    print(f"    {'arrangement':<16}{'closures yes':<14}{'engine fires':<14}verdict")
    cells = {0: [0, 0], 1: [0, 0], 2: [0, 0]}   # [closure_yes, engine_fires]
    names = {0: "same-node", 1: "one-link", 2: "off-axis (trap)"}
    with tempfile.TemporaryDirectory() as d:
        for i in range(m):
            dom = _domain(i)
            eng = Engine(_project(Path(d) / f"d{i}", _domain_model(dom), dom["sheet"]))
            path, _cost = close(dom["have"], dom["refs"], dom["collapses"], TARGET)
            goal = lambda v, inst=dom["inst"]: any(True for _ in v.triples((inst, HUB.overBudget, None)))  # noqa: E731
            fires = eng.search(goal, max_depth=3) is not None
            cells[dom["arrang"]][0] += path is not None
            cells[dom["arrang"]][1] += fires
    for a in (0, 1, 2):
        c, e = cells[a]
        n = max(1, m // 3)
        verdict = "agree" if c == e else ("closure over-accepts" if c > e else "closure misses")
        print(f"    {names[a]:<16}{f'{c}/{n}':<14}{f'{e}/{n}':<14}{verdict}")
    agree = sum(1 for a in (0, 1, 2) if cells[a][0] == cells[a][1])
    print(f"\n    agreement: {agree}/3 arrangements; the coarse closure's false positives are")
    print("    exactly the off-axis class -- the sample application is what rejects them\n")
    return {"agree": agree, "trap_over": cells[2][0] > cells[2][1]}


# --- part 2: scale ----------------------------------------------------------------------------

def part2(scales: list) -> dict:
    print("Part 2 -- what does scale cost? (the compile emits both sides)\n")
    print("    the `vocab:refines` compile emits *both* sides per edge, so N refinements are 2N")
    print("    judges; here N domains each refine one hub node, and the load-time derive runs them\n")
    print(f"    {'refinements':<14}{'judges':<10}{'load+derive':<14}{'bounded (D57)'}")
    rows = []
    with tempfile.TemporaryDirectory() as d:
        for n in scales:
            refs, concepts, sheet = [], [HUB.Thing], []
            for i in range(n):
                x = Namespace(f"urn:stress:s{i}:").X
                refs.append((x, HUB.Thing)); concepts.append(x)
                sheet.append(f"<{STRESS[f'i{i}']}> a <{x}> .")
            lines = _declared(concepts, refs) + _judges(refs, "urn:stress:k") + [RULE]
            t = time.perf_counter()
            eng = Engine(_project(Path(d) / f"s{n}", "\n".join(lines) + "\n", " ".join(sheet)))
            elapsed = time.perf_counter() - t
            judges = len(eng.judges)
            bounded = all(ALL not in reads(SPARQL_PFX + j.query) for j in eng.judges if j.query)
            derived = len(eng.derived.graph)
            rows.append((n, judges, elapsed, bounded))
            print(f"    {n:<14}{judges:<10}{f'{elapsed*1000:.0f} ms':<14}{bounded}  ({derived} derived)")
    linear = rows[-1][2] < 6 * rows[0][2]   # 4x the input within 6x the time, roughly linear
    print(f"\n    roughly linear: {linear}; every judge stays constant-predicate -- no ALL (D57)\n")
    return {"linear": linear, "bounded": all(r[3] for r in rows)}


# --- part 3: the chain horizon ----------------------------------------------------------------

def part3(lengths: list) -> dict:
    print("Part 3 -- how far does a chain reach? (load-time derive vs the search's rounds)\n")
    print(f"    {'chain L':<10}{'load-time (ordered)':<22}{'search (fixpoint): reaches'}")
    rows = []
    with tempfile.TemporaryDirectory() as d:
        for L in lengths:
            refs = [(CHAIN[f"c{j}"], CHAIN[f"c{j+1}"]) for j in range(L)]
            concepts = [CHAIN[f"c{j}"] for j in range(L + 1)]
            top, last = CHAIN.top, CHAIN[f"c{L}"]
            lines = _declared(concepts, refs) + _judges(refs, "urn:chain:r")
            lines.append(f'<urn:chain:top> a lr:Judge ; lr:query '
                         f'"CONSTRUCT {{ ?x <{top}> true }} WHERE {{ ?x a <{last}> }}" .')
            sheet = f"<urn:chain:x> a <{CHAIN.c0}> ."
            eng = Engine(_project(Path(d) / f"c{L}", "\n".join(lines) + "\n", sheet))
            x = CHAIN.x
            load = any(True for _ in eng.derived.graph.triples((x, top, None)))
            goal = lambda v, x=x, top=top: any(True for _ in v.triples((x, top, None)))  # noqa: E731
            search = eng.search(goal, max_depth=1) is not None
            rows.append((L, load, search))
            print(f"    {L:<10}{str(load):<22}{'yes' if search else 'no  (past its horizon)'}")
    load_all = all(r[1] for r in rows)
    horizon = max((r[0] for r in rows if r[2]), default=0)
    print(f"\n    the ordered load-time derive reaches every L: {load_all}; the search's own derive")
    print(f"    is a *fixpoint with a round budget*, so it stops at L = {horizon} -- a real horizon")
    print("    to name: a long refinement chain is reached at load, but not by a stalled tick\n")
    return {"load_all": load_all, "search_finite": not all(r[2] for r in rows), "horizon": horizon}


# --- part 4: robustness -----------------------------------------------------------------------

def part4() -> dict:
    print("Part 4 -- robustness: a refinement cycle, and a punned node\n")
    cy = Namespace("urn:stress:cy:")
    a, b = cy.A, cy.B
    refs = [(a, b), (b, a)]
    lines = _declared([a, b], refs) + _judges(refs, "urn:stress:z")
    sheet = f"<{STRESS.ax}> a <{a}> ."
    refused = False
    with tempfile.TemporaryDirectory() as d:
        try:
            Engine(_project(Path(d) / "cycle", "\n".join(lines) + "\n", sheet))
        except ValueError as e:
            refused = "cycle" in str(e)
    print(f"    a refines b, b refines a: the engine *refuses* it at load (D38, no fixpoint): {refused}")
    print("    -- a refinement cycle is a cycle in the judge graph: a load error, not a hang\n")

    pn = Namespace("urn:stress:pn:")
    p, q = pn.P, pn.Q
    lines2 = _declared([p, q], [(p, q)]) + _judges([(p, q)], "urn:stress:w")
    sheet2 = f"<{STRESS.ap}> a <{p}> ; <{p}> <{STRESS.av}> ."
    with tempfile.TemporaryDirectory() as d:
        eng = Engine(_project(Path(d) / "pun", "\n".join(lines2) + "\n", sheet2))
        g = eng.derived.graph
        t = any(True for _ in g.triples((STRESS.ap, RDF.type, q)))
        pr = any(True for _ in g.triples((STRESS.ap, q, STRESS.av)))
    print("    a punned node `p` (used as a type *and* a predicate), p refines q:")
    print(f"      the type side fires: {t};  the predicate side fires: {pr}")
    print("    -- both: the entailment is position-determined, so a node used in both positions")
    print("    gets *both* entailments (the uniform read; a shape would declare the position)\n")
    return {"cycle_refused": refused, "pun": t and pr}


def run() -> bool:
    r1 = part1(15)
    r2 = part2([50, 100, 200])
    r3 = part3([4, 7, 8, 16])
    r4 = part4()

    ok = (r1["agree"] == 2 and r1["trap_over"]   # 2/3 agree; the off-axis class diverges by design
          and r2["linear"] and r2["bounded"]
          and r3["load_all"] and r3["search_finite"]
          and r4["cycle_refused"] and r4["pun"])
    print("PASS: the closure over-accepts only the off-axis class (the sample app rejects it); the"
          if ok else "FAIL: an expected stress result did not hold.")
    print("  compile stays bounded and roughly linear at scale; the ordered derive reaches any chain")
    print("  the search's round budget does not; a cycle is refused at load and a punned node is uniform.")
    return ok


def check() -> int:
    print("bench_shape_stress -- the shape language and the one-vocabulary closure under pressure\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
