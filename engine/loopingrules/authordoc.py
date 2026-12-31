"""Authoring a pack from prose: the sectioned front door (doc/notes/pack_authoring.md §6-7).

An author writes a **markdown document with a small, predefined set of sections** (the headings are the
target; the sentences inside are free). This module is the **first slice** -- *one section, not the
parse* (§7): the document parses into `au:Section` / `au:Sentence` nodes, the **registry** of section
kinds is data (a meta-pack), one section (**Terms**) compiles by an explicit table, the emit loads, and
**two verifiers** run (form: shapes + author-lints; meaning: a validation corpus). The semantic parse
(sentence -> shape) is a later slice; here the shape is chosen explicitly.

The same driver routes every line to the layer its **heading** declares -- a **fact** (-> the sheet,
checked by the shapes, `nl.py`) or a **definition** (-> a pack, checked by the shapes *and* the
author-lints). Nothing is committed without ratification; an unknown heading or an unresolved line is
an **ask** (`lr:Clarify`), never a silent pick (`grounding.md` §4-5, `patterns.md` §4).

    from rdflib import Graph
    from loopingrules import authordoc as A

    reg = A.load_registry(Graph().parse("examples/authoring/registry.ttl"))
    draft = A.author(markdown, reg, base=Namespace("https://example.org/billing#"),
                     engine=engine, focus=EX.b)
    A.emit_turtle(draft, ...)     # the definitions (Turtle the engine loads into a pack)
    A.author_lints(draft, reg)    # the form verifier's findings
"""

from __future__ import annotations

import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, RDFS, URIRef

from . import mapping, semantic
from .vocab import LR

AU = Namespace("https://loopingrules.org/authoring#")
_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*$")
_LIST = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
_ARTICLE = re.compile(r"^(?:a|an|the)\s+")


# --- the document -> sections (the parser) ---------------------------------------------------

@dataclass(frozen=True)
class Section:
    """One heading and the sentences under it (blank lines dropped; list markers stripped)."""
    heading: str
    lines: tuple


def parse(markdown: str) -> list[Section]:
    """A markdown document -> its sections, in order. `#`..`######` start a section; every non-blank
    line under it is a sentence. A line before the first heading is dropped (a document starts with
    its first section)."""
    out: list[Section] = []
    heading: str | None = None
    lines: list[str] = []

    def flush() -> None:
        if heading is not None:
            out.append(Section(heading, tuple(lines)))

    for raw in markdown.splitlines():
        m = _HEADING.match(raw)
        if m:
            flush()
            heading, lines = m.group(2).strip(), []
            continue
        text = raw.strip()
        if heading is None or not text:
            continue
        lines.append(_LIST.sub("", text))
    flush()
    return out


def document(sections: list[Section]) -> Graph:
    """The document as triples (`au:Section` / `au:Sentence`), in order -- the authoring *sheet*."""
    g = Graph()
    g.bind("au", AU)
    for i, sec in enumerate(sections, 1):
        node = AU[f"section{i}"]
        g.add((node, RDF.type, AU.Section))
        g.add((node, AU.heading, Literal(sec.heading)))
        g.add((node, AU.order, Literal(i)))
        for j, line in enumerate(sec.lines, 1):
            s = AU[f"sentence{i}_{j}"]
            g.add((s, RDF.type, AU.Sentence))
            g.add((s, AU.text, Literal(line)))
            g.add((s, AU.order, Literal(j)))
            g.add((node, AU.sentence, s))
    return g


# --- the registry (data) ---------------------------------------------------------------------

@dataclass(frozen=True)
class Kind:
    """One section kind: its element kind, its target layer, its verifier, and its heading aliases."""
    name: str
    kind: str
    target: str
    aliases: tuple


def _local(term) -> str:
    return str(term).rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(text).lower()).strip()


def load_registry(graph: Graph) -> dict:
    """The section kinds a registry graph declares, by normalized heading (label and every alias)."""
    out: dict = {}
    for node in graph.subjects(RDF.type, AU.Section):
        aliases = [str(x) for x in graph.objects(node, AU.alias)]
        label = graph.value(node, RDFS.label)
        name = str(label) if label is not None else _local(node)
        kind = Kind(name, _local(graph.value(node, AU.kind)), _local(graph.value(node, AU.target)),
                    tuple(aliases) or (name,))
        for heading in {(str(label) if label is not None else name), *aliases}:
            out[norm(heading)] = kind
    return out


