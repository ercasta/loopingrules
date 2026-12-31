"""The assembler's glue: a reading over the fixed edit alphabet (doc/notes/assemble.md §3.3).

The glue connects a *provided* shape to a *required* one with a **reading** -- a path in the edit
alphabet (`vocab:refines` is a swap, an `lr:Translation` tagged `asm:edit` is a collapse/interpose),
found by a bounded, monotone closure whose cost is the edit distance. The reading is **data**: it names
declared pieces, so `lr assemble` records it without defining anything.
"""

from __future__ import annotations

from rdflib import Graph, Literal, Namespace

from loopingrules.assemble import Reading, alphabet, assemble_project, edits_of, glue, threshold

LR = Namespace("https://loopingrules.org/ns#")
ASM = Namespace("https://loopingrules.org/assembly#")
VOCAB = Namespace("urn:vocab:")
D = Namespace("urn:d:")

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix asm: <https://loopingrules.org/assembly#> . '
       '@prefix rl: <https://loopingrules.org/rl#> . @prefix vocab: <urn:vocab:> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix d: <urn:d:> .\n')

EDITS = PFX + (
    "d:sub vocab:refines d:sup .\n"
    'd:tx a lr:Translation ; rdfs:label "a is b" ; asm:edit asm:collapse ; '
    'lr:query "CONSTRUCT { ?r d:out ?v } WHERE { ?r d:a ?q . ?q d:b ?v }" .\n')


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


def test_a_refines_edge_is_a_swap_and_a_tagged_translation_is_a_collapse():
    edits = edits_of(_graph(EDITS))
    swap = next(e for e in edits if e.kind == "swap")
    collapse = next(e for e in edits if e.kind == "collapse")
    assert swap.cost == 0 and swap.fidelity == "exact"
    assert swap.inputs == frozenset({D.sub}) and swap.outputs == frozenset({D.sup})
    assert collapse.cost == 1 and collapse.inputs == frozenset({D.a, D.b})
    assert collapse.outputs == frozenset({D.out})


def test_a_translation_without_a_kind_is_not_an_edit():
    ttl = PFX + 'd:tx a lr:Translation ; lr:query "CONSTRUCT { ?s d:x ?o } WHERE { ?s d:y ?o }" .'
    assert edits_of(_graph(ttl)) == []


def test_the_cost_and_fidelity_are_data():
    ttl = PFX + 'asm:swap a asm:Edit ; asm:cost 5 ; asm:fidelity "cheap" .'
    assert alphabet(_graph(ttl))["swap"] == {"cost": 5, "fidelity": "cheap"}


def test_the_alphabet_defaults_to_the_three_builtins():
    alpha = alphabet(_graph(PFX))
    assert alpha["swap"]["cost"] == 0 and alpha["collapse"]["cost"] == 1 and alpha["interpose"]["cost"] == 1


def test_glue_finds_a_swap_chain_at_cost_zero():
    r = glue({D.sup}, {D.sub}, edits_of(_graph(EDITS)))
    assert isinstance(r, Reading) and r.cost == 0 and r.kinds == ("swap",)


def test_glue_finds_a_collapse_at_cost_one_and_records_the_translation():
    r = glue({D.out}, {D.a, D.b}, edits_of(_graph(EDITS)))
    assert r.cost == 1 and r.kinds == ("collapse",) and len(r.edits) == 1


def test_glue_refuses_an_unreachable_requirement():
    assert glue({D.nope}, {D.sub}, edits_of(_graph(EDITS))) is None


def test_glue_with_nothing_required_is_none():
    assert glue(set(), {D.sub}, edits_of(_graph(EDITS))) is None


def test_a_reading_is_a_path_of_declared_pieces():
    r = glue({D.sup, D.out}, {D.sub, D.a, D.b}, edits_of(_graph(EDITS)))
    assert r.cost == 1 and set(r.kinds) == {"swap", "collapse"} and "swap" in str(r)


# --- the cheapest reading, not the first (assemble.md §3.3) --------------------------------------

def test_glue_picks_the_cheapest_reading_not_the_first_declared():
    """An exact swap (cost 0) must beat a lossy collapse (cost 1) that reaches the same name, even when
    the collapse is declared first."""
    ttl = PFX + (
        'd:tx a lr:Translation ; rdfs:label "sub -> sup (lossy)" ; asm:edit asm:collapse ; '
        'lr:query "CONSTRUCT { ?s d:sup ?v } WHERE { ?s d:sub ?v }" .\n'
        "d:sub vocab:refines d:sup .\n")
    edits = edits_of(_graph(ttl))
    collapse_first = sorted(edits, key=lambda e: 0 if e.kind == "collapse" else 1)
    r = glue({D.sup}, {D.sub}, collapse_first)
    assert r.cost == 0 and r.kinds == ("swap",) and r.fidelity == "exact"


def test_glue_breaks_a_cost_tie_by_fidelity():
    """Two cost-1 edits to the same name: the less-invented one (lossy < invented) wins."""
    ttl = PFX + (
        "asm:sloppy a asm:Edit ; asm:cost 1 ; asm:fidelity \"invented\" .\n"
        "asm:tidy   a asm:Edit ; asm:cost 1 ; asm:fidelity \"lossy\" .\n"
        'd:s1 a lr:Translation ; rdfs:label "sloppy" ; asm:edit asm:sloppy ; '
        'lr:query "CONSTRUCT { ?s d:sup ?v } WHERE { ?s d:sub ?v }" .\n'
        'd:s2 a lr:Translation ; rdfs:label "tidy" ; asm:edit asm:tidy ; '
        'lr:query "CONSTRUCT { ?s d:sup ?v } WHERE { ?s d:sub ?v }" .\n')
    r = glue({D.sup}, {D.sub}, edits_of(_graph(ttl)))
    assert r.cost == 1 and r.fidelity == "lossy"


