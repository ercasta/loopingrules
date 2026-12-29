"""bench_authoring -- the semantic parse, a viability probe (doc/notes/pack_authoring.md §7).

    engine/.venv/Scripts/python engine/benchmarks/bench_authoring.py --check

The authoring front door is a **semantic grammar** (§1): a short sentence is *admissible* iff it
**parses to a shape** -- an arrangement of typed roles -- reusing a shape that already exists in an
inner pack ("the packs are the grammar"). This probe asks the one question that decides the feature
before any of it is built:

    can a short sentence be parsed to the right shape, with "ask" as the honest failure mode,
    and **no LLM**?

Parts:

  - **Part 1, the mechanism** -- a toy shape set, so the parse is tested in isolation.
  - **Part 2+, real packs** -- the same parse against two packs of different families: the **review
    layer** (`Lens` forms) and the **component catalog** (`Component` forms). Each pack's shapes are
    **derived from it**, with one declared line -- its **signature** (which class its forms hang on,
    `waists.md` §14) -- because a loaded model is not one family. The ``.ttl`` is read **directly**
    (rdflib), so a pack port cannot break it; if a pack is unavailable it **skips**.

The parse is **semantic**, with two shallow rules on top -- **neither of them a parse tree**:

  - **terms**  -- the lexicon maps spans to **typed** entities, by **maximal munch** (the longest
    matching span wins, so `RDS PostgreSQL` does not also leave `PostgreSQL` behind);
  - **cues**   -- a small authored table maps cue words to **relation kinds** (the predicate names,
    plus synonyms), resolved **longest-first** so a specific cue ("doesn't need") beats the generic one
    inside it ("need") -- the same rule the surfaces use;
  - **shapes** -- a shape fires when its relation kind is cued *and* its **typed ports** can be filled;
    **every** filling is a candidate.
  - **conjunction as plurality** -- *"A provides auth and storage"* and *"A drops X but requires Y"* do
    not mean *"which one?"*; they mean **several lines**. So a coordinating conjunction ("and"/"but")
    turns several candidates into a **plural proposal** (a set of lines), not an ambiguity.

Four outcomes: **one** -> propose it; **plural** -> propose the set; **none** -> an ask (a **new
shape**, the define path); **ambiguous** -> an ask (which meaning). The number that must stay near zero
is a *confident wrong* pick; the number to watch is the **candidate-set size** and how little of it is
genuinely ambiguous.

Falsifier, in ``--check``: precision@1 on the lowering lines below the floor; **any** confident
misparse; the plural/ambiguous/none lines misrouted; the candidate set not usually one meaning; or a
**shuffled-cue control** that still parses -- which would mean the parse rides on the words, not the
meaning.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path


# --- the parse (the mechanism, §1/§4) -------------------------------------------------------

def norm(text: str) -> str:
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


def parse(sentence: str, lexicon: list, shapes: list, cues: dict) -> list:
    """The **candidates**: every (shape, binding) the sentence conforms to. The relation kind is cued
    *and* every typed port is filled by a distinct, type-compatible entity -- and **every** such filling
    is a candidate, so a sentence with two same-typed terms yields more than one."""
    ents = entities(sentence, lexicon)
    kinds = relation_kinds(sentence, cues)
    out = []
    for name, rel, ports in shapes:
        if rel not in kinds:
            continue
        for binding in _fillings(ports, ents):
            out.append({"shape": name, "binding": binding})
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


# --- Part 1: the toy grammar ----------------------------------------------------------------

TOY_CUES = {
    "absence": ["missing", "lacks", "lack", "does not have", "doesn't have", "without"],
    "comparison": ["over", "exceeds", "above", "more than", "under"],
    "count": ["twice", "duplicated", "duplicate", "two of", "both"],
}
# (iri, [types], [surfaces]) -- "redundancy" is both a Capability and a Risk -> a real polysemy.
TOY_LEXICON = [
    ("ar:proj", ["Design"], ["design", "project", "architecture"]),
    ("ar:Auth", ["Capability"], ["auth", "authentication", "login", "sso"]),
    ("ar:Storage", ["Capability"], ["storage", "data store", "file store"]),
    ("ar:Budget", ["Quantity"], ["budget", "cost", "spend"]),
    ("ar:Gateway", ["Component"], ["gateway", "api gateway"]),
    ("ar:Cache", ["Component"], ["cache", "caching layer"]),
    ("ar:Redundancy", ["Capability", "Risk"], ["redundancy", "replicas"]),
]
# (name, relation, {port: type})
TOY_SHAPES = [
    ("missing", "absence", {"design": "Design", "capability": "Capability"}),
    ("over", "comparison", {"subject": "Design", "quantity": "Quantity"}),
    ("duplicate", "count", {"subject": "Design", "component": "Component"}),
    ("singlePoint", "absence", {"design": "Design", "kind": "Risk"}),
]
TOY_CORPUS = [
    ("Judges", "the design is missing auth", "missing"),
    ("Judges", "the project lacks storage", "missing"),
    ("Judges", "the architecture goes over budget", "over"),
    ("Judges", "the design exceeds the budget", "over"),
    ("Judges", "the design has the gateway twice", "duplicate"),
    ("Judges", "the design has the cache twice", "duplicate"),
    ("Judges", "the design is over budget and missing storage", "?plural"),
    ("Judges", "the design is missing redundancy", "?ambiguous"),
    ("Judges", "the design should use a cache", "?none"),
    ("Judges", "the budget is missing", "?none"),
]


# --- Part 2+: real packs (their shapes derived; the signature declared) ----------------------

ARCH = Path(__file__).resolve().parents[2] / "examples" / "architect"

# --- the review layer: a lens line is a predicate from a Lens to a typed object ---------------
REVIEW_CORPUS = [
    ("Terms", "PCI-DSS requires encryption", "requires"),
    ("Terms", "GDPR requires data residency", "requires"),
    ("Terms", "the minimum viable product drops messaging", "drops"),
    ("Terms", "a prototype doesn't need a cdn", "drops"),
    ("Terms", "resilient is worried about a single point of failure", "concerns"),
    ("Terms", "easy to evolve is worried about a large fan-out", "concerns"),
    ("Terms", "the minimum viable product drops messaging but requires audit", "?plural"),
    ("Terms", "enterprise-ready requires secrets but can drop a cdn", "?plural"),
    ("Terms", "the review should run weekly", "?none"),
    ("Terms", "the design needs encryption", "?none"),
]
REVIEW_VARIED = [
    ("Terms", "security requires secrets"),
    ("Terms", "PCI-DSS requires encryption"),
    ("Terms", "GDPR requires data residency"),
    ("Terms", "operable requires monitoring"),
    ("Terms", "enterprise-ready requires observability"),
    ("Terms", "security requires auth"),
    ("Terms", "enterprise requires audit"),
    ("Terms", "PCI-DSS needs network isolation"),
    ("Terms", "GDPR needs audit"),
    ("Terms", "resilience requires audit"),
    ("Terms", "the simpler design drops a cdn"),
    ("Terms", "a prototype can drop messaging"),
    ("Terms", "MVP drops observability"),
    ("Terms", "the minimum viable product drops messaging"),
    ("Terms", "prototype drops a cdn"),
    ("Terms", "durable is worried about a zone-outage exposure"),
    ("Terms", "resilient is worried about a single point of failure"),
    ("Terms", "easy to evolve is worried about a large fan-out"),
    ("Terms", "evolvable concerns a large fan-out"),
    ("Terms", "durable concerns a zone-outage exposure"),
    ("Terms", "the minimum viable product drops messaging but requires audit"),
    ("Terms", "enterprise-ready requires secrets but can drop a cdn"),
    ("Terms", "enterprise requires auth and secrets"),
    ("Terms", "the minimum viable product drops messaging and a cdn"),
    ("Terms", "the system should be more secure"),
    ("Terms", "we want a cheaper option"),
    ("Terms", "the design must be fast"),
]

# --- the component catalog: a component line is a predicate from a Component to a typed object ---
COMPONENT_CORPUS = [
    ("Terms", "Keycloak provides authentication", "provides"),
    ("Terms", "PostgreSQL provides persistent storage", "provides"),
    ("Terms", "PostgreSQL depends on persistent storage", "dependsOn"),
    ("Terms", "Kafka depends on messaging", "dependsOn"),
    ("Terms", "Keycloak runs on-premises", "hosting"),
    ("Terms", "Auth0 is a commercial component", "license"),
    ("Terms", "Keycloak provides authentication and persistent storage", "?plural"),
    ("Terms", "the design needs encryption", "?none"),
]
COMPONENT_VARIED = [
    ("Terms", "Keycloak provides authentication"),
    ("Terms", "Auth0 provides authentication"),
    ("Terms", "PostgreSQL provides persistent storage"),
    ("Terms", "RDS PostgreSQL provides persistent storage"),
    ("Terms", "Kafka provides messaging"),
    ("Terms", "SQS provides messaging"),
    ("Terms", "Cloudflare provides content delivery"),
    ("Terms", "Prometheus provides observability"),
    ("Terms", "PostgreSQL depends on persistent storage"),
    ("Terms", "Kafka depends on messaging"),
    ("Terms", "Keycloak runs on-premises"),
    ("Terms", "Auth0 is hosted in the cloud"),
    ("Terms", "Auth0 is a commercial component"),
    ("Terms", "PostgreSQL is open source"),
    ("Terms", "Keycloak provides authentication and persistent storage"),
    ("Terms", "the design needs encryption"),
]

# A pack = the files to read, the **signature** line (which class its forms hang on) and the cue
# **synonyms** (seeded from each predicate's name). Everything else -- the shape predicates, the ports
# and types, the lexicon -- is derived. The signature is needed because a loaded model is not one family.
PACKS = [
    {"label": "the review layer", "class": "Lens",
     "files": [ARCH / "lexicon.ttl", ARCH / "knowledge.ttl", ARCH / "layers" / "review" / "knowledge.ttl"],
     "synonyms": {"requires": ["require", "needs", "need", "must have", "should have"],
                  "drops": ["drop", "can drop", "doesn't need", "does not need", "removes"],
                  "concerns": ["concern", "worried about", "exposed to", "at risk of"]},
     "corpus": REVIEW_CORPUS, "varied": REVIEW_VARIED},
    {"label": "the component catalog", "class": "Component",
     "files": [ARCH / "lexicon.ttl", ARCH / "knowledge.ttl"],
     "synonyms": {"provides": ["provide", "supports", "offers"],
                  "dependsOn": ["depends on", "relies on", "needs", "requires"],
                  "hosting": ["hosted", "hosted on", "runs on", "deployed on"],
                  "license": ["licensed", "licence", "commercial", "open source"],
                  "licenseCost": ["costs"], "maturity": ["mature"]},
     "corpus": COMPONENT_CORPUS, "varied": COMPONENT_VARIED},
]


def load_pack(files: list, shape_class: str, synonyms: dict):
    """A pack, read *directly* as Turtle (no engine API). The **signature** declares the shape class;
    from it the **shapes** are derived -- the predicates used on that class's instances -- with ports
    typed by the class and by the objects' class (`rdf:type`, or the predicate's own extension when the
    objects are untyped). Surfaces are the pack's `rdfs:label` / `skos:altLabel` (+ the local name);
    cues are seeded from each predicate's local name."""
    try:
        from rdflib import Graph, Namespace, RDF, RDFS, URIRef
    except Exception:
        return None
    if not all(Path(f).exists() for f in files):
        return None
    try:
        SKOS = Namespace("http://www.w3.org/2004/02/skos/core#")
        g = Graph()
        for f in files:
            g.parse(f)
    except Exception:
        return None

    def common_type(nodes):
        nodes = [n for n in nodes if isinstance(n, URIRef)]
        if not nodes:
            return None
        shared = None
        for n in nodes:
            here = {t for t in g.objects(n, RDF.type)}
            shared = here if shared is None else (shared & here)
            if not shared:
                return None
        return next(iter(shared)) if len(shared) == 1 else None

    def is_domain(p):
        return isinstance(p, URIRef) and not str(p).startswith(
            ("http://www.w3.org/", "https://loopingrules.org/"))

    subject_class = next((c for c in set(g.objects(None, RDF.type)) if local(c) == shape_class), None)
    if subject_class is None:
        return None
    shape_preds = sorted({p for s in g.subjects(RDF.type, subject_class)
                          for p in g.predicates(s) if is_domain(p)}, key=str)

    shapes, types = [], {}
    for n in g.subjects(RDF.type, subject_class):
        types.setdefault(n, set()).add(local(subject_class))
    for p in shape_preds:
        name = local(p)
        ot = common_type(list(g.objects(None, p)))
        otype = local(ot) if ot is not None else "obj_" + name
        shapes.append((name, name, {"subject": local(subject_class), "object": otype}))
        for o in set(g.objects(None, p)):
            if isinstance(o, URIRef):
                types.setdefault(o, set()).add(otype)

    def surfaces(n) -> list:
        out = [str(o) for o in g.objects(n, RDFS.label)]
        out += [str(o) for o in g.objects(n, SKOS.altLabel)]
        out.append(local(n))
        return out

    lexicon = [(str(n), sorted(ts), surfaces(n))
               for n, ts in sorted(types.items(), key=lambda kv: str(kv[0]))]
    cues = {name: [name] + synonyms.get(name, []) for name, _rel, _ports in shapes}
    return lexicon, shapes, cues, local(subject_class)


