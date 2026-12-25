"""examples/call-protocol: two models talking through a request (doc/notes/orchestration.md)."""

import shutil
from pathlib import Path

from rdflib import RDF, Literal, Namespace

from loopingrules.engine import Engine
from loopingrules.project import Project, mint
from loopingrules.vocab import LR

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "call-protocol"
CLI = Namespace("https://example.org/cli#")
REQ = Namespace("https://loopingrules.org/request#")


def _engine(tmp_path):
    proj = tmp_path / "call protocol"
    shutil.copytree(EXAMPLE, proj, ignore=shutil.ignore_patterns(".lr"))
    return Engine(Project.load(proj), approver=lambda call: True)


def _frames(eng, job):
    """The request frames posted over this job."""
    return [r for r in eng.sheet.subjects(RDF.type, REQ.Request) if (r, REQ.over, job) in eng.sheet]


def test_a_callee_answers_and_the_caller_resumes(tmp_path):
    eng = _engine(tmp_path)
    job = mint()
    eng.edit(add=[(job, RDF.type, CLI.Job), (job, CLI.x, Literal(2)), (job, CLI.y, Literal(3))])

    assert eng.run(max_ticks=20).status == "done"
    eng.refresh()

    assert eng.sheet.value(job, CLI.total) == Literal(5)
    [frame] = _frames(eng, job)  # exactly one frame, and it is kept (not deleted)
    assert (frame, REQ.answer, Literal(5)) in eng.sheet
    assert eng.sheet.value(frame, LR.status) == LR.Done


def test_the_run_is_interruptible_between_steps(tmp_path):
    eng = _engine(tmp_path)
    job = mint()
    eng.edit(add=[(job, RDF.type, CLI.Job), (job, CLI.x, Literal(2)), (job, CLI.y, Literal(3))])

    # one tick: the caller posts the request. The frame waits (Pending); nothing else can run.
    assert eng.step().status == "applied"
    [frame] = _frames(eng, job)
    assert eng.sheet.value(frame, LR.status) == LR.Pending
    assert not list(eng.sheet.objects(job, CLI.total))

    # interrupt: the user edits an input mid-run. The pending frame persists; the run resumes.
    eng.edit(add=[(job, CLI.y, Literal(10))], remove=[(job, CLI.y, Literal(3))])
    assert eng.run(max_ticks=20).status == "done"
    eng.refresh()
    assert eng.sheet.value(job, CLI.total) == Literal(12)
