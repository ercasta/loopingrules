"""The bridge: a loaded model -> the shared matcher's inputs (doc/notes/nl_mapping.md).

`semantic.py` is the matcher. It turns a sentence into **shapes**, and it is pure: it knows nothing
about where the shapes come from. This module is the **bridge** -- it reads a model (RDF graphs) and
produces the pieces the matcher takes. It does no matching of its own; it only *finds* what the model
already says, so the packs stay the grammar (doc/notes/pack_authoring.md section 1).

Two sources, two jobs (section 3): the **SHACL node shapes** say what a node may carry, and the **read
patterns** of judges / action proposers / operations / translations say what is reasoned over. Each
domain predicate becomes **one shape**, selected by its own **cue** -- a pattern is *split* into its
predicates, so no new multi-predicate shape format is needed. The **lexicon** is the model's
vocabulary; the **hub** half surfaces a slot with the words of the roles bound to it
(doc/notes/hubs.md section 6). A term that *names a shape* (the `names` map) has no home yet -- its
form is open (doc/notes/matching.md section 7), so `names` is empty until that is decided.
"""

from __future__ import annotations

from rdflib import RDF, RDFS, URIRef, Variable

from .readsets import _triples
from .store import prepared, prologue
from .validation import SH
from .vocab import LR

SKOS = "http://www.w3.org/2004/02/skos/core#"
PREF_LABEL = URIRef(SKOS + "prefLabel")
ALT_LABEL = URIRef(SKOS + "altLabel")
# A term's surfaces: its labels (rdfs:label and skos:prefLabel), its synonyms (skos:altLabel),
# then its local name.
_LABELS = (RDFS.label, PREF_LABEL, ALT_LABEL)

# A role is a hub term: `hub:budget a hub:Role` (doc/notes/hubs.md section 3).
HUB_ROLE = URIRef("https://loopingrules.org/hub#Role")


def local(term) -> str:
    """The local name of an IRI: the part after the last `#` or `/`."""
    return str(term).rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def _is_domain(p) -> bool:
    """A domain predicate: a pack's own name, not RDF/S/RDFS/SHACL/OWL and not the engine's `lr:`."""
    return (isinstance(p, URIRef)
            and not str(p).startswith(("http://www.w3.org/", str(LR))))


def surfaces(graphs, term) -> list[str]:
    """A term's surfaces: its labels (rdfs:label and skos:prefLabel), its synonyms (skos:altLabel) --
    read from any of `graphs` -- then its local name. Order is preserved, duplicates folded."""
    seen: set[str] = set()
    out: list[str] = []
    for g in graphs:
        for p in _LABELS:
            for o in g.objects(term, p):
                s = str(o)
                if s.lower() not in seen:
                    seen.add(s.lower())
                    out.append(s)
    if local(term).lower() not in seen:
        out.append(local(term))
    return out


# --- the hub half (slice 1) ----------------------------------------------------------------

def role_bindings(graph) -> dict:
    """predicate -> the bindings that point a hub role at it.

    A binding is one line in knowledge: `?class <role> ?predicate`, where `<role> a hub:Role`
    (doc/notes/hubs.md section 3). It says *this domain's predicate serves this role*. The result
    maps each predicate to the `(class, role)` bindings that name it.
    """
    out: dict = {}
    for role in graph.subjects(RDF.type, HUB_ROLE):
        for cls, predicate in graph.subject_objects(role):
            out.setdefault(predicate, []).append((cls, role))
    return out


def slot_surfaces(graph, predicate) -> list[str]:
    """A slot predicate's surfaces: its own labels, plus the labels of the hub roles bound to it.

    This is the hub move for the NL half (doc/notes/hubs.md section 6): the word is defined once, in
    the hub, and surfaces the slot in every domain that binds the role. A predicate with no binding
    keeps only its own words; a bound role adds its own (its local name at least).
    """
    out = surfaces([graph], predicate)
    seen = {s.lower() for s in out}
    for _cls, role in role_bindings(graph).get(predicate, []):
        for s in surfaces([graph], role):
            if s.lower() not in seen:
                seen.add(s.lower())
                out.append(s)
    return out


# --- the lexicon ---------------------------------------------------------------------------

def _classes(graph) -> set:
    """The classes the model names: anything declared `rdfs:Class` / `owl:Class`, anything an
    instance's `rdf:type` points at, and every `sh:targetClass`."""
    out = {c for c in graph.objects(None, RDF.type) if isinstance(c, URIRef)}
    out |= {c for c in graph.objects(None, SH.targetClass) if isinstance(c, URIRef)}
    for declared in (RDFS.Class, URIRef("http://www.w3.org/2002/07/owl#Class")):
        out |= {s for s in graph.subjects(RDF.type, declared) if isinstance(s, URIRef)}
    return out


