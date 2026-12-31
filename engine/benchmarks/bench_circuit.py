"""bench_circuit -- one clocked edge, and two machines (doc/notes/circuit.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_circuit.py --check

The engine's default is *settle, then select one*. The **circuit** reading makes the clock the only
control: on **one edge** every enabled component fires from the same snapshot, and **shapes flow**.
**Selection and effect are special**: a **pick** (`lr:pick true`) competes -- one wins; the default is a
**flow** (every applicable one applies on one edge). The **merge law is the author's rule** (a lattice);
the engine **reports** where a merge happened (`ClockEdge.merged`), it never resolves one.

The probe runs two machines on the one clocked engine (`Engine.clock`):

  - **the flows** -- a small stock: three flows each contribute their rate; a **judge** sums them into
    the level. On one edge all three apply, so the level settles at once; sequentially it grows. The
    endpoint is the **same number**.
  - **four-in-a-row** -- a decision: the moves are **picks**, so the game plays **identically** to the
    sequential engine; without the pick they all fire at once and the game breaks.

Falsifiers, in `--check`:
  F1  the edge is not parallel: a flow does not fire unless it is picked.
  F2  the pick is not needed: the game plays identically **without** it (the hazard is not real).
  F3  the merge is invented: a multi-writer place is resolved instead of reported.
  F4  the numbers differ: the clocked endpoint is not the sequential endpoint.
  F5  the game differs with the pick: a different move, or a different turn.
"""

from __future__ import annotations

import re
import shutil
import sys
import tempfile
from pathlib import Path

from rdflib import Namespace  # noqa: E402

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402
from loopingrules.trust import TrustStore  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
EX = Namespace("urn:ex:")
C4 = Namespace("https://example.org/c4#")

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix ex: <urn:ex:> .\n')
PACKAGE = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix dcterms: <http://purl.org/dc/terms/> .\n'
           '<urn:lr:package:probe> a lr:Package ; dcterms:title "probe" .\n')

# three flows, and a judge that sums their rates into the level (the stock's aggregate).
STOCK = PFX + """
ex:level_tally a lr:Judge ; rdfs:label "the level" ;
  lr:algorithm "total.py#level" ; lr:reads [ lr:predicate ex:rate ] ; lr:derives ex:level .
ex:flowA a lr:ActionProposer ; rdfs:label "flow A" ; lr:where "?s a ex:Stock ." ;
  lr:consideration [ rdfs:label "the stock" ; lr:pattern "?s a ex:Stock" ; lr:weight 1 ] ;
  lr:combine lr:Sum ; lr:params "s" ; lr:insert "?s ex:rate 3 ." .
ex:flowB a lr:ActionProposer ; rdfs:label "flow B" ; lr:where "?s a ex:Stock ." ;
  lr:consideration [ rdfs:label "the stock" ; lr:pattern "?s a ex:Stock" ; lr:weight 1 ] ;
  lr:combine lr:Sum ; lr:params "s" ; lr:insert "?s ex:rate 5 ." .
ex:flowC a lr:ActionProposer ; rdfs:label "flow C" ; lr:where "?s a ex:Stock ." ;
  lr:consideration [ rdfs:label "the stock" ; lr:pattern "?s a ex:Stock" ; lr:weight 1 ] ;
  lr:combine lr:Sum ; lr:params "s" ; lr:insert "?s ex:rate -2 ." .
"""
STOCK_CODE = '''"""The stock's level: the sum of the flows' rates (an algorithm judge, D59)."""
from rdflib import Literal, URIRef

RATE, LEVEL = URIRef("urn:ex:rate"), URIRef("urn:ex:level")


def level(triples):
    total = {}
    for s, p, o in triples:
        if p == RATE:
            total[s] = total.get(s, 0) + int(o.toPython())
    return {(s, LEVEL, Literal(n)) for s, n in total.items()}
'''


def _stock(root: Path) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    (root / "package.ttl").write_text(PACKAGE, encoding="utf-8")
    (root / "model.ttl").write_text(STOCK, encoding="utf-8")
    (root / "total.py").write_text(STOCK_CODE, encoding="utf-8")
    (root / "sheet.ttl").write_text(PFX + "ex:s a ex:Stock .\n", encoding="utf-8")
    eng = Engine(Project.load(root, persist=False), approver=lambda _c: True,
                 trust=TrustStore(root, root / "trust.ttl"))
    eng.trust_algorithms()
    return eng


def _level(eng: Engine):
    eng.refresh()
    v = eng.view.value(EX.s, EX.level)
    return None if v is None else int(v)


