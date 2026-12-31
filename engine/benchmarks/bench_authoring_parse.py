"""bench_authoring_parse -- the semantic parse in the authoring driver (pack_authoring.md §4, §7).

    engine/.venv/Scripts/python engine/benchmarks/bench_authoring_parse.py --check

The first authoring slice compiled a section by an **explicit table** (§7). This slice makes it *from
prose*: a short sentence under a section is parsed to a **shape** drawn from the packs that **exist**
(the bridge, `mapping.py`) -- the packs are the grammar. Each parse carries its **evidence** (the shape,
the anchoring cues, the terms, a shape's unfilled ports), so a weak parse cannot look strong. One shape
-- or a conjunction's set -- is a **proposal**; a **gap** or a genuine **ambiguity** is an **ask**,
never a silent pick.

The worked case is the request/answer waist over the m,n,k packs: `a request wants who is winning the
most` lowers to `req:Request req:wants gm:mostWins`, in the packs' own terms.

Falsifiers, in `--check`:
  F1  a sentence does not parse to the shape a person would expect (precision@1 below the floor).
  F2  a **confident wrong** pick: a lowering line that resolves to a different shape.
  F3  the evidence is missing (a parse cannot be judged): no shape, cues or terms.
  F4  a gap or an ambiguity is **picked** silently instead of asked.
  F5  the driver is not one: the same `author()` does not route a parsed definition to a pack.
  F6  the parse is not deterministic (the same document twice differs).
"""

from __future__ import annotations

import sys
from pathlib import Path

from rdflib import Graph, Namespace

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules import authordoc as A  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
REQ = Namespace("https://loopingrules.org/request#")
GM = Namespace("https://loopingrules.org/game#")
TN = Namespace("https://loopingrules.org/turn#")

# The packs that make the grammar: the request waist, turns and games, and a game's sheet.
FILES = ["requests/knowledge.ttl", "requests/model.ttl", "turn/knowledge.ttl", "turn/model.ttl",
         "game/knowledge.ttl", "game/model.ttl", "grid/knowledge.ttl", "tic-tac-toe/sheet.ttl"]

# A labelled corpus: (sentence, expected shape | ?outcome). Authored, not tuned to the parser.
CORPUS = [
    ("a request wants who is winning the most", "wants"),
    ("a request wants how many turns have been played", "wants"),
    ("a request is over a game", "over"),
    ("the design needs encryption", "?none"),
    ("we want a cheaper option", "?none"),
]

# What a person would expect the lowering to say, in the packs' own terms.
WANT_MOST_WINS = (REQ.Request, REQ.wants, GM.mostWins)

DOC = """# Terms
- a request wants who is winning the most
- a request wants how many turns have been played

# Terms
- the design needs some encryption
"""


def _graph() -> Graph:
    g = Graph()
    for f in FILES:
        g.parse(EXAMPLES / f, format="turtle")
    return g


def _short(term) -> str:
    return str(term).rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def run() -> bool:
    ok = True
    g = _graph()
    inputs = A.bridge(g)
    names = [n for n, _r, _p in inputs["shapes"]]
    predicates = A._predicates(g)

    print("Part 1 -- the bridge: the packs are the grammar\n")
    print(f"    shapes derived from the packs: {sorted(names)}")
    print(f"    the model's vocabulary: {len(inputs['lexicon'])} terms\n")
    bridge_ok = {"wants", "over", "board", "startWith"} <= set(names) and len(inputs["lexicon"]) >= 10
    print(f"    -> a shape per predicate, a lexicon from the packs [F1]: {bridge_ok}\n")
    ok = ok and bridge_ok

    print("Part 2 -- the parse: a sentence -> a shape, with evidence; gaps ask\n")
    lowering = misparse = 0
    gaps_ok = clear = 0
    evidence_ok = True
    for sentence, expected in CORPUS:
        interp = A.interpret(sentence, inputs)
        got = interp["outcome"]
        ev = interp["evidence"]
        if expected.startswith("?"):
            gaps_ok += got == expected
        else:
            clear += 1
            lowering += got == expected
            misparse += (not got.startswith("?")) and got != expected
        evidence_ok = evidence_ok and bool(ev["shapes"] or ev["cues"] or interp["unknown"])
        low = [t for c in interp["candidates"] for t in A.lower(c, predicates)]
        tail = "  -> " + " ".join(_short(x) for x in low[0]) if low else ""
        print(f"    [{got!r:<6}] {sentence!r}")
        print(f"        want {expected!r} | cues {ev['cues']} | terms {ev['terms']} | "
              f"unfilled {ev['unfilled']} | unknown {interp['unknown']}{tail}")
    prec = lowering / clear if clear else 0.0
    print(f"    lowering {clear}: precision@1 {prec:.2f} | confident misparses {misparse} | "
          f"gaps ok {gaps_ok}/{len(CORPUS) - clear}")
    print(f"    -> a clear line resolves, a gap asks, and every parse carries evidence [F1-F4]: "
          f"{prec == 1.0 and misparse == 0 and gaps_ok == len(CORPUS) - clear and evidence_ok}\n")
    ok = ok and prec == 1.0 and misparse == 0 and gaps_ok == len(CORPUS) - clear and evidence_ok

    print("Part 3 -- the driver: the same author() lowers a parsed definition to a pack\n")
    registry = A.load_registry(Graph().parse(EXAMPLES / "authoring" / "registry.ttl"))
    draft = A.author(DOC, registry, inputs=inputs, graph=g)
    lowered = {t for t in draft.definitions}
    got_want = WANT_MOST_WINS in lowered
    asked = any("gap" in w or "ambiguous" in w for w in draft.findings)
    print(f"    `a request wants who is winning the most` -> {_short(REQ.wants)} {_short(GM.mostWins)}: "
          f"{got_want}")
    print(f"    definitions: {len(draft.definitions)} | asks {len(draft.asks)} | "
          f"findings {draft.findings}")
    print(f"    -> the parse feeds the driver; a gap is an ask [F5]: {got_want and asked and not draft.ok}\n")
    ok = ok and got_want and asked and not draft.ok

    print("Part 4 -- the parse is deterministic (D52)\n")
    draft2 = A.author(DOC, registry, inputs=inputs, graph=g)
    same = draft2.definitions == draft.definitions and draft2.asks == draft.asks
    print(f"    the same document twice: identical definitions and asks: {same}")
    print(f"    -> it replays [F6]: {same}\n")
    ok = ok and same

    print("PASS: a sentence under a section parses to a shape from the packs that exist, with its"
          if ok else "FAIL: the semantic parse did not hold.")
    if ok:
        print("  evidence; a clear line lowers to the packs' own terms, a gap or an ambiguity is an")
        print("  ask; the same driver routes it to a pack; and the parse is deterministic.")
    return ok


def check() -> int:
    print("bench_authoring_parse -- the semantic parse in authoring (doc/notes/pack_authoring.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
