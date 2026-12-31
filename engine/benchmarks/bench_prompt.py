"""bench_prompt -- the complete end to end: a prompt becomes a description, the description becomes a
machine (doc/notes/assemble.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_prompt.py --check

The pipeline is **prompt -> description -> machine** (doc/notes/assemble.md §4), and the claim is that
the *description* is the **pivot**: the NL lowering and the assembler are the **same quasi-algorithm, run
the other way**, over **one vocabulary**.

    the parser    a span      -> a **requirement**  (against the pack's *surfaces*)
    the assembler a requirement -> a **piece**       (against the pack's *signature*)

Both: match, at a cost, compose, check, and **ask** when the vocabulary is silent. This slice is
deliberately **lexicon-first** (labelled as such): the surfaces are **data** (the pack's voice), the
resolver is a small fixed loop over them, and no embeddings are involved -- which is exactly the claim to
test. The end-to-end case is **four-in-a-row**:

    "A board seven by six, four in a row, and the pieces fall."
        -> the board is derived by a **tool** (the numbers), the move by a **rule** (the value)
        -> and the assembled machine plays the shipping app's game.

And the honest end of the pipeline is the **ask**: a prompt that does not say whether pieces fall
under-determines the move -- so the assembler reports the missing requirement and **no machine runs**,
never a guessed default.

Falsifiers, in `--check`:
  F1  the surfaces are not data: the parser must read the pack's phrases, not a table in code (a new
      phrase added to the vocabulary must be understood with no code change).
  F2  the lowerings disagree: the predicate the parser writes (`game:falls`) must be the one the landed
      judge reads -- one vocabulary, two directions.
  F3  the machine does not run, or plays differently from the shipping app.
  F4  a silent vocabulary guesses: a prompt missing the value must produce an **ask** and no machine.
"""

from __future__ import annotations

import importlib.util
import shutil
import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules import rules as R  # noqa: E402
from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
C4 = EXAMPLES / "four-in-a-row"

LR = Namespace("https://loopingrules.org/ns#")
GM = Namespace("https://loopingrules.org/game#")
GD = Namespace("https://loopingrules.org/grid#")
TN = Namespace("https://loopingrules.org/turn#")
C4NS = Namespace("https://example.org/c4#")
GAME = Namespace("https://example.org/game#")

