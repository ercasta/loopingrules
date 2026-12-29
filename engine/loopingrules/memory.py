"""Memory: a ring of the most recent changes, kept current from the journal (design D58).

A run is a sequence of transactions -- a tick, an edit, a tool result, an ack, an undo -- and
the journal already holds them. **Memory** materializes the last handful of those transactions
as triples, so that judges, action proposers and operations can *read* what just happened. It is
not a function of the current state (a judge is), so it cannot be a judge: it is a projection of
the journal tail, rebuilt from it, never journaled, and correct under undo and replay.

The layout is a **circular buffer**: a fixed pool of `lr:size` slots reused as it wraps, with a
cursor pointing at the newest.

    lr:memory a lr:Memory ; lr:size 64 ; lr:head <slot> ; lr:seq 1234 .
    <slot> a lr:Slot ; lr:seq 1234 ; lr:index 18 ;
           lr:kind lr:Added | lr:Removed | lr:Modified | lr:Changed ;
           lr:source "tick" ; lr:label "count lines" ; lr:about <subject> ;
           lr:added <a1>, <a2> ; lr:removed <d1> .
    <a1> a rdf:Statement ; rdf:subject s ; rdf:predicate p ; rdf:object o .

A slot's `lr:seq` is the journal position (monotone: a bigger number is newer), so readers can
order slots and tell how recent one is; `lr:index` is its position in the ring. The changed
triples are restated with RDF's own reification, so a **removed** triple survives in its slot
(the "backup": the board no longer holds it, the memory does). A slot is `lr:Modified` when a
removal and an addition share a subject and either a predicate or an object (a value changed),
`lr:Changed` when a transaction mixed unrelated adds and removes, else `lr:Added` / `lr:Removed`.

Slots and statements use fixed `urn:lr:mem:` names (position in the ring, not the journal
number), so rewriting a slot diffs cleanly against the previous memory: the evicted slot's
triples are removed, the new one's are added.

Memory is **off unless a model declares it**: knowledge says

    lr:memory a lr:Memory ; lr:size 64 .

so every existing model is byte-for-byte unchanged. It is a read-only part of `Engine.view`
(sheet + knowledge + derived + memory); nothing writes it by hand.
"""

from __future__ import annotations

from rdflib import RDF, Graph, Literal, Namespace, URIRef
from rdflib.namespace import XSD

from .vocab import LR

ADDED, REMOVED, MODIFIED, CHANGED = LR.Added, LR.Removed, LR.Modified, LR.Changed
DEFAULT_SIZE = 32
MEMORY_NS = Namespace("urn:lr:mem:")
_MEM = str(MEMORY_NS)


def size(g: Graph) -> int:
    """The declared ring size, or 0 (memory off) when the model declares no `lr:Memory`.
    `lr:size` on `lr:memory` sets it; a bare declaration uses the default."""
    declared = (LR.memory, RDF.type, LR.Memory) in g or g.value(LR.memory, LR.size) is not None
    if not declared:
        return 0
    value = g.value(LR.memory, LR.size)
    if value is None:
        return DEFAULT_SIZE
    try:
        return max(0, int(value.toPython()))
    except (TypeError, ValueError):
        return DEFAULT_SIZE


def slot_iri(n: int, size: int) -> URIRef:
    """The ring slot for journal transaction `n` (its position wraps)."""
    return URIRef(f"{_MEM}slot:{n % size}")


def _statement_iri(n: int, size: int, which: str, i: int) -> URIRef:
    return URIRef(f"{_MEM}slot:{n % size}:{which}{i}")


def classify(added: list, deleted: list):
    """The slot's kind: Modified when a removal and an addition are a single value's change,
    Changed when puts and takes are mixed, else Added / Removed."""
    if added and deleted:
        for d in deleted:
            for a in added:
                if d != a and d[0] == a[0] and (d[1] == a[1] or d[2] == a[2]):
                    return MODIFIED
        return CHANGED
    return ADDED if added else REMOVED


def commit(tx, size: int) -> set:
    """One transaction's triples in the ring (its slot), without the ledger's cursor."""
    slot = slot_iri(tx.n, size)
    out = {(slot, RDF.type, LR.Slot),
           (slot, LR.seq, Literal(tx.n, datatype=XSD.integer)),
           (slot, LR["index"], Literal(tx.n % size, datatype=XSD.integer)),
           (slot, LR.kind, classify(tx.added, tx.deleted))}
    if tx.headers.get("kind"):
        out.add((slot, LR.source, Literal(tx.headers["kind"])))
    if tx.headers.get("label"):
        out.add((slot, LR.label, Literal(tx.headers["label"])))
    for i, t in enumerate(tx.added):
        node = _statement_iri(tx.n, size, "a", i)
        out |= {(node, RDF.type, RDF.Statement), (node, RDF.subject, t[0]),
                (node, RDF.predicate, t[1]), (node, RDF.object, t[2])}
        out.add((slot, LR.added, node))
    for i, t in enumerate(tx.deleted):
        node = _statement_iri(tx.n, size, "d", i)
        out |= {(node, RDF.type, RDF.Statement), (node, RDF.subject, t[0]),
                (node, RDF.predicate, t[1]), (node, RDF.object, t[2])}
        out.add((slot, LR.removed, node))
    for subject in {t[0] for t in tx.added} | {t[0] for t in tx.deleted}:
        out.add((slot, LR.about, subject))
    return out


def cursor(head_n: int, size: int) -> set:
    """The ledger's pointer: the newest slot and its sequence number."""
    return {(LR.memory, LR.head, slot_iri(head_n, size)),
            (LR.memory, LR.seq, Literal(head_n, datatype=XSD.integer))}


def build(journal: list, size: int) -> Graph:
    """The last `size` transactions of `journal`, as the memory graph. Deterministic: the same
    journal and size give the same triples (so replay and the observer rule hold). Used at load;
    after that the engine updates only the slots that changed (`_sync_memory`)."""
    g = Graph()
    g.bind("lr", LR)
    g.bind("rdf", RDF)
    g.bind("mem", MEMORY_NS)
    if not size:
        return g  # memory off: nothing at all in the view
    g.add((LR.memory, RDF.type, LR.Memory))
    g.add((LR.memory, LR.size, Literal(size, datatype=XSD.integer)))
    txs = journal[-size:]
    for tx in txs:
        for t in commit(tx, size):
            g.add(t)
    if txs:
        for t in cursor(txs[-1].n, size):
            g.add(t)
    return g
