"""Prototype of the lexicon flywheel (`doc/notes/vocabulary_learning.md`), steps 1 and 2.

    .venv/Scripts/python benchmarks/learn_vocabulary.py [min_support]

Step 1 is the record shape: `activity.input_record` (the utterance, the focus, the converter's
proposed spans, the terms the user kept, any correction). Step 2 is this learner: read those
records, **align spans to terms**, aggregate, and emit **candidate `skos:altLabel` lines plus a
check report** -- *unapplied*. The checks are the [`vocabulary.md`](vocabulary.md) ones
(collision, ambiguity, coverage, genericity), because growing a lexicon naively is unsafe: the
runtime benchmark found `logging` silently shadowing the label `audit logging`.

The log here is hand-fed (as `learn_recovery.py`'s policies are synthetic); in real use the
`proposed` spans come from the runtime converter and the corrections from the user's edits.
"""

from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

from rdflib import Namespace

sys.path.insert(0, str(Path(__file__).resolve().parent))  # the sibling benchmark

import bench_nl_input as b  # noqa: E402
from loopingrules import activity  # noqa: E402
from loopingrules.project import Project  # noqa: E402

AR = Namespace("https://example.org/architect#")
REV = Namespace("https://example.org/review#")
EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "architect"

STOPWORDS = {"the", "a", "an", "it", "this", "that", "we", "you", "and", "or", "of", "to",
             "for", "is", "be", "with", "on", "in"}


def prefixed(term) -> str:
    """`ar:Storage` / `rev:PciDss` for the demo output."""
    s = str(term)
    for ns, prefix in ((str(AR), "ar:"), (str(REV), "rev:")):
        if s.startswith(ns):
            return prefix + s.split("#")[-1]
    return s


def surfaces_by_term() -> dict:
    """term IRI -> the surface forms the *current* lexicon already resolves to it."""
    out: dict = {}
    for group in b.build_lexicon():
        for item in group:
            out.setdefault(item["term"], set()).update(b.norm(s) for s in item["surfaces"])
    return out


# --- step 1: a hand-fed log (in real use, from the converter + the user's edits) ----------

def demo_log() -> list[dict]:
    project = Project.load(EXAMPLE, persist=False)
    recs = []

    def add(sentence, proposed, kept, correction=None):
        recs.append(activity.input_record(
            project, sentence, "ar:projB",
            [{"span": s, "term": t} for s, t in proposed], kept, correction))

    # a converter mistake, corrected: the user means Auth, not Secrets  -> a new altLabel
    for _ in range(4):
        add("let users log in", [("log in", AR.Secrets)], [AR.Auth],
            [{"span": "log in", "from": AR.Secrets, "to": AR.Auth}])
    # a second corrected mapping -> another new altLabel
    for _ in range(3):
        add("the data must stay resident in the EU", [("data resident", AR.Storage)],
            [AR.DataResidency], [{"span": "data resident", "from": AR.Storage, "to": AR.DataResidency}])
    # a surface the lexicon already has -> nothing to learn
    for _ in range(5):
        add("we need storage", [("storage", AR.Storage)], [AR.Storage])
    # a candidate that shadows another term's label -> must be rejected
    for _ in range(3):
        add("we want logging", [("logging", AR.Observability)], [AR.Observability])
    # one span that resolves to two terms -> ask, do not label
    for _ in range(3):
        add("is it compliant?", [("compliant", REV.PciDss)], [REV.PciDss])
    for _ in range(2):
        add("is it compliant?", [("compliant", REV.Gdpr)], [REV.Gdpr])
    # the converter matched nothing; the user built it by hand -> a structural gap
    for _ in range(2):
        add("keep it under seven, our own kit", [], [AR.OnPrem])
    # a proposal the user kept rejecting -> a negative (a bad mapping)
    for _ in range(3):
        add("put secrets in the vault", [("vault", AR.Auth)], [AR.Secrets])
    return recs


# --- step 2: align, aggregate, check -------------------------------------------------------

