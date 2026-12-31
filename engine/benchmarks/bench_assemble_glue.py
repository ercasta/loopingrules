"""bench_assemble_glue -- the assembler's glue: a reading that connects two shapes (doc/notes/assemble.md
§3.3-4, §5).

    engine/.venv/Scripts/python engine/benchmarks/bench_assemble_glue.py --check

The six steps are inventory / land / **glue** / adapt / check / configure (§3). The glue: where a
requirement and its provider are stated in **different shapes**, insert a **reading** -- the **cheapest**
path in the fixed **edit alphabet** (`asm:swap` cost 0/exact, `asm:collapse` lossy, `asm:interpose`
invented), found by a **bounded shortest-path search** over the declared edits, its cost the edit
distance. A reading **past the ask threshold** (`asm:askThreshold`) is the **ask**, never a silent lossy
glue. The vocabulary is one (D61): a `vocab:refines` edge is a swap; an `lr:Translation` tagged `asm:edit`
is a collapse or an interpose.

Two things make it honest (assemble.md §6): the search is **coarse** (it keys on *names*, not on which
node carries a value, so a node can look reachable while the arrangement is wrong), so it is paired
with a **sample check** -- apply the reading to the domain's own graph and see the piece fire. The
search **orders**, the sample **decides**. And the reading is **data**: it names declared pieces; the
assembler writes no new definition.

Falsifiers, in `--check`:
  F1  the alphabet is not data: a kind's cost/fidelity is not read from `asm:Edit`.
  F2  the search does not find a path it should (a fit domain is refused), or finds one it should not
      (an unreachable domain is satisfied).
  F3  a cost is wrong (a swap is not cost 0, a collapse is not cost 1).
  F4  the sample does not reject the arrangement trap (the search is fooled and the sample is not).
  F5  the glue writes a definition, or `lr assemble` does not record the reading it found.
  F6  the search takes the first declared path, not the cheapest (an exact swap loses to a lossy
      collapse declared before it).
  F7  a reading past the ask threshold is applied silently, instead of being asked.
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Namespace, RDF

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules.assemble import assemble_project, edits_of, glue  # noqa: E402
from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402

VOCAB = Namespace("urn:vocab:")
HUB = Namespace("urn:shape:hub:")
AR = Namespace("urn:shape:ar:")
BUY = Namespace("urn:shape:buy:")
CTL = Namespace("urn:shape:ctl:")
TRAP = Namespace("urn:shape:trap:")
EX = Namespace("urn:shape:ex:")
ASM = Namespace("https://loopingrules.org/assembly#")
LR = Namespace("https://loopingrules.org/ns#")

PREFIXES = (
    "@prefix lr:    <https://loopingrules.org/ns#> . "
    "@prefix rdfs:  <http://www.w3.org/2000/01/rdf-schema#> . "
    "@prefix asm:   <https://loopingrules.org/assembly#> . "
    "@prefix vocab: <urn:vocab:> . @prefix hub: <urn:shape:hub:> . "
    "@prefix ar:    <urn:shape:ar:> . @prefix buy: <urn:shape:buy:> . "
    "@prefix ctl:   <urn:shape:ctl:> . @prefix trap: <urn:shape:trap:> . "
    "@prefix ex:    <urn:shape:ex:> .\n")

PACKAGE = ('@prefix lr: <https://loopingrules.org/ns#> . '
           '@prefix dcterms: <http://purl.org/dc/terms/> .\n'
           '<urn:lr:package:probe> a lr:Package ; dcterms:title "probe" .\n')

# the required shape: what the rule (the landed piece) reads
TARGET = {HUB.Thing, HUB.budget, HUB.spend}

# the one vocabulary (D61): the domain's words refine the pack's (swaps)
REFINES = [
    (AR.Design, HUB.Thing), (AR.budget, HUB.budget), (AR.totalCost, HUB.spend),
    (BUY.Request, HUB.Thing), (BUY.budget, HUB.budget),
    (CTL.Thing, HUB.Thing), (CTL.budget, HUB.budget),
    (TRAP.Thing, HUB.Thing), (TRAP.budget, HUB.budget), (TRAP.amount, HUB.spend),
]
CONCEPTS = [AR.Design, AR.budget, AR.totalCost, BUY.Request, BUY.budget, BUY.chosen, BUY.total,
            CTL.Thing, CTL.budget, CTL.amount, TRAP.Thing, TRAP.budget, TRAP.owner, TRAP.amount,
            HUB.Thing, HUB.budget, HUB.spend]

# the collapsed edit: the chosen quote's total is the request's spend (a translation, tagged as data)
COLLAPSE = ('buy:purchaseSpend a lr:Translation ; rdfs:label "the quote total is the spend" ; '
            'asm:edit asm:collapse ; lr:query '
            '"CONSTRUCT { ?r hub:spend ?v } WHERE { ?r buy:chosen ?q . ?q buy:total ?v }" .')

RULE = ('hub:judgeOverBudget a lr:Judge ; rdfs:label "over budget" ;\n'
        '  lr:query "CONSTRUCT { ?t hub:overBudget true } WHERE { '
        '?t a hub:Thing . ?t hub:budget ?b . ?t hub:spend ?s . FILTER(?s > ?b) }" .')

# the alphabet, declared as data (the assembler pack ships it; here it is stated for the probe)
ALPHABET = ('asm:swap a asm:Edit ; asm:cost 0 ; asm:fidelity "exact" . '
            'asm:collapse a asm:Edit ; asm:cost 1 ; asm:fidelity "lossy" . '
            'asm:interpose a asm:Edit ; asm:cost 1 ; asm:fidelity "invented" .')

DOMAINS = [
    ("architect", "ex:a a ar:Design ; ar:budget 100 ; ar:totalCost 130 .",
     "budget and spend on one node -- swaps alone (cost 0)"),
    ("purchase", "ex:r a buy:Request ; buy:budget 100 ; buy:chosen ex:q1 . ex:q1 buy:total 130 .",
     "spend on the chosen quote -- one collapse (cost 1)"),
    ("unreachable", "ex:c a ctl:Thing ; ctl:budget 100 ; ctl:amount 130 .",
     "no declared edit reaches it -- the honest refusal"),
    ("trap", "ex:t a trap:Thing ; trap:budget 100 ; trap:owner ex:o . ex:o trap:amount 130 .",
     "the nodes are reachable, the arrangement is not"),
]


def _model() -> str:
    lines = [PREFIXES]
    lines += [f"<{c}> a vocab:Vocabulary ." for c in CONCEPTS]
    lines += [f"<{sub}> vocab:refines <{sup}> ." for sub, sup in REFINES]
    lines += [ALPHABET, RULE, COLLAPSE, "lr:translations lr:depth 3 ."]
    return "\n".join(lines) + "\n"


def _project(root: Path, sheet: str) -> Project:
    root.mkdir(parents=True, exist_ok=True)
    (root / "package.ttl").write_text(PACKAGE, encoding="utf-8")
    (root / "model.ttl").write_text(_model(), encoding="utf-8")
    (root / "sheet.ttl").write_text(PREFIXES + sheet, encoding="utf-8")
    return Project.load(root, persist=False)


def _concepts(sheet: str) -> set:
    """The vocabulary a domain *uses* -- its types and its predicates (usage, not kind)."""
    g = Graph()
    g.parse(data=PREFIXES + sheet, format="turtle")
    types = {o for _s, _p, o in g.triples((None, RDF.type, None))}
    preds = {p for _s, p, _o in g}
    return (types | preds) - {RDF.type, VOCAB.Vocabulary}


def _short(reading) -> str:
    return str(reading) if reading is not None else "-- (no path)"


def run() -> bool:
    ok = True
    edits = edits_of(Graph().parse(data=_model(), format="turtle"))

    print("Part 1 -- the edit alphabet is data; the closure finds a reading per domain\n")
    kinds = {(str(e.kind), e.cost) for e in edits}
    swaps = {e for e in edits if e.kind == "swap"}
    collapses = [e for e in edits if e.kind == "collapse"]
    print(f"    the alphabet ({len(edits)} edits): {len(swaps)} swaps (cost 0) + "
          f"{len(collapses)} collapse(s) (cost 1)")
    for e in collapses:
        print(f"      {e.kind}: {e.name}  reads {sorted(str(x).rsplit(':', 1)[-1] for x in e.inputs)}"
              f" -> {sorted(str(x).rsplit(':', 1)[-1] for x in e.outputs)}")
    alpha_ok = ("swap", 0) in kinds and ("collapse", 1) in kinds
    print(f"    -> the cost and fidelity are read from `asm:Edit` [F1, F3]: {alpha_ok}\n")
    ok = ok and alpha_ok

    with tempfile.TemporaryDirectory() as d:
        print(f"    {'domain':<12} {'provided':<44} closure (the reading)")
        readings = {}
        for name, sheet, _note in DOMAINS:
            provided = _concepts(sheet)
            readings[name] = glue(TARGET, provided, edits)
            prov = ",".join(sorted(str(c).rsplit(":", 1)[-1] for c in provided))
            print(f"    {name:<12} {prov:<44} {_short(readings[name])}")

        arch, pur = readings["architect"], readings["purchase"]
        unr, trap = readings["unreachable"], readings["trap"]
        print()
        print(f"    architect: cost {arch.cost if arch else '-'} (a swap chain, a role binding)")
        print(f"    purchase:  cost {pur.cost if pur else '-'} (one collapse)")
        closure_ok = (arch is not None and arch.cost == 0 and pur is not None and pur.cost == 1
                      and unr is None)
        print(f"    -> the closure finds the fit and the collapse, refuses the unreachable "
              f"[F2, F3]: {closure_ok}\n")
        ok = ok and closure_ok

        print("    the cheapest reading, not the first declared [F6]\n")
        probe = (PREFIXES + "vocab:sub vocab:refines vocab:sup .\n"
                 'ex:tx a lr:Translation ; rdfs:label "lost" ; asm:edit asm:collapse ; '
                 'lr:query "CONSTRUCT { ?s vocab:sup ?v } WHERE { ?s vocab:sub ?v }" .\n')
        pe = edits_of(Graph().parse(data=probe, format="turtle"))
        costly_first = sorted(pe, key=lambda e: 0 if e.kind == "collapse" else 1)
        cheapest = glue({VOCAB.sup}, {VOCAB.sub}, costly_first)
        first_deciding = [e.kind for e in costly_first]        # what the old (greedy) closure would take
        cheap_ok = cheapest is not None and cheapest.cost == 0 and cheapest.kinds == ("swap",)
        print(f"    a swap (cost 0) and a collapse (cost 1) reach the same name; declared {first_deciding}")
        print(f"    -> the search takes {cheapest.kinds if cheapest else '-'} (cost "
              f"{cheapest.cost if cheapest else '-'}), not the first declared [F6]: {cheap_ok}\n")
        ok = ok and cheap_ok

        print("Part 2 -- the sample check: the closure orders, the sample decides\n")
        results = {}
        for name, sheet, _note in DOMAINS:
            eng = Engine(_project(Path(d) / name, sheet))
            goal = lambda v: any(True for _ in v.triples((None, HUB.overBudget, None)))  # noqa: E731
            results[name] = eng.search(goal, max_depth=4) is not None
            print(f"    {name:<12} closure {_short(readings[name]):<48} engine "
                  f"{'fires' if results[name] else 'stall'}")
        print()
        print("    architect/purchase fire, unreachable stalls -- the reading is confirmed on a sample")
        print(f"    trap: closure {_short(trap)} (fooled -- the nodes are reachable) -> engine "
              f"{'FIRES (wrong!)' if results['trap'] else 'stall (the sample rejects it)'}")
        sample_ok = (results["architect"] and results["purchase"]
                     and not results["unreachable"] and not results["trap"])
        print(f"    -> the sample rejects the arrangement trap the closure cannot see [F4]: "
              f"{sample_ok}\n")
        ok = ok and sample_ok

        print("Part 3 -- the reading is data: `lr assemble` records it, and writes no definition\n")
        app = Path(d) / "app"
        shutil.copytree(Path(d) / "purchase", app)
        (app / "package.ttl").write_text(
            PACKAGE + ("@prefix hub: <urn:shape:hub:> . @prefix buy: <urn:shape:buy:> .\n"
                       "<urn:lr:package:probe> lr:provides buy:Request , buy:budget , buy:chosen , "
                       "buy:total ;\n  lr:requires hub:Thing , hub:budget , hub:spend .\n"),
            encoding="utf-8")
        (app / "assemble.ttl").write_text(
            PREFIXES + "@prefix rl: <https://loopingrules.org/rl#> .\n"
            "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n"
            "ex:lands a rl:Rule ; rl:law rl:Judge ;\n"
            "  rl:when ( [ rl:s rl:v:d ; rl:p rdf:type ; rl:o ex:Desc ] ) ;\n"
            "  rl:then ( [ rl:add [ rl:s rl:v:d ; rl:p ex:lands ; rl:o hub:Thing ] ] ) .\n"
            "ex:myDesc a ex:Desc .\n", encoding="utf-8")
        result = assemble_project(app)
        written = Graph().parse(app / "assembled.ttl", format="turtle")
        depth = written.value(LR.translations, LR.depth)
        no_def = not any(o in (LR.Judge, LR.ActionProposer, LR.Operation)
                         for _s, _p, o in written.triples((None, RDF.type, None)))
        print(f"    the unmet requirement -> reading {[str(r) for r in result.readings]}")
        print(f"    assembled.ttl: `lr:translations lr:depth {depth}` (the fallback the reading needs);"
              f" no definition written {no_def}")
        print(f"    -> the glue is data: it turns on a declared piece, it defines nothing [F5]: "
              f"{bool(result.readings) and depth is not None and no_def}\n")
        ok = ok and bool(result.readings) and depth is not None and no_def

        print("Part 4 -- the ask threshold: a reading past it is asked, not applied [F7]\n")
        ask = Path(d) / "ask"
        shutil.copytree(Path(d) / "purchase", ask)
        (ask / "package.ttl").write_text(
            PACKAGE + "<urn:lr:package:probe> lr:provides <urn:vocab:start> ; "
                      "lr:requires <urn:vocab:end> .\n",
            encoding="utf-8")
        (ask / "model.ttl").write_text(
            PREFIXES + 'ex:t1 a lr:Translation ; rdfs:label "start -> mid" ; asm:edit asm:collapse ; '
            'lr:query "CONSTRUCT { ?s vocab:mid ?v } WHERE { ?s vocab:start ?v }" .\n'
            'ex:t2 a lr:Translation ; rdfs:label "mid -> end" ; asm:edit asm:collapse ; '
            'lr:query "CONSTRUCT { ?s vocab:end ?v } WHERE { ?s vocab:mid ?v }" .\n', encoding="utf-8")
        (ask / "assemble.ttl").write_text(
            PREFIXES + "@prefix rl: <https://loopingrules.org/rl#> .\n"
            "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n"
            "ex:lands a rl:Rule ; rl:law rl:Judge ;\n"
            "  rl:when ( [ rl:s rl:v:x ; rl:p rdf:type ; rl:o ex:Desc ] ) ;\n"
            "  rl:then ( [ rl:add [ rl:s rl:v:x ; rl:p ex:lands ; rl:o ex:Piece ] ] ) .\n"
            "ex:myDesc a ex:Desc .\n", encoding="utf-8")
        asked = assemble_project(ask)
        (ask / "model.ttl").write_text(
            (ask / "model.ttl").read_text(encoding="utf-8") + "asm:glue asm:askThreshold 2 .\n",
            encoding="utf-8")
        raised = assemble_project(ask)
        ask_ok = (not asked.readings and asked.glue_ask is not None and asked.glue_ask.cost == 2
                  and len(raised.readings) == 1 and raised.readings[0].cost == 2
                  and raised.glue_ask is None)
        print(f"    two collapses cost 2; the threshold 1 asks: reading {[str(r) for r in asked.readings]}"
              f", ask {asked.glue_ask}")
        print(f"    raise `asm:askThreshold` to 2 and it applies: cost "
              f"{raised.readings[0].cost if raised.readings else '-'}")
        print(f"    -> a reading past the ask threshold is asked, never a silent lossy glue [F7]: "
              f"{ask_ok}\n")
        ok = ok and ask_ok

    print("PASS: the assembler's glue -- the cheapest reading over the fixed edit alphabet, asked when"
          if ok else "FAIL: the glue did not hold.")
    if ok:
        print("  past the ask threshold, and confirmed by a sample. The search orders (cheap, coarse),")
        print("  the sample decides (the arrangement trap is refused), and the reading is *data*: a path")
        print("  of declared pieces, never a synthesized composite and never a new definition.")
    return ok


def check() -> int:
    print("bench_assemble_glue -- the assembler's glue (doc/notes/assemble.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
