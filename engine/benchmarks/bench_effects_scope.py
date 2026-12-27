"""The effect as the **scope**: the rung-2/3 ladder, on real functions (Open 16, B).

    .venv/Scripts/python benchmarks/bench_effects_scope.py --check

Rung 2 (`bench_scoped_coding.py`) recovered **calibration** with an authored `code:role`: a flat
scorer cannot hold a preference that *differs by scope*, a scoped one can. §1.13 claims that scope
is an **effect**. This bench makes the claim on the *real* substrate: functions parsed by `pyast`,
their day-count **effect** derived by the map (`bench_effects_accrual.py`), and the decision --
which divisor to choose -- depending on the **convention** the function belongs to (an effect
value: USD wants ACT/360, GBP wants ACT/365).

    flat    one preferred divisor for all functions          -> can satisfy one convention only
    scoped  a preferred divisor *per effect* (the convention)-> satisfies every convention

Then rung 3's **staging**: an operation *gated* on the effect (the functions whose current effect
differs from their convention) sees only those candidates, not the whole space.

The scope is *derived* (the convention is an effect value from the map, and each function's current
effect is read off the flow), not a raw boolean field. Falsifier, in `--check`: a flat scorer holds
both conventions (it cannot), or the effect-gate does not prune.
"""

from __future__ import annotations

import re
import sys
import tempfile
from pathlib import Path

from rdflib import Namespace, URIRef

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))
import bench_effects_accrual as ea  # noqa: E402  (the effect model + the pyast runner)

from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402

EFFX = ea.EFFX
PREFIX = "@prefix effx: <https://example.org/effx#> .\n"

CONVENTIONS = '''
effx:USD a effx:Convention ; effx:effect "ACT/360" .
effx:GBP a effx:Convention ; effx:effect "ACT/365" .
'''

# The gated/pruning candidate operation: it only sees functions whose current effect differs from
# their convention's (the effect acting as an activation gate, rung 3 / policy_engine.md §1.9).
GATED = '''
effx:anyDivisor a lr:Operation ; rdfs:label "choose a divisor (ungated)" ;
  lr:where """ ?f effx:convention ?conv . VALUES ?d { 360 365 366 }
                FILTER NOT EXISTS { ?c effx:on ?f } """ ;
  lr:insert """ [] a effx:Fix ; effx:on ?f ; effx:to ?d . """ .

effx:fixDivisor a lr:Operation ; rdfs:label "fix a function toward its convention (effect-gated)" ;
  lr:where """ ?f effx:convention ?conv . ?conv effx:effect ?want .
                ?f effx:effect ?cur . FILTER(?cur != ?want)
                FILTER NOT EXISTS { ?c effx:on ?f } """ ;
  lr:insert """ [] a effx:Fix ; effx:on ?f ; effx:to ?want . """ .
'''

# Real functions, grouped by the convention (the effect) they belong to. Two are wrong -- their
# current effect differs from their convention: usd_daily and gbp_accrue.
SNIPPET = '''def usd_daily(rate):
    return rate / 365


def usd_accrue(principal, rate, days):
    return principal * rate * days / 360


def gbp_daily(rate):
    return rate / 365


def gbp_accrue(principal, rate, days):
    return principal * rate * days / 360
'''

CONVENTION = {"usd_daily": "USD", "usd_accrue": "USD", "gbp_daily": "GBP", "gbp_accrue": "GBP"}
DIVISORS = (360, 365, 366)     # the real day-count constants


def sheet_ttl() -> str:
    snip = Path(tempfile.mkdtemp()) / "snippet.py"
    snip.write_text(SNIPPET, encoding="utf-8")
    parts = [PREFIX]
    for q, conv in CONVENTION.items():
        # pyast's blank-node labels are document-local (`_:n1` in every file), so rename them
        # per function before concatenating, or the bodies would collide.
        ttl = re.sub(r"_:n(\d+)", lambda m, q=q: f"_:{q}_{m.group(1)}", ea.parse(snip, q))
        parts.append(ttl)
        parts.append(f"<urn:py:loans.{q}> effx:convention effx:{conv} .\n")
    return "".join(parts)


def build(model: str, sheet: str) -> Engine:
    d = Path(tempfile.mkdtemp())
    (d / "model.ttl").write_text(model, encoding="utf-8")
    (d / "sheet.ttl").write_text(sheet, encoding="utf-8")
    return Engine(Project.load(d, persist=False))


