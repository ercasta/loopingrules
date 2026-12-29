"""bench_translation_compile -- compiling translation *pipelines* into direct translations.

    engine/.venv/Scripts/python engine/benchmarks/bench_translation_compile.py --check

doc/notes/translations.md §9. Author a few translation **passes** that compose (M+N, maintained by
hand); then compile their **compositions** offline into direct translations (the flat table), so a
stalled tick *looks up* a translation instead of walking a chain -- trading **runtime memory** (the
derived translations loaded and checked) for **runtime speed** (no chain search).

The one thing that makes it safe: **the path stays the definition**. A compiled macro must derive
exactly what its expanded chain derives on a corpus (a *differential* test, the compiler's
translation-validation); a macro that does not is the falsifier. So the probe also runs a **mangled**
macro as a control -- if the test cannot catch it, the test is vacuous.

A probe: read directly (rdflib, no engine API) on a tiny toy, so the mechanism is visible.
"""

from __future__ import annotations

import sys

from rdflib import Literal, Namespace, RDF, URIRef, Variable

M = Namespace("https://example.org/me#")
TRUE = Literal(True)

# A translation pass: a 1-triple LHS read as a 1-triple RHS, with a **cost** and a **fidelity**
# (doc/notes/translations.md §5: framing costs; exact / lossy / refuses).
def rule(name, lhs, rhs, cost=1, fidelity="exact"):
    return {"name": name, "lhs": (lhs,), "rhs": (rhs,), "cost": cost, "fidelity": fidelity}


RULES = [
    # an exact chain: person -> agent -> node  (cost 1 + 1)
    rule("person-is-agent", (Variable("x"), RDF.type, M.Person), (Variable("x"), M.isAgent, TRUE)),
    rule("agent-is-node", (Variable("x"), M.isAgent, TRUE), (Variable("x"), M.counts, TRUE)),
    rule("node-is-thing", (Variable("x"), M.counts, TRUE), (Variable("x"), M.isNode, TRUE)),
    # a cheaper *direct* edge for the pair person -> counts (so the compiler must prefer it)
    rule("person-is-node", (Variable("x"), RDF.type, M.Person), (Variable("x"), M.counts, TRUE)),
    # a lossy chain: soldier -> hasWeapon -> armed  (a default composes with a default)
    rule("soldier-has-weapon", (Variable("x"), RDF.type, M.Soldier), (Variable("x"), M.hasWeapon, TRUE),
         fidelity="lossy"),
    rule("weapon-armed", (Variable("x"), M.hasWeapon, Variable("w")), (Variable("x"), M.armed, TRUE),
         fidelity="lossy"),
    # a chain whose *intermediate* is not an authored output: worker -> hasRole -> isStaff -> hasBadge.
    # The intermediate (isStaff) is a target in its own right, so the compiler must emit a macro for
    # it too -- not only for the chain's final shape (doc/notes/translations.md §9, the closure).
    rule("worker-has-role", (Variable("x"), RDF.type, M.Worker), (Variable("x"), M.hasRole, M.Staff)),
    rule("role-is-staff", (Variable("x"), M.hasRole, M.Staff), (Variable("x"), M.isStaff, TRUE)),
    rule("staff-has-badge", (Variable("x"), M.isStaff, TRUE), (Variable("x"), M.hasBadge, TRUE)),
]

DEPTH = 3  # the flat N: chains up to this many passes

# The corpus the differential test reads each macro against (the compiler's translation-validation).
CORPUS = [
    ((M.a, RDF.type, M.Person), (M.s, RDF.type, M.Soldier)),
    ((M.b, RDF.type, M.Soldier), (M.c, RDF.type, M.Person), (M.c, M.hasWeapon, TRUE)),
    ((M.d, RDF.type, M.Person),),
    ((M.w, RDF.type, M.Worker),),
]


# --- rules: match, apply, compose (a tiny unification over triples) -------------------------

def _vars(triples) -> set:
    return {x for t in triples for x in t if isinstance(x, Variable)}


