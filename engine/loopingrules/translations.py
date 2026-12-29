"""Translations: read a shape as another shape, only when the tick would otherwise stall
(doc/notes/translations.md).

A translation is **judge-shaped** -- a SPARQL CONSTRUCT: it reads the state and writes triples.
But its triples are **not** part of the shared view. They are computed into a **fallback overlay**,
only when the competition finds no applicable action ("nothing matches exactly"), tried in
**recency** order, up to a flat **depth** (N). The overlay is used to *retry* the competition and is
**never merged**: the translated shape is a *reading*, not a change, so the sheet and the shared
derived view are untouched.

    ex:degreeAsCentral a lr:Translation ; rdfs:label "a central cell is a central thing" ;
      lr:query \"\"\"CONSTRUCT { ?cell ex:central ?d } WHERE { ?cell gd:degree ?d }\"\"\" .

A translation is a **definition** (D28), off unless declared. `lr:enabled false` turns one off; the
model sets the flat depth with `lr:translations lr:depth N` in knowledge; `Engine.set_translations`
turns the whole system off for a session (the hallucination lever, D37's shape). Translations never
compete -- they only *awaken* a judge or a proposer -- and a translation that fired is recorded in
the tick's **report** (the decision's explanation, `pack_authoring.md` principle 8), never on a
triple, so nothing tracks provenance (`translations.md`).
"""

from __future__ import annotations

from dataclasses import dataclass

from rdflib import BNode, Graph, RDF, RDFS, URIRef

from .readsets import affected, reads, touched
from .security import check_query
from .store import prepared, prologue
from .vocab import LR

DEFAULT_DEPTH = 1   # how many translation passes a fallback may chain, unless the model says
RANK_WINDOW = 64    # the last transactions recency is read from (a bound, not a policy)


@dataclass
class Translation:
    """One shape read as another: a CONSTRUCT whose triples go to the fallback overlay."""

    iri: URIRef
    name: str
    query: str
    layer: str | None = None
    reads: frozenset = frozenset()   # the D33 read-set keys (for the recency order)
    enabled: bool = True
    comment: str = ""                # an authored gloss (rdfs:comment), for the explanation


def load_translations(g: Graph, layer: str | None = None) -> list[Translation]:
    """The lr:Translations of a graph. Refuses a malformed one, like a judge: lr:query must be a
    CONSTRUCT whose template predicates are constants and whose template makes no blank nodes."""
    out = []
    prefixes = prologue(g)
    for iri in sorted(set(g.subjects(RDF.type, LR.Translation)), key=str):
        label = g.value(iri, RDFS.label)
        name = str(label) if label else g.namespace_manager.normalizeUri(iri)
        query = g.value(iri, LR.query)
        if query is None:
            raise ValueError(f"translation {name} has no lr:query")
        text = prefixes + str(query)
        check_query(text, f"translation {name}")
        q = prepared(text)
        if q.algebra.name != "ConstructQuery":
            raise ValueError(f"translation {name}: lr:query must be a CONSTRUCT")
        for s, p, o in q.algebra.template or ():  # an empty CONSTRUCT { } has none
            if not isinstance(p, URIRef):
                raise ValueError(f"translation {name}: the template's predicates must be constants")
            if isinstance(s, BNode) or isinstance(o, BNode):
                raise ValueError(f"translation {name}: the template can't make blank nodes")
        enabled = g.value(iri, LR.enabled)
        out.append(Translation(iri, name, str(query), layer, reads(text),
                               True if enabled is None else bool(enabled.toPython()),
                               comment=str(g.value(iri, RDFS.comment) or "")))
    return out


def depth(g: Graph) -> int:
    """The flat translation depth (N): how many passes a fallback may chain. `lr:translations lr:depth`
    in knowledge; the default when the model says nothing; 0 disables the fallback."""
    value = g.value(LR.translations, LR.depth)
    if value is None:
        return DEFAULT_DEPTH
    try:
        return max(0, int(value.toPython()))
    except (TypeError, ValueError):
        return DEFAULT_DEPTH


def rank(translations: list[Translation], journal: list, window: int = RANK_WINDOW) -> list[Translation]:
    """The translations in **recency** order: the one touching the newest change first; a translation
    nothing recent touched goes last; ties fall back to the IRI, so the order is deterministic and
    replays (D52). Recency is the first slice's policy (`translations.md`): a fresh fact is usually
    the one whose vocabulary is not yet joined, so it is the one worth trying first."""
    tail = journal[-window:] if window and journal else []
    def newest(t: Translation) -> int:
        best = -1
        for tx in tail:
            if affected(t.reads, touched(tx.added | tx.deleted)):
                best = max(best, tx.n)
        return best
    return sorted(translations, key=lambda t: (-newest(t), str(t.iri)))
