"""bench_migrate -- migrate one small example to the new model, and check the run is unchanged.

    engine/.venv/Scripts/python engine/benchmarks/bench_migrate.py --check

The gate before any deletion (doc/notes/domino.md, the order of work): take a real example that runs
on the *old* mechanism -- `examples/call-protocol`, three operations chosen by a two-level
operation controller -- and express the same decisions with **action proposers** (small changes that
compete), the driver as a **consideration**, no two-level scoring. Then run both and compare.

The example now *ships* the migrated form (order-of-work step 3), so the old mechanism is frozen
here (`ORIGINAL_*`, verbatim from before the migration) and written over the copied project; the
rest of the example (the sheet, the packages) still comes from disk.

  1. the original: operations + `req:pendingFirst`, selected by `pick` (D34);
  2. the migrated: the same three decisions as `lr:ActionProposer`, the driver as an `lr:consideration`;
  3. the run: the same sequence of applied changes and the same result;
  4. the finding: the driver's soft score is *redundant* here -- applicability alone decides, so the
     migration drops it and the run is still identical (the "what is reducible" the gate is for).

Falsifier, in ``--check``: the migrated model does not load or run; the sequence or the result differs
from the original; or the dropped driver changes the run (it should not, here).
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from rdflib import RDF, Literal, Namespace

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
EXAMPLES = ENGINE.parent / "examples"
sys.path.insert(0, str(ENGINE))

from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402
from loopingrules.vocab import LR  # noqa: E402

ORIGINAL = EXAMPLES / "call-protocol"
CLI = Namespace("https://example.org/cli#")
REQ = Namespace("https://loopingrules.org/request#")

PFX = ("@prefix lr:    <https://loopingrules.org/ns#> .\n"
       "@prefix cli:   <https://example.org/cli#> .\n"
       "@prefix req:   <https://loopingrules.org/request#> .\n"
       "@prefix adder: <https://example.org/adder#> .\n"
       "@prefix sh:    <http://www.w3.org/ns/shacl#> .\n"
       "@prefix xsd:   <http://www.w3.org/2001/XMLSchema#> .\n"
       "@prefix rdfs:  <http://www.w3.org/2000/01/rdf-schema#> .\n\n")

# --- the migrated caller (model.ttl): each operation becomes an action proposer ------------------
# A hard consideration is the anchor (where it applies) and the base score (it is worth doing).
MIGRATED_MODEL = PFX + '''
cli:Sum a req:Interface .

cli:ask a lr:ActionProposer ; rdfs:label "ask for the sum" ;
  lr:combine lr:Sum ;
  lr:consideration [ lr:pattern """ ?job a cli:Job ; cli:x ?x ; cli:y ?y .
                                FILTER NOT EXISTS { ?job cli:total ?t }
                                FILTER NOT EXISTS { ?r a req:Request ; req:over ?job } """
                     ; lr:weight 1 ; lr:hard true ] ;
  lr:params "job" ;
  lr:insert """ [] a req:Request ; req:wants cli:Sum ; req:over ?job ; req:caller ?job ;
                  lr:status lr:Pending . """ .

cli:adopt a lr:ActionProposer ; rdfs:label "take the sum" ;
  lr:combine lr:Sum ;
  lr:consideration [ lr:pattern """ ?job a cli:Job .
                                ?r a req:Request ; req:over ?job ; req:wants cli:Sum ; lr:status lr:Done ;
                                   req:answer ?v .
                                FILTER NOT EXISTS { ?job cli:total ?t } """
                     ; lr:weight 1 ; lr:hard true ] ;
  lr:params "job" ;
  lr:insert "?job cli:total ?v ." .
'''

# --- the migrated callee (layers/adder/adder.ttl): the driver becomes a consideration -------------
# The driver `req:pendingFirst` scored the answering operation 5; here the answering proposer reads
# the same fact (a pending request that wants the interface it serves) as a consideration.
MIGRATED_ADDER = PFX + '''
cli:Sum req:servedBy adder:sum .

adder:sum a lr:ActionProposer ; rdfs:label "answer: sum" ;
  lr:combine lr:Sum ;
  lr:consideration [ lr:pattern """ ?req a req:Request ; req:wants cli:Sum ; req:over ?job ;
                                    lr:status lr:Pending .
                                ?job cli:x ?x ; cli:y ?y .
                                BIND(?x + ?y AS ?s) """
                     ; lr:weight 1 ; lr:hard true ] ;
  lr:consideration [ lr:pattern "?req req:wants cli:Sum . cli:Sum req:servedBy <adder:sum>" ;
                     lr:weight 5 ] ;
  lr:params "req" ;
  lr:delete "?req lr:status lr:Pending ." ;
  lr:insert "?req req:answer ?s ; lr:status lr:Done ." .
'''

# The protocol layer keeps the frame's shape; the naive fair driver is gone (see the finding).
MIGRATED_REQUESTS = PFX + '''
req:RequestShape a sh:NodeShape ; sh:targetClass req:Request ;
  sh:property [ sh:path req:wants  ; sh:maxCount 1 ] ;
  sh:property [ sh:path req:over   ; sh:maxCount 1 ] ;
  sh:property [ sh:path req:caller ; sh:maxCount 1 ] ;
  sh:property [ sh:path lr:status  ; sh:maxCount 1 ] ;
  sh:property [ sh:path req:answer ] .
'''

# --- the original, frozen: the same example on the *old* mechanism (operation + controller) ------
ORIGINAL_MODEL = PFX + '''
cli:JobShape a sh:NodeShape ; sh:targetClass cli:Job ;
  sh:property [ sh:path cli:x ; sh:maxCount 1 ; sh:datatype xsd:integer ] ;
  sh:property [ sh:path cli:y ; sh:maxCount 1 ; sh:datatype xsd:integer ] ;
  sh:property [ sh:path cli:total ; sh:maxCount 1 ; sh:datatype xsd:integer ] .

cli:Sum a req:Interface .

cli:ask a lr:Operation ; rdfs:label "ask for the sum" ;
  lr:params "job" ;
  lr:where """ ?job a cli:Job ; cli:x ?x ; cli:y ?y .
                FILTER NOT EXISTS { ?job cli:total ?t }
                FILTER NOT EXISTS { ?r a req:Request ; req:over ?job } """ ;
  lr:insert """ [] a req:Request ; req:wants cli:Sum ; req:over ?job ; req:caller ?job ;
                  lr:status lr:Pending . """ .

cli:adopt a lr:Operation ; rdfs:label "take the sum" ;
  lr:params "job" ;
  lr:where """ ?job a cli:Job .
                ?r a req:Request ; req:over ?job ; req:wants cli:Sum ; lr:status lr:Done ;
                   req:answer ?v .
                FILTER NOT EXISTS { ?job cli:total ?t } """ ;
  lr:insert "?job cli:total ?v ." .
'''

ORIGINAL_ADDER = PFX + '''
cli:Sum req:servedBy adder:sum .

adder:sum a lr:Operation ; rdfs:label "answer: sum" ;
  lr:params "req" ;
  lr:where """ ?req a req:Request ; req:wants cli:Sum ; req:over ?job ; lr:status lr:Pending .
                ?job cli:x ?x ; cli:y ?y .
                BIND(?x + ?y AS ?s) """ ;
  lr:delete "?req lr:status lr:Pending ." ;
  lr:insert "?req req:answer ?s ; lr:status lr:Done ." .
'''

ORIGINAL_REQUESTS = PFX + '''
req:RequestShape a sh:NodeShape ; sh:targetClass req:Request ;
  sh:property [ sh:path req:wants  ; sh:maxCount 1 ] ;
  sh:property [ sh:path req:over   ; sh:maxCount 1 ] ;
  sh:property [ sh:path req:caller ; sh:maxCount 1 ] ;
  sh:property [ sh:path lr:status  ; sh:maxCount 1 ] ;
  sh:property [ sh:path req:answer ] .

req:pendingFirst a lr:OperationController ; rdfs:label "serve pending requests first" ;
  lr:query """SELECT (5 AS ?score) WHERE {
                GRAPH lr:action { lr:this lr:operation ?op }
                ?r a req:Request ; lr:status lr:Pending ; req:wants ?i .
                ?i req:servedBy ?op }""" .
'''


def _load(proj: Path, activity: Path) -> Engine:
    return Engine(Project.load(proj), approver=lambda call: True, activity_path=activity)


def original(tmp: Path) -> Engine:
    proj = Path(tempfile.mkdtemp(dir=tmp)) / "call-protocol"
    shutil.copytree(ORIGINAL, proj, ignore=shutil.ignore_patterns(".lr"))
    (proj / "model.ttl").write_text(ORIGINAL_MODEL)
    (proj / "layers" / "requests" / "requests.ttl").write_text(ORIGINAL_REQUESTS)
    (proj / "layers" / "adder" / "adder.ttl").write_text(ORIGINAL_ADDER)
    return _load(proj, proj / "activity.jsonl")


def migrated(tmp: Path, driver: bool = True) -> Engine:
    proj = Path(tempfile.mkdtemp(dir=tmp)) / "call-protocol"
    shutil.copytree(ORIGINAL, proj, ignore=shutil.ignore_patterns(".lr"))
    (proj / "model.ttl").write_text(MIGRATED_MODEL)
    (proj / "layers" / "requests" / "requests.ttl").write_text(MIGRATED_REQUESTS)
    (proj / "layers" / "adder" / "adder.ttl").write_text(
        MIGRATED_ADDER if driver else MIGRATED_ADDER.replace(
            '  lr:consideration [ lr:pattern "?req req:wants cli:Sum . cli:Sum req:servedBy <adder:sum>" ;\n'
            '                     lr:weight 5 ] ;\n', ""))
    return _load(proj, proj / "activity.jsonl")


def run_scenario(eng: Engine, job) -> dict:
    """Add a job (x=2, y=3) and run to rest; return the run's trace and its result."""
    eng.edit(add=[(job, RDF.type, CLI.Job), (job, CLI.x, Literal(2)), (job, CLI.y, Literal(3))])
    names = []
    for _ in range(20):
        result = eng.step()
        names.append(result.application.operation.name if result.application else result.status)
        if result.status != "applied":
            break
    eng.refresh()
    frame = next(r for r in eng.sheet.subjects(RDF.type, REQ.Request) if (r, REQ.over, job) in eng.sheet)
    return {"trace": names, "total": eng.sheet.value(job, CLI.total),
            "answer": eng.sheet.value(frame, REQ.answer), "status": eng.sheet.value(frame, LR.status)}


