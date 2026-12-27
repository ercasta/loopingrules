"""The vocabulary delta -- does knowledge-as-data scale? (doc/notes/vocabulary_delta.md)

    .venv/Scripts/python benchmarks/bench_vocabulary_delta.py --check

The instrument the note specs (SS5): parse each pack's `*.ttl` for **distinct predicate/class
IRIs**, classify each as **code-side** (`py:`, `math:`) or **domain-side** (the goal/domain's own)
vs the **shared** core (`lr:`, `sh:`, `cr:`...), and print the *new* vs *reused* split when a second
goal/domain is added -- the slope of `|V(A u B)|` against `|V(A)| + |V(B)|`.

Two axes (doc/notes/vocabulary_delta.md SS3):

    1. second goal, same code   accrual-check (conformance)  vs  the effects goal (day-count)
    2. second domain, same shape accrual-check               vs  purchase

Both pairs share *code*: axis 1 runs two goals over `examples/accrual-check/code/loans.py`; axis 2
runs one goal shape over two apps. The reading (SS1): `|V(A u B)| << |V(A)| + |V(B)|` is
knowledge-as-data scaling (the hub bet); `~= sum` is bespoke-per-goal.

**This instrument exists because `bench_effects_wide.py` axis D came back `k*m`** (the hub's *rule*
does not transfer across shapes -- purchase needs a bridge). The full delta prices that, bucket by
bucket, rather than by the single effect vocabulary axis D measured.

Falsifier, in `--check`: a pair whose code-side atoms are *not* mostly reused (the hub bet fails),
or whose reading does not match the printed slope.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from rdflib import Graph, Literal, RDF, URIRef

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
REPO = ENGINE.parent
EXAMPLES = REPO / "examples"

sys.path.insert(0, str(ENGINE))
import bench_effects_accrual as ea  # noqa: E402

from loopingrules.vocab import LR  # noqa: E402

# --- what counts (the unit: a declared term, not a word; doc/notes/vocabulary_delta.md SS2) -----

CODE = "https://loopingrules.org/py#"
MATH = "https://loopingrules.org/math#"
CORE = {
    "https://loopingrules.org/ns#",            # lr:  (the engine's own vocabulary)
    "https://loopingrules.org/core#",          # cr:
    "https://loopingrules.org/recipe#",        # rc:
    "http://www.w3.org/ns/shacl#",             # sh:
    "http://www.w3.org/2000/01/rdf-schema#",   # rdfs:
    "http://www.w3.org/1999/02/22-rdf-syntax-ns#",   # rdf:
    "http://www.w3.org/2001/XMLSchema#",       # xsd:
    "http://www.w3.org/2002/07/owl#",          # owl:
}


def _namespace(iri: str) -> str:
    s = str(iri)
    if "#" in s:
        return s.rsplit("#", 1)[0] + "#"
    return s.rsplit("/", 1)[0] + "/"


def bucket(iri: str) -> str:
    """Where a term lives: the code vocabulary, the shared core, or the goal/domain's own."""
    ns = _namespace(iri)
    if ns in (CODE, MATH):
        return "code-side"
    if ns in CORE:
        return "shared"
    return "domain-side"


_PREFIXED = re.compile(r"\b([A-Za-z_][\w.-]*):([A-Za-z_][\w.-]*)\b")


def _sparql_terms(text: str, namespaces: dict) -> set:
    """The `prefix:local` names inside a SPARQL fragment (a string literal): the py:/math: relations
    a rule *names in its query* are not triples until it runs, so the text must be scanned too."""
    out = set()
    for pre, local in _PREFIXED.findall(text):
        if pre in namespaces:
            out.add(namespaces[pre] + local)
    return out


def terms(text: str) -> set:
    """The distinct declared IRIs of a pack: every predicate, every IRI in object position, and
    every `prefix:local` named inside a query's text."""
    g = Graph()
    g.parse(data=text, format="turtle")
    namespaces = {p: str(n) for p, n in g.namespaces()}
    out = set()
    for _, p, o in g:
        out.add(str(p))
        if isinstance(o, URIRef):
            out.add(str(o))
        elif isinstance(o, Literal):
            out |= _sparql_terms(str(o), namespaces)
    return out


def operations(text: str) -> int:
    g = Graph()
    g.parse(data=text, format="turtle")
    return sum(1 for _ in g.subjects(RDF.type, LR.Operation))


def mappings(text: str) -> int:
    """The authored name-mappings (chk:maps / chk:codeName) -- where brittleness concentrates; they
    live in the query text, so scan predicates *and* literals."""
    hits = 0
    for _, p, o in Graph().parse(data=text, format="turtle"):
        for token in (str(p), str(o) if isinstance(o, Literal) else ""):
            hits += token.count("chk:maps") + token.count("chk:codeName")
    return hits


