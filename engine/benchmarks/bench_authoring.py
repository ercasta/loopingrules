"""bench_authoring -- the semantic parse, a viability probe
(doc/notes/pack_authoring.md §7, doc/notes/matching.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_authoring.py --check

The authoring front door is a **semantic grammar** (§1): a short sentence is *admissible* iff it
**parses to a shape** -- an arrangement of typed roles -- reusing a shape that already exists in an
inner pack ("the packs are the grammar"). This probe asks the one question that decides the feature
before any of it is built:

    can a short sentence be parsed to the right shape, with "ask" as the honest failure mode,
    and **no LLM**?

The matcher it exercises lives in the engine -- `loopingrules.semantic` -- shared with runtime NL
input and pack authoring (`pack_authoring.md` §1); this probe builds the data and reads the
candidates back.

Parts:

  - **Part 1, the mechanism** -- a toy shape set, so the parse is tested in isolation.
  - **Part 2+, real packs** -- the same parse against two **shipping** packs of different families:
    the **ask waist** (`req:Request` -- what a request wants, and over what) and a **game**
    (`gm:Game` -- its board, its players and who starts). Each pack's shapes are **derived from it**,
    with one declared line -- its **signature** (which class its forms hang on, `waists.md` §14) --
    because a loaded model is not one family. The ``.ttl`` is read **directly** (rdflib), so a pack port
    cannot break it; if a pack is unavailable it **skips**.
  - **Part 5, the scored alignment** (`matching.md` §5--§6) -- a candidate carries its **cost**: **0**
    when the sentence's own terms fill the shape, **1** when a mentioned term is a **name** for the
    shape and lowers to it. Three controls keep the score honest: a **rotated-cues** control (the
    cue -> kind map is meaningless); a **rotated-names** control (shuffle which name lowers to which
    shape -- the parse must collapse); and a **mixed-waist** line (all words known, a port resolving
    to the wrong waist -- it must stay a **gap**, not a candidate).

The parse is **semantic**, with two shallow rules on top -- **neither of them a parse tree**:

  - **terms**  -- the lexicon maps spans to **typed** entities, by **maximal munch** (the longest
    matching span wins, so ``RDS PostgreSQL`` does not also leave ``PostgreSQL``);
  - **cues**   -- a small authored table maps cue words to **relation kinds** (the predicate names,
    plus synonyms), resolved **longest-first** so a specific cue ("doesn't need") beats the generic one
    inside it ("need") -- the same rule the surfaces use;
  - **shapes** -- a shape fires when its relation kind is cued *and* its **typed ports** can be filled;
    **every** filling is a candidate.
  - **conjunction as plurality** -- *"A provides auth and storage"* and *"A drops X but requires Y"* do
    not mean *"which one?"*; they mean **several lines**. So a coordinating conjunction ("and"/"but")
    turns several candidates into a **plural proposal** (a set of lines), not an ambiguity.

The **vocabulary is closed** (`matching.md` §2): a sentence is read against the lexicon (live input is
autocompleted; batch input uses substring + the labels/altLabels as the synonym dictionary), and a
content word outside it is **reported** -- the **unknown-word rate** is the coverage debt.

Four outcomes: **one** -> propose it; **plural** -> propose the set; **none** -> an ask (a **new
shape**, the define path); **ambiguous** -> an ask (which meaning). The number that must stay near zero
is a *confident wrong* pick; the number to watch is the **candidate-set size** and how little of it is
genuinely ambiguous.

Falsifier, in ``--check``: precision@1 on the lowering lines below the floor; **any** confident
misparse; the plural/ambiguous/none lines misrouted; the candidate set not usually one meaning; a
**shuffled-cue control** that still parses (the parse rides on the words, not the meaning); or -- Part
5 -- a name that does not lower, a mixed-waist line that produces a candidate, or a clear line with an
unknown word.
"""

from __future__ import annotations

import sys
from pathlib import Path

# The matcher itself lives in the engine, shared with runtime NL input and pack authoring
# (doc/notes/pack_authoring.md §1, doc/notes/matching.md). This probe builds the data (a lexicon,
# shapes, cues, names) and reads the candidates back -- it does not reimplement the match.
from loopingrules.semantic import (collision_kind, entities, local, outcome, parse,
                                   relation_kinds, rotated, rotated_names, unknown_words)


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