def _is_engine(term) -> bool:
    """The engine's `lr:` names and the RDF/S/RDFS/SHACL/OWL machinery are scaffolding, not a pack's
    vocabulary, so they are not words the matcher should resolve."""
    return str(term).startswith(("http://www.w3.org/", str(LR)))


def _structural(graph, term) -> bool:
    """A SHACL node or property shape (a `sh:`-typed node) is scaffolding, not vocabulary: it may
    carry a label ("a request") that would otherwise shadow the real class the shape targets."""
    sh = str(SH)
    return any(str(c).startswith(sh) for c in graph.objects(term, RDF.type))


# A judge / operation / proposer / translation is a rule, not a word: its label names *it*, it is
# never typed to fill a slot, so it is not vocabulary the matcher resolves.
_RULE_TYPES = (LR.Judge, LR.Operation, LR.ActionProposer, LR.Translation)


def _is_rule(graph, term) -> bool:
    return any(c in _RULE_TYPES for c in graph.objects(term, RDF.type))


def lexicon(graph) -> list:
    """The model's vocabulary for the matcher: `(term, [type, ...], [surface, ...])` per term.

    A **term** is anything carrying a label (its words), a class, or an instance. Its **types** are
    the classes it belongs to (`rdf:type`), so the matcher can tell a request from a game; a *class*
    is typed by its own local name, so a generic mention ("a request") fills a port of that type.
    The matcher's surfaces read the whole model, never a bespoke grammar.
    """
    classes = _classes(graph)
    terms = set(classes)
    for p in _LABELS:
        terms |= set(graph.subjects(p, None))
    out = []
    for t in sorted(terms, key=str):
        if not isinstance(t, URIRef) or _structural(graph, t) or _is_rule(graph, t) or _is_engine(t):
            continue
        if t in classes:
            types = [local(t)]                       # a class is a term of its own type
        else:
            types = sorted({local(c) for c in graph.objects(t, RDF.type) if isinstance(c, URIRef)})
        out.append((str(t), types, surfaces([graph], t)))
    return out


# --- the shapes ----------------------------------------------------------------------------

def _common_type(graph, nodes) -> str | None:
    """The one class every node shares (an object's type), or None if they differ or are untyped."""
    nodes = [n for n in nodes if isinstance(n, URIRef)]
    if not nodes:
        return None
    shared: set | None = None
    for n in nodes:
        here = {local(t) for t in graph.objects(n, RDF.type)}
        shared = here if shared is None else (shared & here)
        if not shared:
            return None
    return next(iter(shared)) if len(shared) == 1 else None


def _object_type(graph, predicate, declared=None) -> str:
    """A port's type: what the shape declares, else the objects' own class, else `obj_<name>`."""
    if declared:
        return declared
    return _common_type(graph, list(graph.objects(None, predicate))) or "obj_" + local(predicate)


def shacl_shapes(graph) -> list:
    """A shape per property of every `sh:NodeShape` -- what a node **may carry**.

    For a node shape targeting class `C` and a property path `P`, the shape is `(P, P, {"subject":
    C, "object": <type>})`, its relation kind the predicate's local name (so the probe's cue selects
    it). The port's type is the shape's `sh:class` / `sh:datatype`, else the objects' own class.
    """
    return [(rel, rel, ports) for rel, ports, _p in _shacl_rows(graph)]


def _shacl_rows(graph) -> list:
    rows = []
    for ns in sorted(set(graph.subjects(RDF.type, SH.NodeShape)), key=str):
        cls = graph.value(ns, SH.targetClass)
        if not isinstance(cls, URIRef):
            continue
        for ps in graph.objects(ns, SH.property):
            path = graph.value(ps, SH.path)
            if not isinstance(path, URIRef):
                continue
            declared = graph.value(ps, SH["class"]) or graph.value(ps, SH.datatype)
            declared = local(declared) if isinstance(declared, URIRef) else None
            rows.append((local(path),
                         {"subject": local(cls), "object": _object_type(graph, path, declared)}, path))
    return rows


def _read_patterns(graph):
    """Every rule's read side, as `(element, wrap, [pattern text, ...])`: a judge's or translation's
    `lr:query` (a full query, `wrap` False), an operation's `lr:where` or a proposer's `lr:where` plus
    its considerations' patterns (a fragment, `wrap` True).
    """
    for typ in (LR.Judge, LR.Translation):
        for iri in graph.subjects(RDF.type, typ):
            q = graph.value(iri, LR.query)
            if q is not None:
                yield iri, False, [str(q)]
    for iri in graph.subjects(RDF.type, LR.Operation):
        w = graph.value(iri, LR.where)
        if w is not None:
            yield iri, True, [str(w)]
    for iri in graph.subjects(RDF.type, LR.ActionProposer):
        parts = []
        w = graph.value(iri, LR.where)
        if w is not None:
            parts.append(str(w))
        for node in graph.objects(iri, LR.consideration):
            p = graph.value(node, LR.pattern)
            if p is not None:
                parts.append(str(p))
        if parts:
            yield iri, True, parts


