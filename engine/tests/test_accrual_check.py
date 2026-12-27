"""examples/accrual-check (code manipulation, step 3): code checked against a business definition.

Runs the real tools (pyast, sympy_eq) through the shell, so it needs sympy, and is slow
(pytest --slow).
"""

import shutil
from pathlib import Path

import pytest
from rdflib import Literal, Namespace, URIRef

from loopingrules.check import check
from loopingrules.engine import Engine
from loopingrules.project import Project

pytest.importorskip("sympy")
pytestmark = pytest.mark.slow  # ~24 s: every tool run starts a Python process; run with --slow

REPO = Path(__file__).resolve().parents[2]
EXAMPLE = REPO / "examples" / "accrual-check"
PY = Namespace("https://loopingrules.org/py#")
CHK = Namespace("https://loopingrules.org/chk#")
ACC = Namespace("https://loopingrules.org/examples/accrual#")


@pytest.fixture
def at_root(monkeypatch):
    monkeypatch.chdir(REPO)  # the sheet's paths are relative to the repository root


def test_lr_check_reports_the_365_bug_only(at_root, tmp_path):
    r = check(EXAMPLE, trust_declared=True, trust_path=tmp_path / "t.ttl")
    assert r.exit_code == 1 and not r.violations and not r.lint, r.as_dict()
    [finding] = r.findings
    assert finding.startswith("Loan.accrued_interest does not compute accrued interest (ACT/360)")
    assert "rate / 365" in finding and "72/73" in finding
    assert r.notes == ["accrual_360 computes accrued interest (ACT/360)."]


def run(project_dir: Path) -> Engine:
    eng = Engine(Project.load(project_dir, persist=False), approver=lambda c: True)
    eng.run(max_ticks=200)
    return eng


def test_the_ast_goes_and_the_results_stay(at_root):
    eng = run(EXAMPLE)
    g = eng.sheet
    assert not list(g.triples((None, PY.scope, None)))
    assert g.value(CHK.loanAccrual, CHK.result) == CHK.Differs
    assert g.value(CHK.plainAccrual, CHK.result) == CHK.Conforms
    assert g.value(CHK.loanAccrual, URIRef("https://loopingrules.org/math#ratio")) == Literal("72/73")
    # mappings are on code entities, so they stay: fields and parameters
    assert g.value(URIRef("urn:py:loans.Loan.annual_rate"), CHK.maps) == ACC.rate  # via chk:codeName
    assert g.value(URIRef("urn:py:loans.Loan.principal"), CHK.maps) == ACC.principal
    assert g.value(URIRef("urn:py:loans.Loan.accrued_interest#days"), CHK.maps) == ACC.days
    assert g.value(URIRef("urn:py:loans.accrual_360#rate"), CHK.maps) == ACC.rate
    assert (URIRef("urn:py:loans.Loan.accrued_interest"), PY.calls, URIRef("urn:py:loans.Loan._daily_rate")) in g


def variant(tmp_path, code: str, qualname: str, extra_sheet: str = "",
            spec: str = "acc:accrual", knowledge: str = "") -> Path:
    """The example, checking one function of another module."""
    d = tmp_path / "accrual-check"
    shutil.copytree(EXAMPLE, d, ignore=shutil.ignore_patterns(".lr", "code"))
    (d / "rates.py").write_text(code, encoding="utf-8")
    if knowledge:
        (d / "knowledge.ttl").write_text(
            (EXAMPLE / "knowledge.ttl").read_text(encoding="utf-8") + knowledge, encoding="utf-8")
    (d / "sheet.ttl").write_text(f'''
@prefix acc: <https://loopingrules.org/examples/accrual#> .
@prefix sumx: <https://loopingrules.org/examples/sum#> .
@prefix prx: <https://loopingrules.org/examples/piece#> .
@prefix chk: <https://loopingrules.org/chk#> .
@prefix py:  <https://loopingrules.org/py#> .
<urn:py:rates> a py:Module ; py:name "rates" ; py:file "{(d / 'rates.py').as_posix()}" .
chk:t a chk:Conformance ; chk:spec {spec} ; chk:module <urn:py:rates> ; chk:qualname "{qualname}" .
{extra_sheet}''', encoding="utf-8")
    return d