def test_a_readings_fidelity_is_its_worst_step():
    ttl = PFX + (
        "d:sub vocab:refines d:mid . d:mid vocab:refines d:sup .\n"
        'd:tx a lr:Translation ; asm:edit asm:interpose ; '
        'lr:query "CONSTRUCT { ?s d:out ?v } WHERE { ?s d:sub ?v }" .\n')
    r = glue({D.sup, D.out}, {D.sub}, edits_of(_graph(ttl)))
    assert set(r.kinds) == {"swap", "interpose"} and r.fidelity == "invented"


# --- the ask threshold (assemble.md §3.3, §6) -----------------------------------------------------

def test_the_ask_threshold_is_data():
    assert threshold(_graph(PFX + "asm:glue asm:askThreshold 2 .")) == 2


def test_the_ask_threshold_defaults_when_the_model_names_none():
    assert threshold(_graph(PFX)) == 1


TWO_COLLAPSES = PFX + (
    'd:t1 a lr:Translation ; rdfs:label "start -> mid" ; asm:edit asm:collapse ; '
    'lr:query "CONSTRUCT { ?s d:mid ?v } WHERE { ?s d:start ?v }" .\n'
    'd:t2 a lr:Translation ; rdfs:label "mid -> end" ; asm:edit asm:collapse ; '
    'lr:query "CONSTRUCT { ?s d:end ?v } WHERE { ?s d:mid ?v }" .\n')
ASK_PACKAGE = (PFX + '@prefix dcterms: <http://purl.org/dc/terms/> .\n'
               '<urn:lr:package:c> a lr:Package ; dcterms:title "c" ;\n'
               "  lr:provides d:start ; lr:requires d:end .\n")


def _ask_project(tmp_path, extra: str = "") -> None:
    (tmp_path / "package.ttl").write_text(ASK_PACKAGE, encoding="utf-8")
    (tmp_path / "model.ttl").write_text(TWO_COLLAPSES + extra, encoding="utf-8")
    (tmp_path / "sheet.ttl").write_text(PFX, encoding="utf-8")
    (tmp_path / "assemble.ttl").write_text(ASSEMBLE, encoding="utf-8")


def test_a_reading_past_the_ask_threshold_is_asked_not_applied(tmp_path):
    """Two collapses cost 2; the default threshold 1 asks rather than applying a lossy glue."""
    _ask_project(tmp_path)
    result = assemble_project(tmp_path)
    assert result.readings == [] and result.glue_ask is not None and result.glue_ask.cost == 2


def test_raising_the_threshold_applies_the_reading(tmp_path):
    _ask_project(tmp_path, "asm:glue asm:askThreshold 2 .")
    result = assemble_project(tmp_path)
    assert len(result.readings) == 1 and result.readings[0].cost == 2 and result.glue_ask is None


# --- the fold: `lr assemble` records the reading, and writes data only -------------------------

READING_PACKAGE = (PFX + '@prefix dcterms: <http://purl.org/dc/terms/> .\n'
                   '<urn:lr:package:c> a lr:Package ; dcterms:title "c" ;\n'
                   "  lr:provides d:a , d:b ; lr:requires d:out .\n")

ASSEMBLE = (PFX + "d:lands a rl:Rule ; rl:law rl:Judge ;\n"
            "  rl:when ( [ rl:s rl:v:d ; rl:p rdf:type ; rl:o d:Desc ] ) ;\n"
            "  rl:then ( [ rl:add [ rl:s rl:v:d ; rl:p d:lands ; rl:o d:Piece ] ] ) .\n"
            "d:myDesc a d:Desc .\n")


def _project(tmp_path) -> None:
    (tmp_path / "package.ttl").write_text(READING_PACKAGE, encoding="utf-8")
    (tmp_path / "model.ttl").write_text(EDITS, encoding="utf-8")
    (tmp_path / "sheet.ttl").write_text(PFX, encoding="utf-8")
    (tmp_path / "assemble.ttl").write_text(ASSEMBLE, encoding="utf-8")


def test_assemble_records_the_reading_it_found(tmp_path):
    _project(tmp_path)
    result = assemble_project(tmp_path)
    assert len(result.readings) == 1 and result.readings[0].cost == 1


def test_the_reading_is_written_as_data_not_a_definition(tmp_path):
    _project(tmp_path)
    assemble_project(tmp_path)
    written = _graph((tmp_path / "assembled.ttl").read_text(encoding="utf-8"))
    assert (LR.translations, LR.depth, Literal(1)) in written       # the fallback the reading needs
    assert not any(o == LR.Judge for _s, _p, o in written)          # but no definition


def test_no_unmet_requirement_finds_no_reading(tmp_path):
    _project(tmp_path)
    (tmp_path / "package.ttl").write_text(
        READING_PACKAGE.replace("lr:requires d:out .", "lr:requires d:a ."), encoding="utf-8")
    assert assemble_project(tmp_path).readings == []