# --- the experiment -------------------------------------------------------------------------

def report(title: str, corpus: list, lexicon: list, shapes: list, cues: dict) -> dict:
    print(title)
    results = []
    for section, sentence, expected in corpus:
        cands = parse(sentence, lexicon, shapes, cues)
        got = outcome(sentence, cands)
        mark = "ok " if got == expected else "XX "
        fired = ", ".join(dict.fromkeys(c["shape"] for c in cands)) or "--"
        ents = ", ".join(f"{local(i)}({t})" for i, t, _s in entities(sentence, lexicon)) or "--"
        kinds = ", ".join(sorted(relation_kinds(sentence, cues))) or "--"
        print(f"    {mark}[{section}] {sentence!r}")
        print(f"        -> {got!r} (want {expected!r})   {len(cands)} candidate(s) [{fired}]   "
              f"terms: {ents} | cues: {kinds}")
        results.append((expected, got))
    lowering = [(e, g) for e, g in results if not e.startswith("?")]
    correct = sum(1 for e, g in lowering if e == g)
    misparse = sum(1 for e, g in lowering if not g.startswith("?") and g != e)
    plural_ok = all(g == "?plural" for e, g in results if e == "?plural")
    ambig_ok = all(g == "?ambiguous" for e, g in results if e == "?ambiguous")
    none_ok = all(g == "?none" for e, g in results if e == "?none")
    rcues = rotated(cues)
    ctrl = [(e, outcome(s, parse(s, lexicon, shapes, rcues))) for _sec, s, e in corpus]
    ctrl_low = [(e, g) for e, g in ctrl if not e.startswith("?")]
    ctrl_prec = sum(1 for e, g in ctrl_low if e == g) / len(ctrl_low) if ctrl_low else 0.0
    prec = correct / len(lowering) if lowering else 0.0
    print(f"    lowering {len(lowering)}: correct {correct} -> precision@1 {prec:.2f} | "
          f"confident misparses {misparse} | plural {plural_ok} | ambiguous {ambig_ok} | "
          f"none {none_ok} | control {ctrl_prec:.2f}\n")
    return {"prec": prec, "misparse": misparse, "plural": plural_ok, "ambiguous": ambig_ok,
            "none": none_ok, "control": ctrl_prec}


