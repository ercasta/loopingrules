"""bench_judge -- the judge as a separate artifact, and the readers over its delta.

    engine/.venv/Scripts/python engine/benchmarks/bench_judge.py --check

`reuse.md` §3 (a judge measures a waist against a target and writes a **delta**; a controller
acts on deltas), §4 (a delta is *structured* -- the witness of the gap, usually exactly the
action's parameters), §5 (the reuse ledger). The handoff's first steps (1)-(3): split the
comparison into a **judge** that *writes* the delta and **readers** that *read* it.

On the **real** substrate (`bench_effects_accrual`): real `loans.py` via `pyast`, the real
definition in `knowledge.ttl`. Today the readers **embed** their judge -- `bench_frame_growth.py`'s
ACTBACK fix op *re-derives the comparison inside the controller*
(`?f effx:effect ?e . ?def effx:effect ?e2 . FILTER(?e != ?e2)`). The split writes the comparison
**once**, as a structured delta (`effx:on` / `effx:target` / `effx:got`), which every reader reads.

Parts:
  1. the judge: a derivation (not an operation) that writes the delta;
  2. the readers: a report and two fixes, reading the delta -- with no comparison in them;
  3. the delta is the action's parameters (target from the spec, got from the code) -- it fixes;
  4. the ledger: grow a *judge* (a coordinate) -- a *bundle* reader is unchanged, an
     *enumerating* reader must be edited (the `m x n` embedding vs `m + n`);
  5. a goal is a bundle of judges (conforms iff the bundle is empty);
  6. a controller *over the deltas* (step 2): it reads the bundle and scores a fix that
     addresses an open delta -- so it composes with a new judge untouched;
  7. the ledger for the controller (the same reading, on the scoring side);
  8. derivations over derivations (the stack, "hidden layers", D38): a layer over a layer.

Falsifier, in `--check`: the judge is not a derivation; the delta is not structured (no
on/target/got); a reader still contains the comparison; the delta's target/got are not the
fix's parameters; the bundle reader grows with the coordinate set; the controller does not
navigate by the delta or does not compose; a cycle of derivations is not refused.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Namespace, RDF, URIRef

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

import bench_effects_accrual as ea  # noqa: E402
import bench_frame_growth as fg  # noqa: E402  (the real embedded fix: ACTBACK)
from loopingrules.derivations import load_derivations, order  # noqa: E402
from loopingrules.vocab import LR  # noqa: E402

EFFX = ea.EFFX
PY = Namespace("https://loopingrules.org/py#")

HEADER = '''@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix lr:   <https://loopingrules.org/ns#> .
@prefix effx: <https://example.org/effx#> .
@prefix py:   <https://loopingrules.org/py#> .
@prefix math: <https://loopingrules.org/math#> .
@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .
'''

# --- the judge: one derivation per coordinate, writing the *delta* ---------------------------
# A judge is a *derivation* (D38): a pure function of the state, so it never has to be applied,
# and it is not an operation a controller could confuse with a move. It writes a *structured*
# delta: which coordinate (`on`), the target (the spec's value) and the got (the code's value) --
# the witness of the gap, and exactly the fix's parameters.
JUDGE = HEADER + '''
effx:judgeBasis a lr:Derivation ; rdfs:label "judge: the day-count" ;
  lr:query """CONSTRUCT { ?f effx:delta ?d .
                         ?d effx:on effx:basis ; effx:target ?t ; effx:got ?g . }
             WHERE { ?def a math:Definition ; effx:basis ?t .
                     ?b a py:Body ; py:function ?f ; py:statement ?r .
                     ?r a py:Return ; py:value ?v . ?v effx:basis ?g .
                     FILTER(?t != ?g)
                     BIND(IRI(CONCAT(STR(?f), "-basis")) AS ?d) }""" .

effx:judgeRounding a lr:Derivation ; rdfs:label "judge: the rounding" ;
  lr:query """CONSTRUCT { ?f effx:delta ?d .
                         ?d effx:on effx:rounding ; effx:target "exact" ; effx:got "rounded" . }
             WHERE { ?def a math:Definition . FILTER NOT EXISTS { ?def effx:rounding ?any }
                     ?b a py:Body ; py:function ?f ; py:statement ?r .
                     ?r a py:Return ; py:value ?v . ?v effx:rounded true .
                     BIND(IRI(CONCAT(STR(?f), "-rounding")) AS ?d) }""" .
'''

# --- the readers: read the delta, never re-compare -------------------------------------------
READERS_DELTA = HEADER + '''
# A report, written *once*, over the *bundle* of deltas -- it names the coordinate each delta
# is on, so a new judge (a new coordinate) needs no change here.
effx:reportDelta a lr:Operation ; rdfs:label "report: from the delta bundle" ;
  lr:params "f" ;
  lr:where """ ?f effx:delta ?d . ?d effx:on ?coord .
                FILTER NOT EXISTS { ?f effx:differsOn ?coord } """ ;
  lr:insert """ ?f effx:differsOn ?coord . """ .

# The day-count fix: reads the target and the got *from the delta* (no comparison), and
# locates the constant the delta named.
effx:fixBasis a lr:Operation ; rdfs:label "fix: the day-count, from the delta" ;
  lr:where """ ?f effx:delta ?d . ?d effx:on effx:basis ; effx:target ?to ; effx:got ?from .
                ?div math:op math:div ; math:right ?n ; py:scope ?s .
                ?n math:const ?from ; py:line ?line .
                FILTER NOT EXISTS { [] a py:ReplaceConstant ; py:at ?n } """ ;
  lr:insert """ [] a py:ReplaceConstant ; py:at ?n ; py:line ?line ; py:from ?from ; py:to ?to ;
                   lr:status lr:Proposed . """ .

# The rounding fix: the coordinate comes from the delta, not from re-reading the code.
effx:fixRounding a lr:Operation ; rdfs:label "fix: the rounding, from the delta" ;
  lr:where """ ?f effx:delta ?d . ?d effx:on effx:rounding .
                ?n a py:Call ; py:func "round" ; py:line ?line .
                FILTER NOT EXISTS { [] a py:UnwrapCall ; py:at ?n } """ ;
  lr:insert """ [] a py:UnwrapCall ; py:at ?n ; py:line ?line ; lr:status lr:Proposed . """ .
'''

# --- the readers that EMBED the judge (today) ------------------------------------------------
# Each reader re-derives its coordinate and re-compares it -- so it embeds the judge. One report
# *per coordinate* (`bench_frame_growth.py`'s ACTBACK does the same in its fixes).
READERS_EMBEDDED = HEADER + '''
effx:reportEmbedded a lr:Operation ; rdfs:label "report: re-derived, the day-count (today)" ;
  lr:params "f" ;
  lr:where """ ?f effx:effect ?e . ?def a math:Definition ; effx:effect ?e2 .
                FILTER(?f != ?def && ?e != ?e2)
                BIND("basis" AS ?coord)
                FILTER NOT EXISTS { ?f effx:differsOn ?coord } """ ;
  lr:insert """ ?f effx:differsOn ?coord . """ .

effx:reportEmbeddedRound a lr:Operation ; rdfs:label "report: re-derived, the rounding (today)" ;
  lr:params "f" ;
  lr:where """ ?f effx:rounding "rounded" . ?def a math:Definition .
                FILTER NOT EXISTS { ?def effx:rounding ?any }
                BIND("rounding" AS ?coord)
                FILTER NOT EXISTS { ?f effx:differsOn ?coord } """ ;
  lr:insert """ ?f effx:differsOn ?coord . """ .
'''

# A third coordinate (a scale), to grow the judge set: a multiplication by a constant.
SCALE = HEADER + '''
effx:scaleMark a lr:Operation ; rdfs:label "the scale a multiplication writes" ;
  lr:where """ ?n math:op math:mul ; math:right ?r . ?r math:const ?c .
                FILTER(?c > 1)
                FILTER NOT EXISTS { ?n effx:scale ?any } """ ;
  lr:insert """ ?n effx:scale ?c . """ .

effx:scaleUp a lr:Operation ; rdfs:label "carry the scale up" ;
  lr:where """ ?p py:scope ?task . ?ch effx:scale ?c .
                { ?p math:op math:mul ; math:left ?ch }
                FILTER NOT EXISTS { ?p effx:scale ?any } """ ;
  lr:insert """ ?p effx:scale ?c . """ .
'''

SCALE_JUDGE = HEADER + '''
effx:judgeScale a lr:Derivation ; rdfs:label "judge: the scale" ;
  lr:query """CONSTRUCT { ?f effx:delta ?d .
                         ?d effx:on effx:scale ; effx:target "1" ; effx:got ?g . }
             WHERE { ?b a py:Body ; py:function ?f ; py:statement ?r .
                     ?r a py:Return ; py:value ?v . ?v effx:scale ?g .
                     FILTER(?g > 1)
                     BIND(IRI(CONCAT(STR(?f), "-scale")) AS ?d) }""" .
'''

SCALE_EMBEDDED = HEADER + '''
effx:reportEmbeddedScale a lr:Operation ; rdfs:label "report: re-derived, the scale (today)" ;
  lr:params "f" ;
  lr:where """ ?b a py:Body ; py:function ?f ; py:statement ?r .
                ?r a py:Return ; py:value ?v . ?v effx:scale ?g . FILTER(?g > 1)
                BIND("scale" AS ?coord)
                FILTER NOT EXISTS { ?f effx:differsOn ?coord } """ ;
  lr:insert """ ?f effx:differsOn ?coord . """ .
'''

# A fix for the third coordinate, to grow the judge set in step 2.
FIX_SCALE = HEADER + '''
effx:fixScale a lr:Operation ; rdfs:label "fix: the scale, from the delta" ;
  lr:where """ ?f effx:delta ?d . ?d effx:on effx:scale ; effx:got ?got .
                ?n math:op math:mul ; math:right ?r . ?r math:const ?got ; py:line ?line .
                FILTER NOT EXISTS { [] a py:ReplaceConstant ; py:at ?n } """ ;
  lr:insert """ [] a py:ReplaceConstant ; py:at ?n ; py:line ?line ; py:from ?got ; py:to 1 ;
                   lr:status lr:Proposed . """ .
'''

# --- step 2: a controller *over the deltas* -------------------------------------------------
# The thin join -- which coordinate each fix addresses -- as *readable data*, not a model term:
# a controller (like a derivation) sees the state and GRAPH lr:action, but **not** the model's
# own triples, so the join has to live where a controller can read it. (Waists.md §14 calls it
# the pack's *signature*: the thin join between its words and the shared coordinates.)
JOIN = '''@prefix lr: <https://loopingrules.org/ns#> .
@prefix effx: <https://example.org/effx#> .

# Keyed on the *coordinate*, not the operation: a fact whose subject is a model operation
# (`effx:fixBasis a lr:Operation`) is folded into the *model*, which a controller cannot read
# (it sees only the state and GRAPH lr:action). A coordinate is not a definition, so this stays
# knowledge, and is readable.
effx:basis    effx:addressedBy effx:fixBasis .
effx:rounding effx:addressedBy effx:fixRounding .
'''

# A controller *over the delta bundle*, written once: an operation that *addresses* the
# coordinate of an **open** delta scores 1. It reads `?d effx:on ?coord` -- the bundle -- so a
# **new judge** (a new coordinate) composes with it untouched (+1 judge, +0 controller).
CONTROLLER = HEADER + '''
effx:preferAddressingTheDelta a lr:OperationController ;
  rdfs:label "prefer a move that addresses an open delta" ;
  lr:query """SELECT (1 AS ?score) WHERE {
                GRAPH lr:action { lr:this lr:operation ?op }
                ?coord effx:addressedBy ?op .
                ?f effx:delta ?d . ?d effx:on ?coord . } LIMIT 1""" .
'''

# The contrast: a controller written *over the operations* -- an enumeration. Adding a
# coordinate means editing this list (+1 judge, +1 controller).
CONTROLLER_ENUM = HEADER + '''
effx:preferKnownFixes a lr:OperationController ;
  rdfs:label "prefer the known fixes (an enumeration)" ;
  lr:query """SELECT ?score WHERE {
                GRAPH lr:action { lr:this lr:operation ?op }
                VALUES (?op ?score) { (effx:fixBasis 1) (effx:fixRounding 1) } }""" .
'''

# --- derivations over derivations: the stack ("hidden layers", D38) -------------------------
# A derivation reading another's predicates runs *after* it (derivations.py `order`); a cycle is
# refused ("no recursion, so no fixpoint"). So a **stack** of derivations -- a layer over a layer --
# is already allowed: AST facts -> coordinate -> delta -> a summary of the deltas -> ...
STACK = HEADER + '''
effx:deltaCount a lr:Derivation ; rdfs:label "how many deltas a frame has" ;
  lr:query """CONSTRUCT { ?f effx:hasDeltas ?n }
             WHERE { SELECT ?f (COUNT(?d) AS ?n) WHERE { ?f effx:delta ?d } GROUP BY ?f }""" .
'''

CYCLE = HEADER + '''
effx:loopA a lr:Derivation ; rdfs:label "loop A" ;
  lr:query """CONSTRUCT { ?x effx:pa ?y } WHERE { ?x effx:pb ?y }""" .
effx:loopB a lr:Derivation ; rdfs:label "loop B" ;
  lr:query """CONSTRUCT { ?x effx:pb ?y } WHERE { ?x effx:pa ?y }""" .
'''

SNIPPET = '''def rounds_once(x):
    return round(x / 360)
'''

# A frame with *both* a day-count delta (360 vs 365) and a rounding delta -- so a controller
# has a real choice to make.
BOTH = '''def bad(x):
    return round(x / 365)
'''

SCALED = '''def scaled(x):
    return (x / 360) * 2
'''


def load(model: str, sheet_ttl: str, knowledge: str = ""):
    d = Path(tempfile.mkdtemp())
    (d / "model.ttl").write_text(model, encoding="utf-8")
    (d / "sheet.ttl").write_text(sheet_ttl, encoding="utf-8")
    (d / "knowledge.ttl").write_text(ea.KNOWLEDGE + knowledge, encoding="utf-8")
    return ea.Engine(ea.Project.load(d, persist=False))


def build(model: str, sheet_ttl: str, knowledge: str = ""):
    eng = load(model, sheet_ttl, knowledge)
    eng.run()
    return eng


def snippet_file(text: str) -> Path:
    p = Path(tempfile.mkdtemp()) / "snippet.py"
    p.write_text(text, encoding="utf-8")
    return p


def deltas(eng, f_iri: str) -> dict:
    """{coordinate: (target, got)} for one frame's delta nodes (derived, so read the view)."""
    f = URIRef(f_iri)
    out = {}
    for d in eng.view.objects(f, EFFX.delta):
        coord = eng.view.value(d, EFFX["on"])
        target = eng.view.value(d, EFFX.target)
        got = eng.view.value(d, EFFX.got)
        out[str(coord)] = (target, got)
    return out


