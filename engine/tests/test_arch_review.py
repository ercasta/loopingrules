"""examples/architect/layers/review: answering architecture-review questions.

A question is a rev:Review naming a rev:Lens. The lens is knowledge — what the review
requires, the risks it cares about, what it would drop — and a few generic operations
report or repair whatever three derivations find, with an ask for the judgement a
derivation can't reach. So a new question is a line, not a new operation; a new *kind*
of premise is one derivation.
"""

import shutil
from pathlib import Path

from rdflib import Namespace, RDF

from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.vocab import LR

AR = Namespace("https://example.org/architect#")
REV = Namespace("https://example.org/review#")
EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "architect"


def copy(tmp_path, name: str = "architect") -> Path:
    proj = tmp_path / name
    shutil.copytree(EXAMPLE, proj, ignore=shutil.ignore_patterns(".lr"))
    return proj


def run_on(eng: Engine) -> None:
    for _ in range(200):
        if eng.step().status != "applied":
            break


def ask(proj: Path, question: str, lens: str, design: str = "ar:proj", applies: bool = False) -> Engine:
    """Add one review question to the sheet, then run to rest. `applies`: a command,
    which acts on what it finds, rather than a report."""
    more = " ; rev:applies true" if applies else ""
    with (proj / "sheet.ttl").open("a", encoding="utf-8") as f:
        f.write("\n@prefix rev: <https://example.org/review#> .\n"
                f"{question} a rev:Review ; rev:about {design} ; rev:lens {lens}{more} .\n")
    eng = Engine(Project.load(proj, persist=False))
    run_on(eng)
    return eng


def findings(eng: Engine, wanted: dict):
    """The findings on the sheet that carry every (predicate, object) asked for."""
    return [f for f in eng.sheet.subjects(RDF.type, LR.Finding)
            if all((f, p, o) in eng.sheet for p, o in wanted.items())]


# --- Q2 / Q5: a requirement gap (knowledge-only) ------------------------------

def test_an_enterprise_review_reports_the_capabilities_it_lacks(tmp_path):
    eng = ask(copy(tmp_path), "rev:qEnt", "rev:Enterprise")
    assert findings(eng, {REV.missing: AR.Secrets})     # nothing provides secret management
    assert findings(eng, {REV.missing: AR.Audit})       # no component provides auditing
    assert not findings(eng, {REV.missing: AR.Auth})    # Keycloak already provides it
    fs = findings(eng, {REV.missing: AR.Secrets})
    assert (fs[0], REV.ofReview, REV.qEnt) in eng.sheet  # the finding belongs to the question
    text = str(eng.sheet.value(fs[0], LR.text))
    assert "enterprise-ready" in text.lower() and "Secrets" in text


def test_a_security_review_reuses_the_same_operation(tmp_path):
    """A second question of the same form is one lens line: no new rule."""
    eng = ask(copy(tmp_path), "rev:qSec", "rev:Security")
    assert findings(eng, {REV.missing: AR.Secrets})
    assert not findings(eng, {REV.missing: AR.Auth})


# --- Q4: a structural risk, gated by an elicited judgement (the ask) ----------

def test_a_resilience_review_asks_for_a_risk_appetite(tmp_path):
    """The premise is derived, but the *verdict* is a judgement: it asks, it does not guess."""
    eng = ask(copy(tmp_path), "rev:qRes", "rev:Resilience")
    questions = list(eng.sheet.subjects(RDF.type, REV.Clarify))
    assert questions and (questions[0], REV.ofReview, REV.qRes) in eng.sheet
    assert (questions[0], REV.asks, REV.tolerates) in eng.sheet
    assert not findings(eng, {REV.atRisk: AR.Prometheus})   # no appetite stated -> no verdict


def test_the_resilience_verdict_follows_the_answer(tmp_path):
    """The same review changes its verdict when the user answers the question."""
    eng = ask(copy(tmp_path), "rev:qRes", "rev:Resilience")
    assert not findings(eng, {REV.atRisk: AR.Prometheus})
    eng.edit(add=[(REV.qRes, REV.tolerates, REV.Low)])       # the user answers: low appetite
    run_on(eng)
    fs = findings(eng, {REV.atRisk: AR.Prometheus})
    assert fs and (fs[0], REV.riskKind, REV.SinglePoint) in eng.sheet
    assert not list(eng.sheet.subjects(RDF.type, REV.Clarify))   # the question is closed


def test_a_high_appetite_accepts_the_risk(tmp_path):
    eng = ask(copy(tmp_path), "rev:qRes", "rev:Resilience")
    eng.edit(add=[(REV.qRes, REV.tolerates, REV.High)])      # tolerate a lot
    run_on(eng)
    assert not findings(eng, {REV.atRisk: AR.Prometheus})


def test_a_review_reports_only_what_its_own_lens_names(tmp_path):
    """The premise is keyed on the review (the occasion), so an enterprise review does
    not report the excess or the risk that other lenses care about."""
    eng = ask(copy(tmp_path), "rev:qEnt", "rev:Enterprise")
    assert not findings(eng, {REV.excess: AR.Kafka})        # only a "drops" lens sees excess
    assert not findings(eng, {REV.atRisk: AR.Prometheus})   # only a "concerns" lens sees risk
    assert not list(eng.sheet.subjects(RDF.type, REV.Clarify))  # and it asks nothing


# --- Q1 / Q3: what a simpler design would drop --------------------------------

def test_a_simpler_review_reports_but_does_not_change_the_design(tmp_path):
    eng = ask(copy(tmp_path), "rev:qSimp", "rev:Simpler")
    assert findings(eng, {REV.excess: AR.Kafka})        # it drops only messaging
    assert not findings(eng, {REV.excess: AR.Cloudflare})
    assert (AR.proj, AR.selected, AR.Kafka) in eng.sheet  # a report edits nothing


