"""bench_migrate_folders -- migrate folder-scan + big-folders to action proposers.

    engine/.venv/Scripts/python engine/benchmarks/bench_migrate_folders.py --check

The second migration (doc/notes/domino.md, order-of-work step 3). Unlike `call-protocol`, here the
controller is **not** redundant: folder-scan offers two counting strategies, its own controllers
prefer one call per file, and the `big-folders` pack switches to a batch call when a folder is big.
So nothing is deleted -- the question is what the controller provided that the new mechanism must be
told explicitly. It finds three things:

  1. **a judge for an aggregate** -- a consideration is a D23 pattern (no COUNT), so the pack's "a
     folder has more than N files" test must be lifted to a *judge* (`ex:isBig`, the pack's
     successor: the pack no longer scores, it *signals*);
  2. **a floor below zero** -- D34 is a pure ranking (it takes the best score, negative or not), so
     the Normal bucket's threshold must sit below the ranking's minimum (`lr:Normal lr:threshold -1`)
     rather than at zero;
  3. **two levels collapse to one sum** -- the operation score (D34) and the within-operation score
     (D36) are added into one consideration total.

Falsifier, in ``--check``: the migrated model does not load or run; the run differs from the
original; the pack no longer steers (the run without the judge does not fall back to per-file, or the
run with it does not batch); or the negative floor is not needed (a floor at 0 does not stall).
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from rdflib import RDF, Namespace

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
EXAMPLES = ENGINE.parent / "examples"
sys.path.insert(0, str(ENGINE))

from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402
from loopingrules.tools.shell import ShellTool  # noqa: E402

EXAMPLE = EXAMPLES / "folder-scan"
PACK = EXAMPLES / "big-folders"
EX = Namespace("https://example.org/folderscan#")

PFX = ("@prefix lr:   <https://loopingrules.org/ns#> .\n"
       "@prefix ex:   <https://example.org/folderscan#> .\n"
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
       "@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .\n\n")

# --- the migrated model: each operation becomes an action proposer --------------------------------
# The hard consideration is the anchor, and its weight is the operation's base score (the base
# controllers' contribution, read off model.ttl's templates exactly as before). The pack's score
# becomes a consideration the proposer reads from the pack's judge.
#
# The floor: D34 ranks and takes the best *regardless of sign* (scanFolder and countLines score -1
# and still run when nothing better applies). A consideration score is squeezed to (-1, 1); so the
# Normal bucket's threshold must sit below the ranking's minimum -- here -1 means "no floor at all",
# and the run stops only when nothing applies, exactly as D34 does. (Part 4 shows a floor at 0
# stalls the run: the floor is load-bearing.)
MIGRATED_MODEL = PFX + '''
lr:Normal lr:threshold FLOOR .

ex:scanFolder a lr:ActionProposer ; rdfs:label "scan folder" ;
  lr:combine lr:Sum ;
  lr:consideration [ lr:pattern """ ?folder a ex:Folder ; ex:path ?path .
                                FILTER NOT EXISTS { ?folder ex:scanned true }
                                BIND(CONCAT("ls -1p '", ?path, "'") AS ?cmd) """
                     ; lr:weight -1 ; lr:hard true ] ;
  lr:insert """ ?folder ex:scanned true .
    _:call a lr:ShellCall ; lr:command ?cmd ; lr:status lr:Pending ; ex:scanOf ?folder . """ .

ex:registerFile a lr:ActionProposer ; rdfs:label "register file" ;
  lr:combine lr:Sum ;
  lr:consideration [ lr:pattern """ ?call ex:scanOf ?folder ; lr:status lr:Done ; lr:stdoutLine ?line .
                                ?line lr:text ?name .
                                FILTER(!STRENDS(?name, "/"))
                                FILTER NOT EXISTS { ?other ex:inFolder ?folder ; ex:name ?name }
                                BIND(IRI(CONCAT(STR(?folder), "_", ENCODE_FOR_URI(?name))) AS ?file) """
                     ; lr:weight 0 ; lr:hard true ] ;
  lr:insert "?file a ex:File ; ex:name ?name ; ex:inFolder ?folder ." .

ex:classifyFile a lr:ActionProposer ; rdfs:label "classify file" ;
  lr:combine lr:Sum ;
  lr:consideration [ lr:pattern """ ?file a ex:File ; ex:name ?name .
                                FILTER(CONTAINS(?name, "."))
                                FILTER NOT EXISTS { ?file ex:extension ?any }
                                BIND(LCASE(REPLACE(?name, "^.*[.]", "")) AS ?ext) """
                     ; lr:weight 1 ; lr:hard true ] ;
  lr:insert "?file ex:extension ?ext ." .

ex:countLines a lr:ActionProposer ; rdfs:label "count lines" ;
  lr:combine lr:Sum ;
  lr:consideration [ lr:pattern """ ?file ex:extension "txt" ; ex:name ?name ; ex:inFolder ?folder .
                                ?folder ex:path ?path .
                                FILTER NOT EXISTS { ?file ex:lineCount ?n }
                                FILTER NOT EXISTS { ?c ex:countOf ?file }
                                FILTER NOT EXISTS { ?b ex:batchOf ?folder }
                                BIND(CONCAT("wc -l < '", ?path, "/", ?name, "'") AS ?cmd) """
                     ; lr:weight -1 ; lr:hard true ] ;
  lr:insert "_:call a lr:ShellCall ; lr:command ?cmd ; lr:status lr:Pending ; ex:countOf ?file ." .

ex:recordCount a lr:ActionProposer ; rdfs:label "record line count" ;
  lr:combine lr:Sum ;
  lr:consideration [ lr:pattern """ ?call ex:countOf ?file ; lr:status lr:Done ; lr:stdoutLine ?line .
                                ?line lr:index 0 ; lr:text ?text .
                                FILTER NOT EXISTS { ?file ex:lineCount ?n }
                                BIND(xsd:integer(REPLACE(?text, "[^0-9]", "")) AS ?count) """
                     ; lr:weight 1 ; lr:hard true ] ;
  lr:insert "?file ex:lineCount ?count ." .

# The base controllers prefer per-file counts (-1 - 2 = -3); the pack's signal adds +6 (its +5
# operation score and its +1 within-operation score, collapsed into one sum, domino.md).
ex:countLinesBatch a lr:ActionProposer ; rdfs:label "count lines (batch)" ;
  lr:combine lr:Sum ;
  lr:consideration [ lr:pattern """ ?folder ex:path ?path ; ex:scanned true .
                                FILTER EXISTS {
                                  ?f ex:inFolder ?folder ; ex:extension "txt" .
                                  FILTER NOT EXISTS { ?f ex:lineCount ?n }
                                  FILTER NOT EXISTS { ?c ex:countOf ?f } }
                                FILTER NOT EXISTS { ?b ex:batchOf ?folder }
                                BIND(CONCAT("wc -l '", ?path, "'/*.txt") AS ?cmd) """
                     ; lr:weight -3 ; lr:hard true ] ;
  lr:consideration [ lr:pattern "?folder ex:isBig true" ; lr:weight 6 ] ;
  lr:insert "_:call a lr:ShellCall ; lr:command ?cmd ; lr:status lr:Pending ; ex:batchOf ?folder ." .

ex:recordBatchCount a lr:ActionProposer ; rdfs:label "record batch count" ;
  lr:combine lr:Sum ;
  lr:consideration [ lr:pattern """ ?call ex:batchOf ?folder ; lr:status lr:Done ; lr:stdoutLine ?line .
                                ?line lr:text ?text .
                                FILTER(!STRENDS(?text, " total"))
                                BIND(REPLACE(?text, "^.*/", "") AS ?name)
                                ?file ex:inFolder ?folder ; ex:name ?name .
                                FILTER NOT EXISTS { ?file ex:lineCount ?n }
                                BIND(xsd:integer(REPLACE(?text, "^ *([0-9]+) .*$", "$1")) AS ?count) """
                     ; lr:weight 1 ; lr:hard true ] ;
  lr:insert "?file ex:lineCount ?count ." .
'''

# --- the pack's successor: a judge, not a controller --------------------------------------------
# The pack no longer scores the shared proposer (rescorers are gone); it *signals*. The base
# countLinesBatch proposer reads `ex:isBig`; without this layer the fact never appears, so per-file
# counting wins. The aggregate lives here because a consideration cannot COUNT (domino.md).
MIGRATED_PACK = PFX + '''
ex:bigFolder a lr:Judge ; rdfs:label "big folders" ;
  lr:query """
    CONSTRUCT { ?folder ex:isBig true }
    WHERE {
      ?folder ex:scanned true .
      OPTIONAL { ?s ex:batchThreshold ?t }
      BIND(COALESCE(?t, 4) AS ?threshold)
      { SELECT ?folder (COUNT(?f) AS ?files) WHERE { ?f ex:inFolder ?folder } GROUP BY ?folder }
      FILTER(?files > ?threshold)
    }
  """ .
'''


def stub_shell() -> ShellTool:
    """The folder-scan pipeline with canned output: 5 files (3 of them .txt), big enough (5 > 4)
    that the pack batches. The command text separates the three calls."""
    listing = "a.txt\nb.txt\nc.txt\nd.md\ne.log\n"
    counts = {"a.txt": 3, "b.txt": 2, "c.txt": 5}

    def run(cmd: str) -> tuple[int, str, str]:
        if cmd.startswith("ls -1p"):
            return 0, listing, ""
        if cmd.startswith("wc -l < "):                 # one call per file:  wc -l < 'folder/name'
            name = cmd.split("/")[-1].rstrip("'")
            return 0, f"{counts.get(name, 0)}\n", ""
        if cmd.startswith("wc -l '"):                   # the batch:  wc -l 'folder'/*.txt
            lines = [f"{counts[n]:>3} data/{n}" for n in ("a.txt", "b.txt", "c.txt")]
            total = sum(counts.values())
            return 0, "\n".join(lines + [f"{total:>3} total"]) + "\n", ""
        raise AssertionError(f"unexpected command {cmd!r}")

    return ShellTool(executor=run)


def project(tmp: Path, *, migrated: bool, pack: bool, floor: float = -1) -> Project:
    proj = Path(tempfile.mkdtemp(dir=tmp)) / "folder-scan"
    shutil.copytree(EXAMPLE, proj, ignore=shutil.ignore_patterns(".lr"))
    (proj / "sheet.ttl").write_text(
        '@prefix ex: <https://example.org/folderscan#> .\n\n'
        'ex:target a ex:Folder ; ex:path "data" .\n')
    if migrated:
        (proj / "model.ttl").write_text(MIGRATED_MODEL.replace("FLOOR", str(floor)))
        (proj / "controllers.ttl").write_text("# migrated: the controllers are the proposers' considerations\n")
    if pack:
        shutil.copytree(PACK, proj / "layers" / "big-folders", ignore=shutil.ignore_patterns(".lr"))
        if migrated:
            (proj / "layers" / "big-folders" / "controllers.ttl").write_text(MIGRATED_PACK)
    return Project.load(proj)


def run_scenario(proj: Project) -> dict:
    eng = Engine(proj, shell=stub_shell(), approver=lambda call: True)
    names = []
    for _ in range(80):
        result = eng.step()
        names.append(result.application.operation.name if result.application else result.status)
        if result.status != "applied":
            break
    eng.refresh()
    g = eng.sheet
    counts = sorted((str(g.value(f, EX.name)), str(g.value(f, EX.lineCount)))
                    for f in g.subjects(RDF.type, EX.File))
    return {"trace": names, "counts": counts}


def _show(tag: str, r: dict) -> None:
    print(f"    {tag:12} {' -> '.join(str(x) for x in r['trace'])}")
    print(f"                 {r['counts']}")


def run() -> bool:
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)

        print("Part 1 -- the original: D34 + controllers (folder-scan, and with the big-folders pack)\n")
        old = run_scenario(project(tmp, migrated=False, pack=True))
        _show("original", old)
        base = run_scenario(project(tmp, migrated=False, pack=False))
        _show("no pack", base)
        print("    -> with the pack it batches; without it, one call per file\n")

        print("Part 2 -- the migrated: the same decisions as action proposers\n")
        new = run_scenario(project(tmp, migrated=True, pack=True))
        _show("migrated", new)
        new_base = run_scenario(project(tmp, migrated=True, pack=False))
        _show("no judge", new_base)
        print(f"    -> the packed run is unchanged: {new == old}")
        print(f"    -> the unpacked run is unchanged: {new_base == base}\n")

        print("Part 3 -- the finding: what the controller provided that the new mechanism needs\n")
        batches = "count lines (batch)" in old["trace"]
        per_file = "count lines" in base["trace"]
        print("    1. a judge for an aggregate -- a consideration is a D23 pattern (no COUNT), so the")
        print("       pack's \"more than N files\" test became the judge ex:isBig (the pack's")
        print("       successor: it signals, it does not score)")
        print("    2. a floor below zero -- D34 is a pure ranking; the Normal bucket's threshold sits")
        print("       below the ranking's minimum (lr:Normal lr:threshold -1), not at zero")
        print("    3. two levels collapse to one sum -- the operation score (D34) and the")
        print("       within-operation score (D36) add into one consideration total\n")
        print(f"    the pack still steers: with the judge it batches ({batches}), without it per-file ({per_file})\n")

        print("Part 4 -- the floor is load-bearing: put it at 0 and the run stalls\n")
        stalled = run_scenario(project(tmp, migrated=True, pack=True, floor=0))
        _show("floor 0", stalled)
        stalled_ok = stalled["trace"] == ["done"]
        print(f"    -> with a zero floor nothing fires at all: {stalled_ok}\n")

        ok = (new == old and new_base == base and batches and per_file
              and old["counts"] == new["counts"] and stalled_ok)
        print("PASS: folder-scan + big-folders migrates to action proposers, run unchanged, and the pack"
              "\n  steers by a judge. Nothing is deleted: here the controller is not redundant -- the"
              "\n  migration names what the old mechanism provided (a judge, a floor, one sum)."
              if ok else "FAIL: the migration does not preserve the run, or the pack no longer steers.")
        return ok


def check() -> int:
    print("bench_migrate_folders -- migrate folder-scan + big-folders; the run must be unchanged (domino.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