def kinds(eng) -> dict:
    return {
        "judge (derivation)": sorted(str(s).rsplit("#", 1)[-1]
                                     for s in eng.model.subjects(RDF.type, LR.Derivation)),
        "reader (operation)": sorted(str(s).rsplit("#", 1)[-1]
                                     for s in eng.model.subjects(RDF.type, LR.Operation)),
    }


def run() -> bool:
    print("Part 1 -- the judge is a *derivation*, and the delta is structured\n")
    loans = ea.parse(ea.LOANS, "Loan._daily_rate")
    eng = build(ea.MODEL + JUDGE + READERS_DELTA, loans)
    k = kinds(eng)
    judge_ok = set(k["judge (derivation)"]) == {"judgeBasis", "judgeRounding"}
    print(f"    judges (derivations): {', '.join(k['judge (derivation)'])}")
    print(f"    readers (operations): {', '.join(k['reader (operation)'])}")
    print(f"    -> the judge is a derivation, not an operation a controller could confuse "
          f"with a move: {judge_ok}\n")

    delta = deltas(eng, "urn:py:loans.Loan._daily_rate")
    print(f"    the delta written on `Loan._daily_rate`: {delta}")
    structured = bool(delta) and all(t is not None and g is not None for t, g in delta.values())
    print("    -> a *structured* delta (on / target / got), not a bare number: "
          f"{structured}\n")

    print("Part 2 -- the readers read the delta, and never re-compare\n")
    delta_src = (ea.MODEL + JUDGE + READERS_DELTA)
    embedded_src = (ea.MODEL + fg.ACTBACK)  # the real embedded readers (bench_frame_growth's fix)
    # the comparison -- the judge's job -- appears in the *embedded* readers, not the delta ones
    compares = "?e != ?e2"
    delta_readers = delta_src[delta_src.index("effx:reportDelta"):]
    emb_readers = embedded_src[embedded_src.index("effx:proposeFix"):]
    print(f"    a comparison ({compares!r}) in the delta readers:        {compares in delta_readers}")
    print(f"    a comparison ({compares!r}) in the real embedded fix: {compares in emb_readers}")
    print("    -> the delta readers contain no comparison (the judge does that once); today's")
    print("       fix re-derives it: "
          f"{compares not in delta_readers and compares in emb_readers}\n")

    print("Part 3 -- the delta is the action's parameters: it fixes\n")
    fixed_basis = next((True for _ in eng.sheet.subjects(RDF.type, PY.ReplaceConstant)), False)
    cr = next(iter(eng.sheet.subjects(RDF.type, PY.ReplaceConstant)), None)
    frm = str(eng.sheet.value(cr, PY["from"])) if cr is not None else "-"
    to = str(eng.sheet.value(cr, PY.to)) if cr is not None else "-"
    print(f"    from the day-count delta -> a change-request: py:from {frm} ; py:to {to}")
    eng_r = build(ea.MODEL + JUDGE + READERS_DELTA,
                  ea.parse(snippet_file(SNIPPET), "rounds_once"))
    fixed_round = next((True for _ in eng_r.sheet.subjects(RDF.type, PY.UnwrapCall)), False)
    print(f"    from the rounding delta -> a py:UnwrapCall: {fixed_round}")
    print(f"    -> the delta's target/got *are* the fix's parameters (360, 365): "
          f"{frm == '365' and to == '360' and fixed_basis and fixed_round}\n")

    print("Part 4 -- the ledger: grow a *judge* (a coordinate)\n")
    # add the scale coordinate + its judge: the *bundle* report needs no change ...
    delta2 = ea.MODEL + SCALE + JUDGE + SCALE_JUDGE + READERS_DELTA
    bundle_unchanged = delta2[delta2.index("effx:reportDelta"):] == delta_src[delta_src.index("effx:reportDelta"):]
    # ... while the *enumerating* report grows by one operation (one comparison site)
    emb2 = ea.MODEL + SCALE + READERS_EMBEDDED + SCALE_EMBEDDED
    emb_report_ops = sum(1 for i in range(len(emb2)) if emb2.startswith("effx:reportEmbedded", i))
    print(f"    with the coordinate set at 2, then 3 (a scale):")
    print(f"      the *bundle* report (`reportDelta`) is byte-identical: {bundle_unchanged}")
    print(f"      the *enumerating* reports grew to {emb_report_ops} operations (one per coordinate)")
    print("    -> a new judge costs +1 derivation and *no* change to the bundle reader -- "
          f"{bundle_unchanged};")
    print(f"       the enumerating reader costs +1 operation per coordinate ({emb_report_ops} now)\n")

    print("Part 5 -- the goal as a bundle of judges\n")
    eng_conform = build(ea.MODEL + JUDGE + READERS_DELTA, ea.parse(ea.LOANS, "accrual_360"))
    conform_delta = deltas(eng_conform, "urn:py:loans.accrual_360")
    print(f"    `accrual_360` delta: {conform_delta or '{}'}  -> conforms iff the bundle is empty")
    print(f"    -> a goal is a *bundle of judges* (here: no delta): {not conform_delta}\n")

    print("Part 6 -- a controller *over the deltas* (step 2)\n")
    label = "prefer a move that addresses an open delta"
    model6 = ea.MODEL + JUDGE + READERS_DELTA + CONTROLLER
    eng6 = load(model6, ea.parse(snippet_file(BOTH), "bad"), JOIN)
    scores: dict = {}
    applied: list = []

    def rec(r):
        if r.application is not None and r.application.op_scores:
            scores[str(r.application.operation.iri).rsplit("#", 1)[-1]] = dict(r.application.op_scores)
        if r.status == "applied" and r.application is not None:
            applied.append(str(r.application.operation.iri).rsplit("#", 1)[-1])

    eng6.run(on_step=rec)
    fix_score = scores.get("fixBasis", {}).get(label, 0.0)
    rep_score = scores.get("reportDelta", {}).get(label, 0.0)
    first_fix = next((i for i, n in enumerate(applied) if n in ("fixBasis", "fixRounding")), None)
    first_rep = next((i for i, n in enumerate(applied) if n == "reportDelta"), None)
    navigates = (fix_score == 1.0 and rep_score == 0.0
                 and first_fix is not None and first_rep is not None and first_fix < first_rep)
    print("    the frame `bad` has a day-count delta *and* a rounding delta.")
    print(f"    `fixBasis` scores {fix_score} -- it *addresses* a coordinate with an open delta;")
    print(f"    `reportDelta` scores {rep_score} -- it names no coordinate, it only reports.")
    print("    the controller reads the *bundle* (`?d effx:on ?coord`), not the operations:")
    print(f"    -> it navigates by the delta (a fix outranks the report): {navigates}\n")

    print("Part 7 -- the ledger: a new judge composes with the controller\n")
    model7 = ea.MODEL + SCALE + JUDGE + SCALE_JUDGE + READERS_DELTA + FIX_SCALE + CONTROLLER
    # the *same* controller, whatever the coordinate set ...
    bundle_same = (CONTROLLER in model6) and (CONTROLLER in model7)
    # ... while the enumerating controller must name the new coordinate
    enum_needs_edit = "(effx:fixScale 1)" not in CONTROLLER_ENUM
    enum_edited = CONTROLLER_ENUM.replace(
        "(effx:fixRounding 1)", "(effx:fixRounding 1) (effx:fixScale 1)")
    print(f"    add the *scale* judge (a 3rd coordinate) + a `fixScale` op + its join:")
    print(f"      the *bundle* controller (`preferAddressingTheDelta`) is byte-identical: {bundle_same}")
    print(f"      the *enumerating* controller must add `(effx:fixScale 1)`: {enum_needs_edit}")
    # and it composes live: the same controller scores the new fix, untouched
    join3 = JOIN + "effx:scale effx:addressedBy effx:fixScale .\n"
    eng7 = load(model7, ea.parse(snippet_file(SCALED), "scaled"), join3)
    sc: dict = {}

    def rec7(r):
        if r.application is not None and r.application.op_scores:
            sc[str(r.application.operation.iri).rsplit("#", 1)[-1]] = dict(r.application.op_scores)

    eng7.run(on_step=rec7)
    scale_score = sc.get("fixScale", {}).get(label, 0.0)
    print(f"    the *same* controller scores the new `fixScale` {scale_score} (it found the new delta).")
    print(f"    -> a new judge costs +1 derivation + a join; the controller is untouched "
          f"({bundle_same}), while the enumerating controller would be edited "
          f"({enum_edited != CONTROLLER_ENUM}).\n")

    print("Part 8 -- derivations over derivations: the stack ('hidden layers', D38)\n")
    eng8 = build(ea.MODEL + JUDGE + STACK, ea.parse(snippet_file(BOTH), "bad"))
    nd = eng8.view.value(URIRef("urn:py:loans.bad"), EFFX.hasDeltas)
    stacked = nd is not None and int(nd) >= 1
    print(f"    a *summary* derivation reads the *delta* layer: `bad` has {nd} deltas")
    print("    the derivations run in order (each after those it reads):")
    for d in eng8.derivations:
        print(f"      {d.name}")
    g = Graph().parse(data=CYCLE, format="turtle")
    try:
        order(load_derivations(g))
        cycle_refused = False
    except ValueError:
        cycle_refused = True
    print(f"    a *cycle* of derivations is refused (no recursion, no fixpoint): {cycle_refused}")
    print(f"    -> a derivation over a derivation (a hidden layer): {stacked and cycle_refused}\n")

    ok = (judge_ok and structured and (compares not in delta_readers and compares in emb_readers)
          and frm == "365" and to == "360" and fixed_basis and fixed_round
          and bundle_unchanged and emb_report_ops == 3 and not conform_delta
          and fix_score == 1.0 and rep_score == 0.0
          and first_fix is not None and first_rep is not None and first_fix < first_rep
          and bundle_same and enum_needs_edit and scale_score == 1.0
          and stacked and cycle_refused)
    print("PASS: the judge is a separate derivation writing a structured delta; the readers read "
          "it\n  without re-comparing; the delta *is* the fix's parameters; a new judge leaves the "
          "bundle\n  reader untouched while the enumerating reader grows; and a goal is the bundle."
          if ok else "FAIL: the reading does not hold.")
    return ok


def check() -> int:
    print("bench_judge -- the judge, separate from the readers over its delta (reuse.md §3-5)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
