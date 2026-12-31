"""bench_assemble_configure -- the assembler's configure: name the run-time values (doc/notes/assemble.md
§3.6, §1).

    engine/.venv/Scripts/python engine/benchmarks/bench_assemble_configure.py --check

The last of the six steps (inventory / land / glue / adapt / check / **configure**). A run has a few
preferences -- `gm:caution`, `gm:likes`, a threshold -- and "prefer engineering to tuning" says: name
them as **values**, with **defaults**, so the run stays mostly silent. So `lr assemble` reads every
value the installed packs **introduce** (`lr:configures`) and its **default** (`lr:default`) and emits
the machine's **configuration surface**. A configured value with **no** default is an **ask** (a value
nothing supplies -- never a guessed default), exactly as a silent landing is.

It is **data**: the surface is a set of `(name lr:default value)` triples -- it defines nothing, so the
model (and its version) never changes; a consideration can read the value, and a player's own value
overrides it.

Falsifiers, in `--check`:
  F1  a configured value is not found, or its default is not read.
  F2  a configured value with no default is not reported as an ask (it is silently given one).
  F3  `lr assemble` does not emit the surface, or it emits a definition.
  F4  a shipping pack's value does not carry a default where it should (the surface is empty/vacuous).
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules.assemble import assemble_project, config_of  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
LR = Namespace("https://loopingrules.org/ns#")
EX = Namespace("urn:c:")
GM = Namespace("https://loopingrules.org/game#")
DCT = Namespace("http://purl.org/dc/terms/")

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <urn:c:> . '
       '@prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n')

PACKAGE = (PFX + '@prefix dcterms: <http://purl.org/dc/terms/> .\n'
           '<urn:lr:package:c> a lr:Package ; dcterms:title "c" ;\n'
           '  lr:configures ex:level , ex:mood .\n'
           'ex:level lr:default 3 .\n')


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


def _project(tmp_path: Path) -> None:
    (tmp_path / "package.ttl").write_text(PACKAGE, encoding="utf-8")
    (tmp_path / "model.ttl").write_text(PFX, encoding="utf-8")
    (tmp_path / "sheet.ttl").write_text(PFX, encoding="utf-8")
    (tmp_path / "assemble.ttl").write_text(
        PFX + "ex:lands a rl:Rule ; rl:law rl:Judge ;\n"
        "  rl:when ( [ rl:s rl:v:d ; rl:p rdf:type ; rl:o ex:Desc ] ) ;\n"
        "  rl:then ( [ rl:add [ rl:s rl:v:d ; rl:p ex:lands ; rl:o ex:Piece ] ] ) .\n"
        "ex:myDesc a ex:Desc .\n", encoding="utf-8")


def run() -> bool:
    ok = True

    print("Part 1 -- the configuration surface is read from the packs\n")
    defaults, asks = config_of(_graph(PACKAGE))
    print(f"    `ex:level` (default 3), `ex:mood` (no default) -> "
          f"defaults {sorted((str(n).rsplit(':', 1)[-1], str(v)) for n, _p, v in defaults)}, "
          f"asks {[str(a).rsplit(':', 1)[-1] for a in asks]}")
    read_ok = (EX.level, LR["default"], Literal(3)) in defaults and asks == [EX.mood]
    print(f"    -> a value with a default, and a value with none (the ask) [F1, F2]: {read_ok}\n")
    ok = ok and read_ok

    print("Part 2 -- `lr assemble` emits the surface as data (no definition)\n")
    with tempfile.TemporaryDirectory() as d:
        root = Path(d) / "app"
        root.mkdir()
        _project(root)
        result = assemble_project(root)
        written = Graph().parse(root / "assembled.ttl", format="turtle")
        emitted = (EX.level, LR["default"], Literal(3)) in written
        no_def = not any(o in (LR.Judge, LR.ActionProposer, LR.Operation)
                         for _s, _p, o in written.triples((None, RDF.type, None)))
        print(f"    assembled.ttl carries `ex:level lr:default 3`: {emitted}; "
              f"no definition written: {no_def}")
        print(f"    the ask is reported, not guessed: "
              f"{[str(a).rsplit(':', 1)[-1] for a in result.asks]}")
        print(f"    -> the machine and its configuration surface are written; the ask is honest "
              f"[F3]: {emitted and no_def and result.asks == [EX.mood]}\n")
        ok = ok and emitted and no_def and result.asks == [EX.mood]

    print("Part 3 -- a shipping pack carries the surface (a default where it belongs)\n")
    game = _graph((EXAMPLES / "game" / "package.ttl").read_text(encoding="utf-8"))
    configured = sorted(str(o).rsplit("#", 1)[-1] for o in game.objects(None, LR.configures))
    caution = game.value(GM.caution, LR["default"])
    likes = game.value(GM.likes, LR["default"])
    print(f"    the `game` pack configures {configured}; `gm:caution` default {caution}, "
          f"`gm:likes` default {likes if likes is not None else '(none -- an ask)'}")
    ship_ok = caution is not None and likes is None
    print(f"    -> a value the run sets has a default, and one that cannot is an ask [F4]: "
          f"{ship_ok}\n")
    ok = ok and ship_ok

    print("PASS: the assembler's six steps close -- configure names the run-time values as data"
          if ok else "FAIL: configure did not hold.")
    if ok:
        print("  (with defaults, the ask when none is supplied), so the run stays mostly silent:")
        print("  the few preferences are named values, not branches in the machine.")
    return ok


def check() -> int:
    print("bench_assemble_configure -- the assembler's configure (doc/notes/assemble.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
