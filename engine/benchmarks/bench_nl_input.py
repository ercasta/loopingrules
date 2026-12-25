"""Can runtime NL input be converted to the model *without* a pretrained model?

    .venv/Scripts/python benchmarks/bench_nl_input.py [seed]

The runtime-input case (`doc/notes/slm.md` §2): a sentence ("it must run on-prem, budget 3, and
we need auth plus storage") becomes triples that fit the model. The target is small, closed
and **checkable**, so the question "do we need a pretrained SLM?" is decided by an ablation,
not by argument. This benchmark is the ablation, mirroring `learn_recovery.py` (D51): the
model gives a **synthesizer** (sample templates x its own vocabulary) and a **verifier**
(the shapes); we synthesize, hold out hand-written phrasings, and keep the cheapest rung
that clears the bar -- *per class of input*.

The ladder:
  T0        rules + exact lexical matching over labels (no learned model at all)
  T1        the same rules, but fuzzy char-trigram matching (from scratch, no pretrained weights)
  random    a negative control: pick terms at random
  keyword   a negative control: hosting + budget by keyword only, no capabilities/lens

Metrics per split: capability P/R/F1, hosting accuracy, budget accuracy, whole-design exact,
lens accuracy; plus, for T0, the out-of-distribution misses classified (a *synonym* gap -- a
word we could add -- versus *phrasing* -- structure the lexicon can't reach). The point is
the *gap*: if T0 already clears the hand-written set and its OOD failures are synonyms, the
answer is "add vocabulary", not "add a model".

Two templates are covered (the architect's runtime inputs): a **design** (capability,
hosting, budget) and a **review** (a lens).
"""

from __future__ import annotations

import random
import re
import sys
import time
from pathlib import Path

from rdflib import RDF, RDFS, Namespace

from loopingrules.engine import Engine
from loopingrules.project import Project

AR = Namespace("https://example.org/architect#")
REV = Namespace("https://example.org/review#")
EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "architect"

# --- the vocabulary, as surfaces ---------------------------------------------
# The *lexicon* is the model's labels plus a small authored synonym set (an altLabel map,
# the "declared -> sensed" vocabulary of D54). T0 and T1 both use it; they differ only in how
# they match. Anything a user says that is not here is a *knowledge* gap, not a model's job.

CAP_SYNONYMS = {
    "Auth": ["auth", "login", "log on", "sign in", "single sign-on", "sso"],
    "Storage": ["storage", "persistent storage", "database", "data store", "file store",
                "store data", "somewhere to store data", "somewhere to put the data"],
    "Messaging": ["messaging", "queue", "message bus", "event bus", "events bus", "streaming"],
    "CDN": ["cdn", "content delivery", "edge cache", "edge"],
    "Gateway": ["gateway", "api gateway"],
    # NB: no "logging" here -- it lives inside another capability's label ("audit logging"),
    # so it shadows it. The collision a vocabulary-collection system must catch.
    "Observability": ["observability", "monitoring", "metrics", "telemetry"],
    "Secrets": ["secrets", "secret management", "key management", "vault", "secret store"],
}
HOSTINGS = [
    (AR.OnPrem, "OnPrem", ["on-prem", "on premise", "on-premises", "self-hosted", "in-house",
                           "our own servers", "our own hardware", "our own", "hosted by us", "by us"]),
    (AR.Cloud, "Cloud", ["cloud", "hosted", "managed", "public cloud", "hosted in the cloud"]),
    (AR.Any, "Any", ["anywhere", "either", "no preference"]),
]
LENS_SYNONYMS = {
    "Enterprise": ["enterprise", "enterprise ready", "enterprise grade"],
    "Security": ["secure", "security", "hardened", "harden"],
    "Resilience": ["resilient", "resilience", "reliable", "reliability", "heavy load", "load"],
    "Simpler": ["simple", "simpler", "simplify", "less complex"],
    "Prototype": ["prototype", "demo", "proof of concept", "simple version"],
    "PciDss": ["pci", "pci dss", "pci-dss"],
    "Gdpr": ["gdpr", "privacy"],
    "Mvp": ["mvp", "minimum viable", "minimal", "lean"],
    "Operable": ["observable", "observability", "operability", "operable", "monitoring"],
    "Durable": ["durable", "zone", "zone outage", "availability", "outage", "downtime",
                "data centre", "datacenter", "region", "going dark"],
    "Evolvable": ["evolvable", "evolve", "flexible", "maintainable", "maintain", "maintenance",
                  "easy to change", "easy to live with"],
    "FiscallyFit": ["within budget", "affordable", "afford", "cost", "money", "cheap", "price"],
}


