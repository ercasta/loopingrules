"""bench_migrate_two_jobs -- migrate two-jobs to action proposers (Phase 2 negotiation).

    engine/.venv/Scripts/python engine/benchmarks/bench_migrate_two_jobs.py --check

The third migration (doc/notes/domino.md; orchestration.md §9, Phase 2). Unlike `call-protocol`,
here the soft score **decides**: two frames compete for one machine, so there is a real tie to break
-- and, unlike `folder-scan`, the tie is between two *requesters*, not two strategies of one model.

It finds three things:

  1. **the soft driver returns.** At the first tick two actions apply (grant *job A's* frame, grant
     *job B's* frame), and the score is what picks between them. `call-protocol`'s driver did no work
     because only one action ever applied; here the score is load-bearing.
  2. **the per-requester weight is now sheet *data*.** The old model hard-coded the priority as a
     controller (`job:serveBFirst`, a within-operation controller on the answerer, keyed to B). The
     migration reads `?job job:servePriority ?w` as a consideration's **value**, so "weigh independent
     intentions" is a fact you *write* -- the Phase 2 successor to *wrap, don't amend*.
  3. **the explicit stop op is redundant.** The old run ends `stopped` on `job:wait` (an empty no-op,
     D21); the action-proposer model stops by itself (nothing above the floor), so `job:wait` is gone.

Falsifier, in ``--check``: the migrated model does not load or run; the applied moves or the finish
order differ from the original (naive *and* steered); the per-requester weight does not reorder; or the
machine is ever held by two jobs at once.
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from rdflib import Literal, Namespace

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
EXAMPLES = ENGINE.parent / "examples"
sys.path.insert(0, str(ENGINE))

from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402

EXAMPLE = EXAMPLES / "two-jobs"
JOB = Namespace("https://example.org/job#")

PFX = ("@prefix lr:   <https://loopingrules.org/ns#> .\n"
       "@prefix job:  <https://example.org/job#> .\n"
       "@prefix req:  <https://loopingrules.org/request#> .\n"
       "@prefix sh:   <http://www.w3.org/ns/shacl#> .\n"
       "@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .\n"
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n\n")

# --- the migrated model: the two moves become action proposers -----------------------------------
# job:use keeps its score (the "automatic" controller's +2) as the anchor's weight; job:wait is gone.
MIGRATED_MODEL = PFX + '''
job:JobShape a sh:NodeShape ; sh:targetClass job:Job ;
  sh:property [ sh:path job:x ; sh:maxCount 1 ; sh:datatype xsd:integer ] ;
  sh:property [ sh:path job:result ; sh:maxCount 1 ; sh:datatype xsd:integer ] .

job:use a lr:ActionProposer ; rdfs:label "work, then release the machine" ;
  lr:combine lr:Sum ;
  lr:consideration [ lr:pattern """ ?job a job:Job ; job:holds job:Machine ; job:x ?x .
                                ?frame a req:Request ; req:over ?job ; req:wants job:Machine ;
                                   lr:status lr:Done ; req:answer true .
                                FILTER NOT EXISTS { ?job job:result ?r }
                                BIND(xsd:integer(?x * 2) AS ?d) """
                     ; lr:weight 2 ; lr:hard true ] ;
  lr:params "job" ;
  lr:delete "?job job:holds job:Machine ." ;
  lr:insert "?job job:result ?d ." .
'''

# --- the machine (the scarce answerer) -- its operation becomes an action proposer ----------------
# Three considerations, the old scores made explicit:
#   the anchor (weight 2, the "automatic" step score);
#   the naive driver `req:pendingFirst` as a *consideration* (weight 5) -- a constant here, so it only
#     matters against a non-serving op, and the stop op is gone (finding 3);
#   the **per-requester weight** -- `?job job:servePriority ?w` read as a value, so a priority is data
#     (finding 2). Absent, it contributes 0.
MIGRATED_MACHINE = PFX + '''
job:Machine a req:Interface ; req:servedBy job:grant .

job:grant a lr:ActionProposer ; rdfs:label "grant the machine" ;
  lr:combine lr:Sum ;
  lr:consideration [ lr:pattern """ ?frame a req:Request ; req:wants job:Machine ; req:over ?job ; lr:status lr:Pending .
                                FILTER NOT EXISTS { ?other job:holds job:Machine } """
                     ; lr:weight 2 ; lr:hard true ] ;
  lr:consideration [ lr:pattern "?frame lr:status lr:Pending" ; lr:weight 5 ] ;
  lr:consideration [ lr:pattern "?frame req:over ?job . ?job job:servePriority ?w"
                     ; lr:value "?w" ; lr:weight 1 ] ;
  lr:params "frame" ;
  lr:delete "?frame lr:status lr:Pending ." ;
  lr:insert "?frame req:answer true ; lr:status lr:Done . ?job job:holds job:Machine ." .
'''

# The protocol layer keeps the frame's shape; the naive driver is gone (its +5 is a consideration now).
MIGRATED_REQUESTS = PFX + '''
req:RequestShape a sh:NodeShape ; sh:targetClass req:Request ;
  sh:property [ sh:path req:wants  ; sh:maxCount 1 ] ;
  sh:property [ sh:path req:over   ; sh:maxCount 1 ] ;
  sh:property [ sh:path req:caller ; sh:maxCount 1 ] ;
  sh:property [ sh:path lr:status  ; sh:maxCount 1 ] ;
  sh:property [ sh:path req:answer ] .
'''


def project(tmp: Path, *, migrated: bool) -> Project:
    proj = Path(tempfile.mkdtemp(dir=tmp)) / "two-jobs"
    shutil.copytree(EXAMPLE, proj, ignore=shutil.ignore_patterns(".lr"))
    if migrated:
        (proj / "model.ttl").write_text(MIGRATED_MODEL)
        (proj / "controllers.ttl").write_text("# migrated: the controllers are the proposers' considerations\n")
        (proj / "layers" / "machine" / "machine.ttl").write_text(MIGRATED_MACHINE)
        (proj / "layers" / "requests" / "requests.ttl").write_text(MIGRATED_REQUESTS)
    return Project.load(proj)


def run_scenario(tmp: Path, *, migrated: bool, favor: str | None = None,
                 priority: int | None = None) -> dict:
    eng = Engine(project(tmp, migrated=migrated))
    if favor:  # the original's steering: switch on a controller (the priority keyed to B)
        for c in eng.controllers:
            if c.name == favor:
                c.active = True
    if priority is not None:  # the migrated steering: write a fact the answerer reads
        eng.edit(add=[(JOB.B, JOB.servePriority, Literal(priority))])
    trace, order, most, end = [], [], 0, "done"
    for _ in range(40):
        result = eng.step()
        eng.refresh()
        end = result.status
        if end != "applied":
            break
        trace.append(result.application.operation.name)
        most = max(most, len(list(eng.sheet.subjects(JOB.holds, JOB.Machine))))
        for job in (JOB.A, JOB.B):
            if job not in order and eng.sheet.value(job, JOB.result) is not None:
                order.append(job)
    return {"trace": trace, "order": [str(j).rsplit("#", 1)[-1] for j in order], "most": most, "end": end}


def _show(tag: str, r: dict) -> None:
    print(f"    {tag:10} {' -> '.join(r['trace'])}  ; finished {r['order']}  "
          f"(held at most {r['most']}, ended {r['end']})")


def run() -> bool:
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)

        print("Part 1 -- the original: two operations + controllers (the naive driver)\n")
        old = run_scenario(tmp, migrated=False)
        _show("naive", old)
        olds = run_scenario(tmp, migrated=False, favor="serve job B's frame first")
        _show("steer B", olds)
        print("    -> the close one wins by frame name (aFrame < bFrame); a controller flips it to B\n")

        print("Part 2 -- the migrated: the same decisions as action proposers\n")
        new = run_scenario(tmp, migrated=True)
        _show("naive", new)
        news = run_scenario(tmp, migrated=True, priority=2)
        _show("steer B", news)
        print(f"    -> the packed run is unchanged (moves + order): {new['trace'] == old['trace'] and new['order'] == old['order']}")
        print(f"    -> the steered run is unchanged: {news['trace'] == olds['trace'] and news['order'] == olds['order']}\n")

        print("Part 3 -- the finding: the soft score returns, made into data\n")
        print("    1. the soft driver returns -- at tick 0 two actions apply (grant A's frame, grant")
        print("       B's frame); the score picks. call-protocol's driver was redundant (one action).")
        print("    2. the per-requester weight is now sheet data -- job:B job:servePriority 2, read as a")
        print("       consideration's value, replaces the hand-written controller job:serveBFirst.")
        print("    3. the stop op is redundant -- the old run ends on the empty no-op job:wait (D21);")
        print("       the action model stops by itself (nothing above the floor).\n")

        reorders = old["order"] == ["A", "B"] and olds["order"] == ["B", "A"] \
            and new["order"] == ["A", "B"] and news["order"] == ["B", "A"]
        single_slot = all(x["most"] <= 1 for x in (old, new, olds, news))
        same_moves = (new["trace"] == old["trace"] and news["trace"] == olds["trace"])
        stops_byte = old["end"] == "stopped" and new["end"] == "done"
        print(f"    the priority reorders the competition: {reorders}")
        print(f"    the machine is a single slot throughout: {single_slot}")
        print(f"    the stop differs (old stopped on job:wait, the action model rests): {stops_byte}\n")

        ok = reorders and single_slot and same_moves and stops_byte
        print("PASS: two-jobs migrates to action proposers -- the soft score returns (a real tie), the"
              "\n  per-requester weight becomes sheet data, and the explicit stop op is no longer needed."
              if ok else "FAIL: the migration does not preserve the competition, or the stop finding fails.")
        return ok


def check() -> int:
    print("bench_migrate_two_jobs -- migrate two-jobs; the competition must be unchanged (domino.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