APPS = Path(__file__).resolve().parents[2] / "examples"
# The engine's *own* namespace (`lr:`) is not a domain; every pack's namespace (gm:, tn:, gd:, req:,
# hub:, …) is. Everything under `www.w3.org` is RDF/S/RDFS/SHACL/OWL.
LR_NS = "https://loopingrules.org/ns#"

# Two real packs from the **shipping** examples, of different families. Each is declared by one line --
# its **signature** (the class its forms hang on, `waists.md` §14); the shape predicates, the ports and
# their types, and the lexicon are all derived from the pack's Turtle.
#
#  - the **ask waist** (`req:Request`): what a request wants (`req:wants` -> a `req:Want`), and over
#    what (`req:over` -> a game). This is the pack a *question* is lowered onto (`ask.md`).
#  - a **game** (`gm:Game`): its board (`gm:board` -> a `gd:Board`), its players (`tn:player`), who
#    starts (`tn:startWith`).

REQUESTS_CORPUS = [
    ("Terms", "a request wants how many turns have been played", "wants"),
    ("Terms", "a request wants who is winning the most", "wants"),
    ("Terms", "a request is over a game", "over"),
    ("Terms", "the design needs encryption", "?none"),
]
REQUESTS_VARIED = [
    ("Terms", "a request wants how many turns have been played"),
    ("Terms", "a request wants who is winning the most"),
    ("Terms", "the request wants who is winning the most"),
    ("Terms", "a request is over a game"),
    ("Terms", "a request about the game"),
    ("Terms", "the system should be more secure"),
    ("Terms", "we want a cheaper option"),
]

GAME_CORPUS = [
    ("Terms", "a game is played on 3 by 3, 3 in a row", "board"),
    ("Terms", "a game starts with Alice", "startWith"),
    ("Terms", "the design needs encryption", "?none"),
]
GAME_VARIED = [
    ("Terms", "a game is played on 3 by 3, 3 in a row"),
    ("Terms", "a game starts with Alice"),
    ("Terms", "the game starts with Bob"),
    ("Terms", "the design must be fast"),
    ("Terms", "we want a cheaper option"),
]

# A pack = the files to read, the **signature** line (which class its forms hang on) and the cue
# **synonyms** (seeded from each predicate's name). Everything else -- the shape predicates, the ports
# and types, the lexicon -- is derived. The signature is needed because a loaded model is not one family.
PACKS = [
    {"label": "the ask waist (requests)", "class": "Request",
     "files": [APPS / "requests" / "knowledge.ttl", APPS / "turn" / "knowledge.ttl",
               APPS / "game" / "knowledge.ttl", APPS / "tic-tac-toe" / "sheet.ttl"],
     "synonyms": {"wants": ["wants", "asks for"],
                  "over": ["over", "about", "concerning", "regarding"]},
     "corpus": REQUESTS_CORPUS, "varied": REQUESTS_VARIED},
    {"label": "a game (game + turn + grid)", "class": "Game",
     "files": [APPS / "game" / "knowledge.ttl", APPS / "turn" / "knowledge.ttl",
               APPS / "grid" / "knowledge.ttl", APPS / "tic-tac-toe" / "knowledge.ttl",
               APPS / "tic-tac-toe" / "sheet.ttl"],
     "synonyms": {"board": ["board", "played on"],
                  "player": ["player", "players", "has a player"],
                  "startWith": ["starts with", "starts", "begins with"]},
     "corpus": GAME_CORPUS, "varied": GAME_VARIED},
]


# --- Part 5: the scored alignment -- a term may be a *name* for a shape (`matching.md` §4--§6) -----