def _mark_picks(root: Path) -> None:
    """A copy of the shipping app with its proposers **declared as picks** (the game is the decision)."""
    for layer in ("game", "requests"):
        p = root / "layers" / layer / "model.ttl"
        if p.exists():
            p.write_text(re.sub(r"a lr:ActionProposer ;", "a lr:ActionProposer ; lr:pick true ;",
                                p.read_text(encoding="utf-8")), encoding="utf-8")


def _cell(app):
    return next((str(o) for _s, p, o in app.inserts if str(p).endswith("#cell")), None)


def _sequential(root: Path) -> list:
    eng = Engine(Project.load(root, persist=False), approver=lambda _c: True)
    cells = []
    for _ in range(400):
        r = eng.step()
        if r.status != "applied" or r.application is None:
            break
        if _cell(r.application):
            cells.append(_cell(r.application))
    return cells


def _clocked(root: Path) -> list:
    eng = Engine(Project.load(root, persist=False), approver=lambda _c: True)
    cells = []
    for _ in range(400):
        edge = eng.clock()
        if not edge.fired:
            break
        cells += [c for c in (_cell(x.application) for x in edge.fired) if c]
    return cells


def run() -> bool:
    ok = True
    with tempfile.TemporaryDirectory() as d:
        print("One clocked edge; and two machines: the flows, and a pick (doc/notes/circuit.md).\n")

        print("Part 1 -- flows in parallel: all three apply on one edge [F1, F4]\n")
        root = Path(d) / "stock"
        eng = _stock(root)
        edge = eng.clock()
        one_edge = _level(eng)
        merged = [str(p).rsplit(":", 1)[-1] for p in edge.merged]
        print(f"    three flows (rates 3, 5, -2); one edge fired {len(edge.fired)} components")
        print(f"    after one edge the level is {one_edge}; the merge reported: {merged}")
        seq = _stock(Path(d) / "stock-seq")
        seq.step()
        after_one_step = _level(seq)
        for _ in range(2):
            seq.step()
        settled = _level(seq)
        print(f"    the same stock, sequential: one step -> {after_one_step}, to rest -> {settled}")
        flows_ok = (len(edge.fired) == 3 and one_edge == settled == 6 and after_one_step == 3)
        print(f"    -> every open flow applies on one edge, to the same number [F1, F4]: {flows_ok}\n")
        ok = ok and flows_ok

        print("Part 2 -- the engine reports the merge, it does not resolve it [F3]\n")
        reported = merged == ["rate"]
        print(f"    three components wrote `ex:rate` on the edge (the judge sums them) -- reported: "
              f"{reported}")
        print(f"    -> the merge law is the author's (a lattice); the engine only names the place [F3]: "
              f"{reported}\n")
        ok = ok and reported

        print("Part 3 -- a pick is required: the game breaks without it [F2]\n")
        loose = Path(d) / "c4-flows"
        shutil.copytree(EXAMPLES / "four-in-a-row", loose)
        broken = _clocked(loose)
        print(f"    clocked four-in-a-row with no pick: {len(broken)} moves (the flows all fire at once)")
        print(f"    -> without a pick the decision is lost -- the moves are not flows [F2]: "
              f"{len(broken) < 30}\n")
        ok = ok and len(broken) < 30

        print("Part 4 -- the pick: the game plays identically [F5]\n")
        seq_app = Path(d) / "c4-seq"
        shutil.copytree(EXAMPLES / "four-in-a-row", seq_app)
        expected = _sequential(seq_app)
        pick_app = Path(d) / "c4-picks"
        shutil.copytree(EXAMPLES / "four-in-a-row", pick_app)
        _mark_picks(pick_app)
        got = _clocked(pick_app)
        print(f"    the same app, its proposers `lr:pick true`: {len(got)} moves vs the sequential "
              f"{len(expected)}")
        print(f"    -> the pick holds the decision, and the game is identical [F5]: "
              f"{got == expected and bool(got)}\n")
        ok = ok and got == expected and bool(got)

        print("The ledger\n")
        print("    one edge fires every enabled component; a **pick** is the special case that holds a\n"
              "    decision. The merge is reported, never resolved. So the engine settles flows in\n"
              "    parallel, and pads a choice where one is needed.\n")

    print("PASS: the clocked edge settles the flows in parallel, reports the merge, and a pick holds the"
          if ok else "FAIL: the circuit did not hold.")
    if ok:
        print("  game. Selection is a component, not the default.")
    return ok


def check() -> int:
    print("bench_circuit -- one clocked edge, and two machines (doc/notes/circuit.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
