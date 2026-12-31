"""bench_recipe -- an authored sequence with ifs, run by the engine (doc/notes/recipe.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_recipe.py --check

The question: **if a skill or a prompt hands over the sequence of operations, with some "ifs", can the
engine run it?** Yes -- the mechanism is the request/frame protocol (doc/notes/orchestration.md) plus a
small **interpreter**, and the interpreter is a **machine**: ordinary operations over the current step
(doc/notes/patterns.md section 4). So a workflow is an **assembly** -- a recipe (the program) + its role
bindings + the skills it calls.

  - a recipe is **data** (`rc:Recipe` / `rc:Step` / `rc:Role`); a **use** binds its roles and gives a
    subject; the interpreter posts one **request** per ask step, advances when it is answered, and
    **branches on a fact**;
  - the **order is found, not written** -- each operation's precondition gates it, so the tick sequences
    them;
  - the **role binding is the seam** -- the same recipe bound differently is a different workflow; a role
    binding is a **cost-0 reading**, so the **assembler** binds it.

Falsifiers, in `--check`:
  F1  the interpreter is not a machine: its operations are not data (a step kind would need an engine edit).
  F2  a step is skipped, or run out of order.
  F3  the branch takes the wrong arm for a fact the subject has (or lacks).
  F4  the role binding is not the seam: the same recipe cannot run a second use by rebinding its roles.
  F5  the workflow is not assembled: the use is hand-written, not landed by the assembler.
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef  # noqa: E402

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules.assemble import assemble_project  # noqa: E402
from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402
from loopingrules.vocab import LR  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
RC = Namespace("https://loopingrules.org/recipe#")
REQ = Namespace("https://loopingrules.org/request#")
EX = Namespace("urn:ex:")

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rc: <https://loopingrules.org/recipe#> . '
       '@prefix req: <https://loopingrules.org/request#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix ex: <urn:ex:> .\n')

PACKAGE = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix dcterms: <http://purl.org/dc/terms/> . '
           '@prefix rc: <https://loopingrules.org/recipe#> .\n'
           '<urn:lr:package:app> a lr:Package ; dcterms:title "app" ;\n'
           "  lr:requires rc:Recipe , rc:Use .\n")

# The domain: two skills that answer a request, one of which leaves a **fact** for the branch to read.
RESOLVERS = PFX + """
ex:gradesBig a lr:ActionProposer ; rdfs:label "grade: big" ;
  lr:where \"\"\"?r a req:Request ; req:wants ex:Grade ; req:over ?subject ; lr:status lr:Pending .
                ?subject ex:amount ?n . FILTER(?n > 5)
                FILTER NOT EXISTS { ?r req:answer ?a }\"\"\" ;
  lr:consideration [ rdfs:label "the amount is big" ;
                     lr:pattern "?r req:wants ex:Grade . ?subject ex:amount ?n" ; lr:weight 1 ] ;
  lr:combine lr:Sum ; lr:params "r" ;
  lr:insert "?r req:answer ex:big . ?subject ex:isBig true ." .

ex:gradesSmall a lr:ActionProposer ; rdfs:label "grade: small" ;
  lr:where \"\"\"?r a req:Request ; req:wants ex:Grade ; req:over ?subject ; lr:status lr:Pending .
                ?subject ex:amount ?n . FILTER(?n <= 5)
                FILTER NOT EXISTS { ?r req:answer ?a }\"\"\" ;
  lr:consideration [ rdfs:label "the amount is small" ;
                     lr:pattern "?r req:wants ex:Grade . ?subject ex:amount ?n" ; lr:weight 1 ] ;
  lr:combine lr:Sum ; lr:params "r" ;
  lr:insert "?r req:answer ex:small . ?subject ex:isSmall true ." .

ex:answersYes a lr:ActionProposer ; rdfs:label "answer: yes" ;
  lr:where \"\"\"?r a req:Request ; req:wants ex:Yes ; req:over ?subject ; req:caller ?use ;
                lr:status lr:Pending . FILTER NOT EXISTS { ?r req:answer ?a }\"\"\" ;
  lr:consideration [ rdfs:label "a yes is wanted" ; lr:pattern "?r req:wants ex:Yes" ; lr:weight 1 ] ;
  lr:combine lr:Sum ; lr:params "r" ;
  lr:insert \"\"\"?r req:answer true . ?use ex:label "yes" .\"\"\" .

