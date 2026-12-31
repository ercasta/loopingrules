"""The assembler: a description lands into a machine (doc/notes/assemble.md).

A **tool**, not an engine feature: landings are `when / then` rules (data), the assembler runs them and
returns the machine's rules. A landing that matches nothing is the **ask** (silent), never a guessed
default -- and nothing is written for a silent assembly.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from rdflib import Graph, Literal, Namespace, RDF

from loopingrules.assemble import assemble, assemble_project, inventory, landings_in, landings_of
from loopingrules.engine import Engine
from loopingrules.project import Project

D = Namespace("urn:d:")
EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
LR = Namespace("https://loopingrules.org/ns#")
PFX = ('@prefix rl: <https://loopingrules.org/rl#> . @prefix d: <urn:d:> . '
       '@prefix lr: <https://loopingrules.org/ns#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n')

# The description names a board and whether pieces fall; the landing copies the value onto the board and
# lands a piece (the **bind** grade: one generic piece plus a value).
DESCRIPTION = PFX + """
d:ttt a d:Description ; d:board d:board ; d:falls true .
d:board d:cols 3 ; d:rows 3 .
"""

LANDING = PFX + """
d:lands a rl:Rule ; rl:label "land the board's judge" ; rl:law rl:Judge ;
  rl:when ( [ rl:s rl:v:d ; rl:p d:board ; rl:o rl:v:b ]
            [ rl:s rl:v:d ; rl:p d:falls ; rl:o rl:v:f ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:b ; rl:p d:falls ; rl:o rl:v:f ] ]
            [ rl:add [ rl:s d:judge ; rl:p rdf:type ; rl:o lr:Judge ] ] ) .
"""

NO_VALUE = PFX + "d:ttt a d:Description ; d:board d:board . d:board d:cols 3 ."


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


def test_landings_are_read_from_data():
    assert [r.name for r in landings_of(_graph(LANDING))] == ["land the board's judge"]


def test_a_landing_lands_the_piece_and_copies_the_value():
    result = assemble(_graph(DESCRIPTION), landings_of(_graph(LANDING)))
    assert (D.judge, RDF.type, LR.Judge) in result.landed        # the piece: an ordinary role, no class
    assert (D.board, D.falls, Literal(True)) in result.landed    # the value, copied in (bind)
    assert result.matched == ["land the board's judge"] and result.ok


def test_a_silent_landing_is_the_ask_not_a_guess():
    result = assemble(_graph(NO_VALUE), landings_of(_graph(LANDING)))
    assert result.landed == set() and not result.ok
    assert result.silent == ["land the board's judge"]           # a requirement unstated -> the ask


def test_assemble_project_writes_the_machine(tmp_path):
    (tmp_path / "assemble.ttl").write_text(DESCRIPTION + LANDING, encoding="utf-8")
    result = assemble_project(tmp_path)
    assert result.ok and (tmp_path / "assembled.ttl").exists()
    written = _graph((tmp_path / "assembled.ttl").read_text(encoding="utf-8"))
    assert (D.judge, RDF.type, LR.Judge) in written


def test_a_silent_assembly_writes_nothing(tmp_path):
    (tmp_path / "assemble.ttl").write_text(NO_VALUE + LANDING, encoding="utf-8")
    result = assemble_project(tmp_path)
    assert not result.ok and not (tmp_path / "assembled.ttl").exists()


def test_a_project_without_a_description_is_refused(tmp_path):
    with pytest.raises(FileNotFoundError):
        assemble_project(tmp_path)


# --- the landings can live in a pack an app references --------------------------------------

def test_landings_in_reads_the_project_and_its_packs(tmp_path):
    """A project's landings are its own `assemble.ttl` **and** every installed pack's `*.ttl`, so a
    pack can provide the landings and the app ships only a description."""
    (tmp_path / "assemble.ttl").write_text(DESCRIPTION, encoding="utf-8")
    pack = tmp_path / "layers" / "assembly"
    pack.mkdir(parents=True)
    (pack / "landings.ttl").write_text(LANDING, encoding="utf-8")
    assert [r.name for r in landings_in(tmp_path)] == ["land the board's judge"]


def test_an_unselected_landing_does_not_block_the_write(tmp_path):
    """A pack carries alternatives; a landing that does not apply is reported in `silent` but the
    assembly still happens (only *nothing* landing is the ask)."""
    other = (PFX + "d:else a rl:Rule ; rl:law rl:Judge ;\n"
             "  rl:when ( [ rl:s rl:v:x ; rl:p d:nope ; rl:o rl:v:y ] ) ;\n"
             "  rl:then ( [ rl:add [ rl:s d:z ; rl:p rdf:type ; rl:o lr:Judge ] ] ) .\n")
    (tmp_path / "assemble.ttl").write_text(DESCRIPTION + LANDING + other, encoding="utf-8")
    result = assemble_project(tmp_path)
    assert result.ok and result.landed and (tmp_path / "assembled.ttl").exists()
    assert result.matched == ["land the board's judge"] and len(result.silent) == 1


def test_the_assembly_packs_load_as_layers(tmp_path):
    """`rl:Rule` is a **definition**, not knowledge: a pack carrying landings (blank nodes and all)
    loads like any other pack, and the engine's tick ignores it (the assembler is a tool). The
    **generic** assembler (`assembly`) and the **domain** pack (`game-assembly`) install side by side
    -- the split that lets the assembler work with any thin pack."""
    for source in ("assembly", "game-assembly"):
        pack = tmp_path / "layers" / source
        pack.mkdir(parents=True)
        for f in (EXAMPLES / source).glob("*.ttl"):
            (pack / f.name).write_bytes(f.read_bytes())
    (tmp_path / "model.ttl").write_text(PFX, encoding="utf-8")
    (tmp_path / "sheet.ttl").write_text(PFX, encoding="utf-8")
    engine = Engine(Project.load(tmp_path, persist=False))  # would raise on blank-node knowledge
    assert landings_in(tmp_path)  # the domain pack's landings are readable from the installed layer
    assert engine.operations == [] and engine.action_proposers == []  # the tick does not run them


# --- the examples: the meaning check (assemble.md §3.5) -------------------------------------

ASM = "@prefix asm: <https://loopingrules.org/assembly#> .\n"
RDFS = "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
EX_DESCRIPTION = PFX + ASM + "d:desc a d:Description ; d:flag true .\n"
EX_LANDING = PFX + """
d:lands a rl:Rule ; rl:law rl:Judge ;
  rl:when ( [ rl:s rl:v:d ; rl:p d:flag ; rl:o rl:v:f ] ) ;
  rl:then ( [ rl:add [ rl:s d:ok ; rl:p rdf:type ; rl:o lr:Judge ] ]
            [ rl:add [ rl:s d:ok ; rl:p lr:query ;
                       rl:o "CONSTRUCT { ?s <urn:d:ok> true } WHERE { ?s a <urn:d:Thing> }" ] ] ) .