def test_a_prototype_review_drops_what_it_does_not_need(tmp_path):
    """The same premise, applied: a command produces a change, not a finding."""
    eng = ask(copy(tmp_path), "rev:qProt", "rev:Prototype", applies=True)
    g = eng.sheet
    assert (AR.proj, AR.selected, AR.Kafka) not in g
    assert (AR.proj, AR.selected, AR.Cloudflare) not in g
    assert (AR.proj, AR.capability, AR.Messaging) not in g
    assert (AR.proj, AR.capability, AR.CDN) not in g
    assert (AR.proj, AR.selected, AR.Postgres) in g     # storage is still wanted


# --- the claim: the backbone does not grow with the questions -----------------

def test_twelve_questions_share_one_backbone(tmp_path):
    """Twelve questions, seven of them added after the first five — one report per form of
    answer, one derivation per *shape* of premise, one ask/close for the elicited verdict.

    Growing the sample costs what the ladder says it costs: four questions reuse a form (a
    lens line each), a new risk *kind* with a known shape is a kind line (no code), a new
    risk *shape* is one derivation (the ask is reused), and a new *form* is one derivation
    and one report. The counts are the measurement; the table lives in
    `doc/architecture_pack_questions.md`.
    """
    eng = Engine(Project.load(copy(tmp_path), persist=False))
    assert len(set(eng.knowledge.subjects(RDF.type, REV.Lens))) == 12
    assert len([o for o in eng.operations if o.layer == "review"]) == 7
    assert len([d for d in eng.derivations if d.layer == "review"]) == 5


# --- Q6 / Q7 / Q8 / Q9: reuse, one lens line each, no code ---------------------

def test_pci_dss_gdpr_and_operability_reuse_report_missing(tmp_path):
    """Three more questions of the "requires" form: one lens line each, same operation."""
    pci = ask(copy(tmp_path, "pci"), "rev:qPci", "rev:PciDss")
    assert findings(pci, {REV.missing: AR.Encryption})
    assert findings(pci, {REV.missing: AR.NetworkIsolation})
    assert findings(pci, {REV.missing: AR.Audit})
    assert not findings(pci, {REV.missing: AR.Auth})            # Keycloak provides it

    gdpr = ask(copy(tmp_path, "gdpr"), "rev:qGdpr", "rev:Gdpr")
    assert findings(gdpr, {REV.missing: AR.DataResidency})

    ops = ask(copy(tmp_path, "ops"), "rev:qOps", "rev:Operable")
    assert findings(ops, {REV.missing: AR.Audit})
    assert not findings(ops, {REV.missing: AR.Observability})   # Prometheus provides it


def test_an_mvp_review_reuses_report_excess(tmp_path):
    """"What is the minimum viable stack" is the "drops" form again: one lens line."""
    eng = ask(copy(tmp_path), "rev:qMvp", "rev:Mvp")
    assert findings(eng, {REV.excess: AR.Kafka})
    assert findings(eng, {REV.excess: AR.Cloudflare})
    assert not findings(eng, {REV.excess: AR.Postgres})         # storage stays


# --- Q10: a new risk *kind* of a known shape — knowledge only ------------------

def test_a_new_risk_kind_reuses_the_ask_and_the_report(tmp_path):
    """"Can it survive a zone outage" names a new kind (rev:ZonalOutage) of the known
    no-redundancy shape: one knowledge line, and the ask/report machinery is untouched."""
    eng = ask(copy(tmp_path), "rev:qZone", "rev:Durable")
    questions = list(eng.sheet.subjects(RDF.type, REV.Clarify))
    assert questions and (questions[0], REV.ofReview, REV.qZone) in eng.sheet
    assert not findings(eng, {REV.atRisk: AR.Prometheus})       # no appetite -> no verdict
    eng.edit(add=[(REV.qZone, REV.tolerates, REV.Low)])
    run_on(eng)
    fs = findings(eng, {REV.atRisk: AR.Prometheus})
    assert fs and (fs[0], REV.riskKind, REV.ZonalOutage) in eng.sheet


# --- Q12: a new risk *shape* — one derivation, ask reused ----------------------

def test_a_new_risk_shape_reuses_the_ask(tmp_path):
    """"Will it be hard to evolve" names a new shape (a large fan-out). One derivation,
    and reportRisk plus the elicited appetite are reused unchanged."""
    eng = ask(copy(tmp_path), "rev:qEvol", "rev:Evolvable")
    assert list(eng.sheet.subjects(RDF.type, REV.Clarify))       # it asks, like any risk
    eng.edit(add=[(REV.qEvol, REV.tolerates, REV.Low)])
    run_on(eng)
    fs = findings(eng, {REV.atRisk: AR.ApiGateway})
    assert fs and (fs[0], REV.riskKind, REV.HighCoupling) in eng.sheet


# --- Q11: a new *form* of answer — a derivation and a report -------------------

def test_an_over_budget_review_reports_a_comparison(tmp_path):
    """"Are we over budget" is a comparison, not a gap: a new premise and a small report,
    keyed on the review like every other finding."""
    eng = ask(copy(tmp_path), "rev:qCost", "rev:FiscallyFit")
    fs = findings(eng, {REV.overBudget: AR.proj})
    assert fs and (fs[0], REV.ofReview, REV.qCost) in eng.sheet


def test_a_within_budget_review_reports_nothing(tmp_path):
    """The new premise is a fact about the design, not a constant: a design within budget
    produces no finding (ar:proj2 costs 0, its budget is 100)."""
    eng = ask(copy(tmp_path), "rev:qCost2", "rev:FiscallyFit", design="ar:proj2")
    assert not findings(eng, {REV.overBudget: AR.proj2})
