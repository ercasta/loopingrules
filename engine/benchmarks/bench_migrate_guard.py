"""bench_migrate_guard -- migrate an operation's guard (`lr:requires`).

    engine/.venv/Scripts/python engine/benchmarks/bench_migrate_guard.py --check

The sixth migration (doc/notes/domino.md, order-of-work step 3). The design table puts
`lr:requires` on the refactor list -- "re-expressed as hard considerations / checks". This bench
asks what a guard is, on the tutorial's real unlock: `tut:introduce` is *"unlocked in lesson 5"*, an
`lr:requires [ rdfs:label "unlocked in lesson 5" ; lr:ask "...#k >= 5" ]` that blocks the operation
until the learner has reached that lesson.

A guard (D22) is a named ASK pattern, **checked per parameter tuple with the parameters bound**: it
does not change the action, it only says whether one may be taken. A **hard consideration** is the
same thing -- a pattern folded into the action proposer's *anchor*, so a candidate exists only where
it holds. So the migration is a direct rewrite, and it finds:

  - **a guard is a hard consideration.** The `lr:ask` becomes `lr:consideration [ lr:pattern "..." ;
    lr:hard true ]`; the anchor is the `where` and the guard joined, exactly as D22 already evaluates
    them together. The run is unchanged: blocked in lesson 4, applied in lesson 5.
  - **a guard that shares no variable with the `where` becomes a cartesian join** -- a global
    precondition. (Here the guard reads the lesson, the `where` reads the people: no join key, so the
    anchor is their product. Cheap, because both sides are small; worth naming.)
  - **the guard's *label* is lost.** A guard names itself ("unlocked in lesson 5"), and the old path
    could list a matched-but-blocked application with that reason -- the UI's "blocked by: ...". A hard
    consideration that fails simply yields no candidate, so the *explanation* has no home in the new
    form. That residue is real, and it is the one thing to give a home (a judge, or the router).

Falsifier, in ``--check``: the migrated model does not load or run; the applied/blocked outcome
differs from the original at either lesson; or the old guard does not in fact name a blocked reason
that the new form drops.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Namespace, RDFS

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
EXAMPLES = ENGINE.parent / "examples"
sys.path.insert(0, str(ENGINE))

from loopingrules.engine import Engine  # noqa: E402
from loopingrules.operations import enumerate_applications  # noqa: E402
from loopingrules.project import Project  # noqa: E402
from loopingrules.vocab import LR  # noqa: E402

EXAMPLE = EXAMPLES / "tutorial"
TUT = Namespace("https://loopingrules.org/tutorial#")
EX = Namespace("https://example.org/")

PFX = ("@prefix lr:   <https://loopingrules.org/ns#> .\n"
       "@prefix tut:  <https://loopingrules.org/tutorial#> .\n"
       "@prefix ex:   <https://example.org/> .\n"
       "@prefix sh:   <http://www.w3.org/ns/shacl#> .\n"
       "@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .\n"
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n\n")

# tut:introduce, verbatim from examples/tutorial/model.ttl (see the drift guard in run()).
INTRODUCE_WHERE = """ ?a ex:knows ?b ; ex:name ?aName . ?b ex:name ?bName .
    FILTER NOT EXISTS { ?a ex:introduced ?b }
    BIND(CONCAT(?aName, " has been introduced to ", ?bName, ".") AS ?text) """
INTRODUCE_GUARD = "tut:progress tut:current ?l . ?l tut:order ?k . FILTER(?k >= 5)"
INTRODUCE_LABEL = "unlocked in lesson 5"
INTRODUCE_INSERT = """ ?a ex:introduced ?b .
    [] lr:channel lr:out ; a lr:Say ; lr:text ?text . """

SHAPES = '''
ex:PersonShape a sh:NodeShape ;
  sh:targetClass ex:Person ;
  sh:property [ sh:path ex:name ; sh:minCount 1 ; sh:maxCount 1 ; sh:datatype xsd:string ] .
'''

# --- the original: the operation, gated by a named guard (D22) -------------------------
ORIGINAL_MODEL = PFX + SHAPES + f'''
tut:introduce a lr:Operation ; rdfs:label "introduce" ;
  lr:params "a b" ;
  lr:where """{INTRODUCE_WHERE}""" ;
  lr:requires [ rdfs:label "{INTRODUCE_LABEL}" ; lr:ask """{INTRODUCE_GUARD}""" ] ;
  lr:insert """{INTRODUCE_INSERT}""" .
'''

# --- the migrated: the same guard, folded into the anchor as a hard consideration ------
MIGRATED_MODEL = PFX + SHAPES + f'''
tut:introduce a lr:ActionProposer ; rdfs:label "introduce" ;
  lr:combine lr:Sum ; lr:params "a b" ;
  lr:consideration [ lr:pattern """{INTRODUCE_WHERE}""" ; lr:hard true ] ;
  lr:consideration [ lr:pattern """{INTRODUCE_GUARD}""" ; lr:hard true ] ;
  lr:insert """{INTRODUCE_INSERT}""" .
'''


def sheet(order: int) -> str:
    return PFX + f'''
ex:ada a ex:Person ; ex:name "Ada" .
ex:bob a ex:Person ; ex:name "Bob" .
ex:ada ex:knows ex:bob .
tut:L{order} a tut:Reading ; tut:order {order} .
tut:progress tut:current tut:L{order} .
'''


def project(tmp: Path, *, migrated: bool, order: int) -> Project:
    proj = Path(tempfile.mkdtemp(dir=tmp)) / "tutorial"
    proj.mkdir()
    (proj / "sheet.ttl").write_text(sheet(order))
    (proj / "model.ttl").write_text(MIGRATED_MODEL if migrated else ORIGINAL_MODEL)
    return Project.load(proj, persist=False)


def scenario(tmp: Path, *, migrated: bool, order: int) -> dict:
    proj = project(tmp, migrated=migrated, order=order)
    eng = Engine(proj)
    # The old guard's explanation: a matched-but-blocked application, with its named reason.
    blocked = sorted(v["message"] for a in enumerate_applications(eng.sheet, eng.operations, eng.model)
                     if not a.valid for v in a.violations)
    trace = []
    for _ in range(20):
        result = eng.step()
        if result.status != "applied":
            break
        trace.append(result.application.operation.name)
    eng.refresh()
    introduced = (EX.ada, EX.introduced, EX.bob) in eng.sheet
    return {"trace": trace, "introduced": introduced, "blocked": blocked}


def _show(tag: str, r: dict) -> None:
    print(f"    {tag:14} introduced {str(r['introduced']):5}   {len(r['trace'])} move(s)   "
          f"blocked by: {r['blocked'] or '--'}")


def _example_introduce() -> tuple[str, str, str]:
    """tut:introduce's where, guard ask and label, read from the example."""
    g = Graph()
    g.parse(EXAMPLE / "model.ttl")
    where = " ".join(str(g.value(TUT.introduce, LR.where)).split())
    node = next(g.objects(TUT.introduce, LR.requires))
    ask = " ".join(str(g.value(node, LR.ask)).split())
    label = str(g.value(node, RDFS.label))
    return where, ask, label


