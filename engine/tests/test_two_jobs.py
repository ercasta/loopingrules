"""examples/two-jobs: a probe of two independent intentions competing for one machine (Phase 2)."""

import shutil
from pathlib import Path

from rdflib import Namespace

from loopingrules.engine import Engine
from loopingrules.project import Project

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "two-jobs"
JOB = Namespace("https://example.org/job#")


def _engine(tmp_path, tag, favor=None):
    proj = tmp_path / tag
    shutil.copytree(EXAMPLE, proj, ignore=shutil.ignore_patterns(".lr"))
    eng = Engine(Project.load(proj))
    if favor:
        for c in eng.controllers:
            if c.name == favor:
                c.active = True
    return eng


def _run(eng):
    """Run to the end, returning (order jobs finished, most holders seen at once)."""
    order, most = [], 0
    for _ in range(40):
        result = eng.step()
        eng.refresh()
        if result.status != "applied":
            break
        most = max(most, len(list(eng.sheet.subjects(JOB.holds, JOB.Machine))))
        for job in (JOB.A, JOB.B):
            if job not in order and eng.sheet.value(job, JOB.result) is not None:
                order.append(job)
    return order, most


def test_both_jobs_finish_and_the_machine_is_a_single_slot(tmp_path):
    """Fairness and no deadlock: both jobs finish, and never two at the machine at once."""
    order, most = _run(_engine(tmp_path, "naive"))
    assert set(order) == {JOB.A, JOB.B}
    assert most <= 1


def test_a_priority_reorders_the_competition(tmp_path):
    """The naive driver serves by frame name (aFrame < bFrame → A); a priority flips it to B.

    This is Phase 2's "weighing independent intentions": today it is expressible only as a
    within-operation controller on the scarce answerer (rank its frames)."""
    naive, _ = _run(_engine(tmp_path, "naive"))
    assert naive[0] == JOB.A
    favored, _ = _run(_engine(tmp_path, "favorB", favor="serve job B's frame first"))
    assert favored[0] == JOB.B