def short(t) -> str:
    return str(t).split("#")[-1]


def label_of(g, term) -> str | None:
    v = g.value(term, RDFS.label)
    return str(v) if v is not None else None


def build_lexicon():
    """(capabilities, hostings, lenses) as lists of {term, surfaces}, from the model."""
    eng = Engine(Project.load(EXAMPLE, persist=False))
    caps = []
    for c in eng.knowledge.subjects(RDF.type, AR.Capability):
        name = short(c)
        surfaces = [s for s in ([label_of(eng.knowledge, c)] + CAP_SYNONYMS.get(name, [])) if s]
        caps.append({"term": c, "short": name, "surfaces": surfaces})
    lenses = []
    for l in eng.knowledge.subjects(RDF.type, REV.Lens):
        name = short(l)
        surfaces = [s for s in ([label_of(eng.knowledge, l)] + LENS_SYNONYMS.get(name, [])) if s]
        lenses.append({"term": l, "short": name, "surfaces": surfaces})
    hostings = [{"term": t, "short": s, "surfaces": sur} for t, s, sur in HOSTINGS]
    return caps, hostings, lenses


# --- matching ----------------------------------------------------------------

def norm(s: str) -> str:
    return " " + re.sub(r"[^a-z0-9]+", " ", s.lower()).strip() + " "


def exact_hit(sentence_norm: str, surface: str) -> bool:
    return norm(surface) in sentence_norm


def trigrams(s: str) -> frozenset:
    s = norm(s)
    return frozenset(s[i:i + 3] for i in range(max(0, len(s) - 2)))


def windows(sentence: str, surface: str) -> list[str]:
    """The word windows of the sentence whose length is within one of the surface's."""
    words = norm(sentence).split()
    k = len(norm(surface).split())
    out = []
    for n in {max(1, k - 1), k, k + 1}:
        for i in range(len(words) - n + 1):
            out.append(" ".join(words[i:i + n]))
    return out


def fuzzy_hit(sentence: str, surface: str, threshold: float = 0.55) -> bool:
    a = trigrams(surface)
    for w in windows(sentence, surface):
        b = trigrams(w)
        if a and b and len(a & b) / len(a | b) >= threshold:
            return True
    return False


NUM_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
             "eight": 8, "nine": 9, "ten": 10, "twenty": 20, "thirty": 30, "forty": 40,
             "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
             "hundred": 100, "thousand": 1000}


def extract_budget(sentence_norm: str) -> int | None:
    for pat in (r"budget\D{0,15}?(\d+)", r"(?:under|spend|cost|more than|max|than)\D{0,15}?(\d+)",
                r"\b(\d+)\b"):
        m = re.search(pat, sentence_norm)
        if m:
            return int(m.group(1))
    if re.search(r"budget|cost|spend|under|than|price", sentence_norm):
        for w in sentence_norm.split():
            if w in NUM_WORDS:
                return NUM_WORDS[w]
    return None


def convert(sentence: str, lexicon, hit) -> dict:
    """Rules + a matcher (`hit`) -> the slots found in the sentence."""
    caps, hostings, lenses = lexicon
    sn = norm(sentence)
    out: dict = {"caps": set(), "hosting": None, "budget": None, "lens": None}
    out["budget"] = extract_budget(sn)
    for h in hostings:
        if any(hit(sn, s) for s in h["surfaces"]):
            out["hosting"] = h["term"]
            break
    for c in caps:
        if any(hit(sn, s) for s in c["surfaces"]):
            out["caps"].add(c["term"])
    best = None
    for l in lenses:
        for s in l["surfaces"]:
            if hit(sn, s) and (best is None or len(s) > best[0]):
                best = (len(s), l["term"])
    if best:
        out["lens"] = best[1]
    return out


# --- the synthesizer: sample the model's own distribution --------------------

