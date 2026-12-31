"""bench_assembly_pack -- the assembler shipped as a pack an app references (doc/notes/assemble.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_assembly_pack.py --check

The assembler's pieces used to live inline in the probes; they now have a home, split by **domain**:
`examples/assembly` is the **generic** assembler (the mechanism only -- the example check, the debug,
the voice mechanism), and `examples/game-assembly` is the **domain** pack (the game's description words
and the landings). An app **references** both (installs them under `layers/`) and ships only a
*description*; `lr assemble` lands the machine's rules. The same boundary as `gen_board`: the generic
*points*, the domain *provides*.

The assembler is **transparent to tools**: it lands `when / then` rules only. A piece that must
*compute* (enumerate cells, count) is a **tool** -- the rule language has no arithmetic -- and a tool
belongs to the **domain pack** that owns it: the board's `gen_board` ships in `grid`, not here.

The worked case is **four-in-a-row**: its hand-written `model.ttl` (the `playable` judge) is dropped,
the domain pack's `asm:landsPlace` landing lands the same piece from the description, and the assembled
machine plays the shipping app's game **exactly**. Its board is `grid`'s tool (the *compute* grade).

Falsifiers, in `--check`:
  F1  the split is not clean: the assembler names a domain (or ships a landing), the domain pack is
      missing -- or either carries a **tool** it should not (a tool belongs to its domain pack).
  F2  an unselected landing blocks the write (a pack has alternatives; only the ask -- nothing
      landed -- must stop an assembly).
  F3  the assembled machine does not run, or plays differently from the shipping app.
  F4  the compute grade is not a tool, or it does not live with its domain pack: `grid`'s `gen_board`
      must reproduce the shipping board.
  F5  a silent vocabulary guesses: a description that omits the value must land nothing.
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

from loopingrules.assemble import assemble_project, landings_in  # noqa: E402
from loopingrules.engine import Engine  # noqa: E402
from loopingrules.lint import lint_signature  # noqa: E402
from loopingrules.project import Project  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
C4 = EXAMPLES / "four-in-a-row"
ASM = EXAMPLES / "assembly"            # the generic assembler (mechanism only)
GAMEASM = EXAMPLES / "game-assembly"   # the game domain: its description words and the landings

LR = Namespace("https://loopingrules.org/ns#")
GM = Namespace("https://loopingrules.org/game#")
ASMNS = Namespace("https://loopingrules.org/assembly#")
C4NS = Namespace("https://example.org/c4#")


def _app_package(title: str) -> str:
    return f"""@prefix lr: <https://loopingrules.org/ns#> .
@prefix dcterms: <http://purl.org/dc/terms/> .
@prefix gm: <https://loopingrules.org/game#> .
@prefix gd: <https://loopingrules.org/grid#> .
@prefix tn: <https://loopingrules.org/turn#> .
@prefix req: <https://loopingrules.org/request#> .
@prefix bool: <https://loopingrules.org/bool#> .
@prefix asm: <https://loopingrules.org/assembly#> .

<urn:lr:package:assembled> a lr:Package ; dcterms:title "{title}" ;
  lr:provides gm:playable ;
  lr:requires gm:Game , gm:mostWins , gd:Board , gd:Cell , gd:Line ,
              tn:Player , tn:turnsPlayed , req:Request , bool:Boolean , asm:GameDescription .
