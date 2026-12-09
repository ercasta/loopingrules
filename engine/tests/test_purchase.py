"""examples/purchase: a second app over core, reused unchanged (the second-app rule, grounding §5)."""

import shutil
from pathlib import Path

from rdflib import RDF, Literal, Namespace

from loopingrules.engine import Engine
from loopingrules.project import Project, mint
from loopingrules.vocab import LR

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
EXAMPLE = EXAMPLES / "purchase"
BUY = Namespace("https://example.org/buy#")
REQ = Namespace("https://loopingrules.org/request#")


def _engine(tmp_path):
    proj = tmp_path / "purchase"
    shutil.copytree(EXAMPLE, proj, ignore=shutil.ignore_patterns(".lr"))
    return Engine(Project.load(proj), approver=lambda call: True)


def _request(eng, budget=None):
    req = mint()
    add = [(req, RDF.type, BUY.Request), (req, RDF.type, BUY.QuoteWanted),
           (req, BUY.item, BUY.Laptop), (req, BUY.quantity, Literal(5)),
           (req, BUY.neededBy, Literal("2026-12-20"))]
    if budget is not None:
        add.append((req, BUY.budget, budget))
    eng.edit(add=add)
    return req


def _frame(eng, req):
    """The app's approval frame over this request (not the recipe's own Select/Branch frames)."""
    frames = [r for r in eng.sheet.subjects(RDF.type, REQ.Request)
              if (r, REQ.over, req) in eng.sheet and (r, REQ.wants, BUY.Approval) in eng.sheet]
    [frame] = frames
    return frame


def test_core_is_reused_unchanged():
    """The probe: this app runs on the *same* core as train-recipes, byte for byte."""
    for pack in ("core", "requests"):
        src = EXAMPLES / "train-recipes" / "layers" / pack
        dst = EXAMPLE / "layers" / pack
        names = sorted(p.name for p in src.glob("*.ttl"))
        assert names
        for name in names:
            assert (dst / name).read_bytes() == (src / name).read_bytes(), f"{pack}/{name}"


def test_a_purchase_is_ordered(tmp_path):
    """No budget: the recipe picks the fastest quote, the approver says yes, the order is issued."""
    eng = _engine(tmp_path)
    req = _request(eng)
    result = eng.run(max_ticks=150)
    assert result.status == "stopped", result
    eng.refresh()

    chosen = eng.sheet.value(req, BUY.chosen)
    assert chosen is not None
    assert eng.sheet.value(chosen, BUY.fromSupplier) == BUY.SupplierC  # lead 2, the fastest
    assert eng.sheet.value(req, BUY.ordered) is not None                # approved and ordered


def test_a_budget_prefers_the_cheapest(tmp_path):
    """A budget switches the order key (the same cr:pickBest branch, bound to buy:total)."""
    eng = _engine(tmp_path)
    req = _request(eng, budget=Literal(100))
    result = eng.run(max_ticks=150)
    assert result.status == "stopped", result
    eng.refresh()

    chosen = eng.sheet.value(req, BUY.chosen)
    assert eng.sheet.value(chosen, BUY.fromSupplier) == BUY.SupplierB  # total 42.50, the cheapest
    assert eng.sheet.value(req, BUY.ordered) is not None


def test_over_budget_waits_for_a_human(tmp_path):
    """The approver declines to fire over budget, so a human answers the frame (stepping mode)."""
    eng = _engine(tmp_path)
    req = _request(eng, budget=Literal(40))  # cheaper than any quote for 5
    result = eng.run(max_ticks=150)
    assert result.status == "stopped", result
    eng.refresh()

    frame = _frame(eng, req)
    assert eng.sheet.value(frame, LR.status) == LR.Pending
    assert eng.sheet.value(req, BUY.ordered) is None

    # the human approves by hand
    eng.edit(add=[(frame, REQ.answer, Literal(True)), (frame, LR.status, LR.Done)],
             remove=[(frame, LR.status, LR.Pending)])
    assert eng.run(max_ticks=100).status == "stopped"
    eng.refresh()
    assert eng.sheet.value(req, BUY.ordered) is not None
