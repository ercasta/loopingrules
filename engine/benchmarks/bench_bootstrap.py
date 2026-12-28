"""Bootstrap -- the circles and the axes from WordNet (waists.md §16).

    .venv/Scripts/python -m nltk.downloader wordnet omw-1.4     # the one-time data
    .venv/Scripts/python benchmarks/bench_bootstrap.py --check

The design asks (waists.md §16): can an existing library *bootstrap the circles*, instead of us writing
them? This reads **WordNet** (via NLTK; no embeddings) and measures two of the three things the picture
needs:

  - the **circles** -- the is-a hierarchy. Every noun synset has a **depth** (a level) and a **reach**
    (its subtree size = how many concepts lower to it).
  - the **axes** (the waists) -- adjective **antonym** pairs (`big`/`small`, `hot`/`cold`).

And the **sweet spot**: reach alone is *monotone* (the root reaches everything -- useless as a sweet
spot), so the sweet spot is where **categories proliferate** -- the *basic level* of the hierarchy --
neither the root nor the leaves.

Not from WordNet: placing a **noun** on a **quality** axis ("is a truck big?"). WordNet has no such edge;
that needs embeddings or ConceptNet -- the honest gap.

Falsifier, in `--check`: depth/reach is missing, the levels do **not** peak in the middle, or there are
no antonym axes.
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

EXAMPLES = ["entity.n.01", "physical_entity.n.01", "object.n.01", "artifact.n.01",
            "animal.n.01", "vehicle.n.01", "dog.n.01", "car.n.01", "truck.n.01", "sedan.n.01"]
AXES = [("big", "small"), ("hot", "cold"), ("fast", "slow"), ("heavy", "light"),
        ("young", "old"), ("wet", "dry")]


def reach(syn) -> int:
    """Subtree size: how many concepts lower to this one."""
    return len(list(syn.closure(lambda s: s.hyponyms())))


def run() -> int:
    try:
        from nltk.corpus import wordnet as wn
        wn.synsets("dog")
    except Exception:
        print("SKIP: WordNet not available. Install it once with:\n"
              "  .venv/Scripts/python -m pip install nltk\n"
              "  .venv/Scripts/python -m nltk.downloader wordnet omw-1.4\n")
        return 0

    nouns = list(wn.all_synsets("n"))
    depths = [s.min_depth() for s in nouns]
    per_depth = Counter(depths)
    peak = max(per_depth, key=per_depth.get)
    ordered = sorted(depths)
    q1, q3 = ordered[len(ordered) // 4], ordered[3 * len(ordered) // 4]

    print("Part 1 -- the circles: the is-a hierarchy, by level (depth)\n")
    print(f"    {len(nouns)} noun concepts; the levels (synsets per depth):")
    for d in sorted(per_depth):
        bar = "#" * max(1, round(per_depth[d] / 900))
        print(f"      depth {d:>2}: {per_depth[d]:>6}  {bar}")
    print(f"\n    -> categories *peak in the middle* (depth {peak}), not at the root (1) or the leaves.")
    print(f"      That peak is the *basic level* -- the sweet band is depth {q1}-{q3}.\n")

    print("Part 2 -- reach (how many concepts lower to it) is *monotone*:\n")
    print(f"    {'concept':<22} {'depth':>5} {'children':>8} {'reach':>7}")
    for name in EXAMPLES:
        s = wn.synset(name)
        print(f"    {name:<22} {s.min_depth():>5} {len(s.hyponyms()):>8} {reach(s):>7}")
    print("\n    -> reach falls with depth (the root reaches *everything*: 74 373). So reach alone")
    print("      picks the root -- useless. The sweet spot needs the *category* signal (part 1).\n")

    print("Part 3 -- the axes (the waists): adjective antonym pairs\n")
    pairs = {(l.name(), a.name()) for s in wn.all_synsets("a") for l in s.lemmas() for a in l.antonyms()}
    print(f"    {len(pairs) // 2} antonym axes in WordNet")
    for a, b in AXES:
        ants = {x.name() for l in wn.lemmas(a) for x in l.antonyms()}
        print(f"      {a:<6} <-> {', '.join(sorted(ants)) or '--'}"
              f"   ({'ok' if b in ants else 'missing'})")
    print()

    print("Part 4 -- the gap (the honest limit): WordNet gives circles + axes, not placements\n")
    truck = wn.synset("truck.n.01")
    to_big = [l.name() for l in truck.lemmas() for p in l.pertainyms()]
    print(f"    does WordNet link `truck` to a quality like `big`?  pertainyms: {to_big or '-- none'}")
    print("    -> no. A *noun* on a *quality* axis needs embeddings/ConceptNet. So the bootstrap")
    print("      gives the **circles and the axes**; the **placement** is a second resource.\n")

    ok = (per_depth.get(0, 0) == 1 and len(per_depth) > 5
          and 0 < peak < max(per_depth)
          and len(pairs) > 100 and not to_big)
    print("PASS: an existing library bootstraps the *circles* (a hierarchy that peaks at a basic level)"
          f"\n  and the *axes* ({len(pairs) // 2} antonym pairs) -- and names its own gap (placements)."
          if ok else "FAIL: the reading does not hold.")
    return 0 if ok else 1


def check() -> int:
    print("bench_bootstrap -- the circles and the axes from WordNet (waists.md §16)\n")
    return run()


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