"""


def _description(falls: str) -> str:
    """A description that names the board, the numbers and the move. `falls` is `true`/`false`, or
    empty for the silent case (a move with no value -- the ask)."""
    move = "c4:place a asm:Place ; asm:falls %s ." % falls if falls else "c4:place a asm:Place ."
    return ("@prefix asm: <https://loopingrules.org/assembly#> .\n"
            "@prefix c4:  <https://example.org/c4#> .\n"
            "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n\n"
            'c4:desc a asm:GameDescription ; rdfs:label "four in a row" ;\n'
            "  asm:board c4:board ; asm:move c4:place .\n"
            "c4:board asm:cols 7 ; asm:rows 6 ; asm:length 4 .\n"
            + move + "\n")


def _tool():
    """The board's tool, from the **domain pack that owns it** (`grid`) -- the assembler is
    transparent to it. Loaded as the caller would."""
    spec = importlib.util.spec_from_file_location("gen_board_grid",
                                                  EXAMPLES / "grid" / "gen_board.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


def _constructed(root: Path, description: str, title: str = "assembled") -> Path:
    """An app that **references** the assembler: four-in-a-row's packs, the generic assembler layer,
    the game-assembly domain layer, and a description -- its hand-written judge removed, so only the
    assembled piece can drive the game."""
    shutil.copytree(C4, root)
    shutil.rmtree(root / "layers" / "grid" / "__pycache__", ignore_errors=True)
    (root / "model.ttl").unlink()
    shutil.copytree(ASM, root / "layers" / "assembly")
    shutil.copytree(GAMEASM, root / "layers" / "game-assembly")
    (root / "assemble.ttl").write_text(description, encoding="utf-8")
    (root / "package.ttl").write_text(_app_package(title), encoding="utf-8")
    return root


def _play(eng: Engine, limit: int = 200) -> tuple:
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


def run() -> bool:
    ok = True
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)

        print("Part 1 -- the assembler is generic; the domain pack carries the words and the landings\n")
        ships = sorted(p.name for p in ASM.iterdir() if p.suffix in (".ttl", ".md"))
        domain_ships = sorted(p.name for p in GAMEASM.iterdir() if p.suffix in (".ttl", ".md"))
        no_tool = not any(p.suffix == ".py" for p in ASM.iterdir())
        domain_no_tool = not any(p.suffix == ".py" for p in GAMEASM.iterdir())
        grid_tool = (EXAMPLES / "grid" / "gen_board.py").exists()
        generic = _graph((ASM / "vocabulary.ttl").read_text(encoding="utf-8"))
        # the assembler **names no domain**: no game word (board / move / a description) in its graph
        game_words = {ASMNS.board, ASMNS.move, ASMNS.GameDescription, ASMNS.Place}
        names_domain = any((s in game_words or o in game_words) for s, _p, o in generic)
        # the domain pack's voice (the surfaces a prompt is lowered onto)
        domain = _graph((GAMEASM / "vocabulary.ttl").read_text(encoding="utf-8"))
        says = sorted(str(o) for o in domain.objects(ASMNS.board, ASMNS.says))
        landings = _graph((GAMEASM / "landings.ttl").read_text(encoding="utf-8"))
        n_landings = len(set(landings.subjects(RDF.type, Namespace("https://loopingrules.org/rl#").Rule)))
        print(f"    examples/assembly (the mechanism) ships: {ships}")
        print(f"    examples/game-assembly (the domain) ships: {domain_ships}, with {n_landings} landings")
        print(f"    the generic assembler names no domain: {not names_domain}; "
              f"the domain's voice (`asm:says`): {says}")
        print(f"    neither pack carries a tool (.py): {no_tool and domain_no_tool}; "
              f"the board's tool lives with `grid`: {grid_tool}")
        pack_ok = (not names_domain and says == ["?cols by ?rows"] and n_landings == 2
                   and no_tool and domain_no_tool and grid_tool)
        print(f"    -> a generic assembler and a domain pack (words + landings), no tool [F1]: {pack_ok}\n")
        ok = ok and pack_ok

        print("Part 2 -- an app references it; its landings are found through the layer\n")
        app = _constructed(root / "app", _description("true"))
        landings = landings_in(app)
        names = [r.name for r in landings]
        print(f"    landings a project references (its `assemble.ttl` + `layers/*/`): {len(names)}")
        for n in names:
            print(f"      - {n}")
        found = len(names) == 2 and any("place-on-empty" in n for n in names) and any("place move" in n for n in names)
        print(f"    -> the pack's landings apply to the app [F1]: {found}\n")
        ok = ok and found

        print("Part 3 -- the description lands a machine as *data*; no rule is written\n")
        result = assemble_project(app)
        falls = (C4NS.board, ASMNS.falls, Literal(True)) in result.landed
        marker = (C4NS.desc, ASMNS.lands, GM.playable) in result.landed
        no_rule = not any(p == LR.query for _s, p, _o in result.landed)
        machine = _graph((GAMEASM / "machine.ttl").read_text(encoding="utf-8"))
        fixed = (GM.playable, RDF.type, LR.Judge) in machine and (GM.playable, LR.query, None) in machine
        print(f"    the description names a place move with a value -> matched {len(result.matched)}, "
              f"silent {len(result.silent)}")
        print(f"    landed data: `asm:falls true` {falls}, `asm:lands gm:playable` {marker}; "
              f"no rule written {no_rule}")
        print(f"    the rule is fixed in the pack (`gm:playable`) {fixed}; "
              f"assembled.ttl written {(app / 'assembled.ttl').exists()} [F2]")
        landed_ok = (result.ok and falls and marker and no_rule and fixed
                     and (app / "assembled.ttl").exists())
        print(f"    -> one requirement landed data only; alternatives stay silent: {landed_ok}\n")
        ok = ok and landed_ok

        print("Part 4 -- the assembled machine plays the shipping app's game exactly\n")
        asm = Engine(Project.load(app, persist=False))
        clean = not lint_signature(asm.model)
        seq, status = _play(asm)
        ship = Engine(Project.load(C4, persist=False))
        seq_ship, _ = _play(ship)
        print(f"    the reference is clean (fit/rent): {clean}")
        print(f"    assembled: {len(seq)} steps -> {status};  shipped: {len(seq_ship)};  "
              f"identical: {seq == seq_ship}")
        print(f"    -> the assembled machine plays the shipping game exactly [F3]: "
              f"{seq == seq_ship and bool(seq)}\n")
        ok = ok and clean and bool(seq) and seq == seq_ship

        print("Part 5 -- the compute grade is a tool in the domain pack, and it reproduces the board\n")
        board = _tool().board_turtle(base="https://example.org/c4#", prefix="c4", cols=7, rows=6, win=4)
        shipped = (C4 / "knowledge.ttl").read_text(encoding="utf-8")
        same = set(_graph(board)) == set(_graph(shipped))
        print(f"    `grid`'s `gen_board` derives {len(set(_graph(board)))} triples; "
              f"equals the shipping board: {same}")
        print(f"    -> a computation is a tool, and it lives with its domain pack [F4]: {same}\n")
        ok = ok and same

        print("Part 6 -- the ask: a silent description lands nothing\n")
        ask = _constructed(root / "ask", _description(""), title="ask")
        ask_result = assemble_project(ask)
        print(f"    a description that names a move but omits the value -> matched {len(ask_result.matched)}, "
              f"landed {len(ask_result.landed)}, written {(ask / 'assembled.ttl').exists()}")
        print(f"    -> no value, no piece, nothing written -- an ask, not a guess [F5]: "
              f"{not ask_result.ok and not (ask / 'assembled.ttl').exists()}\n")
        ok = ok and not ask_result.ok and not (ask / "assembled.ttl").exists()

        print("PASS: the assembler is generic and a domain pack ships the words and the landings"
              if ok else "FAIL: the assembly split did not land a working machine.")
        if ok:
            print("  -- and it is transparent to tools (the board's lives with `grid`); an app that")
            print("  references both packs ships only a description and gets a machine that plays the")
            print("  shipping game exactly. A landing that does not apply stays silent; a requirement")
            print("  never stated is the ask.")
        return ok


def check() -> int:
    print("bench_assembly_pack -- the assembler shipped as a pack (doc/notes/assemble.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
