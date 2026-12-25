"""Runtime NL input: a sentence -> triples about a focus (`loopingrules/nl.py`), and the
runtime-input record the paste writes for the lexicon learner (`doc/notes/vocabulary_learning.md`)."""

import shutil
from pathlib import Path

from fastapi.testclient import TestClient
from rdflib import Literal, Namespace, RDF, URIRef

from loopingrules import nl
from loopingrules.api import create_app
from loopingrules.engine import Engine
from loopingrules.project import Project

AR = Namespace("https://example.org/architect#")
REV = Namespace("https://example.org/review#")
EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "architect"


def copy(tmp_path) -> Path:
    proj = tmp_path / "architect"
    shutil.copytree(EXAMPLE, proj, ignore=shutil.ignore_patterns(".lr"))
    return proj


def load(tmp_path) -> Engine:
    return Engine(Project.load(copy(tmp_path), persist=False))


# --- the converter ---------------------------------------------------------------------------

def test_a_sentence_fills_a_design(tmp_path):
    """The Design's declared slots, matched from words: hosting, budget, capabilities."""
    eng = load(tmp_path)
    d = nl.convert(eng, "cloud, budget 40, and we need auth and storage", AR.proj)
    t = set(d["triples"])
    assert (AR.proj, AR.hosting, AR.Cloud) in t
    assert (AR.proj, AR.budget, Literal(40)) in t
    assert (AR.proj, AR.capability, AR.Auth) in t and (AR.proj, AR.capability, AR.Storage) in t
    assert {s["span"] for s in d["spans"]} >= {"auth", "storage", "cloud"}


def test_an_unknown_slot_is_not_filled(tmp_path):
    """A shape also allows things the engine writes (`ar:selected`/`ar:waived`); a user never
    types them, so they are not in the registry and are not filled."""
    eng = load(tmp_path)
    t = set(nl.convert(eng, "keycloak, waived storage, 3", AR.proj)["triples"])
    assert not any(p in (AR.selected, AR.waived) for _, p, _ in t)


def test_a_question_starts_a_review(tmp_path):
    """A goal *about* the focus: a review about a design, whose lens is matched from words."""
    eng = load(tmp_path)
    t = nl.convert(eng, "is it enterprise ready?", AR.proj)["triples"]
    node = next(s for s, p, o in t if p == RDF.type and o == REV.Review)
    assert (node, REV.about, AR.proj) in t and (node, REV.lens, REV.Enterprise) in t


def test_a_statement_does_not_start_a_review(tmp_path):
    """A lens word in a statement ("high availability") is not an ask, so it spawns nothing."""
    eng = load(tmp_path)
    t = nl.convert(eng, "we need storage and high availability, budget 5", AR.proj)["triples"]
    assert not any(o == REV.Review for _, p, o in t if p == RDF.type)
    assert (AR.proj, AR.capability, AR.Storage) in t


# --- the endpoint and the record -------------------------------------------------------------

def test_the_endpoint_returns_a_draft_and_the_paste_records_it(tmp_path):
    proj = copy(tmp_path)
    focus = "<https://example.org/architect#proj3>"
    text = "cloud, budget 40, and we need auth and storage"
    with TestClient(create_app(proj, trust_path=tmp_path / "trust.ttl")) as c:
        c.post("/api/sheet/triples", json={"s": "ar:proj3", "p": "a", "o": "ar:Design"})
        draft = c.post("/api/nl", json={"text": text, "focus": focus}).json()
        assert draft["turtle"] and draft["spans"]
        applied = c.post("/api/paste", json={"turtle": draft["turtle"],
                                            "nl": {"text": text, "focus": focus}})
        assert applied.status_code == 200 and applied.json()["count"] == 4
        records = c.get("/api/activity").json()["records"]
    assert len(records) == 1 and records[0]["source"] == "input"
    assert records[0]["nl"] == text
    assert records[0]["focus"] == "https://example.org/architect#proj3"
    assert {s["span"] for s in records[0]["proposed"]} >= {"cloud", "auth", "storage"}
    assert "https://example.org/architect#Cloud" in records[0]["kept"]


def test_a_review_said_in_words_gets_an_answer(tmp_path):
    """The whole point: say a review in words, run the model, and it answers — here ar:proj is
    over budget (5 > 3), so a finding."""
    proj = copy(tmp_path)
    focus = "<https://example.org/architect#proj>"
    with TestClient(create_app(proj, trust_path=tmp_path / "trust.ttl")) as c:
        draft = c.post("/api/nl", json={"text": "is it within budget?", "focus": focus}).json()
        assert "rev:Review" in draft["turtle"]
        c.post("/api/paste", json={"turtle": draft["turtle"], "nl": {"text": "is it within budget?", "focus": focus}})
        for _ in range(60):
            c.post("/api/autopilot/step")
        sheet = c.get("/api/sheet").json()
    texts = [t["o"]["short"] for t in sheet["triples"] if t["p"]["short"] == "lr:text"]
    assert any("over budget" in s for s in texts)
