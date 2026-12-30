"""Compiling translation chains into direct macros (doc/notes/translations.md §9, D60).

A macro is one direct translation standing for a chain, built and verified up front (the offline
compile), then **looked up** by a stalled tick before the walk. Off unless the model asks
(`lr:translations lr:macros true`).
"""

from __future__ import annotations

from rdflib import Namespace, URIRef, Variable

from loopingrules import compile as C
from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.readsets import ALL, reads

EX = Namespace("urn:ex:")
PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <urn:ex:> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

CHAIN = """
ex:rawIsMid a lr:Translation ; rdfs:label "raw is mid" ;
  lr:query "CONSTRUCT { ?x ex:mid ?v } WHERE { ?x ex:raw ?v }" .
ex:midIsValue a lr:Translation ; rdfs:label "mid is value" ;
  lr:query "CONSTRUCT { ?x ex:value ?v } WHERE { ?x ex:mid ?v }" .
ex:valueIsFinal a lr:Translation ; rdfs:label "value is final" ;
  lr:query "CONSTRUCT { ?x ex:final ?v } WHERE { ?x ex:value ?v }" .
"""

SHEET = PFX + "ex:a ex:raw 7 ."


def make(tmp_path, model: str, sheet: str = SHEET) -> Engine:
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "package.ttl").write_text(
        '@prefix lr: <https://loopingrules.org/ns#> . '
        '@prefix dcterms: <http://purl.org/dc/terms/> . '
        '<urn:lr:package:p> a lr:Package ; dcterms:title "p" ; lr:version "0.1.0" .',
        encoding="utf-8")
    (tmp_path / "model.ttl").write_text(model, encoding="utf-8")
    (tmp_path / "sheet.ttl").write_text(sheet, encoding="utf-8")
    return Engine(Project.load(tmp_path, persist=False))


# --- the compose + the table ------------------------------------------------------------------

def test_a_chain_compiles_to_one_macro(tmp_path):
    eng = make(tmp_path, PFX + CHAIN + "lr:translations lr:depth 3 ; lr:macros true .")
    m = {tuple(t.name for t in mac.chain): mac for mac in eng.macros}[("raw is mid", "mid is value")]
    (heads, bodies), _ = C.extract(m.query)
    assert {t[1] for t in bodies} == {EX.raw}            # reads only the *input*
    assert {t[1] for t in heads} == {EX.value}           # writes the chain's *target* (the intermediate
    assert eng.macro_dropped == []                       # has its own macro -- the closure, §9)


def test_a_direct_edge_beats_a_longer_chain(tmp_path):
    """The authored `raw -> value` seeds the table at cost 1, so the `raw -> mid -> value` macro is
    not emitted for that pair (no spurious shortcut)."""
    model = PFX + CHAIN + """
ex:rawIsValue a lr:Translation ; rdfs:label "raw is value" ;
  lr:query "CONSTRUCT { ?x ex:value ?v } WHERE { ?x ex:raw ?v }" .
lr:translations lr:depth 3 ; lr:macros true .
"""
    eng = make(tmp_path, model)
    exact = [m for m in eng.macros
             if {t[1] for t in m.heads} == {EX.value} and {t[1] for t in m.bodies} == {EX.raw}]
    assert exact == []


def test_a_non_composable_translation_is_skipped(tmp_path):
    """A body with a FILTER is not in the BGP-only fragment, so it is never part of a macro."""
    model = PFX + CHAIN + """
ex:filtered a lr:Translation ; rdfs:label "filtered" ;
  lr:query "CONSTRUCT { ?x ex:final ?v } WHERE { ?x ex:value ?v . FILTER(?v > 0) }" .
lr:translations lr:depth 3 ; lr:macros true .
"""
    eng = make(tmp_path, model)
    assert eng.macros
    assert all("filtered" not in (t.name for t in m.chain) for m in eng.macros)


def test_off_by_default(tmp_path):
    """No `lr:macros true`, no table -- a model with translations is otherwise unchanged."""
    eng = make(tmp_path, PFX + CHAIN + "lr:translations lr:depth 3 .")
    assert eng.macros == []


def test_every_macro_read_set_is_bounded(tmp_path):
    """D57: a macro is constant-predicate, so its read set is finite -- never ALL."""
    eng = make(tmp_path, PFX + CHAIN + "lr:translations lr:depth 3 ; lr:macros true .")
    assert eng.macros
    assert all(ALL not in reads(m.query) for m in eng.macros)


# --- the differential test --------------------------------------------------------------------

def test_a_wrong_macro_is_caught(tmp_path):
    """A macro whose head shape is not what its chain derives is refused by the differential test."""
    eng = make(tmp_path, PFX + CHAIN + "lr:translations lr:depth 3 ; lr:macros true .")
    rules = {t.name: t for t in eng.translations}
    heads = ((Variable("x"), EX.final, Variable("v")),)     # claims to derive `final` from `raw`...
    bodies = ((Variable("x"), EX.raw, Variable("v")),)
    bad = C.Macro(URIRef("urn:lr:macro:bad"), "wrong", heads, bodies, C._render(heads, bodies),
                  2, chain=(rules["raw is mid"], rules["mid is value"]))
    assert C.verify(bad, "PREFIX ex: <urn:ex:>\n") is False


# --- the runtime lookup (before the walk) ------------------------------------------------------

# The IRI order is adversarial: the greedy depth-2 walk tries `numberIsValue` *before* its
# prerequisite `rawIsNumber` and so never chains them. Without the macro the tick must search; with
# it, one compiled hop unstalls first.
ADVERSARIAL = """
ex:numberIsValue a lr:Translation ; rdfs:label "number is value" ;
  lr:query "CONSTRUCT { ?x ex:value ?v } WHERE { ?x ex:number ?v }" .
ex:rawIsNumber a lr:Translation ; rdfs:label "raw is number" ;
  lr:query "CONSTRUCT { ?x ex:number ?v } WHERE { ?x ex:raw ?v }" .
ex:take a lr:ActionProposer ; rdfs:label "take the value" ;
  lr:where "?x ex:value ?v" ;
  lr:consideration [ lr:pattern "?x ex:value ?v" ; lr:weight 1 ] ;
  lr:params "x" ;
  lr:insert "?x ex:taken true" .
"""


def test_the_tick_looks_up_a_macro_before_the_walk(tmp_path):
    model = PFX + ADVERSARIAL
    on = make(tmp_path / "on", model + "lr:translations lr:depth 2 ; lr:macros true .")
    best, report = on.decide_actions()
    assert best is not None and best.operation.name == "take the value"
    assert report.translated == ["raw is number", "number is value"]
    assert report.explored == 0                       # the lookup fired; the search was never needed

    off = make(tmp_path / "off", model + "lr:translations lr:depth 2 .")
    best2, report2 = off.decide_actions()
    assert best2 is not None and best2.operation.name == "take the value"
    assert report2.explored > 0                        # without the macro the tick had to search