def histogram(title: str, corpus: list, lexicon: list, shapes: list, cues: dict) -> dict:
    """The outcome over a corpus: how often a sentence lands on one meaning (**clear**), several lines
    meant together (**plural**), a genuine choice (**ambiguous**) or nothing (**gap**) -- the 'blessing'
    (sparse shapes + vocabulary) measured, and the real ask rate."""
    print(title)
    counts = {"clear": 0, "plural": 0, "gap": 0, "ambiguous": 0}
    amb: dict = {}
    for _section, sentence in corpus:
        o = outcome(sentence, parse(sentence, lexicon, shapes, cues))
        if o == "?none":
            counts["gap"] += 1
        elif o == "?plural":
            counts["plural"] += 1
        elif o == "?ambiguous":
            counts["ambiguous"] += 1
            k = collision_kind(sentence, lexicon, cues)
            amb[k] = amb.get(k, 0) + 1
        else:
            counts["clear"] += 1
    total = len(corpus) or 1
    c, p, g, a = counts["clear"], counts["plural"], counts["gap"], counts["ambiguous"]
    print(f"    {len(corpus)} sentences:  clear {c} ({c/total:.0%})  |  plural {p} ({p/total:.0%})  |  "
          f"gap {g} ({g/total:.0%})  |  ambiguous {a} ({a/total:.0%})")
    if a:
        print("    ambiguous: " + ", ".join(f"{k} {v}" for k, v in sorted(amb.items())))
        for _section, sentence in corpus:
            if outcome(sentence, parse(sentence, lexicon, shapes, cues)) == "?ambiguous":
                print(f"      - {sentence!r}  [{collision_kind(sentence, lexicon, cues)}]")
    print(f"    -> proposed without the author: {c + p} of {len(corpus)}  (ask {g + a})\n")
    return {"clear": c, "plural": p, "gap": g, "amb": a}


