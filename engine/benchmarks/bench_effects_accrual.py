"""The effects map on the **real substrate**, through the **real engine** (Open 16, A).

    .venv/Scripts/python benchmarks/bench_effects_accrual.py --check

`bench_effects_coding.py` built the effects algebra on a synthetic graph. This one takes the
next step the note asks for: the **real** code (`examples/accrual-check/code/loans.py`), parsed
by the **real** `pyast` tool, with the effect derived by **model operations the engine runs** --
no Python fold, no synthetic graph. Then the effect is turned from a derivation into a *decision
input*: a real edit is **priced** by the effect it produces -- and the **target is data**, read
from the definition (`knowledge.ttl`), not a literal in this file.

Two **dimensions** and their causing fragments (policy_engine.md §1.13):

    basis     a division by a day-count constant (div + const), carried up scalings and `round`
    rounding  a `round(...)` call, carried up the same way

The *same* dimensions read the spec: `effx:specBasis` parses the definition's `math:formula`
string (`"... / 360"`) into the definition's basis, so the target effect is derived from the
knowledge, not hard-coded. The flow is the engine's: it matches the operations tick by tick.

    Loan._daily_rate   -> ACT/365          (the bug; the definition is ACT/360 -> interference)
    accrual_360        -> ACT/360          (conforms)
    (x/360) / 365      -> ACT/365          (a second basis ABSORBS the first)
    (x/360) * 2        -> ACT/360          (scaling is a different dimension: independent)
    round(x / 360)     -> ACT/360 rounded  (two dimensions compose: independent)
    round(round(x/360))-> ACT/360 rounded  (rounding is idempotent)

**The priced edit.** The definition's effect (derived from `knowledge.ttl`) is the *target*. Each
candidate edit to `_daily_rate`'s divisor is applied to the source, re-extracted with `pyast`, and
its effect compared to the target -- a per-feature **judge** (policy_engine.md §1.7) that scores 1
iff the effect matches: `360 -> 1` (the fix), `365 -> 0` (the baseline), `366 -> 0`.

Falsifier, in `--check`: the engine does not derive the expected effect, the target does not come
from the definition, or the priced edit does not single out the fix.
"""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

from rdflib import Namespace, URIRef

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent                      # .../engine   (the package root and the tool's cwd)
REPO = ENGINE.parent

sys.path.insert(0, str(ENGINE))
from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402

EFFX = Namespace("https://example.org/effx#")
ACC = Namespace("https://loopingrules.org/examples/accrual#")
SCOPE = "urn:effx:task"
LOANS = REPO / "examples" / "accrual-check" / "code" / "loans.py"
KNOWLEDGE = (REPO / "examples" / "accrual-check" / "knowledge.ttl").read_text(encoding="utf-8")

