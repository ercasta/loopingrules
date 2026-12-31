"""bench_assemble_adapt -- the assembler's adapt: where a reading should live (doc/notes/assemble.md
§3.4, §5).

    engine/.venv/Scripts/python engine/benchmarks/bench_assemble_adapt.py --check

The fourth of the six steps (inventory / land / glue / adapt / check / configure). The glue finds a
**reading** -- a path of declared pieces -- and by default it is **local**: the *requiring* pack names the
coordinate it needs, so the projection lives with the side that may name the other
([`interpretations.md`](../../doc/notes/interpretations.md) §2). The reading must be **lifted** to a
shared **readings pack** only when the trigger fires (a rule, not a feeling): the two sides are
**siblings** (neither requires the other, so neither may name the other), or a **second consumer** needs
the same projection (the rent rule). An installed readings pack *is* the home; failing one, the honest
outcome is the **ask** -- never a guessed pack.

It is **data**: the decision reads the packs' signatures and writes nothing; the reading it lifts to is a
declared piece. Read it with [`assemble.md`](../../doc/notes/assemble.md) §3.4/§5 and
[`shape_surface.md`](../../doc/notes/shape_surface.md) §5 ("an adapter is a shape").

Falsifiers, in `--check`:
  F1  a local reading is lifted (the trigger is too eager).
  F2  a sibling or a second-consumer case is *not* lifted (the trigger does not bite).
  F3  a missing readings pack is guessed instead of asked.
  F4  a pack that does not `lr:provide` the coordinate is accepted as the home (a dead name).
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Namespace, RDF

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules.assemble import adapt, assemble_project, consumers, readings_pack  # noqa: E402

LR = Namespace("https://loopingrules.org/ns#")
D = Namespace("urn:d:")
DCT = Namespace("http://purl.org/dc/terms/")

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix d: <urn:d:> . '
       '@prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix asm: <https://loopingrules.org/assembly#> . '
       '@prefix vocab: <urn:vocab:> . '
       '@prefix dcterms: <http://purl.org/dc/terms/> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n')

# the reading the glue would find: a collapse from {d:a, d:b} to d:out
INPUTS = {D.a, D.b}
TARGET = D.out

# the four signature shapes around one coordinate (`d:out`), and the provider of its inputs (`d:buy`)
LOCAL = PFX + (
    'd:app a lr:Package ; dcterms:title "app" ; lr:requires d:out , d:a .\n'
    'd:buy a lr:Package ; dcterms:title "buy" ; lr:provides d:a , d:b .\n')
SECOND = PFX + (
    'd:app1 a lr:Package ; dcterms:title "app1" ; lr:requires d:out , d:a .\n'
    'd:app2 a lr:Package ; dcterms:title "app2" ; lr:requires d:out .\n'
    'd:buy a lr:Package ; dcterms:title "buy" ; lr:provides d:a , d:b .\n')
SIBLINGS = PFX + (
    'd:app a lr:Package ; dcterms:title "app" ; lr:requires d:out .\n'
    'd:buy a lr:Package ; dcterms:title "buy" ; lr:provides d:a , d:b .\n')
LIFTED = LOCAL + 'd:hub a lr:Package ; dcterms:title "hub" ; lr:library true ; lr:provides d:out .\n'
# the trap: a pack that carries the coordinate but does not *provide* it -- not a home (the rent rule)
DEAD = LOCAL + 'd:dead a lr:Package ; dcterms:title "dead" ; lr:library true .\n'


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


def _decision(ttl: str):
    return adapt(_graph(ttl), TARGET, INPUTS)


def run() -> bool:
    ok = True

    print("Part 1 -- the home is data: the consumers, and a readings pack\n")
    print(f"    consumers of d:out in LOCAL:    "
          f"{[str(p).rsplit(':', 1)[-1] for p in consumers(_graph(LOCAL), TARGET)]}")
    print(f"    consumers of d:out in SECOND:   "
          f"{sorted(str(p).rsplit(':', 1)[-1] for p in consumers(_graph(SECOND), TARGET))}")
    print(f"    a readings pack for d:out in LIFTED: "
          f"{str(readings_pack(_graph(LIFTED), TARGET)).rsplit(':', 1)[-1]}")
    data_ok = (len(consumers(_graph(SECOND), TARGET)) == 2
               and readings_pack(_graph(LIFTED), TARGET) == D.hub)
    print(f"    -> the decision reads the signature, writes nothing [F1]: {data_ok}\n")
    ok = ok and data_ok

    print("Part 2 -- local, siblings, a second consumer, and the lift\n")
    local, second, siblings, lifted = _decision(LOCAL), _decision(SECOND), _decision(SIBLINGS), \
        _decision(LIFTED)
    print(f"    {'case':<10} {'kind':<8} why")
    for label, a in (("local", local), ("second", second), ("siblings", siblings), ("lifted", lifted)):
        print(f"    {label:<10} {a.kind:<8} {a.why}")
    print()
    print("    local    -- one consumer, and it names the pack holding the material: the requiring")
    print("                pack hosts the reading (no adapter)")
    print("    siblings -- neither side requires the other: it must be lifted (the ask, no pack)")
    print("    second   -- a second consumer needs the projection: lifted too (the rent rule)")
    print("    lifted   -- a shared readings pack provides the coordinate: that is the home")
    decisions_ok = (local.kind == "local" and second.kind == "ask" and siblings.kind == "ask"
                    and lifted.kind == "lifted" and lifted.home == D.hub)
    print(f"    -> the triggers bite only where they should [F2, F3]: {decisions_ok}\n")
    ok = ok and decisions_ok

    print("Part 3 -- a pack that carries but does not provide the coordinate is not a home\n")
    dead = readings_pack(_graph(DEAD), TARGET)
    print(f"    a library pack with no `lr:provides d:out`: readings_pack -> {dead} [F4]")
    print(f"    -> a reading pack nobody requires is the description-length trap: refused "
          f"[F4]: {dead is None}\n")
    ok = ok and dead is None

    print("Part 4 -- the fold: `lr assemble` reports the decision, and writes no definition\n")
    with tempfile.TemporaryDirectory() as d:
        root = Path(d) / "app"
        root.mkdir()
        (root / "package.ttl").write_text(
            PFX + 'd:app a lr:Package ; dcterms:title "app" ; lr:provides d:a , d:b ; '
                  "lr:requires d:out .\n", encoding="utf-8")
        (root / "model.ttl").write_text(
            PFX + 'd:tx a lr:Translation ; asm:edit asm:collapse ; '
                  'lr:query "CONSTRUCT { ?r d:out ?v } WHERE { ?r d:a ?q . ?q d:b ?v }" .\n',
            encoding="utf-8")
        (root / "sheet.ttl").write_text(PFX, encoding="utf-8")
        (root / "assemble.ttl").write_text(
            PFX + "d:lands a rl:Rule ; rl:law rl:Judge ;\n"
                  "  rl:when ( [ rl:s rl:v:d ; rl:p rdf:type ; rl:o d:Desc ] ) ;\n"
                  "  rl:then ( [ rl:add [ rl:s rl:v:d ; rl:p d:lands ; rl:o d:Piece ] ] ) .\n"
                  "d:myDesc a d:Desc .\n", encoding="utf-8")
        result = assemble_project(root)
        written = _graph((root / "assembled.ttl").read_text(encoding="utf-8"))
        no_def = not any(o in (LR.Judge, LR.ActionProposer, LR.Operation)
                         for _s, _p, o in written.triples((None, RDF.type, None)))
        print(f"    the reading reaches d:out -> adapter {[(str(a.kind), str(a.why)) for a in result.adapters]}")
        print(f"    assembled.ttl defines nothing for it: {no_def}")
        print(f"    -> adapt is a decision over data, not a written definition [F1]: "
              f"{[a.kind for a in result.adapters] == ['local'] and no_def}\n")
        ok = ok and [a.kind for a in result.adapters] == ["local"] and no_def

    print("PASS: the assembler's adapt -- a reading stays local, or is lifted to a shared readings pack"
          if ok else "FAIL: the adapt step did not hold.")
    if ok:
        print("  (siblings, or a second consumer), or asks when none is installed -- never a guessed")
        print("  pack. The decision is data, and the adapter is a *lift* (a coordinate both sides name),")
        print("  never a bridge in code.")
    return ok


def check() -> int:
    print("bench_assemble_adapt -- the assembler's adapt (doc/notes/assemble.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