DESIGN_TEMPLATES = [
    "we need {caps}, it must run {host}, budget {n}",
    "{caps} plus {host} hosting, budget {n}",
    "run it {host}, budget {n}, and it needs {caps}",
    "{caps} are needed, {host} deployment, budget {n}",
    "budget {n}, {host}, we want {caps}",
    "for {host} with a budget of {n} we need {caps}",
]
REVIEW_TEMPLATES = [
    "is it {lens}?",
    "check whether it is {lens}",
    "will it be {lens}?",
    "review it for being {lens}",
    "is this {lens}?",
]


def join_and(items: list[str]) -> str:
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return ", ".join(items[:-1]) + " and " + items[-1]


def synthesize(rng, lexicon, n_design: int, n_review: int) -> list[dict]:
    caps, hostings, lenses = lexicon
    out = []
    for _ in range(n_design):
        chosen = rng.sample(caps, rng.randint(1, min(3, len(caps))))
        h = rng.choice(hostings)
        n = rng.choice([1, 2, 3, 5, 10, 40, 100])
        sentence = rng.choice(DESIGN_TEMPLATES).format(
            caps=join_and([rng.choice(c["surfaces"]) for c in chosen]),
            host=rng.choice(h["surfaces"]), n=n)
        out.append({"sentence": sentence, "goal": "design",
                    "caps": {c["term"] for c in chosen}, "hosting": h["term"], "budget": n})
    for _ in range(n_review):
        l = rng.choice(lenses)
        sentence = rng.choice(REVIEW_TEMPLATES).format(lens=rng.choice(l["surfaces"]))
        out.append({"sentence": sentence, "goal": "review", "lens": l["term"]})
    return out


# --- hand-written held-out sets ----------------------------------------------
# REAL: natural phrasings, within the lexicon.
# OOD-A: the phrasings that *motivated* the synonym additions (some now covered).
# OOD-B: written *after* the additions, with different words -- so it stays a clean held-out
#        set: it measures whether a *family* of synonyms generalizes, and where the residual is.

REAL = [
    ("it must run on-prem, budget 3, and we need auth plus storage",
     {"goal": "design", "caps": ["Auth", "Storage"], "hosting": "OnPrem", "budget": 3}),
    ("give it authentication and messaging, on-prem, budget 5",
     {"goal": "design", "caps": ["Auth", "Messaging"], "hosting": "OnPrem", "budget": 5}),
    ("cloud deployment with a budget of 40, and it needs storage and cdn",
     {"goal": "design", "caps": ["Storage", "CDN"], "hosting": "Cloud", "budget": 40}),
    ("we want an api gateway and observability, anywhere, budget 10",
     {"goal": "design", "caps": ["Gateway", "Observability"], "hosting": "Any", "budget": 10}),
    ("on premise, budget 2, authentication",
     {"goal": "design", "caps": ["Auth"], "hosting": "OnPrem", "budget": 2}),
    ("budget 100, cloud, we want content delivery",
     {"goal": "design", "caps": ["CDN"], "hosting": "Cloud", "budget": 100}),
    ("is this enterprise ready?", {"goal": "review", "lens": "Enterprise"}),
    ("check whether it is secure", {"goal": "review", "lens": "Security"}),
    ("will it survive under heavy load?", {"goal": "review", "lens": "Resilience"}),
    ("can we get a simpler version?", {"goal": "review", "lens": "Simpler"}),
    ("make a prototype", {"goal": "review", "lens": "Prototype"}),
    ("is it gdpr ready?", {"goal": "review", "lens": "Gdpr"}),
]

OOD_A = [
    ("lock it down to our own servers, keep the spend under 3, we will need login and "
     "somewhere to store data",
     {"goal": "design", "caps": ["Auth", "Storage"], "hosting": "OnPrem", "budget": 3},
     "synonym: 'somewhere to store data'"),
    ("ship it to the public cloud and dont spend more than 40, we need a file store",
     {"goal": "design", "caps": ["Storage"], "hosting": "Cloud", "budget": 40},
     "synonym: 'file store'"),
    ("hosted by us, budget of three, and we want the events bus",
     {"goal": "design", "caps": ["Messaging"], "hosting": "OnPrem", "budget": 3},
     "phrasing: word number; 'hosted' collides with Cloud"),
    ("we need monitoring, on-prem, budget 1",
     {"goal": "design", "caps": ["Observability"], "hosting": "OnPrem", "budget": 1},
     "ok: should pass (a control)"),
    ("can it take a whole data centre going dark?",
     {"goal": "review", "lens": "Durable"}, "synonym: 'data centre going dark'"),
    ("does it fit the money we have?",
     {"goal": "review", "lens": "FiscallyFit"}, "synonym: 'the money we have'"),
    ("will it be easy to live with?",
     {"goal": "review", "lens": "Evolvable"}, "synonym: 'easy to live with'"),
    ("are we within budget?", {"goal": "review", "lens": "FiscallyFit"},
     "ok: should pass (a control)"),
]