def run() -> bool:
    where, ask, label = _example_introduce()
    assert " ".join(INTRODUCE_WHERE.split()) == where, "INTRODUCE_WHERE drifted from examples/tutorial"
    assert " ".join(INTRODUCE_GUARD.split()) == ask, "INTRODUCE_GUARD drifted from examples/tutorial"
    assert INTRODUCE_LABEL == label, "INTRODUCE_LABEL drifted from examples/tutorial"

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)

        print("Part 1 -- the original: an operation gated by a named guard (lr:requires, D22)\n")
        old4 = scenario(tmp, migrated=False, order=4)
        old5 = scenario(tmp, migrated=False, order=5)
        _show("lesson 4", old4)
        _show("lesson 5", old5)
        print("    -> blocked before the lesson (with its reason), taken after it\n")

        print("Part 2 -- the migrated: the guard is a hard consideration folded into the anchor\n")
        new4 = scenario(tmp, migrated=True, order=4)
        new5 = scenario(tmp, migrated=True, order=5)
        _show("lesson 4", new4)
        _show("lesson 5", new5)
        same = (old4["introduced"] == new4["introduced"] and old5["introduced"] == new5["introduced"]
                and old5["trace"] == new5["trace"])
        print(f"    -> the outcome is unchanged at both lessons: {same}\n")

        print("Part 3 -- the finding: a guard is a hard consideration -- and its label is lost\n")
        print("    1. the guard is a hard consideration -- lr:ask becomes lr:consideration")
        print("       [ lr:pattern ... ; lr:hard true ], the anchor being where and guard joined,")
        print("       exactly as D22 evaluates them together. Blocked in 4, applied in 5: unchanged.")
        print("    2. with no shared variable the guard is a cartesian join -- a global precondition")
        print("       (here the guard reads the lesson, the where the people: no join key). Cheap,")
        print("       both sides small, but worth naming.")
        print("    3. the guard's label is lost -- a hard consideration that fails yields no candidate,")
        print("       so the old 'blocked by: unlocked in lesson 5' explanation has no home.\n")

        named = old4["blocked"] == [INTRODUCE_LABEL]
        dropped = new4["blocked"] == []
        print(f"    the old guard names its blocked reason: {named}")
        print(f"    the hard consideration drops it: {dropped}\n")

        ok = same and old4["introduced"] is False and old5["introduced"] and named and dropped
        print("PASS: a guard migrates to a hard consideration -- the block and the take are unchanged;"
              "\n  and the finding is the residue: the guard's label has no home in a hard consideration."
              if ok else "FAIL: the guard does not migrate faithfully, or the label is not lost.")
        return ok


def check() -> int:
    print("bench_migrate_guard -- migrate lr:requires to a hard consideration; the block is unchanged (domino.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