# --- the Terms compiler (the explicit table) -------------------------------------------------

def _camel(words: str) -> str:
    parts = [w for w in re.split(r"[^A-Za-z0-9]+", words) if w]
    return "".join(p[:1].upper() + p[1:] for p in parts)


_SUB = re.compile(r"^(?P<a>.+?)\s+(?:is|are)\s+(?:a\s+kind\s+of\s+|a\s+|an\s+)(?P<b>.+)$")
_CLASS = re.compile(r"^(?P<a>.+?)\s+(?:is|are)\s+(?:a|an)\s+class$")
_PROP = re.compile(r"^(?P<a>.+?)\s+(?:is|are)\s+(?:a|an)\s+property$")


def terms(sentence: str, base, known=frozenset()) -> tuple:
    """One Terms line -> the vocabulary triples it compiles to (the explicit table, §2):
    `X is a class` -> `X a rdfs:Class`; `X is a property` -> `X a rdf:Property`;
    `X is a [kind of] Y` -> `X rdfs:subClassOf Y`. A term the packs already know is **reused** (no
    `a rdfs:Class` is re-stated). Returns `(triples, reason)`; `reason` set means an **ask**."""
    text = norm(sentence.rstrip("."))
    m = _CLASS.match(text)
    if m:
        return [(URIRef(str(base) + _camel(_ARTICLE.sub("", m.group("a")))), RDF.type, RDFS.Class)], None
    m = _PROP.match(text)
    if m:
        return [(URIRef(str(base) + _camel(_ARTICLE.sub("", m.group("a")))), RDF.type, RDF.Property)], None
    m = _SUB.match(text)
    if m:
        a = URIRef(str(base) + _camel(_ARTICLE.sub("", m.group("a"))))
        b = URIRef(str(base) + _camel(_ARTICLE.sub("", m.group("b"))))
        # the *subject* is what the line defines; the *object* is a reference -- it must already be
        # known or defined earlier in the document (else it is a forward reference, a lint).
        out = [(a, RDFS.subClassOf, b)]
        if a not in known:
            out.append((a, RDF.type, RDFS.Class))
        return out, None
    return [], f"cannot compile {sentence!r}: not a form the Terms table knows (an ask)"


# --- the semantic parse (the packs are the grammar) ------------------------------------------

def bridge(graph) -> dict:
    """The matcher's inputs (`lexicon`, `shapes`, `cues`) from a loaded model -- the one bridge runtime
    NL input and authoring share (`nl_mapping.md`). It finds only what the model already says, so the
    packs stay the grammar (`pack_authoring.md` §1)."""
    return mapping.build(graph)


def _predicates(graph) -> dict:
    """`{local name: predicate IRI}` over a model's own (domain) predicates, so a parsed shape's
    relation can be written back as the predicate it came from."""
    out: dict = {}
    for p in set(graph.predicates(None, None)):
        if isinstance(p, URIRef) and mapping._is_domain(p):
            out.setdefault(mapping.local(p), p)
    return out


def interpret(sentence: str, inputs: dict) -> dict:
    """A sentence -> the **shape(s)** it conforms to, with its **evidence** (`pack_authoring.md` §4-§5):
    the shape, the anchoring **cues**, the terms it resolved, and a shape's **unfilled ports**. The
    `outcome` is one shape (a proposal), `?plural` (several lines meant together), `?ambiguous` (a
    genuine choice) or `?none` (a gap) -- the last two become an **ask**, never a silent pick."""
    lex, shapes, cues = inputs["lexicon"], inputs["shapes"], inputs["cues"]
    cands = semantic.parse(sentence, lex, shapes, cues, inputs.get("names"))
    ents = {t for _i, t, _s in semantic.entities(sentence, lex)}
    kinds = semantic.relation_kinds(sentence, cues)
    unfilled = {name: [port for port, typ in ports.items() if typ not in ents]
                for name, rel, ports in shapes if rel in kinds}
    unfilled = {n: v for n, v in unfilled.items() if v}
    return {"sentence": sentence, "outcome": semantic.outcome(sentence, cands), "candidates": cands,
            "evidence": {"shapes": sorted({c["shape"] for c in cands}), "cues": sorted(kinds),
                         "terms": sorted(semantic.local(t) for t in ents), "unfilled": unfilled},
            "unknown": semantic.unknown_words(sentence, lex, cues)}