ex:answersNo a lr:ActionProposer ; rdfs:label "answer: no" ;
  lr:where \"\"\"?r a req:Request ; req:wants ex:No ; req:over ?subject ; req:caller ?use ;
                lr:status lr:Pending . FILTER NOT EXISTS { ?r req:answer ?a }\"\"\" ;
  lr:consideration [ rdfs:label "a no is wanted" ; lr:pattern "?r req:wants ex:No" ; lr:weight 1 ] ;
  lr:combine lr:Sum ; lr:params "r" ;
  lr:insert \"\"\"?r req:answer true . ?use ex:label "no" .\"\"\" .
"""

# The recipe: ask the grade, then a branch on a fact, then one of two closing asks.
RECIPE = PFX + """
rc:grade a rc:Recipe ; rc:first rc:g1 .
rc:g1 a rc:Step ; rc:asks rc:probe ; rc:next rc:g2 .
rc:g2 a rc:Step ; rc:when rc:flag ; rc:then rc:g3 ; rc:else rc:g4 .
rc:g3 a rc:Step ; rc:asks rc:onThen .
rc:g4 a rc:Step ; rc:asks rc:onElse .
"""

# Two uses of the *same* recipe over the *same* subject, differing only in the role binding rc:flag.
SHEET = RECIPE + """
ex:job ex:amount 7 .
ex:u1 a rc:Use ; rc:recipe rc:grade ; rc:subject ex:job ;
  rc:probe ex:Grade ; rc:flag ex:isBig ; rc:onThen ex:Yes ; rc:onElse ex:No .
ex:u2 a rc:Use ; rc:recipe rc:grade ; rc:subject ex:job ;
  rc:probe ex:Grade ; rc:flag ex:isSmall ; rc:onThen ex:Yes ; rc:onElse ex:No .
"""

# A description + a landing: the assembler *lands* the use (the workflow is an assembly).
ASSEMBLE = PFX + """
ex:landsUse a rl:Rule ; rl:law rl:Judge ;
  rl:when ( [ rl:s rl:v:j ; rl:p rdf:type ; rl:o ex:Job ]
            [ rl:s rl:v:j ; rl:p ex:flag ; rl:o rl:v:f ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:j ; rl:p rdf:type   ; rl:o rc:Use ] ]
            [ rl:add [ rl:s rl:v:j ; rl:p rc:recipe ; rl:o rc:grade ] ]
            [ rl:add [ rl:s rl:v:j ; rl:p rc:subject ; rl:o rl:v:j ] ]
            [ rl:add [ rl:s rl:v:j ; rl:p rc:probe ; rl:o ex:Grade ] ]
            [ rl:add [ rl:s rl:v:j ; rl:p rc:flag ; rl:o rl:v:f ] ]
            [ rl:add [ rl:s rl:v:j ; rl:p rc:onThen ; rl:o ex:Yes ] ]
            [ rl:add [ rl:s rl:v:j ; rl:p rc:onElse ; rl:o ex:No ] ] ) .