def align(records: list[dict]):
    """(positives, negatives, confusion, gaps): span -> term, from the records."""
    pos, neg = Counter(), Counter()
    conf = defaultdict(Counter)
    gaps = []
    for r in records:
        kept = set(r["kept"])
        corr = {c["span"]: c for c in (r.get("correction") or [])}
        for p in r["proposed"]:
            span, term = p["span"], p["term"]
            if span in corr:                       # corrected: a positive for the new term,
                c = corr[span]                     # a negative for the old
                pos[(span, c["to"])] += 1
                neg[(span, c["from"])] += 1
                conf[span][c["to"]] += 1
            elif term in kept:                     # accepted as proposed
                pos[(span, term)] += 1
                conf[span][term] += 1
            else:                                  # proposed but rejected
                neg[(span, term)] += 1
        if not r["proposed"]:
            gaps.append(r["nl"])
    return pos, neg, conf, gaps


def classify(span, counts, surfaces, min_support):
    """One span's verdict: (status, span, best_term, support, reason)."""
    total = sum(counts.values())
    if total < min_support:
        return None
    best = counts.most_common(1)[0][0]
    words = b.norm(span).split()
    if not words or all(w in STOPWORDS for w in words) or len(b.norm(span).strip()) < 3:
        return ("REJECT", span, best, total, "generic (stopwords or too short)")
    if b.norm(span) in surfaces.get(best, set()):
        return ("SKIP", span, best, total, "already a surface of that term")
    if len([t for t, c in counts.items() if c > 0]) > 1:
        spread = ", ".join(f"{b.short(t)}:{c}" for t, c in counts.most_common())
        return ("ASK", span, best, total, f"ambiguous ({spread}) -> clar, not a label")
    for other, surs in surfaces.items():
        if other == best:
            continue
        hit = next((s for s in surs if b.norm(span) in s or s in b.norm(span)), None)
        if hit:
            return ("REJECT", span, best, total,
                    f"collision: shadows a surface of {b.short(other)} ({hit.strip()!r})")
    return ("PASS", span, best, total, "new")


def learn(records, surfaces, min_support):
    pos, neg, conf, gaps = align(records)
    rows = [v for span, counts in conf.items()
            if (v := classify(span, counts, surfaces, min_support)) is not None]
    order = {"PASS": 0, "SKIP": 1, "ASK": 2, "REJECT": 3}
    rows.sort(key=lambda r: (order[r[0]], -r[3]))
    return rows, neg, gaps


def main() -> None:
    min_support = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    records = demo_log()
    surfaces = surfaces_by_term()

    print(f"log: {len(records)} runtime-input records "
          f"(source '{records[0]['source']}', model {records[0]['model'][:8]}...)")
    sample = records[0]
    proposed = [(p["span"], b.short(p["term"])) for p in sample["proposed"]]
    print(f"example record: nl={sample['nl']!r} proposed={proposed} "
          f"kept={[b.short(t) for t in sample['kept']]}")

    rows, neg, gaps = learn(records, surfaces, min_support)

    print(f"\ncandidates (support >= {min_support}):")
    for status, span, term, n, reason in rows:
        print(f"  {status:<6} {b.short(term):<14} {span!r:<24} support {n}  -- {reason}")

    if gaps:
        print(f"\nstructural gaps ({len(gaps)} -- the converter matched nothing; a rule, not a label):")
        for s in sorted(set(gaps)):
            print(f"  {s!r}")
    if neg:
        print("\nnegatives (proposed and rejected -- downweight or remove):")
        for (span, term), n in neg.most_common():
            print(f"  {span!r} -> {b.short(term)} ({n})")

    passing = [(span, term) for status, span, term, n, _ in rows if status == "PASS"]
    print("\n--- lexicon.proposed.ttl (unapplied) ---")
    by_term = defaultdict(list)
    for span, term in passing:
        by_term[term].append(span)
    for term in sorted(by_term, key=b.short):
        labels = ", ".join(f'"{s}"' for s in sorted(by_term[term]))
        print(f"{prefixed(term)}  skos:altLabel {labels} .")
    if not passing:
        print("(nothing passed)")


if __name__ == "__main__":
    main()
