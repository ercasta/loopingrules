"""bench_translation_compile -- compiling translation *pipelines* into direct macros (D60).

    engine/.venv/Scripts/python engine/benchmarks/bench_translation_compile.py --check

doc/notes/translations.md §9, D60. Author a few translation **passes** that compose (M+N, by hand);
the engine then compiles their **compositions** into direct translations (the flat table) and a
stalled tick *looks up* one instead of searching a chain. The compile is
`engine/loopingrules/compile.py` (off unless the model asks with `lr:translations lr:macros true`).

The one thing that makes it safe: **the path stays the definition**. Each macro is verified against its
expanded chain on a sample (a *differential* test); a macro that does not hold is dropped. So the probe
also runs a **mangled** macro as a control -- if the test cannot catch it, the test is vacuous.

This probe drives the **engine's own** compiler (it used to re-implement a toy in the bench).
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from rdflib import Literal, Namespace, RDF, URIRef, Variable

from loopingrules import compile as C
from loopingrules.engine import Engine
from loopingrules.project import Project

EX = Namespace("urn:ex:")
PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <urn:ex:> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")
PACKAGE = ('@prefix lr: <https://loopingrules.org/ns#> . '
           '@prefix dcterms: <http://purl.org/dc/terms/> . '
           '<urn:lr:package:p> a lr:Package ; dcterms:title "p" ; lr:version "0.1.0" .')

# The authored passes: two exact chains, an authored *direct* edge that beats a chain, and a chain whose
# intermediate (`isStaff`) is a target in its own right (so a macro is emitted for it too).
PASSES = """
ex:personAgent a lr:Translation ; rdfs:label "person is agent" ;
  lr:query "CONSTRUCT { ?x ex:isAgent true } WHERE { ?x a ex:Person }" .
ex:agentNode a lr:Translation ; rdfs:label "agent is node" ;
  lr:query "CONSTRUCT { ?x ex:counts true } WHERE { ?x ex:isAgent true }" .
ex:nodeThing a lr:Translation ; rdfs:label "node is thing" ;
  lr:query "CONSTRUCT { ?x ex:isNode true } WHERE { ?x ex:counts true }" .
ex:personCounts a lr:Translation ; rdfs:label "person is counts (direct)" ;
  lr:query "CONSTRUCT { ?x ex:counts true } WHERE { ?x a ex:Person }" .
ex:workerRole a lr:Translation ; rdfs:label "worker has role" ;
  lr:query "CONSTRUCT { ?x ex:hasRole ex:Staff } WHERE { ?x a ex:Worker }" .
ex:roleStaff a lr:Translation ; rdfs:label "role is staff" ;
  lr:query "CONSTRUCT { ?x ex:isStaff true } WHERE { ?x ex:hasRole ex:Staff }" .
ex:staffBadge a lr:Translation ; rdfs:label "staff has badge" ;
  lr:query "CONSTRUCT { ?x ex:hasBadge true } WHERE { ?x ex:isStaff true }" .
"""

DECLARE = "lr:translations lr:depth 3 ; lr:macros true ."
SHEET = PFX + "ex:a a ex:Person . ex:w a ex:Worker ."
SPARQL_PFX = "PREFIX ex: <urn:ex:> PREFIX lr: <https://loopingrules.org/ns#>\n"


def _engine(root: Path, declare: str) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    (root / "package.ttl").write_text(PACKAGE, encoding="utf-8")
    (root / "model.ttl").write_text(PFX + PASSES + declare, encoding="utf-8")
    (root / "sheet.ttl").write_text(SHEET, encoding="utf-8")
    return Engine(Project.load(root, persist=False))


def _shape(macro) -> tuple:
    return ({t[1] for t in macro.bodies}, {t[1] for t in macro.heads})


def _short(terms) -> str:
    return ", ".join(str(t).rsplit(":", 1)[-1] for t in terms) or "--"


def run() -> bool:
    print("The engine compiles translation pipelines into direct macros (D60).\n")
    with tempfile.TemporaryDirectory() as d:
        eng = _engine(Path(d) / "on", DECLARE)
        off = _engine(Path(d) / "off", "lr:translations lr:depth 3 .")

    print("Part 1 -- the authored passes (the M+N, composed by search at runtime)\n")
    for t in eng.translations:
        print(f"    {t.name}")

    print("\nPart 2 -- the compiled macros (chains up to 3, cheapest per shape-pair)\n")
    for m in eng.macros:
        bodies, heads = _shape(m)
        print(f"    {m.name:<46} reads {_short(bodies):<26} writes {_short(heads)}")
    print(f"    -> {len(eng.translations)} authored passes compiled into {len(eng.macros)} macros")

    print("\nPart 3 -- the differential test: every macro agrees with its chain (the path is the truth)\n")
    sound = all(C.verify(m, SPARQL_PFX) for m in eng.macros)
    print(f"    every macro verified against its expansion on a sample: {sound}; "
          f"dropped: {eng.macro_dropped or 'none'}")

    print("\nPart 4 -- the checks: the direct edge wins, and off is off\n")
    shapes = [_shape(m) for m in eng.macros]
    direct = ({RDF.type}, {EX.counts}) in shapes
    print(f"    the authored 'person is counts' beats 'person is agent then agent is node' (no macro "
          f"for that pair): {not direct}")
    intermediate = ({RDF.type}, {EX.isStaff}) in shapes
    print(f"    an intermediate is a target too -- a macro reads only `worker`, writes `isStaff`: "
          f"{intermediate}")
    print(f"    off by default (no `lr:macros true`): {off.macros == []}")

    print("\nPart 5 -- the control: a mangled macro must FAIL the same test\n")
    rules = {t.name: t for t in eng.translations}
    head = ((Variable("x"), EX.hasBadge, Literal(True)),)
    body = ((Variable("x"), RDF.type, EX.Person),)
    bad = C.Macro(URIRef("urn:lr:macro:bad"), "mangled", head, body, C._render(head, body), 2,
                  chain=(rules["person is agent"], rules["agent is node"], rules["node is thing"]))
    caught = not C.verify(bad, SPARQL_PFX)
    print(f"    mangled (Person ==> hasBadge): "
          f"{'caught' if caught else 'NOT caught -- the test is vacuous'}")

    ok = bool(eng.macros) and sound and not direct and intermediate and off.macros == [] and caught
    print("\nPASS: the engine compiles the passes' compositions into direct macros that each derive what"
          if ok else "\nFAIL: a compiled macro disagrees with its chain, or a control was not caught.")
    print("  their chain derives; an authored direct edge beats a longer chain; the table is off unless")
    print("  asked for; and a mangled macro is caught -- the path stays the definition, the table a cache.")
    return ok


def check() -> int:
    print("bench_translation_compile -- compiling translation pipelines into direct macros (D60)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
