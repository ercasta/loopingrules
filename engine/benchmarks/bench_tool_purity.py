"""bench_tool_purity -- a declared tool, and whether it is side-effect free (doc/notes/algorithm_tools.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_tool_purity.py --check

A tool is the engine's escape hatch (D7/D59): an external process whose Turtle output joins the sheet
(D42). A pack declares one as **data** (`lr:Tool`): how to run it (`lr:command`, a template whose
`'{}'` are arguments) and whether it is **side-effect free** (`lr:pure`). A pure tool's **only** effect
is the triples it writes -- nothing else in the world changes -- so a search may run it
**speculatively** (`Engine.run_tool`) and roll it back like any other delta; an effectful tool (the
default) is **refused** a speculative run -- it would leave a side effect, so it needs a **commit**.
The engine trusts the flag; it does not verify it (a tool is an external process).

The worked case is the `grid` pack's **own** tool, `gen_board.py` (the "compute" grade,
doc/notes/assemble.md §10): declared `lr:Tool ; lr:pure true`, it turns the numbers (m, n, k) into the
board. Run speculatively it reproduces the shipped tic-tac-toe board **and commits nothing**; run
committed (an ordinary pending `lr:ShellCall`, through the tool phase) it writes back and journals --
the flag makes a tool *searchable*, it does **not** make it read-only.

Falsifiers, in `--check`:
  F1 the pack's tool is not read as a declared, pure tool.
  F2 a speculative run computes the board but leaves the sheet and the journal untouched.
  F3 an effectful tool is NOT refused a speculative run (or is executed).
  F4 a pure tool cannot write back when committed (the flag must not make it read-only).
  F5 an argument that could break out of its quoting is accepted.
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project, mint  # noqa: E402
from loopingrules.tools.decl import ToolEffectError  # noqa: E402
from loopingrules.tools.shell import ShellTool  # noqa: E402
from loopingrules.vocab import LR  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
TTT = EXAMPLES / "tic-tac-toe"
GD = Namespace("https://loopingrules.org/grid#")
TT = Namespace("https://example.org/ttt#")

# an **effectful** tool: a command that touches the world. It must never run speculatively -- so the
# fake executor records every command, and the control asserts it was never called.
EFFECTFUL = (
    "@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/> . "
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
    'ex:rm a lr:Tool ; rdfs:label "an effectful tool" ; lr:command "rm -rf \'{}\'" ; lr:pure false .\n')


def _effectful(tmp: Path):
    root = tmp / "effectful"
    root.mkdir(parents=True)
    (root / "model.ttl").write_text(EFFECTFUL, encoding="utf-8")
    (root / "sheet.ttl").write_text("@prefix lr: <https://loopingrules.org/ns#> .\n", encoding="utf-8")
    calls: list = []

    def executor(command: str):
        calls.append(command)
        return 0, "", ""       # a tool that "touches the world"; it must never be called here

    eng = Engine(Project.load(root, persist=False), shell=ShellTool(executor=executor))
    return eng, calls


def run() -> bool:
    ok = True
    ttt = Engine(Project.load(TTT, persist=False))

    print("Part 1 -- the pack's tool, read as data\n")
    tool = next((t for t in ttt.tools if str(t.iri).endswith("genBoard")), None)
    declared = tool is not None and tool.pure and tool.format == LR.Turtle and "'{}'" in tool.command
    print(f"    {tool.label if tool else '-'}  pure {tool.pure if tool else '-'}  "
          f"command {tool.command if tool else '-'}")
    print(f"    -> `grid` declares `gen_board.py` as a **pure** tool (lr:Tool ; lr:pure true) [F1]: "
          f"{declared}\n")
    ok = ok and declared

    print("Part 2 -- a speculative run computes the board and commits nothing [F2]\n")
    args = ["https://example.org/ttt#", "ttt", 3, 3, 3]
    before_sheet, before_journal = set(ttt.sheet), len(ttt.project.journal)
    added = ttt.run_tool(tool, args)
    shipped = set(Graph().parse(TTT / "knowledge.ttl", format="turtle"))
    quiet = set(ttt.sheet) == before_sheet and len(ttt.project.journal) == before_journal
    print(f"    ran the tool: {len(added)} triples, equal to the shipped board: {added == shipped}")
    print(f"    the sheet is unchanged, the journal is unchanged -> nothing committed: {quiet}")
    print(f"    -> a pure tool runs speculatively and is safe to roll back [F2]: {added == shipped and quiet}\n")
    ok = ok and added == shipped and quiet

    print("Part 3 -- an effectful tool is refused, and is never executed [F3]\n")
    with tempfile.TemporaryDirectory() as d:
        eng, calls = _effectful(Path(d))
        eff = next(t for t in eng.tools if not t.pure)
        refused = False
        try:
            eng.run_tool(eff)
        except ToolEffectError as e:
            refused = True
        print(f"    {eff.label}: lr:pure false -> refused a speculative run: {refused}")
        print(f"    the executor was called {len(calls)} time(s) -> the side effect never happened")
        print(f"    -> an effectful tool needs a **commit**, never a speculative run [F3]: "
              f"{refused and not calls}\n")
        ok = ok and refused and not calls

    print("Part 4 -- the flag makes a tool searchable, not read-only: a committed run writes back [F4]\n")
    command = tool.render(args)
    call = mint()
    ttt.approver = lambda _call: True
    ttt.edit(add=[(call, RDF.type, LR.ShellCall), (call, LR.command, Literal(command)),
                  (call, LR.status, LR.Pending), (call, LR.stdoutFormat, LR.Turtle)])
    n0 = len(set(ttt.sheet))
    ttt.tool_phase()
    wrote = set(ttt.sheet) - before_sheet
    print(f"    a pending lr:ShellCall ran in the tool phase: {len(wrote)} triples written to the "
          f"sheet, the journal grew: {len(ttt.project.journal) > before_journal}")
    print(f"    -> a pure tool still writes back when committed (the normal path is unchanged) [F4]: "
          f"{len(wrote) > 0 and len(ttt.project.journal) > before_journal}\n")
    ok = ok and wrote and len(ttt.project.journal) > before_journal

    print("Part 5 -- an argument cannot break out of its quoting [F5]\n")
    bad = False
    try:
        tool.render(["https://x/'; rm -rf / #", "ttt", 3, 3, 3])
    except ValueError:
        bad = True
    print(f"    an argument with a single quote is refused before anything runs: {bad}\n")
    ok = ok and bad

    print("PASS: a tool is declared, pure ones run speculatively and roll back, effectful ones need a"
          if ok else "FAIL: the tool/purity contract did not hold.")
    if ok:
        print("  commit. The engine trusts the `lr:pure` flag; the pack's own gen_board reproduces the")
        print("  shipped board with nothing committed, and still writes back when committed.")
    return ok


def check() -> int:
    print("bench_tool_purity -- a declared tool and its side-effect-free flag (algorithm_tools.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
