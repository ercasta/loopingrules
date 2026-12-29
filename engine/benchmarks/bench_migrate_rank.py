"""bench_migrate_rank -- migrate architect's candidate rank (a within-operation `lr:Controller`).

    engine/.venv/Scripts/python engine/benchmarks/bench_migrate_rank.py --check

The fourth migration (doc/notes/domino.md, order-of-work step 3). The first three each isolated one
thing -- a redundant driver, a load-bearing operation controller, a soft tie between two requesters.
This one isolates the **within-operation candidate rank** (D36): architect's `ar:cheap`, a
`lr:Controller` that ranks an operation's *candidates* by `-licenseCost`.

In the old two-level world (D34) the *operation* controller `ar:serve` (score 3) picks which
operation to run, then the *candidate* controller `ar:cheap` ranks that operation's applications. The
real catalog has a genuine tie to break: when a design accepts any hosting (`ar:Any`), both Keycloak
(cost 0) and Auth0 (cost 20) provide `ar:Auth`, and both Postgres (0) and RDS Postgres (30) provide
`ar:Storage`. Run the original on such a design and `ar:cheap` chooses the free ones.

The migration collapses the two levels into **one** proposer, and finds:

  1. **the candidate rank is a consideration with a value** -- `ar:cheap`'s `BIND(-?cost AS ?score)`
     becomes `lr:consideration [ lr:pattern "?c ar:licenseCost ?cost" ; lr:value "-?cost" ; lr:weight 1 ]`,
     which is exactly the learner's numeric feature (`learn_recovery.py`, `bench_fit`), so a fitted
     weight already has a home. The candidates of the proposer are the candidates of the operation --
     the same parameter tuples -- so nothing is lost.
  2. **two levels collapse into one sum** -- the operation score (`ar:serve`'s 3, the anchor's hard
     weight) and the within-operation score (`-cost`, a valued consideration) add into one total, as
     `bench_migrate_folders` found for folder-scan.

Falsifier, in ``--check``: the migrated model does not load or run; the chosen components differ from
the original; or the value is **not** load-bearing -- without it the tie does not move to the
expensive component, which would mean the rank rode on the enumeration order, not the score.
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from rdflib import Namespace

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
EXAMPLES = ENGINE.parent / "examples"
sys.path.insert(0, str(ENGINE))

from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402

EXAMPLE = EXAMPLES / "architect"
AR = Namespace("https://example.org/architect#")

PFX = ("@prefix lr:   <https://loopingrules.org/ns#> .\n"
       "@prefix ar:   <https://example.org/architect#> .\n"
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
       "@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .\n\n")

# architect's own ar:select, verbatim -- the real operation, on the real catalog.
SELECT_WHERE = """ ?d a ar:Design ; ar:capability ?cap .
    FILTER NOT EXISTS { ?d ar:selected ?y . ?y ar:provides ?cap }
    ?c a ar:Component ; ar:provides ?cap .
    FILTER NOT EXISTS {
      ?d ?dim ?wanted . ?dim a ar:Dimension .
      FILTER NOT EXISTS { ?d ar:waived ?w . ?w ar:waives ?cap ; ar:dimension ?dim }
      ?c ?dim ?have .
      FILTER(?wanted != ar:Any && ?have != ar:Any && ?have != ?wanted) } """

# --- the original: the operation, and the two controllers -----------------------------
ORIGINAL_MODEL = PFX + f'''
ar:select a lr:Operation ; rdfs:label "select a component" ;
  lr:where """{SELECT_WHERE}""" ;
  lr:insert "?d ar:selected ?c ." .
'''

ORIGINAL_CONTROLLERS = PFX + '''
ar:serve a lr:OperationController ; rdfs:label "serve the design" ;
  lr:query """SELECT (3 AS ?score) WHERE {
                GRAPH lr:action { lr:this lr:operation ar:select } }""" .

ar:cheap a lr:Controller ; rdfs:label "prefer cheaper components" ;
  lr:query """SELECT ?score WHERE {
                GRAPH lr:action { lr:this lr:operation ?op ;
                                  lr:binds [ lr:var "c" ; lr:value ?c ] }
                ?c ar:licenseCost ?cost . BIND(-?cost AS ?score) }""" .
'''

# --- the migrated: one proposer; the operation score is the anchor, the rank a value --------
def migrated(*, valued: bool) -> str:
    value = ('''
  lr:consideration [ lr:pattern "?c ar:licenseCost ?cost" ; lr:value "-?cost" ; lr:weight 1 ] ;'''
             if valued else "")
    return PFX + f'''
ar:select a lr:ActionProposer ; rdfs:label "select a component" ;
  lr:combine lr:Sum ;
  lr:consideration [ lr:pattern """{SELECT_WHERE}""" ; lr:weight 3 ; lr:hard true ] ;{value}
  lr:insert "?d ar:selected ?c ." .
'''

# --- the sheet: a design that accepts any hosting, so the catalog offers a genuine tie --------
SHEET = PFX + '''
ar:tie a ar:Design ;
  ar:capability ar:Auth , ar:Storage ;
  ar:hosting ar:Any ;
  ar:budget 100 .
'''


def _example_where() -> str:
    """architect's own `ar:select` pattern, read from the example -- so the constant above cannot
    drift from the operation the migration is about."""
    from rdflib import Graph

    from loopingrules.vocab import LR
    g = Graph()
    g.parse(EXAMPLE / "model.ttl")
    return " ".join(str(g.value(AR.select, LR.where)).split())


def project(tmp: Path, *, migrated_model: str | None, controllers: str) -> Project:
    """A minimal architect: the real `knowledge.ttl` (the catalog), and only the select path --
    so the bench isolates the candidate rank, not the whole trajectory."""
    proj = Path(tempfile.mkdtemp(dir=tmp)) / "architect"
    proj.mkdir()
    shutil.copyfile(EXAMPLE / "knowledge.ttl", proj / "knowledge.ttl")
    (proj / "sheet.ttl").write_text(SHEET)
    if migrated_model is None:
        (proj / "model.ttl").write_text(ORIGINAL_MODEL)
        (proj / "controllers.ttl").write_text(controllers)
    else:
        (proj / "model.ttl").write_text(migrated_model)
        (proj / "controllers.ttl").write_text("# migrated: the controllers are the proposer's considerations\n")
    return Project.load(proj, persist=False)


def scenario(proj: Project) -> dict:
    eng = Engine(proj)
    trace = []
    for _ in range(40):
        result = eng.step()
        if result.status != "applied":
            break
        trace.append(result.application.operation.name)
    eng.refresh()
    g = eng.view  # through the view: the catalog is knowledge
    tie = AR.tie
    chosen = {str(g.value(c, AR.provides)).rsplit("#", 1)[-1]: str(c).rsplit("#", 1)[-1]
              for c in g.objects(tie, AR.selected)}
    return {"trace": trace, "chosen": chosen}


def _show(tag: str, r: dict) -> None:
    picks = ", ".join(f"{k}->{v}" for k, v in sorted(r["chosen"].items())) or "--"
    print(f"    {tag:12} {len(r['trace'])} move(s)   chosen: {picks}")


def run() -> bool:
    assert " ".join(SELECT_WHERE.split()) == _example_where(), \
        "SELECT_WHERE drifted from examples/architect's ar:select"

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)

        print("Part 1 -- the original: an operation controller (D34) then a candidate controller (D36)\n")
        old = scenario(project(tmp, migrated_model=None, controllers=ORIGINAL_CONTROLLERS))
        _show("original", old)
        print("    -> ar:cheap ranks the four candidates by -licenseCost and takes a free one\n")

        print("Part 2 -- the migrated: one proposer (the anchor is ar:serve's 3, the rank a value)\n")
        new = scenario(project(tmp, migrated_model=migrated(valued=True), controllers=""))
        _show("migrated", new)
        print(f"    -> the chosen components are unchanged: {new['chosen'] == old['chosen']}\n")

        print("Part 3 -- the finding: the candidate rank is a consideration with a *value*\n")
        print("    1. the rank is a valued consideration -- BIND(-?cost AS ?score) becomes")
        print('       lr:consideration [ lr:pattern "?c ar:licenseCost ?cost" ; lr:value "-?cost" ].')
        print("       The learner's feature (bench_fit) is exactly this, so a fitted weight has a home.")
        print("    2. two levels collapse into one sum -- the operation score (ar:serve's 3, the")
        print("       anchor's hard weight) and the within-operation score (-cost) add into one total.\n")

        print("Part 4 -- the value is load-bearing: drop it and the tie moves to the expensive component\n")
        ctrl = scenario(project(tmp, migrated_model=migrated(valued=False), controllers=""))
        _show("no value", ctrl)
        moved = ctrl["chosen"].get("Auth") == "Auth0" and new["chosen"].get("Auth") == "Keycloak"
        print(f"    -> without -?cost the free choice is lost and Auth0 (cost 20) wins: {moved}\n")

        ok = new["chosen"] == old["chosen"] and moved
        print("PASS: architect's candidate rank migrates to a valued consideration -- the chosen"
              "\n  components are unchanged, the two levels become one sum, and the value decides."
              if ok else "FAIL: the migration does not preserve the choice, or the value is idle.")
        return ok


def check() -> int:
    print("bench_migrate_rank -- migrate architect's candidate rank; the choice must be unchanged (domino.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
