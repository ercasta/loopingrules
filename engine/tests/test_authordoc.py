"""Authoring a pack from prose: the sectioned front door (doc/notes/pack_authoring.md §6-7).

The first slice: a document parses into sections, the registry is data, the **Terms** section compiles
by an explicit table, the emit is plain Turtle, and the same driver routes a fact to the sheet and a
definition to a pack. These are the unit properties; the probe (`bench_authoring_pack.py`) exercises
the slice end to end.
"""

from __future__ import annotations

from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, RDFS, URIRef

from loopingrules import authordoc as A
from loopingrules.engine import Engine
from loopingrules.project import Project

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
BILLING = Namespace("https://example.org/billing#")
REQ = Namespace("https://loopingrules.org/request#")
GM = Namespace("https://loopingrules.org/game#")
PACK_FILES = ("requests/knowledge.ttl", "requests/model.ttl", "turn/knowledge.ttl",
              "turn/model.ttl", "game/knowledge.ttl", "game/model.ttl", "grid/knowledge.ttl",
              "tic-tac-toe/sheet.ttl")
PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/billing#> . "
       "@prefix sh: <http://www.w3.org/ns/shacl#> . "
       "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
       "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n")
MODEL = PFX + ("ex:Budget a rdfs:Class .\n"
               'ex:amount a rdf:Property ; rdfs:label "budget" .\n'
               "ex:BudgetShape a sh:NodeShape ; sh:targetClass ex:Budget ;\n"
               "  sh:property [ sh:path ex:amount ; lr:input true ; sh:datatype xsd:integer ] .\n")
SHEET = PFX + "ex:b a ex:Budget .\n"


def registry() -> dict:
    return A.load_registry(Graph().parse(EXAMPLES / "authoring" / "registry.ttl"))


def engine(tmp_path) -> Engine:
    (tmp_path / "model.ttl").write_text(MODEL, encoding="utf-8")
    (tmp_path / "sheet.ttl").write_text(SHEET, encoding="utf-8")
    return Engine(Project.load(tmp_path, persist=False))


def test_a_document_parses_into_sections():
    sections = A.parse("# Terms\n- Expense is a class.\n\n# Facts\n- budget 4\n")
    assert [s.heading for s in sections] == ["Terms", "Facts"]
    assert sections[0].lines == ("Expense is a class.",)
    doc = A.document(sections)
    assert len(list(doc.subjects(RDF.type, A.AU.Section))) == 2
    assert len(list(doc.subjects(RDF.type, A.AU.Sentence))) == 2


def test_the_registry_is_data_and_an_alias_resolves():
    reg = registry()
    assert A.norm("Terms") in reg and A.norm("Vocabulary") in reg and A.norm("Concepts") in reg
    assert reg[A.norm("Concepts")].target == "Pack"


def test_terms_compiles_by_an_explicit_table():
    cls, _ = A.terms("Expense is a class", BILLING)
    assert cls == [(BILLING.Expense, RDF.type, RDFS.Class)]
    prop, _ = A.terms("amount is a property", BILLING)
    assert prop == [(BILLING.Amount, RDF.type, RDF.Property)]
    triples, why = A.terms("an Expense is a Payment", BILLING, known={BILLING.Payment})
    assert (BILLING.Expense, RDFS.subClassOf, BILLING.Payment) in triples
    assert (BILLING.Expense, RDF.type, RDFS.Class) in triples
    assert (BILLING.Payment, RDF.type, RDFS.Class) not in triples  # a known term is reused


def test_an_unknown_form_is_an_ask():
    triples, why = A.terms("the sky is blue today", BILLING)
    assert triples == [] and "ask" in why


def test_an_unknown_heading_is_an_ask_and_a_clarify():
    draft = A.author("# Nonsense\n- hmm.\n", registry(), base=BILLING)
    assert draft.asks and not draft.ok
    assert "lr:Clarify" in A.ask_turtle(draft)


def test_the_same_driver_sends_a_fact_to_the_sheet_and_a_definition_to_a_pack(tmp_path):
    eng = engine(tmp_path)
    doc = "# Terms\n- Expense is a class.\n- Payment is a class.\n- an Expense is a Payment.\n\n# Facts\n- budget 4\n"
    draft = A.author(doc, registry(), base=BILLING, engine=eng, focus=BILLING.b)
    assert draft.facts == [(BILLING.b, BILLING.amount, Literal(4))]
    assert (BILLING.Expense, RDFS.subClassOf, BILLING.Payment) in draft.definitions
    assert draft.ok


def test_a_forward_reference_is_a_lint():
    draft = A.author("# Terms\n- an Expense is a Payment.\n", registry(), base=BILLING)
    assert any("forward reference" in w for w in A.author_lints(draft, registry()))


def test_the_emit_is_deterministic():
    doc = "# Terms\n- Expense is a class.\n- a Payment is a class.\n- an Expense is a Payment.\n"
    a = A.author(doc, registry(), base=BILLING)
    b = A.author(doc, registry(), base=BILLING)
    assert A.emit_turtle(a, BILLING) == A.emit_turtle(b, BILLING)
    assert A.emit_turtle(a, BILLING).count("subClassOf") == 1


def test_the_meaning_verifier_catches_a_wrong_definition(tmp_path):
    good = [(BILLING.Expense, RDFS.subClassOf, BILLING.Payment)]
    wrong = [(BILLING.Payment, RDFS.subClassOf, BILLING.Expense)]
    corpus = PFX + "ex:e1 a ex:Expense .\n"
    assert A.check_meaning(good, corpus, (BILLING.e1, RDF.type, BILLING.Payment), base=BILLING) == []
    assert A.check_meaning(wrong, corpus, (BILLING.e1, RDF.type, BILLING.Payment), base=BILLING)


def test_a_model_with_no_authoring_pack_is_unchanged(tmp_path):
    """The registry is a tool's data, never the tick's: an engine that does not load it is unchanged
    (the module is not imported by the engine's run)."""
    eng = engine(tmp_path)
    assert eng.lint == []  # nothing about authoring leaks into a plain model


# --- the semantic parse (the packs are the grammar) ------------------------------------------

def pack_inputs():
    g = Graph()
    for f in PACK_FILES:
        g.parse(EXAMPLES / f, format="turtle")
    return g, A.bridge(g)


def test_the_parse_lowers_a_sentence_to_the_packs_terms():
    g, inputs = pack_inputs()
    interp = A.interpret("a request wants who is winning the most", inputs)
    assert interp["outcome"] == "wants"
    assert interp["evidence"]["cues"] == ["wants"]
    assert interp["evidence"]["terms"] == ["Request", "Want"]
    triples = [t for c in interp["candidates"] for t in A.lower(c, A._predicates(g))]
    assert (REQ.Request, REQ.wants, GM.mostWins) in triples


def test_a_gap_is_an_ask_not_a_pick():
    g, inputs = pack_inputs()
    interp = A.interpret("the design needs encryption", inputs)
    assert interp["outcome"] == "?none" and interp["unknown"]
    draft = A.author("# Terms\n- the design needs encryption\n", registry(), inputs=inputs, graph=g)
    assert draft.asks and not draft.definitions and not draft.ok


def test_the_driver_routes_a_parsed_definition_to_a_pack():
    g, inputs = pack_inputs()
    doc = "# Terms\n- a request wants who is winning the most\n- a request is over a game\n"
    draft = A.author(doc, registry(), inputs=inputs, graph=g)
    assert (REQ.Request, REQ.wants, GM.mostWins) in draft.definitions
    assert draft.ok and len(draft.parsed) == 2
