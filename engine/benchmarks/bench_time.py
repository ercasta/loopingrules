"""bench_time -- the `time` pack: a period, and the union it needs.

    engine/.venv/Scripts/python engine/benchmarks/bench_time.py --check

The **fifth and last core machine** of the tower (doc/notes/waists.md), after `state` (a `COUNT`),
`stock-flow` (a `SUM`), `list` (a composition) and `plan` (a longest path). It builds the facet an earlier
pass **refused** (waists.md §13): a *period* -- a span from one instant to another -- as against a plain
*duration* (a number). Where the tool had no representation for a period, and a definition that read one was
left unchecked, the machine makes the period first-class:

  - a pure **tool** (`tm:span`) for the **aggregate**: each period's length, and a timeline's **covered**
    time -- the **union** of its periods, overlaps counted once. A union is arithmetic and merge, what a
    composable rule cannot express (doc/notes/rule_triples.md section 5);
  - two `when / then` **rules** for the **reasoning**, both **positive** (comparisons in the condition):
    two periods **overlap** (`tm:overlaps`), and a period **covers** an instant (`tm:covers`).

It **provides the places** (`tm:Period`, `tm:Instant`, `tm:Timeline`, `tm:overlaps`, `tm:covers`,
`tm:length`, `tm:covered`) and requires nothing. The bar is that the union is **right** -- it equals an
independent sweep -- **and** that the refused case closes: for periods that do not overlap, the covered time
is exactly their summed lengths, the duration the older vocabulary could already express.

Falsifiers, in `--check`:
  F1  the pack's tool is not read as a declared, **pure** tool (or its command is not declared).
  F2  the tool does not compute (length, or covered, wrong), or it committed something.
  F3  a rule does not fire: an overlapping pair is not `tm:overlaps`, or a covering period does not cover.
  F4  `tm:covered` is not the union (an independent sweep disagrees -- e.g. it double-counts an overlap).
  F5  the duration case is not subsumed (disjoint periods: covered != the sum of their lengths).
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, URIRef  # noqa: E402

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules.engine import Engine  # noqa: E402
from loopingrules.package import declared, manifests  # noqa: E402
from loopingrules.project import Project  # noqa: E402
from loopingrules.vocab import LR  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
TIME = EXAMPLES / "time"

TM = Namespace("https://loopingrules.org/time#")
EX = Namespace("urn:ex:")

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix tm: <https://loopingrules.org/time#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix ex: <urn:ex:> .\n')

# t: a[1,4], b[3,6], c[10,12] -- a and b overlap, so the union covers [1,6] + [10,12] = 7 (naive sum 8).
# u: c[10,12], d[13,14] -- disjoint, so the union is their sum, 3 (the duration case).
SHEET = PFX + """
ex:t a tm:Timeline ; tm:period ex:a , ex:b , ex:c .
ex:u a tm:Timeline ; tm:period ex:c , ex:d .
ex:a tm:from 1  ; tm:to 4  .
ex:b tm:from 3  ; tm:to 6  .
ex:c tm:from 10 ; tm:to 12 .
ex:d tm:from 13 ; tm:to 14 .
ex:now a tm:Instant ; tm:at 5 .
"""
REVERSED = PFX + """
ex:t a tm:Timeline ; tm:period ex:bad .
ex:bad tm:from 9 ; tm:to 2 .
"""


def _app(root: Path, sheet: str = SHEET) -> Engine:
    shutil.copytree(TIME, root / "layers" / "time")
    (root / "model.ttl").write_text(PFX, encoding="utf-8")
    (root / "sheet.ttl").write_text(sheet, encoding="utf-8")
    return Engine(Project.load(root, persist=False), approver=lambda _c: True)


def _tool(eng: Engine, name: str):
    return next((t for t in eng.tools if str(t.iri).endswith(name)), None)


def _spec(eng: Engine) -> str:
    g = Graph()
    keys = {TM["from"], TM.to, TM.at, TM.period}
    for s, p, o in eng.view:
        if p in keys or (p == RDF.type and o in (TM.Period, TM.Instant, TM.Timeline)):
            g.add((s, p, o))
    return " ".join(g.serialize(format="turtle").split())


def _spans(eng: Engine, tool) -> dict:
    got = eng.run_tool(tool, [_spec(eng)])
    return {(str(s).rsplit(":", 1)[-1], str(p).rsplit("#", 1)[-1]): float(o) for s, p, o in got}


def _union(intervals) -> float:
    """An independent union length (a second sweep), for the cross-check."""
    total, lo, hi = 0.0, None, None
    for f, t in sorted(intervals):
        if lo is None:
            lo, hi = f, t
        elif f <= hi:
            hi = max(hi, t)
        else:
            total += hi - lo
            lo, hi = f, t
    return total + (hi - lo) if lo is not None else 0.0


def run() -> bool:
    ok = True
    with tempfile.TemporaryDirectory() as d:
        root = Path(d) / "app"
        eng = _app(root)
        tool = _tool(eng, "span")

        print("The `time` pack: a period; a tool for the union, rules for the collisions.\n")
        print("Part 1 -- the pack: the places, the pure tool, and the declared command [F1]\n")
        package = URIRef("urn:lr:package:time")
        provides = set(eng.model.objects(package, LR.provides))
        declares = bool(tool) and declared(manifests(root), tool.render(["x"])) is True
        pack_ok = (tool is not None and tool.pure and tool.format == LR.Turtle
                   and "time_span" in tool.command and declares
                   and {TM.Period, TM.Instant, TM.Timeline, TM.overlaps, TM.covers,
                        TM.length, TM.covered} <= provides)
        print(f"    tool {tool.label if tool else '-'}  pure {tool.pure if tool else '-'}  "
              f"command {tool.command if tool else '-'}")
        print(f"    provides time's words and the coverage places: {TM.covered in provides}; "
              f"declares its command: {declares}")
        print(f"    -> a vocabulary, a pure tool, a declared command [F1]: {pack_ok}\n")
        ok = ok and pack_ok

        print("Part 2 -- the tool: the spans, speculatively [F2]\n")
        before = set(eng.sheet)
        got = _spans(eng, tool)
        quiet = set(eng.sheet) == before
        good = (got[("a", "length")], got[("b", "length")], got[("c", "length")]) == (3.0, 3.0, 2.0)
        print(f"    a[1,4] length {got[('a', 'length')]}; b[3,6] length {got[('b', 'length')]}; "
              f"c[10,12] length {got[('c', 'length')]}")
        print(f"    the sheet is untouched (speculative): {quiet}")
        print(f"    -> each period's length, the tool's [F2]: {good and quiet}\n")
        ok = ok and good and quiet

        print("Part 3 -- the rules: overlap, and cover an instant [F3]\n")
        overlaps = {(str(a).rsplit(":", 1)[-1], str(b).rsplit(":", 1)[-1])
                    for a, b in eng.view.subject_objects(TM.overlaps)}
        covers = sorted(str(p).rsplit(":", 1)[-1] for p in eng.view.subjects(TM.covers, EX.now))
        rule_ok = overlaps == {("a", "b"), ("b", "a")} and covers == ["b"]
        print(f"    the overlapping pairs: {sorted(overlaps)};  the periods covering now(5): {covers}")
        print(f"    -> the rules fire only where they should [F3]: {rule_ok}\n")
        ok = ok and rule_ok

        print("Part 4 -- the bar: the covered time is the union [F4]\n")
        spans = [(1.0, 4.0), (3.0, 6.0), (10.0, 12.0)]
        independent = _union(spans)
        naive = sum(t - f for f, t in spans)
        covered = got[("t", "covered")]
        union_ok = covered == independent == 7.0 and covered != naive
        print(f"    t: a[1,4], b[3,6], c[10,12];  the tool's covered {covered}")
        print(f"    an independent sweep gives {independent}; the naive sum (double-counting the overlap) "
              f"would be {naive}")
        print(f"    -> the union counts the overlap once [F4]: {union_ok}\n")
        ok = ok and union_ok

        print("Part 5 -- the refusal closes: a duration is time's disjoint case [F5]\n")
        disjoint = got[("u", "covered")]
        sum_u = (12.0 - 10.0) + (14.0 - 13.0)
        subsumes = disjoint == sum_u == 3.0
        print(f"    u: c[10,12], d[13,14] -- disjoint;  covered {disjoint}, the summed lengths {sum_u}")
        print(f"    -> with no overlap, covered is exactly the duration facet [F5]: {subsumes}\n")
        ok = ok and subsumes

        print("Part 6 -- the honest boundary: a reversed period is skipped\n")
        rev = _app(Path(d) / "reversed", REVERSED)
        rev_got = _spans(rev, _tool(rev, "span"))
        print(f"    a period from 9 to 2 -- reversed; the tool emits {len(rev_got)} spans")
        print(f"    -> a reversed period is skipped, never a negative length: {not rev_got}\n")
        ok = ok and not rev_got

        print("The ledger\n")
        print("    the `time` pack makes a **period** first-class -- the facet waists.md section 13\n"
              "    refused -- and builds a **pure tool** for a **new kind** of aggregate, a **union**,\n"
              "    where state's was a `COUNT`, stock-flow's a `SUM` and plan's a longest path. The tool\n"
              "    computes the coverage, the rules name the collisions -- the boundary declared.\n")

    print("PASS: the time pack computes the spans, names the overlaps, and matches the union"
          if ok else "FAIL: the time pack did not compute the spans, name the overlaps, or match the union.")
    if ok:
        print("  -- a period is representable now; a duration is its disjoint case.")
    return ok


def check() -> int:
    print("bench_time -- the time pack: a period, a union, rules for the collisions (waists.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