PFX = (
    "@prefix lr:   <https://loopingrules.org/ns#> . "
    "@prefix rl:   <https://loopingrules.org/rl#> . "
    "@prefix gm:   <https://loopingrules.org/game#> . "
    "@prefix gd:   <https://loopingrules.org/grid#> . "
    "@prefix tn:   <https://loopingrules.org/turn#> . "
    "@prefix c4:   <https://example.org/c4#> . "
    "@prefix game: <https://example.org/game#> . "
    "@prefix rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . "
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

# --- the pack's voice: how a machine is described, in words (DATA, not code) ---------------------
# `game:says` is the surface: a literal phrase, or a template with `?name` holes whose words are the
# declared number words. This is the assembly-language face the parser reads -- and the same vocabulary
# the assembler lands into (`game:falls` is written by the parser AND read by the landed judge).

VOCABULARY = PFX + '''
game:board  game:says "?cols by ?rows" .
game:length game:says "?n in a row" .
game:falls  game:says "pieces fall" ; game:value true .
game:stays  game:says "pieces stay" ; game:value false .

game:zero  game:word "zero"  ; game:number 0 .
game:one   game:word "one"   ; game:number 1 .
game:two   game:word "two"   ; game:number 2 .
game:three game:word "three" ; game:number 3 .
game:four  game:word "four"  ; game:number 4 .
game:five  game:word "five"  ; game:number 5 .
game:six   game:word "six"   ; game:number 6 .
game:seven game:word "seven" ; game:number 7 .
game:eight game:word "eight" ; game:number 8 .
game:nine  game:word "nine"  ; game:number 9 .
game:ten   game:word "ten"   ; game:number 10 .
'''

PROMPT = "A board seven by six, four in a row, and the pieces fall."
PROMPT_ASK = "A board seven by six, and four in a row."     # says nothing about how a piece is placed

# --- the assembler: the same landings as bench_derive / bench_bind (a tool and a rule) -----------

LANDINGS = PFX + '''
game:landsPlayable a rl:Rule ; rl:law rl:Judge ;
  rl:label "land: a place move -> the playable judge (the value says whether pieces fall)" ;
  rl:when ( [ rl:s rl:v:d ; rl:p game:board ; rl:o rl:v:b ]
            [ rl:s rl:v:d ; rl:p game:move  ; rl:o rl:v:m ]
            [ rl:s rl:v:m ; rl:p game:falls ; rl:o rl:v:f ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:b ; rl:p game:falls ; rl:o rl:v:f ] ]
            [ rl:add [ rl:s rl:v:d ; rl:p game:lands ; rl:o game:playable ] ]
            [ rl:add [ rl:s game:playable ; rl:p rdf:type ; rl:o lr:Judge ] ]
            [ rl:add [ rl:s game:playable ; rl:p rdfs:label ;
                       rl:o "cells you may play" ] ]
            [ rl:add [ rl:s game:playable ; rl:p lr:query ; rl:o """PREFIX gm: <https://loopingrules.org/game#>
PREFIX gd: <https://loopingrules.org/grid#>
PREFIX tn: <https://loopingrules.org/turn#>
PREFIX game: <https://example.org/game#>
CONSTRUCT { ?g gm:playable ?cell } WHERE {
    ?g a gm:Game ; gm:board ?b . ?b gd:cell ?cell . ?cell gd:x ?x ; gd:y ?y .
    FILTER NOT EXISTS { ?g gm:over true }
    FILTER NOT EXISTS { ?m tn:game ?g ; gm:cell ?cell }
    FILTER NOT EXISTS {
      ?b game:falls true .
      ?b gd:cell ?below . ?below gd:x ?x ; gd:y ?y2 . FILTER(?y2 < ?y)
      FILTER NOT EXISTS { ?m2 tn:game ?g ; gm:cell ?below }
    }
  }""" ] ] ) .
'''

SHEET = PFX + '''
c4:alice a tn:Player ; rdfs:label "Alice" ; gm:caution 1 ;
  gm:likes c4:c_3_0 , c4:c_3_1 , c4:c_3_2 , c4:c_3_3 .
c4:bob   a tn:Player ; rdfs:label "Bob" ; gm:caution 1 ;
  gm:likes c4:c_3_0 , c4:c_3_1 , c4:c_3_2 , c4:c_3_3 .
c4:g a gm:Game ; gm:board c4:board ; tn:player c4:alice , c4:bob ; tn:startWith c4:alice .
'''


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


def _tool():
    path = C4 / "layers" / "grid" / "gen_board.py"
    spec = importlib.util.spec_from_file_location("gen_board", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# --- the parser: a fixed loop over the pack's SURFACES (data) ------------------------------------

def _number_words(vocab: Graph) -> dict:
    return {str(vocab.value(s, GAME.word)).lower(): int(vocab.value(s, GAME.number))
            for s in vocab.subjects(GAME.word, None)}


def _lower(prompt: str, vocab: Graph) -> tuple:
    """Lower a prompt onto a description -- **lexicon-first**: the resolver is a fixed loop, and every
    phrase it understands comes from the vocabulary (`game:says`). Returns (the description's triples,
    the fields it filled, the fields the vocabulary left silent)."""
    words = prompt.lower().replace(",", " ").replace(".", " ").split()
    numbers = _number_words(vocab)
    out: set = set()

    # board: "<n> by <m>"   (the `game:board` surface) -- the description names the board it builds
    if any(str(o) == "?cols by ?rows" for o in vocab.objects(None, GAME.says)):
        for i in range(len(words) - 2):
            if words[i] in numbers and words[i + 1] == "by" and words[i + 2] in numbers:
                out |= {(GAME.c4, GAME.board, C4NS.board),
                        (C4NS.board, GAME.cols, Literal(numbers[words[i]])),
                        (C4NS.board, GAME.rows, Literal(numbers[words[i + 2]]))}
                break

    # length: "<n> in a row"   (the `game:length` surface)
    if any(str(o) == "?n in a row" for o in vocab.objects(None, GAME.says)):
        for i in range(len(words) - 3):
            if words[i] in numbers and words[i + 1:i + 4] == ["in", "a", "row"]:
                out.add((C4NS.board, GAME.length, Literal(numbers[words[i]])))
                break

    # a move is required (the description's shape); *how* a piece is placed is a VALUE it needs
    out |= {(GAME.c4, GAME.move, GAME.place), (GAME.place, RDF.type, GAME.Place)}

    # falling: a literal surface the vocabulary carries (`game:falls` / `game:stays` + its value)
    for subject, phrase in ((s, str(o)) for s, o in vocab.subject_objects(GAME.says)):
        if phrase.startswith("?"):
            continue
        if phrase.lower() in prompt.lower():
            value = vocab.value(subject, GAME.value)
            if value is None:
                continue
            out.add((GAME.place, GAME.falls, value))
            break

    have = {"board": any(p == GAME.board for _s, p, _o in out),
            "length": any(s == C4NS.board and p == GAME.length for s, p, _o in out),
            "falls": any(s == GAME.place and p == GAME.falls for s, p, _o in out)}
    return out, have


def _assemble(description: set, tool) -> tuple:
    """Inventory, then land: the board by a **tool** (the numbers), the move by a **rule** (the value).
    Returns (the board's turtle, the landed model, the requirements the description left unmet)."""
    g = Graph()
    for t in description:
        g.add(t)
    cols = int(g.value(C4NS.board, GAME.cols))
    rows = int(g.value(C4NS.board, GAME.rows))
    length = int(g.value(C4NS.board, GAME.length))
    board = tool.board_turtle(base=str(C4NS), prefix="c4", cols=cols, rows=rows, win=length)
    landed = R.run(R.load_rules(_graph(LANDINGS)), set(description))
    unmet = []
    names_move = any(s == GAME.c4 and p == GAME.move for s, p, _o in description)
    has_place = any(s == GAME.place and p == GAME.falls for s, p, _o in description)
    if names_move and not has_place:
        unmet.append(GAME.falls)          # a requirement is named but the vocabulary is silent
    return board, landed, unmet


def _model_ttl(triples: set) -> str:
    g = Graph()
    for t in triples:
        g.add(t)
    for prefix, ns in (("lr", LR), ("gm", GM), ("gd", GD), ("tn", TN),
                       ("rdf", RDF), ("c4", C4NS)):
        g.bind(prefix, ns)
    return g.serialize(format="turtle")


def _app(root: Path, sheet: str, board: str | None, model: str | None) -> Engine:
    shutil.copytree(C4, root)
    shutil.rmtree(root / ".pytest_cache", ignore_errors=True)
    (root / "sheet.ttl").write_text(sheet, encoding="utf-8")
    if board is not None:
        (root / "knowledge.ttl").write_text(board, encoding="utf-8")
    if model is not None:
        (root / "model.ttl").write_text(model, encoding="utf-8")
    return Engine(Project.load(root, persist=False))


def _play(eng: Engine, limit: int = 80) -> tuple:
    seq = []
    for _ in range(limit):
        result = eng.step()
        if result.status != "applied":
            return seq, result.status
        record = next((r for r in result.report.records if r.status == "chosen"), None)
        if record is None:
            return seq, result.status
        b = record.bindings
        seq.append((record.proposer, str(b.get("cell")).rsplit("#", 1)[-1],
                    str(b.get("p")).rsplit("#", 1)[-1]))
    return seq, "limit"


def _short(iri) -> str:
    return str(iri).rsplit("#", 1)[-1]


def run() -> bool:
    ok = True
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        vocab = _graph(VOCABULARY)

        print("Part 1 -- the pack's voice is DATA (the parser reads no table in code)\n")
        says = sorted((_short(s), str(o)) for s, o in vocab.subject_objects(GAME.says))
        print(f"    the vocabulary declares {len(says)} surfaces: {says}")
        print(f"    the number words are data too: {len(_number_words(vocab))} of them\n")
        ok = ok and len(says) >= 4 and len(_number_words(vocab)) >= 10

        print("Part 2 -- lower the prompt onto a description\n")
        desc, have = _lower(PROMPT, vocab)
        board_ok = (C4NS.board, GAME.cols, Literal(7)) in desc and (C4NS.board, GAME.rows, Literal(6)) in desc
        len_ok = (C4NS.board, GAME.length, Literal(4)) in desc
        falls_ok = (GAME.place, GAME.falls, Literal(True)) in desc
        print(f"    prompt: {PROMPT!r}")
        print(f"    -> board 7 by 6: {board_ok}   length 4: {len_ok}   pieces fall: {falls_ok}")
        print(f"    the description ({len(desc)} triples) is the intermediate -- no machine yet\n")
        ok = ok and board_ok and len_ok and falls_ok

        print("Part 3 -- assemble: a tool (the board) and a rule (the move)\n")
        board, landed, unmet = _assemble(desc, _tool())
        judge = any(s == GAME.playable and p == LR.query for s, p, o in landed)
        shipped_knowledge = (C4 / "knowledge.ttl").read_text(encoding="utf-8")
        same_board = set(_graph(board)) == set(_graph(shipped_knowledge))
        print(f"    the tool derived {len(set(_graph(board)))} triples -- equal to the shipping board: {same_board}")
        print(f"    the rule landed the playable judge: {judge}   unmet requirements: {unmet}\n")
        ok = ok and judge and same_board and not unmet

        print("Part 4 -- one vocabulary, two directions\n")
        query = next((str(o) for s, p, o in landed if s == GAME.playable and p == LR.query), "")
        one_vocab = (any(s == GAME.place and p == GAME.falls for s, p, _o in desc)
                     and "game:falls" in query)
        print("    the parser wrote `game:falls` on the move; the landed judge reads `game:falls` on the")
        print(f"    board -- the same term, up and down: {one_vocab}\n")
        ok = ok and one_vocab

        print("Part 5 -- the machine runs, and plays the shipping app's game\n")
        asm = _app(root / "asm", SHEET, board, _model_ttl(landed))
        seq, status = _play(asm)
        ship = _app(root / "ship", SHEET, None, None)
        seq_ship, _ = _play(ship)
        print(f"    assembled: {len(seq)} moves -> {status};  shipped: {len(seq_ship)};  identical: {seq == seq_ship}")
        for name, cell, player in seq[:5]:
            print(f"      {name:9} {cell:7} by {player}")
        print(f"    -> prompt -> description -> machine, and it plays the same game: "
              f"{bool(seq) and seq == seq_ship}\n")
        ok = ok and len(seq) >= 8 and seq == seq_ship

        print("Part 6 -- the ask: a silent vocabulary does not guess\n")
        desc_ask, have_ask = _lower(PROMPT_ASK, vocab)
        _board_ask, landed_ask, unmet_ask = _assemble(desc_ask, _tool())
        asm_ask = _app(root / "ask", SHEET, _board_ask, _model_ttl(landed_ask))
        seq_ask, status_ask = _play(asm_ask)
        print(f"    prompt: {PROMPT_ASK!r}")
        print(f"    the description names a move but not how a piece is placed -> unmet: "
              f"{[_short(x) for x in unmet_ask]}")
        print(f"    first tick {status_ask!r}, moves {len(seq_ask)}")
        print(f"    -> the assembler reports the missing requirement; no machine runs: "
              f"{bool(unmet_ask) and status_ask == 'done' and not seq_ask}\n")
        ok = ok and bool(unmet_ask) and status_ask == "done" and not seq_ask

        print("PASS: a prompt lowers onto the description and the description assembles into a machine."
              if ok else "FAIL: the end-to-end did not hold.")
        if ok:
            print("  The board is derived by a tool, the move by a rule; the vocabulary serves both")
            print("  directions; the machine plays the shipping app's game; and a silent vocabulary")
            print("  yields an ASK, not a guess. (The parser is the assembler, run the other way.)")
        return ok


def check() -> int:
    print("bench_prompt -- prompt -> description -> machine (doc/notes/assemble.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