def messages(eng):
    return [m.text for m in eng.messages("out")]


def test_names_flow_through_assignments_and_helpers_with_arguments(tmp_path):
    code = ("BASIS = 360\n\n"
            "def per_day(r, basis):\n    return r / basis\n\n"
            "def accrue(principal, rate, days):\n"
            "    d = per_day(rate, 360)\n    x = principal * d\n    x = x * days\n    return x\n")
    eng = run(variant(tmp_path, code, "accrue"))
    assert eng.sheet.value(CHK.t, CHK.result) == CHK.Conforms, messages(eng)


def test_unsupported_code_is_reported_not_guessed(tmp_path):
    code = ("def accrue(principal, rate, days):\n"
            "    while days > 0:\n"
            "        days = days - 1\n"
            "    return principal * rate * days / 360\n")
    eng = run(variant(tmp_path, code, "accrue"))
    assert eng.sheet.value(CHK.t, CHK.result) == CHK.Unchecked
    assert messages(eng) == ["accrue can't be checked yet: line 2 has a While, which the check doesn't handle."]
    assert not list(eng.sheet.triples((None, PY.scope, None)))


def test_a_guard_branch_is_now_checked_not_unsupported(tmp_path):
    """Since step 4, an if/else branch is a math:Cond, written as a Piecewise -- so a guard the
    definition does not carry is *reported as a difference*, not hidden behind 'can't check'."""
    code = ("def accrue(principal, rate, days):\n"
            "    if days < 0:\n"
            "        return 0\n"
            "    return principal * rate * days / 360\n")
    eng = run(variant(tmp_path, code, "accrue"))
    assert eng.sheet.value(CHK.t, CHK.result) == CHK.Differs, messages(eng)


def test_calls_outside_the_module_are_reported(tmp_path):
    code = "import math\n\ndef accrue(principal, rate, days):\n    return math.floor(principal * rate * days / 360)\n"
    eng = run(variant(tmp_path, code, "accrue"))
    assert eng.sheet.value(CHK.t, CHK.result) == CHK.Unchecked
    assert "calls math.floor" in messages(eng)[0]


def test_an_unmapped_name_shows_in_the_difference(tmp_path):
    code = "def accrue(principal, rate, days, fee):\n    return principal * rate * days / 360 + fee\n"
    eng = run(variant(tmp_path, code, "accrue"))
    assert eng.sheet.value(CHK.t, CHK.result) == CHK.Differs
    assert "code_fee" in messages(eng)[0]


def test_an_authored_mapping_wins(tmp_path):
    code = "def accrue(amount, rate, days):\n    return amount * rate * days / 360\n"
    eng = run(variant(tmp_path, code, "accrue",
                      "<urn:py:rates.accrue#amount> chk:maps acc:principal ."))
    assert eng.sheet.value(CHK.t, CHK.result) == CHK.Conforms, messages(eng)


def test_a_missing_function_is_a_finding(tmp_path):
    eng = run(variant(tmp_path, "def other():\n    return 1\n", "accrue"))
    assert eng.sheet.value(CHK.t, CHK.result) == CHK.Error
    assert messages(eng) == ["accrue couldn't be checked: pyast: no function accrue in "
                             f"{(tmp_path / 'accrual-check' / 'rates.py').as_posix()}"]


SUM_KNOWLEDGE = '''
@prefix sumx: <https://loopingrules.org/examples/sum#> .
@prefix math: <https://loopingrules.org/math#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

# A fold definition: the accrued interest summed over `periods` (code manipulation, step 4).
sumx:summed a math:Definition ; rdfs:label "summed accrual" ;
  math:formula "Sum((rate * amount), (i, 0, periods))" ;
  math:uses sumx:rate , sumx:amount , sumx:periods .
sumx:rate     rdfs:label "rate" .
sumx:amount   rdfs:label "amount" .
sumx:periods  rdfs:label "periods" .
'''


