"""Runtime NL input (`doc/notes/slm.md` §2, `doc/notes/vocabulary_learning.md`): a sentence -> triples
about a focus, from the model's **shapes**, its **lexicon** (labels + altLabels) and a small
**input-goal registry**. No pretrained model: rules + matching, verified afterwards by the
shapes.

The model declares what may be *stated* (not everything a shape allows -- the engine also
writes `ar:selected`/`ar:waived`, which a user never types):

```turtle
ar:Design  a lr:InputGoal ; lr:slot ar:capability , ar:hosting , ar:budget .
rev:Review a lr:InputGoal ; lr:about rev:about ; lr:slot rev:lens .
```

- A **goal with no `lr:about`** is filled *on the focus*: each `lr:slot` property is matched
  against the sentence (a `sh:class` property its instances, a `sh:in` its values, a datatype a
  number), and the triples go on the focus.
- A **goal with an `lr:about`** is a *new node about the focus* (a review about a design, whose
  `lr:about` path has `sh:class` = the focus's class): the sentence is matched against its
  `lr:slot`s and the goal node is minted on apply. It is only started when the sentence *asks*
  (`?` or an intent word), so a lens word in a statement does not spawn one.

The result is a **draft** (Turtle + the spans it matched), never applied here: the caller runs
it through the normal paste path -- one undoable edit, validated by the shapes, blank nodes
minted.
"""

from __future__ import annotations

import re

from rdflib import BNode, Graph, Literal, RDF, RDFS, URIRef
from rdflib.namespace import XSD

from .suggest import _rule
from .validation import SH
from .vocab import LR

SKOS = "http://www.w3.org/2004/02/skos/core#"
PREF_LABEL = URIRef(SKOS + "prefLabel")
ALT_LABEL = URIRef(SKOS + "altLabel")
# A term's surfaces: its labels (rdfs:label and skos:prefLabel), its synonyms (skos:altLabel),
# then its local name.
_LABELS = (RDFS.label, PREF_LABEL, ALT_LABEL)

_NUM_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
              "eight": 8, "nine": 9, "ten": 10, "twenty": 20, "thirty": 30, "forty": 40,
              "fifty": 50, "hundred": 100}

# A goal about the focus is only *asked for*, not merely mentioned.
_INTENT = (" is it", " is this", " are we", " will it", " would it", " can we", " can you",
           " should we", " do we", " review", " check", " audit", " assess", " harden",
           " ready", " make", " build", " give me", " we want", " we need a")


def norm(text: str) -> str:
    return " " + re.sub(r"[^a-z0-9]+", " ", str(text).lower()).strip() + " "


def local(term) -> str:
    return str(term).split("#")[-1].split("/")[-1]


def _surfaces_of(engine, term) -> list[str]:
    """A term's surfaces: its prefLabel/altLabel (any graph), then its local name."""
    seen: set[str] = set()
    out: list[str] = []
    for g in (engine.knowledge, engine.sheet):
        for p in _LABELS:
            for o in g.objects(term, p):
                s = str(o)
                if s.lower() not in seen:
                    seen.add(s.lower())
                    out.append(s)
    if local(term).lower() not in seen:
        out.append(local(term))
    return out


def lexicon(engine) -> list[dict]:
    """Every term carrying a label or altLabel, with its surfaces (for the UI, or a check)."""
    terms = set()
    for g in (engine.knowledge, engine.sheet):
        for p in _LABELS:
            terms |= set(g.subjects(p, None))
    return [{"term": t, "surfaces": _surfaces_of(engine, t)} for t in sorted(terms, key=str)]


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


def _match_rule(engine, sentence_norm: str, rule) -> list[tuple]:
    """(value, span) pairs a property rule matches in the sentence."""
    if rule.values:
        cands = list(rule.values)
    elif rule.cls is not None:
        cands = _instances(engine, rule.cls)
    elif rule.datatype == XSD.integer:
        n = _number(sentence_norm)
        return [(Literal(n), str(n))] if n is not None else []
    else:
        return []
    out = []
    for value in cands:
        span = _match_term(engine, sentence_norm, value)
        if span:
            out.append((value, span))
    return out


def _declarations(engine) -> dict:
    """class -> {"slots": [path...], "about": path|None}, from the `lr:InputGoal` registry."""
    out: dict = {}
    for g in (engine.knowledge, engine.sheet):
        for cls in g.subjects(RDF.type, LR.InputGoal):
            d = out.setdefault(cls, {"slots": [], "about": None})
            for p in g.objects(cls, LR.slot):
                if isinstance(p, URIRef) and p not in d["slots"]:
                    d["slots"].append(p)
            about = g.value(cls, LR.about)
            if isinstance(about, URIRef):
                d["about"] = about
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
    """A sentence about `focus` -> a draft: {turtle, triples, spans}."""
    sn = norm(sentence)
    triples: list = []
    spans: list[dict] = []

    if focus is not None:
        decls = _declarations(engine)
        focus_classes = set(engine.sheet.objects(focus, RDF.type)) | set(engine.knowledge.objects(focus, RDF.type))

        def fill(cls, paths):
            for path in paths:
                rule = _rule_for_path(engine, cls, path)
                if rule is None:
                    continue
                for value, span in _match_rule(engine, sn, rule):
                    yield path, value, span

        # (1) fill the focus itself (its class is a goal with no `lr:about`)
        for cls in focus_classes:
            d = decls.get(cls)
            if d and d["about"] is None:
                for path, value, span in fill(cls, d["slots"]):
                    triples.append((focus, path, value))
                    spans.append({"span": span, "term": value})

        # (2) a new goal about the focus (a review about a design)
        asks = "?" in sentence or any(w in (" " + sn) for w in _INTENT)
        for cls, d in decls.items():
            if d["about"] is None or not asks:
                continue
            about_rule = _rule_for_path(engine, cls, d["about"])
            if about_rule is None or about_rule.cls not in focus_classes:
                continue
            filled = [(p, v, s) for p, v, s in fill(cls, d["slots"])]
            if filled:
                node = BNode()
                triples += [(node, RDF.type, cls), (node, d["about"], focus)]
                triples += [(node, p, v) for p, v, _ in filled]
                spans += [{"span": s, "term": v} for _, v, s in filled]

    g = Graph()
    for prefix, ns in engine.model.namespaces():
        g.bind(prefix, ns, override=True)
    for t in triples:
        g.add(t)
    return {"turtle": g.serialize(format="turtle") if triples else "", "triples": triples, "spans": spans}
