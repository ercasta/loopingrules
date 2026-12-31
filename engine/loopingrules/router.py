"""The router: a prompt reaches the right machine (doc/notes/router.md).

The **first** pack a prompt meets is not the assembler -- it is the router. Given an utterance, in a
system with packs loaded and **machines on the sheet**, it returns a **(context, verb)**: which machine
the message is for (a machine on the sheet, the ask waist, or the assembler) and what it wants (the four
verbs of `assembly.md` §2, plus the ask). Then the context's **local** vocabulary does the lowering.

The routing is **vocabulary-first**:

    the verb      a small, fixed **routing vocabulary** -- the kinds and their cue words
    the context   each context's **surface vocabulary**, derived **on the fly** from the concepts it
                  touches, re-exposing the packs it uses (an assembly re-exposes the vocabulary of its
                  constituents)

A shared word is a genuine **ambiguity**: the honest outcome is the **ask**, never a silent pick. The
routing is a **read** -- it picks a destination and writes nothing.

    from loopingrules.router import contexts, route
    ctxs = contexts(engine)
    route(engine, "place a piece in the four in a row game", ctxs)
    # -> {"verb": "run", "context": "c4", "why": "matched ['four in a row']"}
"""

from __future__ import annotations

from dataclasses import dataclass, field

from rdflib import Namespace, RDF, URIRef

from . import mapping
from .validation import SH
from .vocab import ASM

GM = Namespace("https://loopingrules.org/game#")
GD = Namespace("https://loopingrules.org/grid#")
REQ = Namespace("https://loopingrules.org/request#")

# The **fixed routing vocabulary** (router.md §2): the kinds, and the cue words that decide the VERB.
# The cues are the router's **own** -- a domain word ("in a row" belongs to the game, not to the router)
# would let a command misroute as a description.
KINDS = {
    "run": ("place", "put", "play", "move", "take", "drop"),
    "question": ("who", "what", "how many", "which", "wins"),
    "assemble": ("assemble", "make a game", "pieces fall", "a game where"),
    "author": ("define", "the word", "a new term"),
}
# the kind of context a verb is served by
SERVES = {"run": "run", "question": "question", "assemble": "assemble"}


@dataclass
class Context:
    """A destination: a **machine** on the sheet, the **ask** waist, or the **assembler** (a pack) -- with
    the surface vocabulary derived for it."""

    name: str
    kind: str                                   # "run" | "question" | "assemble"
    anchors: set = field(default_factory=set)
    vocab: set = field(default_factory=set)


def norm(sentence: str) -> str:
    return " " + " ".join("".join(ch if ch.isalnum() else " " for ch in str(sentence).lower()).split()) + " "


def verb(sentence: str, kinds: dict | None = None) -> str | None:
    """The verb: the **longest cue** the fixed routing vocabulary matches; none -> `None` (a gap)."""
    sn, best, best_len = norm(sentence), None, 0
    for kind, cues in (kinds or KINDS).items():
        for cue in cues:
            if f" {cue} " in sn and len(cue) > best_len:
                best, best_len = kind, len(cue)
    return best


def _surfaces(engine, term) -> list:
    return mapping.surfaces([engine.sheet, engine.knowledge, engine.model, engine.shapes], term)


def vocabulary(engine, anchors) -> set:
    """A context's surface vocabulary, **on the fly** (router.md §3): the words of the anchors, plus the
    words of the **predicates and types they use** -- so the constituent packs are re-exposed at top
    level.

    The walk **physically follows the machine's structure on the sheet** (router.md Finding 1): it expands
    only to nodes of a **machine type** (the types of the anchors -- a board, a cell, a game), so it never
    crosses a shared node. A player both games share is not a machine node, so the walk stops there (it
    would otherwise reach the *other* board's cells through `gm:likes`). That is what keeps two machines'
    contexts apart."""
    graphs = [engine.sheet, engine.knowledge]
    types = {t for a in anchors for g in graphs for t in g.objects(a, RDF.type)}
    touched, frontier = set(anchors), set(anchors)
    while frontier:
        nxt: set = set()
        for a in frontier:
            for g in graphs:
                for s, p, o in g.triples((a, None, None)):
                    touched.add(p)
                    if isinstance(o, URIRef) and set(g.objects(o, RDF.type)) & types:
                        nxt.add(o)
                for s, p, o in g.triples((None, None, a)):
                    touched.add(p)
                    if isinstance(s, URIRef) and set(g.objects(s, RDF.type)) & types:
                        nxt.add(s)
        frontier = {t for t in nxt if t not in touched}
        touched |= nxt
    words: set = set()
    for t in touched:
        if isinstance(t, URIRef):
            words |= {s.lower() for s in _surfaces(engine, t)}
    return words