def test_a_fold_over_periods_is_checked(tmp_path):
    """A sum over periods is written out and compared -- not reported as Unchecked."""
    code = ("def accrue(rate, amount, periods):\n"
            "    total = 0\n"
            "    for i in range(periods):\n"
            "        total += rate * amount\n"
            "    return total\n")
    eng = run(variant(tmp_path, code, "accrue", spec="sumx:summed", knowledge=SUM_KNOWLEDGE))
    assert eng.sheet.value(CHK.t, CHK.result) == CHK.Conforms, messages(eng)
    assert not list(eng.sheet.triples((None, PY.scope, None)))


def test_a_fold_with_a_different_bound_differs(tmp_path):
    code = ("def accrue(rate, amount, periods):\n"
            "    total = 0\n"
            "    for i in range(periods + 1):\n"
            "        total += rate * amount\n"
            "    return total\n")
    eng = run(variant(tmp_path, code, "accrue", spec="sumx:summed", knowledge=SUM_KNOWLEDGE))
    assert eng.sheet.value(CHK.t, CHK.result) == CHK.Differs, messages(eng)


PIECE_KNOWLEDGE = '''
@prefix prx: <https://loopingrules.org/examples/piece#> .
@prefix math: <https://loopingrules.org/math#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

# A branch definition: a marginal rate, 10% below the threshold, 20% at or above it
# (code manipulation, step 4 -- a day-count convention is usually a branch).
prx:bracket a math:Definition ; rdfs:label "marginal rate" ;
  math:formula "Piecewise((amount * 0.1, amount < threshold), (amount * 0.2, True))" ;
  math:uses prx:amount , prx:threshold .
prx:amount    rdfs:label "amount" .
prx:threshold rdfs:label "threshold" .
'''


def test_a_conditional_is_checked(tmp_path):
    """An if/else branch is written as a Piecewise and compared -- not reported as Unchecked."""
    code = ("def bracket(amount, threshold):\n"
            "    return amount * 0.1 if amount < threshold else amount * 0.2\n")
    eng = run(variant(tmp_path, code, "bracket", spec="prx:bracket", knowledge=PIECE_KNOWLEDGE))
    assert eng.sheet.value(CHK.t, CHK.result) == CHK.Conforms, messages(eng)
    assert not list(eng.sheet.triples((None, PY.scope, None)))


def test_a_conditional_with_a_different_branch_differs(tmp_path):
    code = ("def bracket(amount, threshold):\n"
            "    if amount < threshold:\n"
            "        return amount * 0.15\n"
            "    return amount * 0.2\n")
    eng = run(variant(tmp_path, code, "bracket", spec="prx:bracket", knowledge=PIECE_KNOWLEDGE))
    assert eng.sheet.value(CHK.t, CHK.result) == CHK.Differs, messages(eng)


INTERVAL_KNOWLEDGE = '''
@prefix prx: <https://loopingrules.org/examples/piece#> .
@prefix math: <https://loopingrules.org/math#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

# A definition whose variable is a *period* (an interval) -- the "time" facet the funnel does not
# have (waists.md §13). A duration (a number of days) is representable; an interval is refused.
prx:spread a math:Definition ; rdfs:label "spread" ;
  math:formula "amount * days / total_days" ;
  math:uses prx:amount , prx:period .
prx:amount rdfs:label "amount" .
prx:period a math:Interval ; rdfs:label "period" .
'''


def test_a_definition_that_reads_a_period_is_refused(tmp_path):
    """The time facet: a definition that reads an interval is *refused* (chk:Unchecked), not silently
    mapped to a number -- the pro-rata gap made honest (waists.md §13)."""
    code = "def spread(amount, days, total_days):\n    return amount * days / total_days\n"
    eng = run(variant(tmp_path, code, "spread", spec="prx:spread", knowledge=INTERVAL_KNOWLEDGE))
    assert eng.sheet.value(CHK.t, CHK.result) == CHK.Unchecked
    assert messages(eng) == ["spread can't be checked: the definition reads 'period', a period -- "
                             "a facet the funnel does not represent."]