# Written after the additions: new words from the added *families*, plus a deliberately novel
# tail (a phrase no lexicon holds, and an ambiguous one that should be *asked*, not guessed).
OOD_B = [
    ("keep it under 4 and use our own hardware, we need a file store",
     {"goal": "design", "caps": ["Storage"], "hosting": "OnPrem", "budget": 4},
     "family: 'our own hardware', 'file store', 'under 4'"),
    ("we need event streaming, cloud, budget 20",
     {"goal": "design", "caps": ["Messaging"], "hosting": "Cloud", "budget": 20},
     "family: 'streaming' (added)"),
    ("is it hardened enough?", {"goal": "review", "lens": "Security"},
     "family: 'hardened'"),
    ("will it stay up if a region fails?", {"goal": "review", "lens": "Durable"},
     "family: 'region'"),
    ("can we afford it?", {"goal": "review", "lens": "FiscallyFit"}, "family: 'afford'"),
    ("let users sign in, on-prem, budget 6",
     {"goal": "design", "caps": ["Auth"], "hosting": "OnPrem", "budget": 6},
     "family: 'sign in'"),
    ("can you hand it to another team easily?", {"goal": "review", "lens": "Evolvable"},
     "novel: 'hand it to another team' -> the residual a model (or an ask) is for"),
    ("will it keep our records safe?", {"goal": "review", "lens": "Security"},
     "ambiguous: Security? Secrets? GDPR? -> the right answer is to ask"),
]


def gold(item, lexicon) -> dict:
    """Map short names in a hand-written target to the vocabulary's IRIs."""
    caps, hostings, lenses = lexicon
    cap_by = {c["short"]: c["term"] for c in caps}
    host_by = {h["short"]: h["term"] for h in hostings}
    lens_by = {l["short"]: l["term"] for l in lenses}
    g = dict(item)
    # synthesized targets already hold IRIs; hand-written ones hold short names (a URIRef is
    # a str, so test membership, not type)
    if "caps" in g:
        g["caps"] = {cap_by[c] if c in cap_by else c for c in g["caps"]}
    if "hosting" in g:
        g["hosting"] = host_by.get(g["hosting"], g["hosting"])
    if "lens" in g:
        g["lens"] = lens_by.get(g["lens"], g["lens"])
    return g


# --- converters --------------------------------------------------------------

def control_random(sentence, lexicon, rng):
    caps, hostings, lenses = lexicon
    k = rng.randint(0, 2)
    return {"caps": set(c["term"] for c in rng.sample(caps, min(k, len(caps)))),
            "hosting": rng.choice(hostings)["term"], "budget": rng.choice([1, 3, 5, 10, 40, 100]),
            "lens": rng.choice(lenses)["term"]}


def control_keyword(sentence, lexicon):
    caps, hostings, lenses = lexicon
    sn = norm(sentence)
    hosting = next((h["term"] for h in hostings if any(norm(s) in sn for s in h["surfaces"])), None)
    return {"caps": set(), "hosting": hosting, "budget": extract_budget(sn), "lens": None}


# --- scoring -----------------------------------------------------------------

def correct(p: dict, g: dict) -> bool:
    """Did the converter get every slot of this item right?"""
    if g["goal"] == "design":
        return p["caps"] == g["caps"] and p["hosting"] == g["hosting"] and p["budget"] == g["budget"]
    return p["lens"] == g["lens"]