def f_iri(q: str) -> URIRef:
    return URIRef(f"urn:py:loans.{q}")


def scope_of(eng: Engine, q: str) -> str | None:
    """The function's scope: the **effect** of its convention (an effect value, from the map)."""
    v = eng.view
    conv = v.value(f_iri(q), EFFX.convention)
    return str(v.value(conv, EFFX.effect)) if conv else None


def current_of(eng: Engine, q: str) -> str | None:
    """The function's current **effect**, read off the derived flow."""
    return next((str(o) for o in eng.view.objects(f_iri(q), EFFX.effect)), None)


def conv_effect(conv: str) -> str:
    return "ACT/360" if conv == "USD" else "ACT/365"


def target_divisor(scope: str) -> int:
    return 360 if scope == "ACT/360" else 365


def agreement(dec, pick) -> float:
    return sum(1 for scope, _ in dec if pick(scope) == target_divisor(scope)) / len(dec)


def calibration(dec) -> tuple[float, float]:
    """Flat: one divisor for all. Scoped: a divisor per effect."""
    return (max(agreement(dec, lambda s, v=v: v) for v in DIVISORS),
            agreement(dec, target_divisor))


def candidates(derived: Engine) -> tuple[int, int]:
    """(ungated, effect-gated) candidate counts, on the state where the effects are known."""
    state = derived.sheet.serialize(format="turtle")
    eng = build(ea.MODEL + CONVENTIONS + GATED, state)
    def count(name):
        return sum(1 for a in eng.applications()
                   if str(a.operation.iri).rsplit("#", 1)[-1] == name)
    return count("anyDivisor"), count("fixDivisor")


def derive(ttl: str) -> Engine:
    eng = build(ea.MODEL + CONVENTIONS, ttl)   # the effect ops only -- no candidate ops
    eng.run()
    return eng


def check() -> int:
    ok = True
    ttl = sheet_ttl()
    eng = derive(ttl)

    dec = [(scope_of(eng, q), q) for q in CONVENTION]
    flat, scoped = calibration(dec)
    ok = ok and flat <= 0.6 and scoped > 0.95
    print(f"  scopes: {sorted(set(s for s, _ in dec))}; flat {flat:.2f}; scoped {scoped:.2f}  "
          f"{'ok' if ok else 'UNEXPECTED'}")

    mismatched = sum(1 for q, c in CONVENTION.items() if current_of(eng, q) != conv_effect(c))
    ungated, gated = candidates(eng)
    ok = ok and gated == mismatched and gated < ungated
    print(f"  candidates: ungated {ungated}, effect-gated {gated} (mismatches)  "
          f"{'ok' if gated == mismatched else 'UNEXPECTED'}")

    print("PASS: the effect is the scope (flat cannot hold two conventions, scoped can), and the "
          "effect-gate prunes." if ok else "FAIL")
    return 0 if ok else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    ttl = sheet_ttl()
    eng = derive(ttl)
    print("The effect as the scope, on real functions (policy_engine.md §1.13, Open 16).\n")
    print("code: four real functions via pyast; each belongs to a convention (an effect value).")
    print("decision: which day-count divisor to use; the convention says which.\n")
    print(f"  {'function':<12} {'convention':<11} {'current effect':<14} wants")
    for q, conv in CONVENTION.items():
        eff, want = current_of(eng, q), conv_effect(conv)
        print(f"  {q:<12} {conv:<11} {str(eff):<14} {want}{'' if eff == want else '   <- differs'}")

    flat, scoped = calibration([(scope_of(eng, q), q) for q in CONVENTION])
    print("\nrung 2 -- calibration:")
    print(f"  {'flat (one divisor for all)':<34} {flat:>6.2f}")
    print(f"  {'effect-scoped (per convention)':<34} {scoped:>6.2f}")

    ungated, gated = candidates(eng)
    print("\nrung 3 -- staging by the effect:")
    print(f"  {'candidates, ungated (func x divisor)':<40} {ungated:>3}")
    print(f"  {'candidates, effect-gated (mismatches)':<40} {gated:>3}")
    print(f"  {'pruned':<40} {ungated - gated:>3}")

    print("\nverdict: the scope is *an effect* (the day-count convention, from the map, with each")
    print("function's current effect read off the flow), and it does the two things the marker did")
    print("in rungs 2-3 -- it scopes the score (calibration) and gates the candidates (staging).")


if __name__ == "__main__":
    main()