def _subst(triples, sub: dict):
    return tuple(tuple(sub.get(x, x) for x in t) for t in triples)


def _unify(a, b, sub: dict):
    """Unify two triples under `sub` (in place); None if they cannot be made equal."""
    for x, y in zip(a, b):
        if isinstance(x, Variable):
            if x in sub and sub[x] != y:
                return None
            sub[x] = y
        elif isinstance(y, Variable):
            if y in sub and sub[y] != x:
                return None
            sub[y] = x
        elif x != y:
            return None
    return sub


def matches(data, pattern) -> list:
    """Every substitution under which `pattern` is a sub-graph of `data` (backtracking)."""
    out: list = []

    def rec(i: int, sub: dict) -> None:
        if i == len(pattern):
            out.append(dict(sub))
            return
        for t in data:
            s2 = _unify(pattern[i], t, dict(sub))
            if s2 is not None:
                rec(i + 1, s2)

    rec(0, {})
    return out


def apply_rule(data, r) -> set:
    add: set = set()
    for sub in matches(data, r["lhs"]):
        add |= set(_subst(r["rhs"], sub))
    return add


def pipeline(data, rules) -> set:
    """Apply the rules in order on a growing graph (one pass each): the *expanded* form."""
    out = set(data)
    for r in rules:
        out |= apply_rule(out, r)
    return out


def compose(r1, r2):
    """Read `r2` through `r1`: unify r1's RHS with r2's LHS, keep r1's LHS and r2's RHS. None when
    they do not compose (no match), or when the head would not be bound by the body (it would
    over-derive). Cost and fidelity compose (worse of the two)."""
    sub = _unify(r1["rhs"][0], r2["lhs"][0], {})
    if sub is None:
        return None
    lhs, rhs = r1["lhs"], _subst(r2["rhs"], sub)
    if not _vars(rhs) <= _vars(lhs):
        return None
    return {"name": f'{r1["name"]}·{r2["name"]}', "lhs": lhs, "rhs": rhs,
            "cost": r1["cost"] + r2["cost"], "fidelity": _worse(r1["fidelity"], r2["fidelity"])}


_ORDER = {"exact": 0, "lossy": 1, "refuses": 2}


def _worse(a: str, b: str) -> str:
    return a if _ORDER[a] >= _ORDER[b] else b


# --- the compile step: all-pairs cheapest path up to DEPTH --------------------------------

def compile_macros(rules, depth: int) -> dict:
    """The cheapest composite ≤ `depth` passes for each (LHS, RHS) pair. Authored rules seed it, so
    a direct authored edge beats a longer chain (no spurious macro). Keys are the (LHS, RHS) pair."""
    best: dict = {}

    def consider(mac) -> None:
        key = (mac["lhs"], mac["rhs"])
        if key not in best or mac["cost"] < best[key]["cost"]:
            best[key] = mac

    level = [dict(r, chain=(r["name"],), length=1) for r in rules]
    for mac in level:
        consider(mac)
    for _ in range(depth - 1):
        nxt = []
        for mac in level:
            for r in rules:
                c = compose(mac, r)
                if c is None:
                    continue
                c = dict(c, chain=mac["chain"] + (r["name"],), length=mac["length"] + 1)
                consider(c)
                nxt.append(c)
        level = nxt
    return best


# --- the run ------------------------------------------------------------------------------

def _on(after, preds) -> set:
    """The facts a form derives, restricted to the macro's **target** shape(s): a macro is a
    shortcut to an endpoint, so it is validated per target -- the chain's *intermediate* shapes are
    reached by their own macros, not smuggled into this one."""
    return {t for t in after if t[1] in preds}


def seeded(data, chain, start_lhs) -> set:
    """What `chain` derives **from a match of `start_lhs`** -- the macro's start shape -- ignoring
    the firings the chain also does on unrelated data. The *offline verifier* is allowed to track
    this (translation-validation); the runtime reading never does."""
    base = set(data)
    seed = set()
    for sub in matches(base, start_lhs):
        seed |= set(_subst(start_lhs, sub))
    derived: set = set()
    for _ in range(len(chain) + 1):
        support = seed | derived
        for r in chain:
            for sub in matches(base | derived, r["lhs"]):
                if set(_subst(r["lhs"], sub)) <= support:
                    derived |= set(_subst(r["rhs"], sub))
    return derived


