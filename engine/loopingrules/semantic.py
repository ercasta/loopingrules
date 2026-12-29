"""The semantic matcher: a sentence -> a **shape**, shared by runtime NL input and pack authoring
(doc/notes/pack_authoring.md §1, doc/notes/matching.md).

One move, two duals: a sentence is *lowered onto a shape* drawn from the packs that exist, and only
then does anything happen -- a **fact** for the sheet, a **definition** for a pack (`nl.py`), or an
**ask**. Both targets call this one matcher; neither compiles its own.

It is **pure**: no rdflib, no engine. The caller builds the four pieces of data and reads the
candidates back:

- a **lexicon** -- `[(term, [type, ...], [surface, ...])]`: the terms in play and the words that name
  them (a surface is matched by **maximal munch**);
- **shapes** -- `[(name, relation, {port: type})]`: the arrangements of typed ports a sentence may
  conform to (in the model these are the packs' own forms);
- **cues** -- `{relation: [word, ...]}`: the words that cue a relation kind, matched **longest-first**;
- **names** -- `{term: (shape, binding)}`: a term that *is a name for* a shape, so mentioning it
  lowers to that shape at cost 1 (`matching.md` §4).

`parse` returns the **candidates** -- every `(shape, binding, cost)` the sentence conforms to -- and
`outcome` collapses them to the honest outcomes: one shape, **plural** (a conjunction means several
lines), **ambiguous** (a genuine ask), or **none** (a gap: define, or ask). Ambiguity and gaps become
asks, never a silent pick (`grounding.md` §4--§5, `patterns.md` §4).
"""

from __future__ import annotations

import re


def norm(text: str) -> str:
    """A sentence (or a surface/phrase) folded for matching: lowercased, punctuation to spaces."""
    return " " + re.sub(r"[^a-z0-9]+", " ", str(text).lower()).strip() + " "


def local(iri) -> str:
    return str(iri).rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def _spans(sentence: str, phrase: str):
    """The spans where a cue or surface matches in the normed sentence: a word on a word boundary, a
    phrase as a substring."""
    p = norm(phrase).strip()
    if not p:
        return []
    pat = re.escape(p) if " " in p else r"\b" + re.escape(p) + r"\b"
    return [(m.start(), m.end()) for m in re.finditer(pat, sentence)]


def entities(sentence: str, lexicon: list) -> list:
    """The typed entities a sentence mentions, by **maximal munch**: the longest matching span wins, and
    an overlapping shorter match is dropped (so `RDS PostgreSQL` does not also yield `PostgreSQL`). A
    polysemous term yields one node per type (so it can fill two ports, and the parse must choose/ask)."""
    sn = norm(sentence)
    matches = []
    for iri, types, surfaces in lexicon:
        for s in surfaces:
            for a, b in _spans(sn, s):
                matches.append((b - a, a, b, iri, tuple(types), str(s)))
    kept, taken = [], []
    for _len, a, b, iri, types, s in sorted(matches, key=lambda m: -m[0]):
        if any(a < tb and ta < b for ta, tb in taken):
            continue
        taken.append((a, b))
        for typ in types:
            kept.append((iri, typ, s))
    return kept


def relation_kinds(sentence: str, cues: dict) -> set:
    """The relation kinds cued in the sentence. **Longest cue wins**: a span inside a longer matched
    cue is dropped (so "doesn't need" suppresses the "need" inside it)."""
    sn = norm(sentence)
    spans = []  # (rel, start, end)
    for rel, words in cues.items():
        for w in words:
            spans += [(rel, a, b) for a, b in _spans(sn, w)]
    kept = [s for s in spans
            if not any(o[1] <= s[1] and s[2] <= o[2] and (o[1], o[2]) != (s[1], s[2]) for o in spans)]
    return {rel for rel, _a, _b in kept}


def _fillings(ports: dict, ents: list) -> list:
    """Every injective assignment of a typed entity to each port -- one **binding**."""
    items = sorted(ports.items())
    out = []

    def rec(i: int, used: set, acc: dict) -> None:
        if i == len(items):
            out.append(dict(acc))
            return
        port, typ = items[i]
        for iri, etyp, _span in ents:
            if etyp == typ and iri not in used:
                used.add(iri)
                acc[port] = iri
                rec(i + 1, used, acc)
                del acc[port]
                used.discard(iri)

    rec(0, set(), {})
    return out


def _type_index(lexicon: list) -> dict:
    """term -> the set of types the lexicon declares for it (so a name's inner terms can be type-checked
    even though the sentence never mentions them)."""
    idx: dict = {}
    for iri, types, _surfaces in lexicon:
        idx.setdefault(iri, set()).update(types)
    return idx