"""
EX_EXAMPLE = (PFX + ASM + RDFS
              + 'd:ex a asm:Example ; rdfs:label "a thing is ok" ;\n'
                '  asm:given """@prefix d: <urn:d:> . d:x a d:Thing .""" ;\n'
                '  asm:expects """@prefix d: <urn:d:> . d:x d:ok true .""" .\n')


def _project(tmp_path, example: str = EX_EXAMPLE) -> None:
    (tmp_path / "model.ttl").write_text(PFX, encoding="utf-8")
    (tmp_path / "sheet.ttl").write_text(PFX, encoding="utf-8")
    (tmp_path / "assemble.ttl").write_text(EX_DESCRIPTION + EX_LANDING + example, encoding="utf-8")


def test_a_description_carries_examples_and_the_machine_is_checked(tmp_path):
    _project(tmp_path)
    result = assemble_project(tmp_path)
    assert result.ok and [e.name for e in result.examples] == ["a thing is ok"]
    assert result.failed == []                      # the landed judge makes the expectation hold


def test_a_wrong_example_is_caught(tmp_path):
    _project(tmp_path, EX_EXAMPLE.replace("d:x d:ok true", "d:x d:nope true"))
    result = assemble_project(tmp_path)
    assert result.ok and len(result.failed) == 1    # an instance where a wrong machine is visible


# --- the inventory: the signature read (assemble.md §3.1) -----------------------------------

def _packages(tmp_path, ttl: str) -> None:
    (tmp_path / "package.ttl").write_text(PFX + ttl, encoding="utf-8")
    (tmp_path / "model.ttl").write_text(PFX, encoding="utf-8")
    (tmp_path / "sheet.ttl").write_text(PFX, encoding="utf-8")


def test_inventory_reports_an_unmet_requirement(tmp_path):
    _packages(tmp_path, "d:app a lr:Package ; lr:requires d:absent .")
    inv = inventory(tmp_path)
    assert inv.unmet() == ["d:absent"] and inv.unused() == []


def test_inventory_pairs_a_provider_with_a_requirer(tmp_path):
    _packages(tmp_path, "d:a a lr:Package ; lr:provides d:x ."
                        "d:b a lr:Package ; lr:requires d:x .")
    inv = inventory(tmp_path)
    assert inv.unmet() == [] and inv.unused() == []