ex:job a ex:Job ; ex:flag ex:isBig .
ex:job ex:amount 7 .
"""
DESCRIBED = RECIPE + "ex:job ex:amount 7 .\n"


def _app(root: Path, sheet: str = SHEET, model: str = RESOLVERS) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    for pack in ("recipe", "requests"):
        shutil.copytree(EXAMPLES / pack, root / "layers" / pack)
    (root / "package.ttl").write_text(PACKAGE, encoding="utf-8")
    (root / "model.ttl").write_text(model, encoding="utf-8")
    (root / "sheet.ttl").write_text(PFX + sheet, encoding="utf-8")
    return Engine(Project.load(root, persist=False), approver=lambda _c: True)


def _label(eng: Engine, use) -> object:
    return eng.view.value(EX[use], EX.label)


def _done(eng: Engine, use) -> bool:
    return (EX[use], RC.done, None) in eng.view


def run() -> bool:
    ok = True
    with tempfile.TemporaryDirectory() as d:
        root = Path(d) / "app"
        eng = _app(root)

        print("The `recipe` pack: an authored sequence with ifs, run by the engine.\n")
        print("Part 1 -- the interpreter is a machine (data), not code [F1]\n")
        package = URIRef("urn:lr:package:recipe")
        provides = set(eng.model.objects(package, LR.provides))
        requires = set(eng.model.objects(package, LR.requires))
        ops = {p.name for p in eng.action_proposers if p.layer == "recipe"}
        pack_ok = ({"Recipe", "Use"} <= {str(x).rsplit("#", 1)[-1] for x in provides}
                   and {REQ.Request, REQ.Want} <= requires
                   and {"start the use", "post the step's request", "advance to the next step",
                        "take the branch's then arm", "take the branch's else arm",
                        "finish the use"} <= ops
                   and eng.algorithm_notes() == {})
        print(f"    the pack provides {len(provides)} places and requires {len(requires)}; "
              f"the interpreter is {len(ops)} ordinary operations")
        print(f"    -> the interpreter is data -- a machine, not code in the loop [F1]: {pack_ok}\n")
        ok = ok and pack_ok

        print("Part 2 -- a use runs the sequence: ask, branch, ask, finish [F2]\n")
        eng.run(max_ticks=60)
        u1, u2 = _label(eng, "u1"), _label(eng, "u2")
        finished = _done(eng, "u1") and _done(eng, "u2")
        print(f"    ex:job ex:amount 7 -> the grade skill wrote ex:isBig")
        print(f"    u1 finishes {_done(eng, 'u1')} label {u1};  u2 finishes {_done(eng, 'u2')} label {u2}")
        print(f"    -> the sequence ran to the end, and the cursor is gone [F2]: {finished}\n")
        ok = ok and finished and u1 is not None and u2 is not None

        print("Part 3 -- the role binding is the seam: same recipe, two workflows [F3, F4]\n")
        expect = str(u1) == "yes" and str(u2) == "no"
        print(f"    u1 binds rc:flag ex:isBig   -> the subject has ex:isBig   -> the then arm -> {u1}")
        print(f"    u2 binds rc:flag ex:isSmall -> the subject lacks ex:isSmall -> the else arm -> {u2}")
        print(f"    -> rebinding a role is a different workflow, on the same skills [F3, F4]: {expect}\n")
        ok = ok and expect

        print("Part 4 -- the workflow is an assembly: the assembler lands the use [F5]\n")
        assembled = Path(d) / "assembled"
        assembled.mkdir(parents=True, exist_ok=True)
        for pack in ("recipe", "requests"):
            shutil.copytree(EXAMPLES / pack, assembled / "layers" / pack)
        (assembled / "package.ttl").write_text(PACKAGE, encoding="utf-8")
        (assembled / "model.ttl").write_text(RESOLVERS, encoding="utf-8")
        (assembled / "sheet.ttl").write_text(PFX + DESCRIBED, encoding="utf-8")
        (assembled / "assemble.ttl").write_text(ASSEMBLE, encoding="utf-8")
        result = assemble_project(assembled)
        written = Graph().parse(assembled / "assembled.ttl", format="turtle")
        landed = (EX.job, RC.recipe, RC.grade) in written and (EX.job, RC.flag, EX.isBig) in written
        eng2 = Engine(Project.load(assembled, persist=False), approver=lambda _c: True)
        eng2.run(max_ticks=60)
        ran = str(_label(eng2, "job")) == "yes"
        print(f"    a description (ex:job a ex:Job ; ex:flag ex:isBig) + one landing -> "
              f"{len(result.landed)} triples")
        print(f"    the landed use runs and branches -> label {_label(eng2, 'job')}")
        print(f"    -> the workflow is landed, not hand-written [F5]: {landed and ran}\n")
        ok = ok and landed and ran

        print("Part 5 -- interruption: stop between steps, resume, finish\n")
        eng3 = _app(Path(d) / "interrupt")
        for _ in range(4):
            eng3.step()
        pending = list(eng3.view.subjects(REQ.wants, EX.Yes)) + list(eng3.view.subjects(REQ.wants, EX.Grade))
        mid = bool(pending) and not _done(eng3, "u1") and not _done(eng3, "u2")
        eng3.run(max_ticks=60)
        resumed = str(_label(eng3, "u1")) == "yes" and _done(eng3, "u1")
        print(f"    after 4 ticks a request is pending and no use is done: {mid}")
        print(f"    run to rest: u1 label {_label(eng3, 'u1')}, done {_done(eng3, 'u1')}")
        print(f"    -> the frame is sheet state, so a stop resumes and finishes: {mid and resumed}\n")
        ok = ok and mid and resumed

        print("The ledger\n")
        print("    an authored sequence with ifs is **data**: a recipe (the program) + the interpreter\n"
              "    (a machine) + the role bindings (a use). The engine runs it, one step per tick; the\n"
              "    order is *found* from the preconditions, and an 'if' is a *fact* a tool can leave.\n")

    print("PASS: the recipe pack runs an authored sequence with ifs, bound by roles, and the assembler"
          if ok else "FAIL: the recipe did not run.")
    if ok:
        print("  lands the workflow. The interpreter is a machine; a workflow is an assembly.")
    return ok


def check() -> int:
    print("bench_recipe -- an authored sequence with ifs, run by the engine (doc/notes/recipe.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
