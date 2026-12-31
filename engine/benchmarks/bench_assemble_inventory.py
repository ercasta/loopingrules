"""bench_assemble_inventory -- the assembler's first step: read the packs' signatures (assemble.md §3.1).

    engine/.venv/Scripts/python engine/benchmarks/bench_assemble_inventory.py --check

The six steps are inventory / land / glue / adapt / check / configure. This slice builds the **first**:
read what the installed packs **provide** and **require** and find the **unmet requirements**. Resolution
is **monotone** (`pack_authoring.md` §3) -- a provider only adds names, never redefines one -- so this is a
greedy read, not a backtracking solve: a `requires` nobody provides is **unmet** (an unanswerable
request), a `provides` nobody requires has **no rent**.

Falsifiers, in `--check`:
  F1  a missing provider is not reported (the fit does not bite).
  F2  a satisfied signature is reported as unmet (false alarm).
  F3  a provided-but-unused name is not reported (no rent is missed).
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules import cli  # noqa: E402
from loopingrules.assemble import inventory  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
C4 = EXAMPLES / "four-in-a-row"
ASM = EXAMPLES / "assembly"            # the generic assembler
GAMEASM = EXAMPLES / "game-assembly"   # the game domain: words + landings

PACKAGE = ("@prefix lr: <https://loopingrules.org/ns#> .\n"
           "@prefix dcterms: <http://purl.org/dc/terms/> .\n"
           "@prefix gm: <https://loopingrules.org/game#> .\n"
           "@prefix gd: <https://loopingrules.org/grid#> .\n"
           "@prefix tn: <https://loopingrules.org/turn#> .\n"
           "@prefix req: <https://loopingrules.org/request#> .\n"
           "@prefix bool: <https://loopingrules.org/bool#> .\n"
           "@prefix asm: <https://loopingrules.org/assembly#> .\n"
           '<urn:lr:package:assembled> a lr:Package ; dcterms:title "assembled" ;\n'
           "  lr:provides gm:playable ;\n"
           "  lr:requires gm:Game , gm:mostWins , gd:Board , gd:Cell , gd:Line ,\n"
           "              tn:Player , tn:turnsPlayed , req:Request , bool:Boolean , asm:GameDescription .\n")


def _app(root: Path) -> Path:
    shutil.copytree(C4, root)
    shutil.rmtree(root / "layers" / "grid" / "__pycache__", ignore_errors=True)
    (root / "model.ttl").unlink()
    shutil.copytree(ASM, root / "layers" / "assembly")
    shutil.copytree(GAMEASM, root / "layers" / "game-assembly")
    (root / "package.ttl").write_text(PACKAGE, encoding="utf-8")
    return root


def run() -> bool:
    ok = True
    with tempfile.TemporaryDirectory() as d:
        app = _app(Path(d) / "app")

        print("Part 1 -- the inventory of a complete app\n")
        inv = inventory(app)
        print(f"    provided: {sorted(inv.provides)}")
        print(f"    required: {sorted(inv.requires)}")
        print(f"    unmet {inv.unmet()}   unused {inv.unused()}")
        clean = not inv.unmet() and not inv.unused()
        print(f"    -> a satisfied signature: no unanswerable request, no dead name [F2]: {clean}\n")
        ok = ok and clean

        print("Part 2 -- a missing provider is an unanswerable request\n")
        shutil.rmtree(app / "layers" / "grid")
        inv2 = inventory(app)
        print(f"    with the `grid` pack removed, unmet: {inv2.unmet()}")
        bit = set(inv2.unmet()) >= {"gd:Board", "gd:Cell", "gd:Line"}
        print(f"    -> the inventory finds what no provider gives [F1]: {bit}\n")
        ok = ok and bit

        print("Part 3 -- a provided-but-unused name has no rent\n")
        lonely = Path(d) / "lonely"
        (lonely).mkdir()
        (lonely / "package.ttl").write_text(
            "@prefix lr: <https://loopingrules.org/ns#> .\n"
            "<urn:lr:package:x> a lr:Package ; lr:provides <urn:x:nobody-wants-this> .\n",
            encoding="utf-8")
        (lonely / "sheet.ttl").write_text("", encoding="utf-8")
        inv3 = inventory(lonely)
        print(f"    a pack that provides a name nobody requires: unused {inv3.unused()}")
        print(f"    -> a name with no consumer is reported [F3]: {bool(inv3.unused())}\n")
        ok = ok and bool(inv3.unused())

        print("Part 4 -- the verb reports the inventory\n")
        fresh = _app(Path(d) / "fresh")
        (fresh / "assemble.ttl").write_text(
            "@prefix asm: <https://loopingrules.org/assembly#> .\n"
            "@prefix c4: <https://example.org/c4#> .\n"
            "c4:desc a asm:GameDescription ; asm:board c4:board ; asm:move c4:place .\n"
            "c4:board asm:cols 7 ; asm:rows 6 ; asm:length 4 .\n"
            "c4:place a asm:Place ; asm:falls true .\n", encoding="utf-8")
        code = cli.main(["assemble", str(fresh)])
        print(f"    -> the verb prints the inventory and exits {code}: {code == 0}\n")
        ok = ok and code == 0

        print("PASS: the assembler's first step -- read the signatures, find the unmet requirements"
              if ok else "FAIL: the inventory did not hold.")
        if ok:
            print("  (a greedy, monotone read: no unanswerable request, no dead name), so the rest of")
            print("  the pipeline -- land, glue, adapt, check, configure -- starts from what is there.")
        return ok


def check() -> int:
    print("bench_assemble_inventory -- the assembler's inventory (doc/notes/assemble.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