# The authored effects model: two dimensions (code + spec), their causing fragments, and the flow.
MODEL = '''@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix lr:   <https://loopingrules.org/ns#> .
@prefix effx: <https://example.org/effx#> .
@prefix py:   <https://loopingrules.org/py#> .
@prefix math: <https://loopingrules.org/math#> .
@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .

# --- the basis dimension: a division by a day-count constant ---
effx:basisDiv a lr:Operation ; rdfs:label "the day-count basis a division writes" ;
  lr:where """ ?n math:op math:div ; math:right ?r ; py:scope ?task .
                ?r math:const ?c .
                FILTER(?c = 360 || ?c = 365 || ?c = 366)
                FILTER NOT EXISTS { ?n effx:basis ?any } """ ;
  lr:insert """ ?n effx:basis ?c . """ .

# --- both dimensions are carried up a scaling or a round call ---
effx:basisUp a lr:Operation ; rdfs:label "carry the basis up" ;
  lr:where """ ?p py:scope ?task . ?ch effx:basis ?c .
                { { ?p math:op math:mul . { ?p math:left ?ch } UNION { ?p math:right ?ch } }
                  UNION
                  { ?p a py:Call ; py:func "round" ; py:arg ?a . ?a py:value ?ch } }
                FILTER NOT EXISTS { ?p effx:basis ?any } """ ;
  lr:insert """ ?p effx:basis ?c . """ .

# --- the rounding dimension: a round(...) call, carried up ---
effx:roundMark a lr:Operation ; rdfs:label "a round call is a rounding" ;
  lr:where """ ?n a py:Call ; py:func "round" ; py:scope ?task .
                FILTER NOT EXISTS { ?n effx:rounded ?any } """ ;
  lr:insert """ ?n effx:rounded true . """ .

effx:roundUp a lr:Operation ; rdfs:label "carry the rounding up" ;
  lr:where """ ?p py:scope ?task . ?ch effx:rounded true .
                { { ?p math:op math:mul . { ?p math:left ?ch } UNION { ?p math:right ?ch } }
                  UNION
                  { ?p a py:Call ; py:func "round" ; py:arg ?a . ?a py:value ?ch } }
                FILTER NOT EXISTS { ?p effx:rounded ?any } """ ;
  lr:insert """ ?p effx:rounded true . """ .

# --- the function's effect: the dimensions of its return value, named ---
effx:nameBasis a lr:Operation ; rdfs:label "name the function's basis effect" ;
  lr:where """ ?b a py:Body ; py:function ?f ; py:statement ?r .
                ?r a py:Return ; py:value ?v . ?v effx:basis ?c .
                FILTER NOT EXISTS { ?f effx:effect ?any }
                BIND(CONCAT("ACT/", STR(?c)) AS ?name) """ ;
  lr:insert """ ?f effx:effect ?name . """ .

effx:nameRounded a lr:Operation ; rdfs:label "name the function's rounding effect" ;
  lr:where """ ?b a py:Body ; py:function ?f ; py:statement ?r .
                ?r a py:Return ; py:value ?v . ?v effx:rounded true .
                FILTER NOT EXISTS { ?f effx:rounding ?any } """ ;
  lr:insert """ ?f effx:rounding "rounded" . """ .

# --- the *spec* dimension: the definition's own effect, read from its formula (knowledge) ---
effx:specBasis a lr:Operation ; rdfs:label "the basis the definition's formula names" ;
  lr:where """ ?def a math:Definition ; math:formula ?f .
                FILTER NOT EXISTS { ?def effx:basis ?any }
                BIND(xsd:integer(REPLACE(?f, "^.*/[ ]*([0-9]+).*$", "$1")) AS ?c)
                FILTER(?c = 360 || ?c = 365 || ?c = 366) """ ;
  lr:insert """ ?def effx:basis ?c . """ .

effx:specName a lr:Operation ; rdfs:label "name the definition's effect" ;
  lr:where """ ?def a math:Definition ; effx:basis ?c .
                FILTER NOT EXISTS { ?def effx:effect ?any }
                BIND(CONCAT("ACT/", STR(?c)) AS ?name) """ ;
  lr:insert """ ?def effx:effect ?name . """ .
'''

# Two functions that make the interference explicit on real `pyast` output.
SNIPPET = '''def over360_then365(x):
    return (x / 360) / 365


def over360_times2(x):
    return (x / 360) * 2


def rounds_once(x):
    return round(x / 360)


def rounds_twice(x):
    return round(round(x / 360))
'''


