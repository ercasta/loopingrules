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


def variant(tmp_path, code: str, qualname: str, extra_sheet: str = "") -> Path:
    """The example, checking one function of another module."""
    d = tmp_path / "accrual-check"
    shutil.copytree(EXAMPLE, d, ignore=shutil.ignore_patterns(".lr", "code"))
    (d / "rates.py").write_text(code, encoding="utf-8")
    (d / "sheet.ttl").write_text(f'''
@prefix acc: <https://loopingrules.org/examples/accrual#> .
@prefix chk: <https://loopingrules.org/chk#> .
@prefix py:  <https://loopingrules.org/py#> .
<urn:py:rates> a py:Module ; py:name "rates" ; py:file "{(d / 'rates.py').as_posix()}" .
chk:t a chk:Conformance ; chk:spec acc:accrual ; chk:module <urn:py:rates> ; chk:qualname "{qualname}" .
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
    code = "def accrue(principal, rate, days):\n    if days < 0:\n        return 0\n    return principal * rate * days / 360\n"
    eng = run(variant(tmp_path, code, "accrue"))
    assert eng.sheet.value(CHK.t, CHK.result) == CHK.Unchecked
    assert messages(eng) == ["accrue can't be checked yet: line 2 has a If, which the check doesn't handle."]
    assert not list(eng.sheet.triples((None, PY.scope, None)))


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