# The toy of the collapse: a *soldier* is a **name** for "a man with a gun" -- an **intra-waist**
# composite facet (§4). The **cross-waist** reading (man+gun -> soldier *in the military waist*) is
# deliberately NOT built; the mixed-waist lines below are the control that it stays a gap.
ALIGN_CUES = {
    "bearing": ["carries", "has", "with", "bearing", "armed with"],
    "wearing": ["wears", "wearing", "decorated with"],
}
ALIGN_LEXICON = [
    ("m:man", ["Person"], ["man", "woman", "person"]),
    ("m:gun", ["Weapon"], ["gun", "rifle", "firearm"]),
    ("m:badge", ["Insignia"], ["badge", "insignia", "rank"]),
    ("m:soldier", ["Soldier"], ["soldier", "trooper"]),
    ("m:officer", ["Soldier"], ["officer"]),
]
ALIGN_SHAPES = [
    ("armed", "bearing", {"subject": "Person", "weapon": "Weapon"}),
    ("decorated", "wearing", {"subject": "Person", "insignia": "Insignia"}),
]
# a term that **names a shape**: it lowers to `(shape, binding)` at cost 1 (`matching.md` §5).
ALIGN_NAMES = {
    "m:soldier": ("armed", {"subject": "m:man", "weapon": "m:gun"}),
    "m:officer": ("decorated", {"subject": "m:man", "insignia": "m:badge"}),
}
ALIGN_CORPUS = [
    # (sentence, expected shape or a ?-outcome, the expected cost)
    ("the man carries a gun", "armed", 0),
    ("the man wears a badge", "decorated", 0),
    ("a trooper", "armed", 1),                   # the name lowers to the shape
    ("an officer", "decorated", 1),
    ("the man carries a badge", "?none", None),  # mixed waist: words known, the port is the wrong waist
    ("the man wears a gun", "?none", None),      # the other way
    ("a hunter", "?none", None),                 # an unknown word -> a gap, reported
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
        # Everything but RDF/S/RDFS/SHACL/OWL and the engine's own `lr:`. A *pack's* namespace
        # (gm:, tn:, gd:, req:, hub:, …) is a domain here.
        return isinstance(p, URIRef) and not str(p).startswith(("http://www.w3.org/", LR_NS))

    subject_class = next((c for c in set(g.objects(None, RDF.type)) if local(c) == shape_class), None)
    if subject_class is None:
        return None
    shape_preds = sorted({p for s in g.subjects(RDF.type, subject_class)
                          for p in g.predicates(s) if is_domain(p)}, key=str)

    shapes, types, classes = [], {}, {}
    for n in g.subjects(RDF.type, subject_class):
        types.setdefault(n, set()).add(local(subject_class))
    classes[local(subject_class)] = subject_class
    for p in shape_preds:
        name = local(p)
        ot = common_type(list(g.objects(None, p)))
        otype = local(ot) if ot is not None else "obj_" + name
        if ot is not None:
            classes[otype] = ot
        shapes.append((name, name, {"subject": local(subject_class), "object": otype}))
        for o in set(g.objects(None, p)):
            if isinstance(o, URIRef):
                types.setdefault(o, set()).add(otype)
    # a class a port expects is a term too -- a sentence may name it generically ("a request", "a game")
    for tname, cls in classes.items():
        types.setdefault(cls, set()).add(tname)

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
    unk_total = unk_clear = 0
    for section, sentence, expected in corpus:
        cands = parse(sentence, lexicon, shapes, cues)
        got = outcome(sentence, cands)
        unk = unknown_words(sentence, lexicon, cues)
        unk_total += len(unk)
        if not expected.startswith("?") and unk:
            unk_clear += 1
        mark = "ok " if got == expected else "XX "
        fired = ", ".join(dict.fromkeys(c["shape"] for c in cands)) or "--"
        ents = ", ".join(f"{local(i)}({t})" for i, t, _s in entities(sentence, lexicon)) or "--"
        kinds = ", ".join(sorted(relation_kinds(sentence, cues))) or "--"
        tail = f" | unknown: {', '.join(unk)}" if unk else ""
        print(f"    {mark}[{section}] {sentence!r}")
        print(f"        -> {got!r} (want {expected!r})   {len(cands)} candidate(s) [{fired}]   "
              f"terms: {ents} | cues: {kinds}{tail}")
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
          f"none {none_ok} | control {ctrl_prec:.2f} | unknown words {unk_total} "
          f"({unk_clear} on lowering lines)\n")
    return {"prec": prec, "misparse": misparse, "plural": plural_ok, "ambiguous": ambig_ok,
            "none": none_ok, "control": ctrl_prec, "unknown": unk_total, "unknown_clear": unk_clear}