def differential(macro, rules_by_name, corpus) -> int:
    """How many corpus states the macro disagrees with its expanded chain on, **at its target shape,
    seeded on its start shape** (0 = a valid macro). The endpoint is the contract; the intermediates
    are not (a differential test, the compiler's translation-validation)."""
    preds = {t[1] for t in macro["rhs"]}
    chain = [rules_by_name[n] for n in macro["chain"]]
    bad = 0
    for data in corpus:
        want = _on(seeded(data, chain, macro["lhs"]), preds)
        got = _on(set(pipeline(data, [macro])) - set(data), preds)
        if want != got:
            bad += 1
    return bad


def run() -> bool:
    by_name = {r["name"]: r for r in RULES}
    authored = {(r["lhs"], r["rhs"]) for r in RULES}
    best = compile_macros(RULES, DEPTH)

    print("Part 1 -- the authored translation passes (the M+N, composed at runtime)\n")
    for r in RULES:
        print(f"    {r['name']:<18} cost {r['cost']}  {r['fidelity']:<5}  "
              f"{_show(r['lhs'][0])} ==> {_show(r['rhs'][0])}")

    print(f"\nPart 2 -- the compiled macros (chains up to {DEPTH}, cheapest per pair, all shapes)\n")
    derived = {}
    for key, mac in sorted(best.items(), key=lambda kv: kv[1]["name"]):
        if key in authored:                       # an authored edge already covers this pair
            continue
        derived[mac["name"]] = mac
        print(f"    {mac['name']:<34} cost {mac['cost']}  {mac['fidelity']:<5}  "
              f"{_show(mac['lhs'][0])} ==> {_show(mac['rhs'][0])}")
    print(f"    -> {len(RULES)} authored passes compiled into {len(derived)} derived translations")

    print("\nPart 3 -- the differential test: each macro vs its expanded chain (the path is the truth)\n")
    missed = 0
    for mac in derived.values():
        bad = differential(mac, by_name, CORPUS)
        print(f"    {'ok ' if bad == 0 else 'XX '}{mac['name']:<34} chain {'·'.join(mac['chain'])}"
              f"   disagreements {bad}")
        missed += bad

    print("\nPart 4 -- the control: a mangled macro must FAIL the same test\n")
    mangled = rule("mangled", (Variable("x"), RDF.type, M.Person), (Variable("x"), M.armed, TRUE))
    mangled = dict(mangled, chain=("person-is-agent",), length=2)
    caught = differential(mangled, by_name, CORPUS)
    print(f"    {'ok ' if caught else 'XX '}mangled  (person ==> armed)   disagreements {caught}"
          f"  {'(caught)' if caught else '(NOT caught -- the test is vacuous)'}")

    print("\nPart 5 -- the trade\n")
    print(f"    authored:   {len(RULES)} passes   (small, by hand)")
    print(f"    compiled:   {len(derived)} direct translations   (a flat table, regenerated, pinned)")
    print(f"    runtime:    a stalled tick looks up one translation instead of walking a chain;")
    print(f"                the table costs memory -- {len(derived)} more translations loaded and")
    print(f"                checked -- paid only when the tick stalls (doc/notes/translations.md §9)")

    ok = missed == 0 and bool(caught) and bool(derived)
    print("\nPASS: the compositions compile to direct translations that derive exactly what their\n"
          "  expanded chains derive, the cheapest path wins (an authored edge beats a longer chain),\n"
          "  and a mangled macro is caught -- the path stays the definition, the table is a cache."
          if ok else "FAIL: a compiled macro disagrees with its chain, or the control was not caught.")
    return ok


def _show(t) -> str:
    return " ".join(str(x) for x in t)


def check() -> int:
    print("bench_translation_compile -- compiling translation pipelines into direct translations\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
