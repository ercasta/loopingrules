"""bench_assemble_examples -- the assembler's check: a description carries **examples**, the assembler
runs the assembled machine on them (doc/notes/assemble.md §3.5, §6; pack_authoring.md §5).

    engine/.venv/Scripts/python engine/benchmarks/bench_assemble_examples.py --check

The assembler's six steps are inventory / land / glue / adapt / check / configure (§3); only *land* and
*ask* were real. This slice builds the **check** -- the half that says whether the assembled machine
*means* what the description said, not merely that it loaded:

    an example = facts to put on the sheet (asm:given) + the triples that must hold after the machine
    runs to rest (asm:expects).

It is the `accrual-check` pattern (D44) carried by the **description**, and it is exactly the
**objective** a variation search scores against -- an instance is where a connection that merely
*connects* but lies becomes visible (§6: connectable is not meaningful).

Falsifiers, in `--check`:
  F1  an example the description carries is not found or not run.
  F2  a good example is reported as failed (the check is wrong).
  F3  a wrong expectation is reported as passed (the check does not bite) -- the confident-wrong.
  F4  the check touches the project's own state instead of a scratch copy.
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Namespace

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules import cli  # noqa: E402
from loopingrules.assemble import assemble_project, examples_of  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
C4 = EXAMPLES / "four-in-a-row"
ASM = EXAMPLES / "assembly"            # the generic assembler
GAMEASM = EXAMPLES / "game-assembly"   # the game domain: words + landings

PFX = ("@prefix asm: <https://loopingrules.org/assembly#> ."
       "@prefix c4: <https://example.org/c4#> ."
       "@prefix gm: <https://loopingrules.org/game#> ."
       "@prefix tn: <https://loopingrules.org/turn#> ."
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

# A description of four-in-a-row that carries one **example**: a column of four, one move from a win.
GIVEN = """@prefix c4: <https://example.org/c4#> .
@prefix gm: <https://loopingrules.org/game#> .
@prefix tn: <https://loopingrules.org/turn#> .
c4:g a gm:Game ; gm:board c4:board ; tn:player c4:alice , c4:bob ; tn:startWith c4:alice .
c4:m1 a tn:Move ; tn:game c4:g ; tn:by c4:alice ; gm:cell c4:c_3_0 .
c4:m2 a tn:Move ; tn:game c4:g ; tn:by c4:bob   ; gm:cell c4:c_0_0 .
c4:m3 a tn:Move ; tn:game c4:g ; tn:by c4:alice ; gm:cell c4:c_3_1 .
c4:m4 a tn:Move ; tn:game c4:g ; tn:by c4:bob   ; gm:cell c4:c_0_1 .
c4:m5 a tn:Move ; tn:game c4:g ; tn:by c4:alice ; gm:cell c4:c_3_2 .
c4:m6 a tn:Move ; tn:game c4:g ; tn:by c4:bob   ; gm:cell c4:c_0_2 ."""

EXPECTS = """@prefix c4: <https://example.org/c4#> .
@prefix gm: <https://loopingrules.org/game#> .
c4:g gm:winner c4:alice ."""


def _description(expects: str = EXPECTS) -> str:
    return (PFX
            + 'c4:desc a asm:GameDescription ; rdfs:label "four in a row" ;\n'
              "  asm:board c4:board ; asm:move c4:place .\n"
              "c4:board asm:cols 7 ; asm:rows 6 ; asm:length 4 .\n"
              "c4:place a asm:Place ; asm:falls true .\n\n"
              + 'c4:ex a asm:Example ; rdfs:label "a column of four wins" ;\n'
              + '  asm:given """' + GIVEN + '""" ;\n'
              + '  asm:expects """' + expects + '""" .\n')


def _package() -> str:
    return ("@prefix lr: <https://loopingrules.org/ns#> .\n"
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


def _app(root: Path, description: str) -> Path:
    shutil.copytree(C4, root)
    shutil.rmtree(root / "layers" / "grid" / "__pycache__", ignore_errors=True)
    (root / "model.ttl").unlink()
    shutil.copytree(ASM, root / "layers" / "assembly")
    shutil.copytree(GAMEASM, root / "layers" / "game-assembly")
    (root / "assemble.ttl").write_text(description, encoding="utf-8")
    (root / "package.ttl").write_text(_package(), encoding="utf-8")
    return root


def run() -> bool:
    ok = True
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)

        print("Part 1 -- the description carries an example\n")
        graph = Graph().parse(data=_description(), format="turtle")
        found = examples_of(graph)
        print(f"    examples found: {[(e.name, len(e.given), len(e.expects)) for e in found]}")
        print(f"    -> the example has facts and an expectation [F1]: "
              f"{len(found) == 1 and bool(found[0].given) and bool(found[0].expects)}\n")
        ok = ok and len(found) == 1 and bool(found[0].given) and bool(found[0].expects)

        print("Part 2 -- the assembled machine is checked against the example\n")
        good = _app(root / "good", _description())
        result = assemble_project(good)
        print(f"    assembled {len(result.landed)} triples; examples {len(result.examples)}; "
              f"failed {len(result.failed)}")
        code = cli.main(["assemble", str(good)])
        print(f"    the verb exits {code}")
        good_ok = result.ok and len(result.examples) == 1 and not result.failed and code == 0
        print(f"    -> the expected win holds; the check passes [F2]: {good_ok}\n")
        ok = ok and good_ok

        print("Part 3 -- a wrong expectation is caught (the confident-wrong)\n")
        wrong_expects = EXPECTS.replace("c4:alice", "c4:bob")
        wrong = _app(root / "wrong", _description(wrong_expects))
        bad = assemble_project(wrong)
        code2 = cli.main(["assemble", str(wrong)])
        print(f"    an example that expects Bob to win: failed {len(bad.failed)}, verb exits {code2}")
        for name, missing in bad.failed:
            print(f"      {name}: {[' '.join(x.n3() for x in t) for t in missing]}")
        wrong_ok = bool(bad.failed) and code2 == 1
        print(f"    -> a connection that lies is caught by the example [F3]: {wrong_ok}\n")
        ok = ok and wrong_ok

        print("Part 4 -- the check is a scratch copy, not the project\n")
        before = sorted(p.relative_to(good) for p in good.rglob("*") if p.is_file())
        assemble_project(good)
        after = sorted(p.relative_to(good) for p in good.rglob("*") if p.is_file())
        print(f"    the project's files after a check: unchanged {before == after}; "
              f"no .lr state: {not (good / '.lr').exists()} [F4]")
        print(f"    -> the check never touches the project's own state: {before == after and not (good / '.lr').exists()}\n")
        ok = ok and before == after and not (good / ".lr").exists()

        print("PASS: a description carries examples, and the assembler runs the assembled machine on them"
              if ok else "FAIL: the examples check did not hold.")
        if ok:
            print("  -- a good example passes, a wrong expectation is caught, and it never touches the")
            print("  project. It is the meaning half of the check, and the objective a variation")
            print("  search would be scored against.")
        return ok


def check() -> int:
    print("bench_assemble_examples -- the assembler's check (doc/notes/assemble.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