def score(converter, items, lexicon) -> dict:
    tp = fp = fn = 0
    host_ok = host_n = bud_ok = bud_n = full_ok = full_n = 0
    lens_ok = lens_n = 0
    t0 = time.perf_counter()
    for it in items:
        g = gold(it["target"] if "target" in it else it, lexicon)
        p = converter(it["sentence"])
        if g["goal"] == "design":
            pc, gc = p["caps"], g["caps"]
            tp += len(pc & gc); fp += len(pc - gc); fn += len(gc - pc)
            host_n += 1; host_ok += p["hosting"] == g["hosting"]
            bud_n += 1; bud_ok += p["budget"] == g["budget"]
            full_n += 1
            full_ok += (pc == gc and p["hosting"] == g["hosting"] and p["budget"] == g["budget"])
        else:
            lens_n += 1; lens_ok += p["lens"] == g["lens"]
    elapsed = time.perf_counter() - t0
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"caps_p": prec, "caps_r": rec, "caps_f1": f1,
            "host": host_ok / host_n if host_n else 0.0,
            "budget": bud_ok / bud_n if bud_n else 0.0,
            "design": full_ok / full_n if full_n else 0.0,
            "lens": lens_ok / lens_n if lens_n else 0.0,
            "ms": 1000 * elapsed / max(1, len(items))}


def table(rows: list[tuple[str, str, dict]]) -> None:
    print(f"\n{'split':<11}{'converter':<9}{'capsP':>7}{'capsR':>7}{'capsF1':>8}"
          f"{'host':>7}{'budget':>8}{'design':>8}{'lens':>7}{'ms/utt':>8}")
    print("-" * 76)
    for split, name, m in rows:
        print(f"{split:<11}{name:<9}{m['caps_p']:>7.2f}{m['caps_r']:>7.2f}{m['caps_f1']:>8.2f}"
              f"{m['host']:>7.2f}{m['budget']:>8.2f}{m['design']:>8.2f}{m['lens']:>7.2f}"
              f"{m['ms']:>8.2f}")


def main() -> None:
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    rng = random.Random(seed)
    lexicon = build_lexicon()
    caps, hostings, lenses = lexicon
    print(f"vocabulary: {len(caps)} capabilities, {len(hostings)} hostings, {len(lenses)} lenses")
    print(f"lexicon surfaces: {sum(len(c['surfaces']) for c in caps)} caps, "
          f"{sum(len(l['surfaces']) for l in lenses)} lenses")

    synthesized = synthesize(rng, lexicon, n_design=280, n_review=120)
    rng.shuffle(synthesized)
    cut = len(synthesized) // 5
    test_synth = [{"sentence": s["sentence"], "target": {k: v for k, v in s.items() if k != "sentence"}}
                  for s in synthesized[:cut]]
    real = [{"sentence": s, "target": t} for s, t in REAL]
    ood_a = [{"sentence": s, "target": t, "note": note} for s, t, note in OOD_A]
    ood_b = [{"sentence": s, "target": t, "note": note} for s, t, note in OOD_B]

    converters = {
        "T0": lambda s: convert(s, lexicon, exact_hit),
        "T1": lambda s: convert(s, lexicon, fuzzy_hit),
        "random": lambda s: control_random(s, lexicon, rng),
        "keyword": lambda s: control_keyword(s, lexicon),
    }
    rows = []
    for split, items in (("synthetic", test_synth), ("real", real),
                         ("ood-a", ood_a), ("ood-b", ood_b)):
        for name, fn in converters.items():
            rows.append((split, name, score(fn, items, lexicon)))
    table(rows)

    for label, items in (("ood-a (motivated the lexicon)", ood_a),
                         ("ood-b (held out after)", ood_b)):
        print(f"\n{label}:")
        n_miss = 0
        for it in items:
            g = gold(it["target"], lexicon)
            marks = []
            for name in ("T0", "T1"):
                ok = correct(converters[name](it["sentence"]), g)
                marks.append(f"{name}:{'ok  ' if ok else 'MISS'}")
                if name == "T0" and not ok:
                    n_miss += 1
            print(f"  [{marks[0]}] [{marks[1]}]  {it['note']}")
            if marks[0] != "T0:ok  ":
                print(f"      {it['sentence']!r}")
        print(f"  T0 misses: {n_miss}/{len(items)}")
    print("\nreading: T0 has no learned model. A residual that a *lexicon line* or a "
          "*normalization* closes is a data fix; only a genuinely novel/ambiguous tail is "
          "where a model (or an ask) earns its place.")


if __name__ == "__main__":
    main()