def _pattern_rows(graph, prefixes: str) -> list:
    """A shape per domain predicate a rule **reads** -- what is reasoned over.

    A pattern is *split*: each domain predicate becomes its own shape, selected by its own cue, so no
    new multi-predicate shape format is needed (doc/notes/nl_mapping.md section 5). A variable is
    typed from a `?x a C` pattern in the same read side, else from the data; a shape with an untyped
    subject or object would never fill, so it is dropped.
    """
    rows = []
    for _iri, wrap, patterns in _read_patterns(graph):
        for text in patterns:
            triples: list = []
            try:
                query = f"{prefixes}SELECT * WHERE {{ {text} }}" if wrap else prefixes + text
                _triples(prepared(query).algebra, triples)
            except Exception:
                continue
            var_types = {s: local(o) for s, p, o in triples
                         if p == RDF.type and isinstance(o, URIRef) and isinstance(s, Variable)}
            for s, p, o in triples:
                if not _is_domain(p):
                    continue
                st = var_types.get(s) if isinstance(s, Variable) else None
                if st is None:
                    st = _common_type(graph, list(graph.subjects(p, None)))
                ot = var_types.get(o) if isinstance(o, Variable) else None
                if ot is None:
                    ot = _object_type(graph, p)
                if st is None or ot.startswith("obj_"):
                    continue                          # an untyped port would never fill: no shape
                rows.append((local(p), {"subject": st, "object": ot}, p))
    return rows


def _rows(graph, prefixes: str) -> list:
    """Every shape as `(relation, ports, predicate)`, from both sources, deduplicated. The predicate
    is carried so a **cue** can be read even when the predicate is never used as a real triple
    (a `sh:path`, or a word inside a query string)."""
    out: list = []
    seen: set = set()
    for rel, ports, predicate in _shacl_rows(graph) + _pattern_rows(graph, prefixes):
        key = (rel, tuple(sorted(ports.items())))
        if key not in seen:
            seen.add(key)
            out.append((rel, ports, predicate))
    return out


def shapes(graph, prefixes: str | None = None) -> list:
    """The model's shapes, from both sources: SHACL (what may be stated) and the read patterns of the
    rules (what is used). One shape per domain predicate, relation = its local name."""
    if prefixes is None:
        prefixes = prologue(graph)
    return [(rel, rel, ports) for rel, ports, _p in _rows(graph, prefixes)]


def cues(graph, predicates) -> dict:
    """The cue table: `{relation: [word, ...]}` -- the words that cue a relation kind, seeded from
    each shape predicate's own surfaces (its label, its synonyms, its local name)."""
    out: dict = {}
    for p in predicates:
        words = out.setdefault(local(p), [])
        for w in surfaces([graph], p):
            if w.lower() not in {x.lower() for x in words}:
                words.append(w)
    return out


def build(graph, prefixes: str | None = None) -> dict:
    """The bridge: a model -> the matcher's inputs. Returns `{lexicon, shapes, cues, names}`.

    `graph` is the loaded model (definitions + knowledge + the data the ports are typed from).
    `names` is empty: a term that *names a shape* needs a declared definition edge whose form is
    open (doc/notes/matching.md section 7), so it is the last piece, not guessed here.
    """
    if prefixes is None:
        prefixes = prologue(graph)
    rows = _rows(graph, prefixes)
    return {"lexicon": lexicon(graph),
            "shapes": [(rel, rel, ports) for rel, ports, _p in rows],
            "cues": cues(graph, {p for _rel, _ports, p in rows}),
            "names": {}}


# --- the runtime input surface (what a person may state) -----------------------------------

def input_paths(graph, cls) -> list:
    """The property paths a person may **state** on `cls`: the class's `sh:property`s flagged
    `lr:input true`.

    The declaration lives **with the shape**, in the pack -- one line -- so there is no separate
    registry: this retires `lr:InputGoal` (doc/notes/nl_mapping.md). What a shape allows but the
    engine writes (a derived predicate, a status) is simply not flagged, so it is not offered for
    input.
    """
    out: list = []
    for ns in graph.subjects(SH.targetClass, cls):
        for ps in graph.objects(ns, SH.property):
            path = graph.value(ps, SH.path)
            flag = graph.value(ps, LR.input)
            if (isinstance(path, URIRef) and flag is not None and flag.toPython() is True
                    and path not in out):
                out.append(path)
    return out
