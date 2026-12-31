"""The `recipe` pack: an authored sequence with ifs, run by the engine (doc/notes/recipe.md).

A **recipe** is data (a program: steps, an asks, a branch); a **use** binds its **roles** and gives a
subject; the **interpreter** is a machine -- ordinary operations over the current step -- so a workflow is
an **assembly**: a recipe + role bindings + the skills it calls. The order is *found* (each precondition
gates), and an "if" is a **fact** the subject has.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from rdflib import Graph, Namespace, URIRef

from loopingrules.assemble import assemble_project
from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.vocab import LR

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
RC = Namespace("https://loopingrules.org/recipe#")
REQ = Namespace("https://loopingrules.org/request#")
EX = Namespace("urn:ex:")

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rc: <https://loopingrules.org/recipe#> . '
       '@prefix req: <https://loopingrules.org/request#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix ex: <urn:ex:> .\n')

PACKAGE = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix dcterms: <http://purl.org/dc/terms/> . '
           '@prefix rc: <https://loopingrules.org/recipe#> .\n'
           '<urn:lr:package:app> a lr:Package ; dcterms:title "app" ; lr:requires rc:Recipe , rc:Use .\n')

RESOLVERS = PFX + """
ex:gradesBig a lr:ActionProposer ; rdfs:label "grade: big" ;
  lr:where \"\"\"?r a req:Request ; req:wants ex:Grade ; req:over ?subject ; lr:status lr:Pending .
                ?subject ex:amount ?n . FILTER(?n > 5)
                FILTER NOT EXISTS { ?r req:answer ?a }\"\"\" ;
  lr:consideration [ rdfs:label "the amount is big" ;
                     lr:pattern "?r req:wants ex:Grade . ?subject ex:amount ?n" ; lr:weight 1 ] ;
  lr:combine lr:Sum ; lr:params "r" ;
  lr:insert "?r req:answer ex:big . ?subject ex:isBig true ." .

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

RECIPE = PFX + """
rc:grade a rc:Recipe ; rc:first rc:g1 .
rc:g1 a rc:Step ; rc:asks rc:probe ; rc:next rc:g2 .
rc:g2 a rc:Step ; rc:when rc:flag ; rc:then rc:g3 ; rc:else rc:g4 .
rc:g3 a rc:Step ; rc:asks rc:onThen .
rc:g4 a rc:Step ; rc:asks rc:onElse .
"""

SHEET = RECIPE + """
ex:job ex:amount 7 .
ex:u1 a rc:Use ; rc:recipe rc:grade ; rc:subject ex:job ;
  rc:probe ex:Grade ; rc:flag ex:isBig ; rc:onThen ex:Yes ; rc:onElse ex:No .
ex:u2 a rc:Use ; rc:recipe rc:grade ; rc:subject ex:job ;
  rc:probe ex:Grade ; rc:flag ex:isSmall ; rc:onThen ex:Yes ; rc:onElse ex:No .
"""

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


def _app(root: Path, sheet: str = SHEET) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    for pack in ("recipe", "requests"):
        shutil.copytree(EXAMPLES / pack, root / "layers" / pack)
    (root / "package.ttl").write_text(PACKAGE, encoding="utf-8")
    (root / "model.ttl").write_text(RESOLVERS, encoding="utf-8")
    (root / "sheet.ttl").write_text(PFX + sheet, encoding="utf-8")
    return Engine(Project.load(root, persist=False), approver=lambda _c: True)


def _label(eng: Engine, use: str):
    return eng.view.value(EX[use], EX.label)


# --- the pack: the interpreter is a machine (data) ------------------------------------------------

def test_the_pack_declares_the_interpreter_as_operations(tmp_path):
    eng = _app(tmp_path)
    ops = {p.name for p in eng.action_proposers if p.layer == "recipe"}
    assert {"start the use", "post the step's request", "advance to the next step",
            "take the branch's then arm", "take the branch's else arm", "finish the use"} <= ops


def test_the_pack_requires_the_request_waist(tmp_path):
    eng = _app(tmp_path)
    requires = set(eng.model.objects(URIRef("urn:lr:package:recipe"), LR.requires))
    assert {REQ.Request, REQ.Want} <= requires


def test_the_interpreter_names_no_domain():
    """The pack is domain-free: no domain word appears in it (a role binding supplies the domain)."""
    for f in (EXAMPLES / "recipe").glob("*.ttl"):
        text = f.read_text(encoding="utf-8").lower()
        assert "example.org" not in text and "urn:ex" not in text, f.name


# --- the run: a sequence with a branch ------------------------------------------------------------

def test_a_use_runs_the_sequence_to_the_end(tmp_path):
    eng = _app(tmp_path)
    eng.run(max_ticks=60)
    assert (EX.u1, RC.done, None) in eng.view            # the cursor is gone, the use is done
    assert eng.view.value(EX.u1, RC.at) is None


def test_the_branch_takes_the_then_arm_when_the_subject_has_the_fact(tmp_path):
    eng = _app(tmp_path)
    eng.run(max_ticks=60)
    assert str(_label(eng, "u1")) == "yes"               # rc:flag isBig; the job is big


def test_the_branch_takes_the_else_arm_otherwise(tmp_path):
    eng = _app(tmp_path)
    eng.run(max_ticks=60)
    assert str(_label(eng, "u2")) == "no"                # rc:flag isSmall; the job is not small


def test_the_role_binding_is_the_seam(tmp_path):
    """The same recipe over the same subject, two role bindings -> two different workflows."""
    eng = _app(tmp_path)
    eng.run(max_ticks=60)
    assert (str(_label(eng, "u1")), str(_label(eng, "u2"))) == ("yes", "no")


def test_a_use_starts_at_the_recipes_first_step(tmp_path):
    ttl = RECIPE + ("ex:job ex:amount 7 ."
                    "ex:u a rc:Use ; rc:recipe rc:grade ; rc:subject ex:job ;"
                    "  rc:probe ex:Grade ; rc:flag ex:isBig ; rc:onThen ex:Yes ; rc:onElse ex:No .")
    eng = _app(tmp_path, ttl)
    assert not (EX.u, RC.at, None) in eng.view           # nothing yet
    eng.step()                                            # rc:start
    assert (EX.u, RC.at, RC.g1) in eng.view


def test_the_run_is_interruptible_between_steps(tmp_path):
    eng = _app(tmp_path)
    for _ in range(4):
        eng.step()
    assert list(eng.view.subjects(REQ.wants, EX.Grade))   # a frame is pending
    assert not (EX.u1, RC.done, None) in eng.view
    eng.run(max_ticks=60)
    assert str(_label(eng, "u1")) == "yes" and (EX.u1, RC.done, None) in eng.view


# --- the assembler lands the workflow -------------------------------------------------------------

def test_the_assembler_lands_a_use_from_a_description(tmp_path):
    """The workflow is an assembly: the assembler lands the use + its role bindings from a description."""
    _app(tmp_path, RECIPE + "ex:job ex:amount 7 .")
    (tmp_path / "assemble.ttl").write_text(ASSEMBLE, encoding="utf-8")
    result = assemble_project(tmp_path)
    written = Graph().parse(tmp_path / "assembled.ttl", format="turtle")
    assert (EX.job, RC.recipe, RC.grade) in written       # the landing wrote the use and its bindings
    assert (EX.job, RC.flag, EX.isBig) in written
    assert result.landed
    eng = Engine(Project.load(tmp_path, persist=False), approver=lambda _c: True)
    eng.run(max_ticks=60)
    assert str(_label(eng, "job")) == "yes"               # the landed use runs and branches
