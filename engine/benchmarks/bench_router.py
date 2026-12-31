"""bench_router -- the router: a prompt reaches the right machine (doc/notes/router.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_router.py --check

The correction the note records: the **assembler** is not "the first pack" to process a prompt -- the
**router** is. A prompt is a message to a **running machine** far more often than a description to
assemble. "Place a piece in the four in a row game" is a command to the machine we built, not an assembly
request; "who is winning the most?" is a question; only "a board seven by six, four in a row, and the
pieces fall" is a description.

This slice: **route** an utterance to a **(context, verb)** (`loopingrules.router`), then let the
context's **local** vocabulary lower it. The routing is **vocabulary-first**: the contexts are the
**machines on the sheet** (plus the ask waist and the assembler), and each context's **surface vocabulary**
is derived **on the fly** -- the words of the concepts it touches, re-exposing the packs it uses
(router.md §3). A shared word is a genuine **ambiguity -> ask**.

Findings the first cut forced (both real, both recorded in the note): the per-context walk must stay on
the machine's **own structure** (following every edge bleeds the two games together through a shared
player), and the fixed **kind** cues must not contain a *domain* word ("in a row" is the game's, not the
router's), or a command misroutes as a description. And a third: **no shipped pack declares an input path
yet** (`lr:input true`) -- the router picks, but a *command* has nowhere to land.

Falsifiers, in `--check`:
  F1  the vocabulary is not derived per context (a flat lexicon cannot separate two machines).
  F2  an utterance does not route to the right (context, verb).
  F3  the shared-vocabulary case picks instead of asking.
  F4  the routing writes anything (it is a read).
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from rdflib import Namespace

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules import mapping  # noqa: E402
from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402
from loopingrules.router import contexts, route  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
C4 = EXAMPLES / "four-in-a-row"
ASM_PACK, GAME_ASM = EXAMPLES / "assembly", EXAMPLES / "game-assembly"
GM = Namespace("https://loopingrules.org/game#")
GD = Namespace("https://loopingrules.org/grid#")
REQ = Namespace("https://loopingrules.org/request#")
TN = Namespace("https://loopingrules.org/turn#")
C4NS = Namespace("https://example.org/c4#")

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix gm: <https://loopingrules.org/game#> . "
       "@prefix gd: <https://loopingrules.org/grid#> . @prefix tn: <https://loopingrules.org/turn#> . "
       "@prefix req: <https://loopingrules.org/request#> . @prefix asm: <https://loopingrules.org/assembly#> . "
       "@prefix ttt: <https://example.org/ttt#> . @prefix c4: <https://example.org/c4#> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

# a **second machine** on the same sheet: a tic-tac-toe game beside four-in-a-row. The two share *every*
# game word, so the router must separate them by their own words -- or ask.
SECOND_MACHINE = PFX + (
    'ttt:gt a gm:Game ; rdfs:label "tic tac toe" ; gm:board ttt:board ;\n'
    "  tn:player c4:alice , c4:bob ; tn:startWith c4:alice .\n"
    'ttt:board asm:falls false .\n'
    'c4:g1 rdfs:label "four in a row" .\n')

UTTERANCES = [
    ("place a piece in the four in a row game", "run", "c4"),
    ("put a mark in the tic tac toe game", "run", "ttt"),
    ("who is winning the most", "question", "ask"),
    ("a board seven by six, four in a row, and the pieces fall", "assemble", "assembler"),
    ("place a piece on the board", "run", None),        # a shared word (a tie) -> the ask (no context)
]


def _app(root: Path) -> Path:
    shutil.copytree(C4, root)
    shutil.rmtree(root / "layers" / "grid" / "__pycache__", ignore_errors=True)
    (root / "model.ttl").unlink()                       # the fixed rule lives in game-assembly now
    shutil.copytree(ASM_PACK, root / "layers" / "assembly")
    shutil.copytree(GAME_ASM, root / "layers" / "game-assembly")
    (root / "knowledge.ttl").write_text(
        (root / "knowledge.ttl").read_text(encoding="utf-8")
        + (EXAMPLES / "tic-tac-toe" / "knowledge.ttl").read_text(encoding="utf-8"), encoding="utf-8")
    (root / "sheet.ttl").write_text(
        (root / "sheet.ttl").read_text(encoding="utf-8") + SECOND_MACHINE, encoding="utf-8")
    (root / "package.ttl").write_text(
        '@prefix lr: <https://loopingrules.org/ns#> . @prefix dcterms: <http://purl.org/dc/terms/> .\n'
        '@prefix gm: <https://loopingrules.org/game#> . @prefix gd: <https://loopingrules.org/grid#> .\n'
        '@prefix tn: <https://loopingrules.org/turn#> . @prefix req: <https://loopingrules.org/request#> .\n'
        '@prefix bool: <https://loopingrules.org/bool#> . @prefix asm: <https://loopingrules.org/assembly#> .\n'
        '<urn:lr:package:router> a lr:Package ; dcterms:title "router" ;\n'
        "  lr:provides gm:playable ;\n"
        "  lr:requires gm:Game , gm:mostWins , gd:Board , gd:Cell , gd:Line ,\n"
        "              tn:Player , tn:turnsPlayed , req:Request , bool:Boolean , asm:GameDescription .\n",
        encoding="utf-8")
    return root


def run() -> bool:
    ok = True
    with tempfile.TemporaryDirectory() as d:
        app = _app(Path(d) / "app")
        engine = Engine(Project.load(app, persist=False))
        ctxs = contexts(engine)

        print("Part 1 -- the contexts, derived on the fly from the sheet + model\n")
        for c in ctxs:
            show = sorted(w for w in c.vocab if " " in w or len(w) > 3)
            print(f"    {c.name:<11} kind {c.kind:<9} {len(c.vocab):3} words: {', '.join(show[:7])}")
        machines = [c for c in ctxs if c.kind == "run"]
        distinct = len({frozenset(c.vocab) for c in ctxs}) == len(ctxs)
        print(f"\n    -> {len(ctxs)} contexts, {len(machines)} machines, each its own vocabulary "
              f"[F1]: {len(machines) == 2 and distinct}\n")
        ok = ok and len(machines) == 2 and distinct

        print("Part 2 -- route the utterances (vocabulary-first)\n")
        print(f"    {'utterance':<52} {'verb':<10} context        why")
        good = 0
        for sentence, want_verb, want_ctx in UTTERANCES:
            got = route(engine, sentence, ctxs)
            hit = got["verb"] == want_verb and got["context"] == want_ctx
            good += 1 if hit else 0
            print(f"    {sentence:<52} {got['verb']:<10} {got['context'] or '-':<14} {got['why']}")
        print(f"\n    precision@1: {good}/{len(UTTERANCES)} [F2, F3]")
        ok = ok and good == len(UTTERANCES)

        print("\nPart 3 -- the machine's input shape: a routed message then lands\n")
        from loopingrules.nl import create
        ask = create(engine, "who is winning the most", REQ.Request)
        ask_ok = any(p == REQ.wants and o == GM.mostWins for _s, p, o in ask["triples"])
        print(f"    the **ask**     'who is winning the most' -> a req:Request with "
              f"req:wants {'gm:mostWins' if ask_ok else '-'}")
        c4 = next(c for c in ctxs if c.name == "c4")
        move = create(engine, "place a piece at c 0 3", TN.Move, scope=c4.anchors)
        cells = [o for _s, p, o in move["triples"] if p == GM.cell]
        print(f"    the **command** 'place a piece at c 0 3' -> a tn:Move with gm:cell "
              f"{[mapping.local(c) for c in cells]}, scoped to the c4 board")
        ttt = next(c for c in ctxs if c.name == "ttt")
        other = [o for _s, p, o in create(engine, "place a piece at c 0 3", TN.Move,
                                          scope=ttt.anchors)["triples"] if p == GM.cell]
        print(f"    the same words, the ttt scope -> {[mapping.local(o) for o in other]} -- c_0_3 is not "
              f"a ttt cell, so nothing lands (the local vocabulary is the **context's**)")
        lower_ok = ask_ok and cells == [C4NS.c_0_3] and not other
        print(f"    -> the declared **input shape** (`lr:input true`) is what lets the router's pick "
              f"land [F5]: {lower_ok}")

        # the motivating example: a **position**, composed by the context's own geometry (the grid
        # pack's axes; `doc/notes/router.md` §7) -- "the upper left corner" is a cell, not a name
        motivating = "place a token on the upper left corner of the four in a row board"
        hit = route(engine, motivating, ctxs)
        corner = [o for _s, p, o in create(engine, motivating, TN.Move, scope=c4.anchors)["triples"]
                  if p == GM.cell]
        print(f"    the **position** {motivating!r}")
        print(f"        -> route ({hit['verb']}, {hit['context']}), then a tn:Move with gm:cell "
              f"{[mapping.local(c) for c in corner]} (upper left, composed from the grid's words)")
        corner_ok = hit["verb"] == "run" and hit["context"] == "c4" and corner == [C4NS.c_0_5]
        print(f"    -> a routed **position** lands too, through the grid's geometry [F6]: "
              f"{lower_ok and corner_ok}\n")
        ok = ok and lower_ok and corner_ok

        print("Part 4 -- routing is a read\n")
        before = set(engine.sheet)
        for sentence, _v, _c in UTTERANCES:
            route(engine, sentence, ctxs)
        print(f"    the sheet is unchanged after every route: {set(engine.sheet) == before} [F4]\n")
        ok = ok and set(engine.sheet) == before

    print("PASS: the router is first -- a prompt routes to the right machine (or asks)" if ok
          else "FAIL: the routing did not hold.")
    if ok:
        print("  by the re-exposed vocabulary of each context, then the context's local vocabulary")
        print("  lowers it. A shared word is an honest ask; the routing is a read.")
    return ok


def check() -> int:
    print("bench_router -- the router (doc/notes/router.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