def parse(file: Path, qualname: str) -> str:
    """Run the real tool: one function as Turtle, scoped."""
    out = subprocess.run(
        [sys.executable, "-m", "loopingrules.tools.pyast", str(file), qualname,
         "--module", "loans", "--scope", SCOPE],
        cwd=str(ENGINE), capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError(f"pyast failed on {qualname}: {out.stderr}")
    return out.stdout


def build(sheet_ttl: str) -> Engine:
    """Model + the tool's output + the definition, driven to a fixpoint by the engine."""
    d = Path(tempfile.mkdtemp())
    (d / "model.ttl").write_text(MODEL, encoding="utf-8")
    (d / "sheet.ttl").write_text(sheet_ttl, encoding="utf-8")
    (d / "knowledge.ttl").write_text(KNOWLEDGE, encoding="utf-8")
    eng = Engine(Project.load(d, persist=False))
    eng.run()
    return eng


def func_effect(eng: Engine, qualname: str) -> tuple[str | None, bool]:
    f = URIRef(f"urn:py:loans.{qualname}")
    basis = next((str(o) for o in eng.sheet.objects(f, EFFX.effect)), None)
    return basis, bool(list(eng.sheet.objects(f, EFFX.rounding)))


def target_effect(eng: Engine) -> tuple[str | None, bool]:
    """The definition's effect, derived from `knowledge.ttl` -- the target, not a literal."""
    basis = next((str(o) for o in eng.sheet.objects(ACC.accrual, EFFX.effect)), None)
    return basis, bool(list(eng.sheet.objects(ACC.accrual, EFFX.rounding)))


def snippet() -> Path:
    p = Path(tempfile.mkdtemp()) / "snippet.py"
    p.write_text(SNIPPET, encoding="utf-8")
    return p


# (function -> the effect the map should derive: (basis, rounded))
CASES = {
    "Loan._daily_rate": ("ACT/365", False),   # the bug (the definition is ACT/360)
    "accrual_360": ("ACT/360", False),        # conforms
    "over360_then365": ("ACT/365", False),    # a second basis absorbs the first
    "over360_times2": ("ACT/360", False),     # scaling is a different dimension
    "rounds_once": ("ACT/360", True),         # two dimensions compose
    "rounds_twice": ("ACT/360", True),        # rounding is idempotent
}


def patched(divisor: int) -> Path:
    """The real edit: `_daily_rate`'s divisor 365 -> `divisor`, as a fresh source, re-extracted."""
    text = LOANS.read_text(encoding="utf-8")
    text = re.sub(r"/\s*365\b", f"/ {divisor}", text, count=1)
    p = Path(tempfile.mkdtemp()) / "loans.py"
    p.write_text(text, encoding="utf-8")
    return p


def measure() -> tuple[tuple, list, list]:
    """(target from the definition, the code cases, the priced edits)."""
    snip = snippet()
    target = None
    rows = []
    for q in CASES:
        src = LOANS if q.startswith(("Loan.", "accrual_")) else snip
        eng = build(parse(src, q))
        if target is None:
            target = target_effect(eng)
        rows.append((q, *func_effect(eng, q)))
    edits = []
    for n in (360, 365, 366):
        eff = func_effect(build(parse(patched(n), "Loan._daily_rate")), "Loan._daily_rate")
        edits.append((n, eff, eff == target))
    return target, rows, edits


def check() -> int:
    target, rows, edits = measure()
    ok = target == ("ACT/360", False)   # the target is read from knowledge.ttl, and is as expected
    print(f"target effect from knowledge.ttl: {target}  {'ok' if ok else 'UNEXPECTED'}")

    print("Effects (two dimensions) derived by the engine from real code:")
    for q, basis, rounded in rows:
        got = (basis, rounded)
        same = got == CASES[q]
        print(f"  {q:<18} => {str(basis):<8} {'rounded' if rounded else 'exact  ':<8} "
              f"{'ok' if same else 'MISMATCH want ' + str(CASES[q])}")
        ok = ok and same

    print("Priced edits (target = the definition's derived effect):")
    for n, eff, hit in edits:
        print(f"  /{n:<4} => {str(eff):<20} score {1 if hit else 0}")
    ok = ok and {n: hit for n, _, hit in edits} == {360: True, 365: False, 366: False}

    print("PASS: the dimensions run on real code *and* the real definition; the target is data, "
          "and the effect prices the edit." if ok else "FAIL")
    return 0 if ok else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    print("Effects on the real substrate, derived by the real engine "
          "(policy_engine.md §1.13, Open 16).\n")
    print("code: examples/accrual-check/code/loans.py via pyast; target: the definition in "
          "knowledge.ttl.\n")
    target, rows, edits = measure()
    print(f"target effect (from the definition): {target[0]}{' rounded' if target[1] else ''}\n")
    print(f"  {'function':<18} {'effect':<16} note")
    notes = {
        "Loan._daily_rate": "divides by 365 -- the bug",
        "accrual_360": "conforms",
        "over360_then365": "a second basis absorbs the first (interference)",
        "over360_times2": "scaling is a different dimension (independent)",
        "rounds_once": "basis and rounding compose (independent)",
        "rounds_twice": "rounding is idempotent",
    }
    for q, basis, rounded in rows:
        eff = f"{basis}{' rounded' if rounded else ''}"
        print(f"  {q:<18} {eff:<16} {notes[q]}")

    print("\nThe effect as a decision input -- candidate edits to `_daily_rate`, priced against the")
    print("definition's (derived) effect; a per-feature judge (policy_engine.md §1.7):")
    for n, eff, hit in edits:
        print(f"  /{n:<4} => {str(eff):<20} score {1 if hit else 0}  "
              f"{'the fix' if hit else ('the baseline' if n == 365 else 'a different day-count')}")

    print("\nverdict: the two dimensions, their causing fragments and the flow live in the *model*,")
    print("and the engine derives the effect -- for code *and* for the spec, so the target is data.")
    print("Priced against it, the effect is a signal an edit can be scored by -- the map as a")
    print("decision input.")


if __name__ == "__main__":
    main()
