"""bench_mapping -- the bridge: a loaded model -> the shared matcher's inputs
(doc/notes/nl_mapping.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_mapping.py --check

The matcher (`loopingrules.semantic`) is pure; the **bridge** (`loopingrules.mapping`) reads a loaded
model and hands it the four inputs. This probe asks the one question the runtime target needs:

    does the worked case -- "who's winning" over the m,n,k family -- lower onto a shape, with the
    model's own SHACL and read patterns as the grammar, and no LLM?

It reads the `requests` app (with `turn`, `game` and a tic-tac-toe sheet) as Turtle, builds the inputs
with `mapping.build`, and parses a small corpus to a shape, with a **rotated-cue** control so the
parse rides on the words, not the meaning. `names` is empty -- a term that names a shape has no home
yet (matching.md section 7) -- so the corpus exercises only the **direct** shapes.
"""

from __future__ import annotations

import sys
from pathlib import Path

from loopingrules import mapping
from loopingrules.semantic import outcome, parse, rotated, unknown_words

APPS = Path(__file__).resolve().parents[2] / "examples"
FILES = [APPS / "requests" / "knowledge.ttl", APPS / "requests" / "model.ttl",
         APPS / "turn" / "knowledge.ttl", APPS / "game" / "knowledge.ttl",
         APPS / "tic-tac-toe" / "sheet.ttl"]

CORPUS = [
    ("Terms", "a request wants how many turns have been played", "wants"),
    ("Terms", "a request wants who is winning the most", "wants"),
    ("Terms", "a request is over a game", "over"),
    ("Terms", "the design needs encryption", "?none"),
]


def load(paths):
    """The app as one graph, read directly as Turtle (rdflib), so a pack port cannot break the probe."""
    try:
        from rdflib import Graph
    except Exception:
        return None
    if not all(Path(p).exists() for p in paths):
        return None
    g = Graph()
    for p in paths:
        g.parse(p)
    return g


def report(title: str, corpus: list, inputs: dict) -> dict:
    print(title)
    lexicon, shapes, cues = inputs["lexicon"], inputs["shapes"], inputs["cues"]
    results, unknown = [], 0
    for section, sentence, expected in corpus:
        cands = parse(sentence, lexicon, shapes, cues, names=inputs["names"])
        got = outcome(sentence, cands)
        unknown += len(unknown_words(sentence, lexicon, cues))
        mark = "ok " if got == expected else "XX "
        fired = ", ".join(dict.fromkeys(c["shape"] for c in cands)) or "--"
        print(f"    {mark}[{section}] {sentence!r}")
        print(f"        -> {got!r} (want {expected!r})   {len(cands)} candidate(s) [{fired}]")
        results.append((expected, got))
    clear = [(e, g) for e, g in results if not e.startswith("?")]
    correct = sum(1 for e, g in clear if e == g)
    misparse = sum(1 for e, g in clear if not g.startswith("?") and g != e)
    none_ok = all(g == "?none" for e, g in results if e == "?none")
    ctrl = [(e, outcome(s, parse(s, lexicon, shapes, rotated(cues)))) for _sec, s, e in corpus]
    ctrl_clear = [(e, g) for e, g in ctrl if not e.startswith("?")]
    ctrl_prec = sum(1 for e, g in ctrl_clear if e == g) / len(ctrl_clear) if ctrl_clear else 0.0
    prec = correct / len(clear) if clear else 0.0
    print(f"    lowering {len(clear)}: correct {correct} -> precision@1 {prec:.2f} | "
          f"confident misparses {misparse} | none {none_ok} | control {ctrl_prec:.2f} | "
          f"unknown words {unknown}\n")
    return {"prec": prec, "misparse": misparse, "none": none_ok, "control": ctrl_prec}


def run() -> bool:
    g = load(FILES)
    if g is None:
        print("SKIP: the requests app is not readable (a pack port may be in progress).\n")
        return True
    inputs = mapping.build(g)
    print(f"the bridge over {len(FILES)} files: lexicon {len(inputs['lexicon'])} terms, "
          f"shapes {len(inputs['shapes'])}, cues {len(inputs['cues'])}\n")
    print("shapes (SHACL and read patterns, one per domain predicate):")
    for _name, rel, ports in sorted(inputs["shapes"], key=lambda s: s[1]):
        print(f"      {rel:<10} " + ", ".join(f"{k}:{v}" for k, v in sorted(ports.items())))
    print()
    m = report("the worked case: \"who's winning\" over the m,n,k family\n", CORPUS, inputs)
    ok = m["prec"] == 1.0 and m["misparse"] == 0 and m["none"] and m["control"] < 0.6
    print("PASS: a sentence lowers onto a shape drawn from a loaded model's own SHACL and read\n"
          "  patterns -- \"who's winning\" lands on 'wants', no confident misparse, control collapses."
          if ok else "FAIL: the reading does not hold.")
    return ok


def check() -> int:
    print("bench_mapping -- the bridge: a loaded model -> the matcher's inputs (nl_mapping.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
