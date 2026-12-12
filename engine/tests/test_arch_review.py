"""examples/architect/layers/review: answering architecture-review questions.

A question is a rev:Review naming a rev:Lens — the *content* of the question (what it
requires, the risks it cares about, what it would drop). A derivation emits a **rev:Premise**
observation; one operation per *reaction* (report / judge / act) consumes it. So a new question
is a lens line, a new kind of a known shape is a knowledge line, a new shape is one derivation,
and a new *form* is a derivation plus a rev:reaction line — no operation. The readers match the
observation by **shape**, never by predicate, so no read set is ALL (D54).
"""

import shutil
from pathlib import Path

from rdflib import Namespace, RDF

from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.readsets import ALL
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


def reported(eng: Engine, form, target, kind=None):
    """The findings filed for an observation of that (form, target)."""
    wanted = {REV.form: form, REV.target: target}
    if kind is not None:
        wanted[REV.kind] = kind
    return findings(eng, wanted)


# --- Q2 / Q5: a requirement gap (knowledge-only) ------------------------------

def test_an_enterprise_review_reports_the_capabilities_it_lacks(tmp_path):
    eng = ask(copy(tmp_path), "rev:qEnt", "rev:Enterprise")
    assert reported(eng, REV.missing, AR.Secrets)       # nothing provides secret management
    assert reported(eng, REV.missing, AR.Audit)         # no component provides auditing
    assert not reported(eng, REV.missing, AR.Auth)      # Keycloak already provides it
    fs = reported(eng, REV.missing, AR.Secrets)
    assert (fs[0], REV.ofReview, REV.qEnt) in eng.sheet  # the finding belongs to the question
    text = str(eng.sheet.value(fs[0], LR.text))
    assert "enterprise-ready" in text.lower() and "Secrets" in text


def test_a_security_review_reuses_the_same_operation(tmp_path):
    """A second question of the same form is one lens line: no new rule."""
    eng = ask(copy(tmp_path), "rev:qSec", "rev:Security")
    assert reported(eng, REV.missing, AR.Secrets)
    assert not reported(eng, REV.missing, AR.Auth)


# --- Q4: a structural risk, gated by an elicited judgement (the ask) ----------

def test_a_resilience_review_asks_for_a_risk_appetite(tmp_path):
    """The observation is derived, but the *verdict* is a judgement: it asks, it does not guess."""
    eng = ask(copy(tmp_path), "rev:qRes", "rev:Resilience")
    questions = list(eng.sheet.subjects(RDF.type, REV.Clarify))
    assert questions and (questions[0], REV.ofReview, REV.qRes) in eng.sheet
    assert (questions[0], REV.asks, REV.tolerates) in eng.sheet
    assert not reported(eng, REV.atRisk, AR.Prometheus)   # no appetite stated -> no verdict


def test_the_resilience_verdict_follows_the_answer(tmp_path):
    """The same review changes its verdict when the user answers the question."""
    eng = ask(copy(tmp_path), "rev:qRes", "rev:Resilience")
    assert not reported(eng, REV.atRisk, AR.Prometheus)
    eng.edit(add=[(REV.qRes, REV.tolerates, REV.Low)])       # the user answers: low appetite
    run_on(eng)
    fs = reported(eng, REV.atRisk, AR.Prometheus, kind=REV.SinglePoint)
    assert fs and (fs[0], REV.ofReview, REV.qRes) in eng.sheet
    assert not list(eng.sheet.subjects(RDF.type, REV.Clarify))   # the question is closed


def test_a_high_appetite_accepts_the_risk(tmp_path):
    eng = ask(copy(tmp_path), "rev:qRes", "rev:Resilience")
    eng.edit(add=[(REV.qRes, REV.tolerates, REV.High)])      # tolerate a lot
    run_on(eng)
    assert not reported(eng, REV.atRisk, AR.Prometheus)


def test_a_review_reports_only_what_its_own_lens_names(tmp_path):
    """The observation is keyed on the review (the occasion), so an enterprise review does
    not report the excess or the risk that other lenses care about."""
    eng = ask(copy(tmp_path), "rev:qEnt", "rev:Enterprise")
    assert not reported(eng, REV.excess, AR.Kafka)          # only a "drops" lens sees excess
    assert not reported(eng, REV.atRisk, AR.Prometheus)     # only a "concerns" lens sees risk
    assert not list(eng.sheet.subjects(RDF.type, REV.Clarify))  # and it asks nothing


# --- Q1 / Q3: what a simpler design would drop --------------------------------

def test_a_simpler_review_reports_but_does_not_change_the_design(tmp_path):
    eng = ask(copy(tmp_path), "rev:qSimp", "rev:Simpler")
    assert reported(eng, REV.excess, AR.Kafka)          # it drops only messaging
    assert not reported(eng, REV.excess, AR.Cloudflare)
    assert (AR.proj, AR.selected, AR.Kafka) in eng.sheet  # a report edits nothing


def test_a_prototype_review_drops_what_it_does_not_need(tmp_path):
    """The same observation, applied: a command produces a change, not a finding."""
    eng = ask(copy(tmp_path), "rev:qProt", "rev:Prototype", applies=True)
    g = eng.sheet
    assert (AR.proj, AR.selected, AR.Kafka) not in g
    assert (AR.proj, AR.selected, AR.Cloudflare) not in g
    assert (AR.proj, AR.capability, AR.Messaging) not in g
    assert (AR.proj, AR.capability, AR.CDN) not in g
    assert (AR.proj, AR.selected, AR.Postgres) in g     # storage is still wanted


# --- Q6 / Q7 / Q8 / Q9: reuse, one lens line each, no code ---------------------

