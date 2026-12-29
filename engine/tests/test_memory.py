"""Memory: a ring of the most recent changes, read by judges and rules (design D58).

Memory is off unless the model declares `lr:memory a lr:Memory`. When it is on, the last
`lr:size` journal transactions are materialized as triples in the view (a slot per
transaction, with the changed triples restated under `lr:added` / `lr:removed`), so a rule
can read what just happened. It is a projection of the journal: rebuilt from it, never
journaled, and correct under undo and replay.
"""

from rdflib import RDF, Literal, URIRef

from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.vocab import LR

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")
MEM = "lr:memory a lr:Memory ; lr:size 4 .\n"
EX = "https://example.org/"
A, V, DONE = URIRef(EX + "a"), URIRef(EX + "v"), URIRef(EX + "done")
GOAL, TOUCHED = URIRef(EX + "goal"), URIRef(EX + "touched")


def make(tmp_path, model: str, sheet: str = "") -> Engine:
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "model.ttl").write_text(PFX + model)
    (tmp_path / "sheet.ttl").write_text(PFX + sheet)
    return Engine(Project.load(tmp_path, persist=False))


def newest(eng: Engine):
    """The slot the cursor points at (the newest change), or None."""
    return eng.memory.value(LR.memory, LR.head)


def test_memory_is_off_unless_declared(tmp_path):
    eng = make(tmp_path, "", "ex:a ex:v 1 .")
    assert eng.memory_size == 0
    assert len(eng.memory) == 0
    assert (LR.memory, None, None) not in eng.view  # nothing leaks into the view
    assert (LR.memory, None, None) not in eng.sheet  # nor the sheet


def test_a_change_becomes_a_slot(tmp_path):
    eng = make(tmp_path, MEM, "ex:a ex:v 1 .")
    eng.edit(add=[(A, DONE, Literal(True))])
    eng.refresh()
    slot = newest(eng)
    assert slot is not None
    assert (slot, LR.seq, Literal(0)) in eng.memory
    assert eng.memory.value(slot, LR.kind) == LR.Added
    assert eng.memory.value(slot, LR.source) == Literal("edit")
    assert (slot, LR.about, A) in eng.memory
    # the added triple is restated by RDF reification
    stmt = eng.memory.value(slot, LR.added)
    assert (stmt, RDF.type, RDF.Statement) in eng.memory
    assert (stmt, RDF.subject, A) in eng.memory
    assert (stmt, RDF.object, Literal(True)) in eng.memory


def test_a_removed_triple_is_backed_up(tmp_path):
    eng = make(tmp_path, MEM, "ex:a ex:v 1 .")
    eng.edit(remove=[(A, V, Literal(1))])
    eng.refresh()
    slot = newest(eng)
    assert eng.memory.value(slot, LR.kind) == LR.Removed
    stmt = eng.memory.value(slot, LR.removed)  # the removed triple survives in the slot
    assert (stmt, RDF.subject, A) in eng.memory
    assert (stmt, RDF.object, Literal(1)) in eng.memory
    assert (A, V, Literal(1)) not in eng.sheet  # gone from the board


def test_a_value_change_is_a_modification(tmp_path):
    eng = make(tmp_path, MEM, "ex:a ex:v 1 .")
    eng.edit(add=[(A, V, Literal(2))], remove=[(A, V, Literal(1))])
    eng.refresh()
    assert eng.memory.value(newest(eng), LR.kind) == LR.Modified


def test_the_ring_wraps_and_the_cursor_points_at_the_newest(tmp_path):
    eng = make(tmp_path, "lr:memory a lr:Memory ; lr:size 2 .\n", "ex:a ex:v 1 .")
    for i in range(3):
        eng.edit(add=[(A, URIRef(EX + f"v{i}"), Literal(i))])
    eng.refresh()
    slots = set(eng.memory.subjects(RDF.type, LR.Slot))
    assert len(slots) == 2  # a fixed pool of two, reused
    seqs = sorted(int(eng.memory.value(s, LR.seq)) for s in slots)
    assert seqs == [1, 2]  # the oldest (0) was overwritten
    head = eng.memory.value(LR.memory, LR.head)
    assert int(eng.memory.value(head, LR.seq)) == 2


def test_a_judge_reads_the_memory(tmp_path):
    judge = '''
    ex:recent a lr:Judge ; rdfs:label "recent changes" ;
      lr:query """CONSTRUCT { ex:goal ex:touched ?s }
                  WHERE { lr:memory lr:head ?h . ?h lr:about ?s }""" .
    '''
    eng = make(tmp_path, MEM + judge, "ex:a ex:v 1 .")
    assert (GOAL, TOUCHED, A) not in eng.derived.graph  # nothing yet
    eng.edit(add=[(A, DONE, Literal(True))])  # a change touches ex:a
    eng.refresh()
    assert (GOAL, TOUCHED, A) in eng.derived.graph


def test_the_fast_matcher_sees_the_memory(tmp_path):
    op = ('ex:note a lr:Operation ; rdfs:label "note" ; '
          'lr:where "lr:memory lr:head ?h" ; lr:insert "ex:mark ex:fired true" .')
    eng = make(tmp_path, MEM + op, "ex:a ex:v 1 .")
    assert not any(a.operation.iri == URIRef(EX + "note") for a in eng.applications())
    eng.edit(add=[(A, DONE, Literal(True))])  # the memory now has a head
    assert any(a.operation.iri == URIRef(EX + "note") for a in eng.applications())


def test_an_undo_is_its_own_slot(tmp_path):
    eng = make(tmp_path, MEM, "ex:a ex:v 1 .")
    eng.edit(add=[(A, DONE, Literal(True))])
    eng.refresh()
    first = newest(eng)
    eng.undo()
    eng.refresh()
    undo_slot = newest(eng)
    assert undo_slot != first  # the undo is itself a transaction, so the memory advances
    assert eng.memory.value(undo_slot, LR.source) == Literal("undo")
    stmt = eng.memory.value(undo_slot, LR.removed)  # the undo removed what the edit added
    assert (stmt, RDF.object, Literal(True)) in eng.memory