def _show(tag: str, r: dict) -> None:
    print(f"    {tag:10} {' -> '.join(str(x) for x in r['trace'])}")
    print(f"               total={r['total']}  frame answer={r['answer']}  status={r['status']}")


def run() -> bool:
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        job = CLI.job1

        print("Part 1 -- the original: operations + the driver controller, picked by D34\n")
        old = run_scenario(original(tmp), job)
        _show("original", old)
        print("    -> three operations chosen by req:pendingFirst and the two-level scoring\n")

        print("Part 2 -- the migrated: the same decisions as action proposers\n")
        new = run_scenario(migrated(tmp), job)
        _show("migrated", new)
        print(f"    -> the run is unchanged (trace and result): {new == old}\n")

        print("Part 3 -- the finding: the driver's soft score is redundant here\n")
        nod = run_scenario(migrated(tmp, driver=False), job)
        _show("no driver", nod)
        print("    each step has exactly one applicable proposer, so applicability alone decides")
        print(f"    -> dropping the driver changes nothing: {nod == old}\n")

        ok = new == old and nod == old and old["total"] == Literal(5)
        print("PASS: call-protocol migrates to action proposers with the run unchanged; the controller "
              "was\n  redundant (applicability decides), so the migration drops it. This is the gate: "
              "what the\n  migration proves reducible, and nothing else, is what a cleanup may remove."
              if ok else "FAIL: the migration does not preserve the run.")
        return ok


def check() -> int:
    print("bench_migrate -- migrate call-protocol to action proposers; the run must be unchanged (domino.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