def lower(candidate: dict, predicates: dict) -> list:
    """A candidate `(shape, binding)` -> its statement in the packs' own terms: the shape's relation over
    the bound subject and object. This is the **lowering** case -- a sentence re-expressed in inner
    terms (`pack_authoring.md` §1); the richer compose (a template, roles bound) is a later slice."""
    pred = predicates.get(candidate["shape"])
    binding = candidate["binding"]
    subj, obj = binding.get("subject"), binding.get("object")
    if pred is None or subj is None or obj is None:
        return []
    return [(URIRef(subj), pred, URIRef(obj))]


# --- the driver ------------------------------------------------------------------------------

@dataclass
class Draft:
    """What one document produced: the parsed sections, the triples for each layer, the asks, and the
    findings. Nothing is committed here -- the caller previews and ratifies."""
    sections: list = field(default_factory=list)
    definitions: list = field(default_factory=list)  # -> a pack (a definition)
    facts: list = field(default_factory=list)         # -> the sheet (a fact)
    asks: list = field(default_factory=list)          # (the line, why) -- an lr:Clarify
    findings: list = field(default_factory=list)      # the author-lints (form)
    compiled: list = field(default_factory=list)      # the lines that reached a layer
    parsed: list = field(default_factory=list)        # the parses (their evidence), for the report

    @property
    def ok(self) -> bool:
        """Nothing to ask and no finding -- the draft may be ratified."""
        return not self.asks and not self.findings


def author(markdown: str, registry: dict, *, base=None, engine=None, focus=None,
           known=frozenset(), inputs=None, graph=None) -> Draft:
    """Route every line to the layer its heading declares, compile it, and collect the asks. A
    **fact** (`au:target au:Sheet`) is lowered onto the focus's shape (`nl.py`, verified by the
    shapes); a **definition** (`au:target au:Pack`) compiles -- by the **semantic parse** when a
    `bridge` (`inputs`) is given (`pack_authoring.md` §4), else by the explicit table (§7). The same
    driver, the correct verifier each (§1.5)."""
    draft = Draft(sections=parse(markdown))
    predicates = _predicates(graph) if graph is not None else {}
    for sec in draft.sections:
        kind = registry.get(norm(sec.heading))
        if kind is None:
            draft.asks.append((sec.heading, "the registry has no such section (unknown heading)"))
            draft.findings.append(f"unknown heading {sec.heading!r}: not in the registry")
            continue
        for line in sec.lines:
            if kind.target == "Sheet":
                _fact(draft, engine, focus, line)
            elif inputs is not None:
                _parse_line(draft, kind, line, inputs, predicates)
            else:
                triples, reason = terms(line, base, known)
                if reason:
                    draft.asks.append((line, reason))
                    draft.findings.append(f"{kind.name}: {reason}")
                else:
                    draft.definitions.extend(triples)
                    draft.compiled.append(line)
    draft.definitions = sorted(set(draft.definitions), key=lambda t: tuple(str(x) for x in t))
    return draft


def _fact(draft: Draft, engine, focus, line: str) -> None:
    """A fact line -> triples about the focus, lowered onto its shape by `nl.py` -- the *same* move as
    runtime input, the same verifier (the shapes). Without a focus and a model it is an ask."""
    if engine is None or focus is None:
        draft.asks.append((line, "a fact needs a focus and a model (an ask)"))
        draft.findings.append(f"{line!r}: no focus to state it about")
        return
    from . import nl
    converted = nl.convert(engine, line, focus)
    if not converted["triples"]:
        draft.asks.append((line, "no input property of the focus's shape matches (an ask)"))
        draft.findings.append(f"{line!r}: nothing the focus's shape lets you state matches")
        return
    draft.facts.extend(converted["triples"])
    draft.compiled.append(line)


