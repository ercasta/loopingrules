"""Runtime NL input (`doc/notes/slm.md` §2, `doc/notes/nl_mapping.md`): a sentence -> triples about a
focus, from the model's **shapes** and its **vocabulary**. No pretrained model: the bridge
(`mapping.py`) supplies the terms and the slot words; this module fills a focus with them.

The model declares what may be *stated* -- not everything a shape allows, because the engine also
writes facts a person never types -- by flagging a property shape. The declaration lives with the
shape, in the pack, so there is **no separate registry** (`lr:InputGoal` is retired):

```turtle
req:RequestShape a sh:NodeShape ; sh:targetClass req:Request ;
  sh:property [ sh:path req:wants ; lr:input true ] .
```

A focus's **input properties** (its class's `sh:property`s flagged `lr:input true`) are matched
against the sentence: a `sh:class` property by its instances, a `sh:in` by its values, a datatype by a
number **named by the slot's own words** -- the predicate's labels, plus the labels of the hub roles
bound to it (`mapping.slot_surfaces`). So "budget 40" fills the slot the hub calls *budget*, in every
domain that binds the role.

The result is a **draft** (Turtle + the spans it matched), never applied here: the caller runs it
through the normal paste path -- one undoable edit, validated by the shapes, blank nodes minted.

A **question** is not this module's job: it is lowered onto the **ask waist** (a `req:Request`,
`doc/notes/ask.md`), which the bridge supplies as an ordinary shape.
"""

from __future__ import annotations

import re

from rdflib import Graph, Literal, RDF, URIRef
from rdflib.namespace import XSD

from . import mapping
from .store import Union
from .suggest import _rule
from .validation import SH

# A goal about the focus is only *asked for*, not merely mentioned (kept for callers).
_INTENT = (" is it", " is this", " are we", " will it", " would it", " can we", " can you",
           " should we", " do we", " review", " check", " audit", " assess", " harden",
           " ready", " make", " build", " give me", " we want", " we need a")

_NUM_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
              "eight": 8, "nine": 9, "ten": 10, "twenty": 20, "thirty": 30, "forty": 40,
              "fifty": 50, "hundred": 100}


def norm(text: str) -> str:
    return " " + re.sub(r"[^a-z0-9]+", " ", str(text).lower()).strip() + " "


def local(term) -> str:
    return mapping.local(term)


def _surfaces_of(engine, term) -> list[str]:
    """A term's words: its labels (any graph), then its local name -- from the bridge."""
    return mapping.surfaces([engine.knowledge, engine.sheet], term)


def lexicon(engine) -> list:
    """The model's vocabulary for the UI or a check: `(term, [type, ...], [surface, ...])`."""
    return mapping.lexicon(Union(engine.knowledge, engine.sheet))


def _match_term(engine, sentence_norm: str, term):
    hits = [s for s in _surfaces_of(engine, term) if norm(s) in sentence_norm]
    return max(hits, key=len) if hits else None


def _instances(engine, cls):
    out: list = []
    for g in (engine.sheet, engine.knowledge):
        for i in g.subjects(RDF.type, cls):
            if isinstance(i, URIRef) and i not in out:
                out.append(i)
    return out


def _number(sentence_norm: str):
    m = re.search(r"\b(\d+)\b", sentence_norm)
    if m:
        return int(m.group(1))
    for w in sentence_norm.split():
        if w in _NUM_WORDS:
            return _NUM_WORDS[w]
    return None


def _named(model, sentence_norm: str, path) -> bool:
    """A datatype slot is filled only when a word **names** it: the predicate's own label or local
    name, or a hub role bound to it (`mapping.slot_surfaces`) -- so a bare number is not enough."""
    return any(norm(s) in sentence_norm for s in mapping.slot_surfaces(model, path))


def _match_rule(engine, sentence_norm: str, rule, path, model) -> list[tuple]:
    """(value, span) pairs a property rule matches in the sentence."""
    if rule.values:
        cands = list(rule.values)
    elif rule.cls is not None:
        cands = _instances(engine, rule.cls)
    elif rule.datatype == XSD.integer:
        n = _number(sentence_norm)
        if n is None or not _named(model, sentence_norm, path):
            return []
        return [(Literal(n), str(n))]
    else:
        return []
    out = []
    for value in cands:
        span = _match_term(engine, sentence_norm, value)
        if span:
            out.append((value, span))
    return out


def _rule_for_path(engine, cls, path):
    """The PropertyRule for `path` on `cls`'s shape, or None."""
    shapes = engine.shapes
    for shape in shapes.subjects(SH.targetClass, cls):
        for ps in shapes.objects(shape, SH.property):
            if shapes.value(ps, SH.path) == path:
                return _rule(shapes, ps)
    return None


def convert(engine, sentence: str, focus: URIRef | None) -> dict:
    """A sentence about `focus` -> a draft: {turtle, triples, spans}.

    The focus's class declares which of its properties a person may state (`lr:input true`); each is
    matched against the sentence and the triples go on the focus. Nothing is written here.
    """
    sn = norm(sentence)
    triples: list = []
    spans: list[dict] = []

    if focus is not None:
        # the model the words are read against: the shapes (definitions) and the knowledge (the hub
        # roles and their bindings) -- the sheet is added for a term's own labels.
        model = Union(engine.shapes, engine.knowledge)
        focus_classes = (set(engine.sheet.objects(focus, RDF.type))
                         | set(engine.knowledge.objects(focus, RDF.type)))
        for cls in focus_classes:
            for path in mapping.input_paths(engine.shapes, cls):
                rule = _rule_for_path(engine, cls, path)
                if rule is None:
                    continue
                for value, span in _match_rule(engine, sn, rule, path, model):
                    triples.append((focus, path, value))
                    spans.append({"span": span, "term": value})

    g = Graph()
    for prefix, ns in engine.model.namespaces():
        g.bind(prefix, ns, override=True)
    for t in triples:
        g.add(t)
    return {"turtle": g.serialize(format="turtle") if triples else "", "triples": triples, "spans": spans}