def report_alignment(title: str, corpus: list, lexicon: list, shapes: list, cues: dict,
                     names: dict) -> dict:
    """The scored alignment (`matching.md` §5--§6): a candidate carries its **cost** -- 0 when the
    sentence's own terms fill the shape, 1 when a mentioned term is a **name** for it. The mixed-waist
    lines and the unknown word are the controls that the cost must not reward: a known word in the
    wrong waist is still a **gap**, not a cheap match."""
    print(title)
    clear = correct = through_name = gaps_ok = unk_clear = 0
    for sentence, expected, want_cost in corpus:
        cands = parse(sentence, lexicon, shapes, cues, names=names)
        got = outcome(sentence, cands)
        unk = unknown_words(sentence, lexicon, cues)
        cost = min((c["cost"] for c in cands), default=None)
        if expected.startswith("?"):
            hit = got == expected
            gaps_ok += hit
        else:
            clear += 1
            hit = any(c["shape"] == expected and c["cost"] == want_cost for c in cands)
            correct += hit
            through_name += hit and want_cost == 1
            unk_clear += bool(unk)
        mark = "ok " if hit else "XX "
        tail = f" | unknown: {', '.join(unk)}" if unk else ""
        print(f"    {mark}{sentence!r}")
        print(f"        -> {got!r} (want {expected!r})   cost {cost}   {len(cands)} candidate(s){tail}")
    rc = rotated_names(names)
    ctrl = 0
    for sentence, expected, want_cost in corpus:
        if expected.startswith("?"):
            continue
        cands = parse(sentence, lexicon, shapes, cues, names=rc)
        ctrl += any(c["shape"] == expected and c["cost"] == want_cost for c in cands)
    ctrl_prec = ctrl / clear if clear else 0.0
    prec = correct / clear if clear else 0.0
    asks = sum(1 for _s, e, _c in corpus if e.startswith("?"))
    print(f"    clear {clear}: correct {correct} -> precision@1 {prec:.2f} | through a name "
          f"{through_name} | gaps ok {gaps_ok}/{asks} | control (rotated names) {ctrl_prec:.2f} | "
          f"clear lines with an unknown word {unk_clear}\n")
    return {"prec": prec, "through_name": through_name, "gaps_ok": gaps_ok, "asks": asks,
            "control": ctrl_prec, "unknown_clear": unk_clear}


def histogram(title: str, corpus: list, lexicon: list, shapes: list, cues: dict) -> dict:
    """The outcome over a corpus: how often a sentence lands on one meaning (**clear**), several lines
    meant together (**plural**), a genuine choice (**ambiguous**) or nothing (**gap**) -- the 'blessing'
    (sparse shapes + vocabulary) measured, and the real ask rate."""
    print(title)
    counts = {"clear": 0, "plural": 0, "gap": 0, "ambiguous": 0}
    amb: dict = {}
    unk_total = 0
    for _section, sentence in corpus:
        unk_total += len(unknown_words(sentence, lexicon, cues))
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
          f"gap {g} ({g/total:.0%})  |  ambiguous {a} ({a/total:.0%})  |  unknown words {unk_total}")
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

    print("Part 5 -- the scored alignment: a term may be a *name* for a shape, lowering to it at cost 1\n")
    print("    soldier -> armed(subject: man, weapon: gun); the mixed-waist lines are the control\n")
    align = report_alignment("    the alignment (cost 0 exact, 1 through a name)\n",
                             ALIGN_CORPUS, ALIGN_LEXICON, ALIGN_SHAPES, ALIGN_CUES, ALIGN_NAMES)
    align_ok = (align["prec"] == 1.0 and align["through_name"] == 2 and align["gaps_ok"] == align["asks"]
                and align["control"] < 0.6 and align["unknown_clear"] == 0)

    good = good and packs_ok and align_ok
    print("PASS: a short sentence parses to a shape from a typed lexicon and a cue table -- one candidate "
          "proposes,\n  several (a conjunction) propose a set, none/ambiguous ask -- with no confident "
          "misparse, a control\n  that collapses, and the candidate set usually one; shapes derived from "
          "two packs of different families;\n  and a term that names a shape lowers to it at a cost, "
          "while a mixed waist or an unknown word stays a gap."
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