def _parse_line(draft: Draft, kind, line: str, inputs: dict, predicates: dict) -> None:
    """A definition line -> the semantic parse (`pack_authoring.md` §4). One shape (or `?plural`, a set
    of lines meant together) lowers to a statement; `?ambiguous` (a genuine choice) and `?none` (a gap)
    become an **ask**. The parse's **evidence** is kept on the draft, so a weak parse cannot look strong.
    """
    interp = interpret(line, inputs)
    draft.parsed.append(interp)
    outcome = interp["outcome"]
    if outcome in ("?ambiguous", "?none"):
        what = "ambiguous" if outcome == "?ambiguous" else "a gap"
        draft.asks.append((line, f"the parse is {what} (an ask)"))
        draft.findings.append(f"{kind.name}: {what} on {line!r}")
        return
    draft.definitions.extend(t for cand in interp["candidates"] for t in lower(cand, predicates))
    draft.compiled.append(line)


# --- the two verifiers -----------------------------------------------------------------------

def author_lints(draft: Draft, registry: dict, known=frozenset()) -> list[str]:
    """The form verifier's second half (§5): registry-compat (an unknown heading), a term that
    resolves to nothing (neither already known nor defined in this document), and a **forward
    reference** (a term used before the document defines it). Findings are precise and structured."""
    out = list(draft.findings)
    defined = {s for s, p, o in draft.definitions
               if p == RDF.type and o in (RDFS.Class, RDF.Property)}
    for _s, p, o in draft.definitions:
        if p == RDFS.subClassOf and o not in defined and o not in known:
            out.append(f"forward reference: {_local(o)} is used but never defined in the document "
                       "(define before use, pack_authoring.md §1)")
    return sorted(set(out))


def verify_facts(draft: Draft, engine) -> list[str]:
    """The form verifier's other half: a statement must break none of the model's shapes. Returns the
    violations as findings (empty when the facts conform)."""
    if not draft.facts or engine is None:
        return []
    from .validation import validate
    view = Graph()
    for t in engine.view:
        view.add(t)
    for t in draft.facts:
        view.add(t)
    found = validate(view, engine.shapes)
    return [f"a stated fact breaks a shape: {v.get('message', v)}" for v in found]


def check_meaning(model: list, corpus_sheet: str, expect, base=None) -> list[str]:
    """The **second verifier** (§5, §7): a definition does not only have to load and lint clean, it has
    to *mean* what it says. Load the emitted definition with a **validation corpus** (a sheet) and check
    its consequence -- the `accrual-check` pattern (D44). `expect` is a triple that must hold; a finding
    means the definition means something else (a confident-wrong, caught)."""
    engine = _engine(model, corpus_sheet, base)
    if expect in engine.view:
        return []
    return [f"the definition does not mean what it says: {_local(expect[1])} does not follow on the "
            f"corpus ({' '.join(_local(x) for x in expect)})"]


def _engine(model: list, sheet_ttl: str, base):
    """A throwaway engine: the emitted model + a corpus sheet (the meaning verifier's rig)."""
    from .engine import Engine
    from .project import Project
    d = Path(tempfile.mkdtemp(prefix="lr-authoring-"))
    g = Graph()
    if base is not None:
        g.bind("ex", base)
    g.bind("lr", LR)
    for t in model:
        g.add(t)
    (d / "model.ttl").write_text(g.serialize(format="turtle"), encoding="utf-8")
    (d / "sheet.ttl").write_text(sheet_ttl, encoding="utf-8")
    return Engine(Project.load(d, persist=False))


# --- the emit --------------------------------------------------------------------------------

def emit_turtle(draft: Draft, base=None, extra=(("lr", LR),)) -> str:
    """The draft's definitions as Turtle a pack loads (sorted, so the same document emits the same
    bytes -- determinism, D52)."""
    g = Graph()
    if base is not None:
        g.bind("ex", base)
    for prefix, ns in extra:
        g.bind(prefix, ns, override=False)
    for t in sorted(draft.definitions, key=lambda x: tuple(str(y) for y in x)):
        g.add(t)
    return g.serialize(format="turtle")


def ask_turtle(draft: Draft) -> str:
    """The draft's asks as `lr:Clarify` resources -- the honest failure mode, for the authoring sheet.
    Each names the line it could not resolve; answering it resolves the ask, and the ladder ends in
    **stop**, so it cannot deadlock (§7.7)."""
    g = Graph()
    g.bind("lr", LR)
    for i, (text, why) in enumerate(draft.asks, 1):
        node = URIRef(f"urn:lr:clarify:{i}")
        g.add((node, RDF.type, LR.Clarify))
        g.add((node, LR.text, Literal(text)))
        g.add((node, LR.about, Literal(why)))
    return g.serialize(format="turtle")
