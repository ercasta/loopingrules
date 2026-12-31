"""The assembler: a description lands into a machine (doc/notes/assemble.md).

A **tool**, not an engine feature: landings are `when / then` rules (data), the assembler runs them and
returns the machine's rules. A landing that matches nothing is the **ask** (silent), never a guessed
default -- and nothing is written for a silent assembly.
"""

from __future__ import annotations

import pytest
from rdflib import Graph, Literal, Namespace, RDF

from loopingrules.assemble import assemble, assemble_project, landings_of

D = Namespace("urn:d:")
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