def test_pci_dss_gdpr_and_operability_reuse_report(tmp_path):
    """Three more questions of the "requires" form: one lens line each, the same operation."""
    pci = ask(copy(tmp_path, "pci"), "rev:qPci", "rev:PciDss")
    assert reported(pci, REV.missing, AR.Encryption)
    assert reported(pci, REV.missing, AR.NetworkIsolation)
    assert reported(pci, REV.missing, AR.Audit)
    assert not reported(pci, REV.missing, AR.Auth)          # Keycloak provides it

    gdpr = ask(copy(tmp_path, "gdpr"), "rev:qGdpr", "rev:Gdpr")
    assert reported(gdpr, REV.missing, AR.DataResidency)

    ops = ask(copy(tmp_path, "ops"), "rev:qOps", "rev:Operable")
    assert reported(ops, REV.missing, AR.Audit)
    assert not reported(ops, REV.missing, AR.Observability)  # Prometheus provides it


def test_an_mvp_review_reuses_the_excess_form(tmp_path):
    """"What is the minimum viable stack" is the "drops" form again: one lens line."""
    eng = ask(copy(tmp_path), "rev:qMvp", "rev:Mvp")
    assert reported(eng, REV.excess, AR.Kafka)
    assert reported(eng, REV.excess, AR.Cloudflare)
    assert not reported(eng, REV.excess, AR.Postgres)       # storage stays


# --- Q10: a new risk *kind* of a known shape — knowledge only ------------------

def test_a_new_risk_kind_reuses_the_ask_and_the_report(tmp_path):
    """"Can it survive a zone outage" names a new kind (rev:ZonalOutage) of the known
    no-redundancy shape: one knowledge line, and the ask/report machinery is untouched."""
    eng = ask(copy(tmp_path), "rev:qZone", "rev:Durable")
    questions = list(eng.sheet.subjects(RDF.type, REV.Clarify))
    assert questions and (questions[0], REV.ofReview, REV.qZone) in eng.sheet
    assert not reported(eng, REV.atRisk, AR.Prometheus)     # no appetite -> no verdict
    eng.edit(add=[(REV.qZone, REV.tolerates, REV.Low)])
    run_on(eng)
    fs = reported(eng, REV.atRisk, AR.Prometheus, kind=REV.ZonalOutage)
    assert fs and (fs[0], REV.ofReview, REV.qZone) in eng.sheet


# --- Q12: a new risk *shape* — one derivation, ask reused ----------------------

def test_a_new_risk_shape_reuses_the_ask(tmp_path):
    """"Will it be hard to evolve" names a new shape (a large fan-out). One derivation,
    and reportRisk plus the elicited appetite are reused unchanged."""
    eng = ask(copy(tmp_path), "rev:qEvol", "rev:Evolvable")
    assert list(eng.sheet.subjects(RDF.type, REV.Clarify))   # it asks, like any risk
    eng.edit(add=[(REV.qEvol, REV.tolerates, REV.Low)])
    run_on(eng)
    fs = reported(eng, REV.atRisk, AR.ApiGateway, kind=REV.HighCoupling)
    assert fs and (fs[0], REV.ofReview, REV.qEvol) in eng.sheet


# --- Q11: a new *form* of answer — a derivation and a knowledge line -----------

def test_an_over_budget_review_reports_a_comparison(tmp_path):
    """"Are we over budget" is a comparison, not a gap: a new observation and its wording,
    filed by the same generic report as every other form."""
    eng = ask(copy(tmp_path), "rev:qCost", "rev:FiscallyFit")
    fs = reported(eng, REV.overBudget, AR.proj)
    assert fs and (fs[0], REV.ofReview, REV.qCost) in eng.sheet


def test_a_within_budget_review_says_so(tmp_path):
    """A yes/no question answers either way: within budget (ar:proj2 costs 0 of 100) it says
    so — a message, not a finding, so `lr check` stays happy."""
    eng = ask(copy(tmp_path), "rev:qCost2", "rev:FiscallyFit", design="ar:proj2")
    assert not reported(eng, REV.overBudget, AR.proj2)     # not a problem, so not a finding
    says = [s for s in eng.sheet.subjects(RDF.type, LR.Say) if eng.sheet.value(s, REV.ofReview)]
    assert says and "within budget" in str(eng.sheet.value(says[0], LR.text))


# --- the claim: the backbone does not grow with the questions -----------------

def test_twelve_questions_share_one_backbone(tmp_path):
    """Twelve questions, seven added after the first five. Four reuse a form (a lens line
    each); a new risk *kind* is a knowledge line; a new risk *shape* is one derivation (the
    ask reused); a new *form* is a derivation and a rev:reaction line — and no operation.
    So the reactions (report / judge / act / ask / close) are fixed while the forms grow."""
    eng = Engine(Project.load(copy(tmp_path), persist=False))
    assert len(set(eng.knowledge.subjects(RDF.type, REV.Lens))) == 12
    assert len([o for o in eng.operations if o.layer == "review"]) == 6
    assert len([d for d in eng.derivations if d.layer == "review"]) == 5


def test_the_observation_readers_are_form_blind_and_read_narrowly(tmp_path):
    """The characteristic shape is the point (D54): every reader matches `?p a rev:Premise`
    with constant predicates, so it neither names a form nor reads everything."""
    eng = Engine(Project.load(copy(tmp_path), persist=False))
    for op in eng.operations:
        if op.layer == "review":
            assert ALL not in eng._op_reads[op.iri], op.name
    # the generic report dispatches on the form's reaction, not on any form itself
    reads = eng._op_reads[REV.report]
    assert REV.reaction in reads
    for form in (REV.missing, REV.excess, REV.atRisk, REV.overBudget):
        assert form not in reads