def contexts(engine) -> list:
    """The destinations, derived from the sheet + model: one context per **machine** (per board), the
    **ask** waist, and the **assembler** (a pack)."""
    out: list[Context] = []
    boards = set(engine.knowledge.subjects(RDF.type, GD.Board)) | set(
        engine.sheet.subjects(RDF.type, GD.Board))
    for board in sorted(boards, key=str):
        anchors = {board}
        for g in (engine.sheet, engine.knowledge):
            anchors |= set(g.objects(board, GD.cell))           # the board's cells
            anchors |= set(g.objects(board, GD.line))           # and its lines
            anchors |= set(g.subjects(GM.board, board))         # and the games that use it
        out.append(Context(_name(board), "run", anchors))
    asks = set(engine.sheet.subjects(RDF.type, REQ.Request))
    if asks:
        # the ask's words are its goals too: `req:wants` points at the term that names the question
        goals = {o for r in asks for g in (engine.sheet, engine.knowledge)
                 for o in g.objects(r, REQ.wants)}
        out.append(Context("ask", "question", asks | goals))
    asm = set(engine.shapes.subjects(SH.targetClass, ASM.GameDescription))
    asm |= set(engine.knowledge.subjects(ASM.says, None))       # the pack's voice (its surfaces)
    if asm:
        out.append(Context("assembler", "assemble", asm))
    for c in out:
        c.vocab = vocabulary(engine, c.anchors)
    return out


def _name(term) -> str:
    """A context's short name: the term's own namespace (`.../c4#board` -> `c4`)."""
    return str(term).rsplit("#", 1)[0].rsplit("/", 1)[-1]


def score(sentence: str, vocab: set) -> tuple:
    """A context's routing score: the matched surfaces, longest-first, non-overlapping (maximal munch)."""
    sn = norm(sentence)
    taken, hits = [], []
    for surface in sorted(vocab, key=lambda s: -len(s)):
        s = surface.strip()
        span = sn.find(f" {s} ")
        if not s or span < 0:
            continue
        end = span + len(s) + 2
        if any(span < tb and ta < end for ta, tb in taken):
            continue
        taken.append((span, end))
        hits.append(s)
    return (sum(len(h) for h in hits), len(hits), hits)


def route(engine, sentence: str, ctxs: list | None = None) -> dict:
    """Route an utterance: the **verb** by the fixed routing vocabulary, the **context** by the
    re-exposed vocabulary (vocabulary-first), and an **ask** on a shared word (a tie) or a gap."""
    verb_kind = verb(sentence)
    if verb_kind is None:
        return {"verb": "ask", "context": None, "why": "no kind word -- a gap"}
    eligible = [c for c in (ctxs if ctxs is not None else contexts(engine))
                if c.kind == SERVES[verb_kind]]
    if not eligible:
        return {"verb": verb_kind, "context": None, "why": "no context serves this verb"}
    scored = sorted(((score(sentence, c.vocab), c.name) for c in eligible),
                    key=lambda sc: (sc[0][0], sc[0][1]), reverse=True)
    (sc, _n, hits), name = scored[0]
    if sc == 0:
        return {"verb": verb_kind, "context": None, "why": "no words match -- a gap"}
    if len(scored) > 1 and scored[1][0][0] == sc:
        return {"verb": verb_kind, "context": None,
                "why": f"shared words {hits} -- ambiguous, ask"}
    return {"verb": verb_kind, "context": name, "why": f"matched {hits}"}
