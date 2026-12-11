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


def copy(tmp_path) -> Path:
    proj = tmp_path / "architect"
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

def test_five_questions_share_one_backbone(tmp_path):
    """Five lenses, five questions — one report per form of answer, one derivation per
    kind of premise, one ask/close for the elicited verdict. Adding the next question of
    an existing kind is a line."""
    eng = Engine(Project.load(copy(tmp_path), persist=False))
    assert len(set(eng.knowledge.subjects(RDF.type, REV.Lens))) == 5
    assert len([o for o in eng.operations if o.layer == "review"]) == 6
    assert len([d for d in eng.derivations if d.layer == "review"]) == 3