def parse(sentence: str, lexicon: list, shapes: list, cues: dict, names: dict | None = None) -> list:
    """The **candidates**: every (shape, binding) the sentence conforms to. A **direct** candidate has
    **cost 0** -- the relation kind is cued *and* every typed port is filled by a distinct,
    type-compatible entity, and **every** such filling is a candidate. A **name** (`matching.md` §4)
    adds a candidate at **cost 1**: a mentioned term whose definition is a `(shape, binding)` lows to
    it, checking the inner terms' declared types."""
    ents = entities(sentence, lexicon)
    kinds = relation_kinds(sentence, cues)
    out = []
    for sname, rel, ports in shapes:
        if rel not in kinds:
            continue
        for binding in _fillings(ports, ents):
            out.append({"shape": sname, "binding": binding, "cost": 0})
    if names:
        tidx = _type_index(lexicon)
        mentioned = {iri for iri, _t, _s in ents}
        for iri, (target, binding) in names.items():
            if iri not in mentioned:
                continue
            for sname, _rel, ports in shapes:
                if sname != target:
                    continue
                if all(ports[p] in tidx.get(v, set()) for p, v in binding.items()):
                    out.append({"shape": sname, "binding": dict(binding), "cost": 1})
    return out


_CONJ = (" and ", " but ", " plus ", " as well as ")


def outcome(sentence: str, cands: list) -> str:
    """One candidate -> the shape; several -> **plural** if a coordinating conjunction is present (the
    lines are meant together), else **ambiguous** (a genuine ask); none -> a gap."""
    if not cands:
        return "?none"
    if len(cands) == 1:
        return cands[0]["shape"]
    return "?plural" if any(c in norm(sentence) for c in _CONJ) else "?ambiguous"


def collision_kind(sentence: str, lexicon: list, cues: dict) -> str:
    """Why a sentence has more than one candidate: two cued relations (a compound), a term with two
    types (a **polysemy**), or two terms of one type (a **same-type** collision)."""
    if len(relation_kinds(sentence, cues)) >= 2:
        return "two-cues"
    by_node: dict = {}
    for iri, typ, _s in entities(sentence, lexicon):
        by_node.setdefault(iri, set()).add(typ)
    if any(len(ts) >= 2 for ts in by_node.values()):
        return "polysemy"
    by_type: dict = {}
    for iri, typ, _s in entities(sentence, lexicon):
        by_type.setdefault(typ, set()).add(iri)
    if any(len(nodes) >= 2 for nodes in by_type.values()):
        return "same-type"
    return "other"


def rotated(cues: dict) -> dict:
    """The control: permute the relation labels among the cue groups, so the cue -> kind map is
    meaningless. A real parse must collapse."""
    keys = list(cues)
    return {keys[i]: cues[keys[(i + 1) % len(keys)]] for i in range(len(keys))}


def rotated_names(names: dict) -> dict:
    """The control for the lowering: shuffle which name lowers to which shape, so the name -> shape map
    is meaningless. A real lowering must collapse."""
    keys = list(names)
    return {keys[i]: names[keys[(i + 1) % len(keys)]] for i in range(len(keys))}


# The words a sentence is expected to do without: articles, copulas, coordinators, pronouns. A content
# word outside the lexicon and the cue table is *not* a stopword -- it is the coverage debt, reported.
_STOP = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being", "and", "but", "or", "nor",
    "of", "to", "on", "in", "at", "by", "for", "from", "that", "this", "these", "those", "it", "its",
    "can", "cannot", "not", "no", "does", "do", "did", "we", "you", "they", "i", "he", "she", "should",
    "must", "have", "has", "had", "as", "well", "also", "with", "without", "when", "while", "if",
    "then", "there", "their", "our", "your", "his", "her", "them", "us", "me", "my", "so", "than",
    "more", "most", "want", "wants", "needs", "need",
}


def _covered(sentence: str, lexicon: list, cues: dict):
    """The normed sentence and the spans any term surface or cue word covers in it."""
    sn = norm(sentence)
    cov = []
    for _iri, _types, surfaces in lexicon:
        for s in surfaces:
            cov += _spans(sn, s)
    for _rel, words in cues.items():
        for w in words:
            cov += _spans(sn, w)
    return sn, cov


def unknown_words(sentence: str, lexicon: list, cues: dict) -> list:
    """The **content words** the sentence uses that the lexicon and the cue table do not cover. The
    **unknown-word rate** is the coverage debt (`matching.md` §2); stopwords are ignored, and a token
    inside a covered span is known."""
    sn, cov = _covered(sentence, lexicon, cues)
    out = []
    for m in re.finditer(r"\S+", sn):
        tok = m.group(0)
        a, b = m.start(), m.end()
        if tok in _STOP:
            continue
        if any(ta <= a and b <= tb for ta, tb in cov):
            continue
        out.append(tok)
    return out