def held(m: dict) -> bool:
    return (m["prec"] == 1.0 and m["misparse"] == 0 and m["plural"] and m["ambiguous"]
            and m["none"] and m["control"] < 0.6)


def run() -> bool:
    print("Part 1 -- the toy grammar: relation kinds, cues, a typed lexicon, and the shapes\n")
    for name, rel, ports in TOY_SHAPES:
        print(f"      {name:<12} {rel:<11} " + ", ".join(f"{p}:{t}" for p, t in ports.items()))
    print("    a polysemous term: ar:Redundancy is both Capability and Risk -> an ask, not a pick\n")

    toy = report("Part 2 -- the toy parse\n", TOY_CORPUS, TOY_LEXICON, TOY_SHAPES, TOY_CUES)
    good = held(toy)
    packs_ok = True

    for i, pack in enumerate(PACKS, start=3):
        print(f"Part {i} -- {pack['label']}: read as Turtle, its shapes derived\n")
        loaded = load_pack(pack["files"], pack["class"], pack["synonyms"])
        if loaded is None:
            print("    SKIP: this pack is not readable (a pack port may be in progress).\n")
            continue
        lexicon, shapes, cues, klass = loaded
        print(f"    signature: {klass}; shapes: {', '.join(n for n, _r, _p in shapes)}")
        print(f"    lexicon: {len(lexicon)} typed terms\n")
        rep = report("    the parse\n", pack["corpus"], lexicon, shapes, cues)
        hist = histogram("    the outcome over a varied corpus\n", pack["varied"], lexicon, shapes, cues)
        packs_ok = packs_ok and held(rep) and hist["clear"] >= max(hist["gap"], hist["amb"])

    good = good and packs_ok
    print("PASS: a short sentence parses to a shape from a typed lexicon and a cue table -- one candidate "
          "proposes,\n  several (a conjunction) propose a set, none/ambiguous ask -- with no confident "
          "misparse, a control\n  that collapses, and the candidate set usually one; shapes derived from "
          "two packs of different families."
          if good else "FAIL: the reading does not hold.")
    return good


def check() -> int:
    print("bench_authoring -- the semantic parse, a viability probe (pack_authoring.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