# --- the packs -----------------------------------------------------------------

def _models(app: str) -> list:
    """A pack's declared vocabulary: every `*.ttl` except the packaging (`package.ttl`), the sheet
    (data) and the `.lr` journal."""
    root = EXAMPLES / app
    out = []
    for p in sorted(root.rglob("*.ttl")):
        if ".lr" in p.parts or p.name in ("package.ttl", "sheet.ttl"):
            continue
        out.append(p.read_text(encoding="utf-8"))
    return out


PACKS = {
    "accrual-check (conformance)": _models("accrual-check"),
    "effects (day-count)": [ea.MODEL],
    "purchase": _models("purchase"),
}


def _union(pack: str) -> set:
    out: set = set()
    for t in PACKS[pack]:
        out |= terms(t)
    return out


def _bucket_counts(vs: set) -> dict:
    out = {"code-side": 0, "domain-side": 0, "shared": 0}
    for iri in vs:
        out[bucket(iri)] += 1
    return out


def pair(name: str, a: str, b: str) -> dict:
    A, B = _union(a), _union(b)
    union = A | B
    new, reused = B - A, B & A
    return {
        "name": name, "a": a, "b": b,
        "size_a": len(A), "size_b": len(B), "union": len(union),
        "new": _bucket_counts(new), "reused": _bucket_counts(reused),
        "new_total": len(new), "reused_total": len(reused),
        "ops_a": sum(operations(t) for t in PACKS[a]),
        "ops_b": sum(operations(t) for t in PACKS[b]),
        "maps_b": sum(mappings(t) for t in PACKS[b]),
        "slope": len(union) / (len(A) + len(B)) if (len(A) + len(B)) else 0.0,
    }


def run() -> list:
    return [pair("axis 1 -- second goal, same code", "accrual-check (conformance)", "effects (day-count)"),
            pair("axis 2 -- second domain, same shape", "accrual-check (conformance)", "purchase")]


# --- the report ----------------------------------------------------------------

def _reading(r: dict) -> str:
    """The slope against the sum (doc/notes/vocabulary_delta.md SS1): a small, shared delta is
    `k+m`; one close to the whole second vocabulary is `k*m` (a fresh, bespoke vocabulary)."""
    frac = r["new_total"] / (r["size_a"] + r["size_b"]) if (r["size_a"] + r["size_b"]) else 0.0
    if r["new"]["code-side"] > r["reused"]["code-side"]:
        return "a fresh *code* vocabulary -- the hub bet fails"
    if frac < 0.15:
        return (f"k+m -- reuses {r['reused']['code-side']} code terms; adds {r['new_total']} "
                f"(the goal's own vocabulary: {r['new']['domain-side']})")
    return (f"the delta is {frac:.0%} of the pair -- {r['new']['domain-side']} bespoke domain terms "
            f"+ {r['new']['shared']} shared-framework terms, {r['reused_total']} reused")


def check() -> int:
    print("bench_vocabulary_delta -- does knowledge-as-data scale? (doc/notes/vocabulary_delta.md)\n")
    rows = run()
    for r in rows:
        print(f"{r['name']}:  A={r['a']}  B={r['b']}")
        print(f"  |V(A)|={r['size_a']}  |V(B)|={r['size_b']}  |V(A u B)|={r['union']}"
              f"  vs sum {r['size_a'] + r['size_b']}   slope {r['slope']:.2f}")
        for k in ("code-side", "domain-side", "shared"):
            print(f"    {k:<12} new {r['new'][k]:>3}   reused {r['reused'][k]:>3}")
        print(f"  B's own stages (operations) {r['ops_b']}, name-mappings {r['maps_b']}")
        print(f"  => {_reading(r)}\n")
    # the falsifier (SS6): a second goal/domain with a *fresh code vocabulary* fails the hub bet
    ok = all(r["new"]["code-side"] <= r["reused"]["code-side"] for r in rows)
    print("PASS: neither a second goal nor a second domain brings a fresh *code* vocabulary --"
          "\n  the py:/math: terms are shared; the domain-side vocabulary is the delta -- read with"
          "\n  `bench_effects_wide.py` axis D (the *rule*, not the words, is what does not cross"
          "\n  shapes)." if ok else "FAIL: a second goal/domain pulled in its own code vocabulary.")
    return 0 if ok else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    for r in run():
        print(f"{r['name']}: |V(A u B)|={r['union']}  vs  {r['size_a'] + r['size_b']}  "
              f"(slope {r['slope']:.2f})")


if __name__ == "__main__":
    main()
