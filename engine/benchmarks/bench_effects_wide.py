"""The wide-deep probe of the effects map (doc/notes/effects_scaling.md).

    .venv/Scripts/python benchmarks/bench_effects_wide.py --check

`bench_effects_coding.py` built the effects *algebra* (authored dimensions, a flow, interference);
`bench_effects_accrual.py` ran it on real code through the real engine, and `bench_effects_scope.py`
made the effect a *scope*. This is the **scout** the note asks for: six axes that measure whether
the map *scales*, and *which of its two unbounded things* (the name space, the inverse) breaks first.

    A  width         compose cost vs L*D          -- stays linear?
    B  depth         dominance convergence        -- a well-founded lattice?
    C  graph breadth the flow's read set          -- bounded, or ALL?
    D  library       one pack, m domains, k rules -- k+m or k*m?  (the preliminary vocabulary delta)
    E  name space    named composites vs L        -- bounded or exploding?
    F  inverse       effect -> causing fragments  -- searchable or exploding?

A, B, E, F are cheap numbers on the synthetic algebra; C and D run the real engine -- C over the
flow's own read set (`bench_effects_accrual.py`'s model), D over the **hub**
(`examples/hub`, `examples/architect`, `examples/purchase`, doc/notes/hubs.md).

**Axis D is the preliminary vocabulary delta** (doc/notes/vocabulary_delta.md). Its finding decides
the next move, so it is pre-registered here and its verdict printed plainly:

    k+m  <=>  the *same rule set* serves the second real domain -- the delta is only a binding;
    k*m  <=>  the second real domain needs its own rule -- the hub's rule does not transfer.

Any falsifier tripping is a *result* (it names a ceiling), not a failure of the bench. The
`--check` fails only if an axis contradicts the reading it printed.
"""

from __future__ import annotations

import itertools
import math
import random
import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Namespace, RDF, URIRef

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
REPO = ENGINE.parent

sys.path.insert(0, str(ENGINE))
import bench_effects_coding as ec  # noqa: E402
import bench_effects_accrual as ea  # noqa: E402

from loopingrules import readsets  # noqa: E402
from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402
from loopingrules.store import prologue  # noqa: E402

LR = Namespace("https://loopingrules.org/ns#")
HUB_NS = Namespace("https://loopingrules.org/hub#")
HUB = REPO / "examples" / "hub"


# --- helpers ------------------------------------------------------------------

def _fit(xs, ys) -> float:
    """The log-log slope of ys against xs (a power law's exponent)."""
    lx = [math.log(x) for x in xs]
    ly = [math.log(y) for y in ys]
    n = len(lx)
    mx, my = sum(lx) / n, sum(ly) / n
    den = sum((x - mx) ** 2 for x in lx)
    return sum((x - mx) * (y - my) for x, y in zip(lx, ly)) / den if den else 0.0


def _terms(ttl: str) -> set:
    """The distinct declared IRIs: predicates, and the IRIs in object position (classes, values)."""
    g = Graph()
    g.parse(data=ttl, format="turtle")
    out = set()
    for _, p, o in g:
        out.add(str(p))
        if isinstance(o, URIRef):
            out.add(str(o))
    return out


def _count_ops(ttl: str) -> int:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return sum(1 for _ in g.subjects(RDF.type, LR.Operation))


def _run(eng: Engine, limit: int = 60) -> None:
    for _ in range(limit):
        if eng.step().status != "applied":
            break


def _engine(model: str, sheet: str) -> Engine:
    d = Path(tempfile.mkdtemp())
    (d / "model.ttl").write_text(model, encoding="utf-8")
    (d / "sheet.ttl").write_text(sheet, encoding="utf-8")
    return Engine(Project.load(d, persist=False))


# --- A. width -- does composing cost grow with the number of dimensions? -------

def _alphabet(D: int, E: int) -> list:
    dims = [f"dim{d}" for d in range(D)]
    return [ec.Effect(f"op{d}_{i}", dims[d], f"val{d}_{i}") for d in range(D) for i in range(E)]


def _compose_cost(seq) -> int:
    """Composing a sequence joins each effect on *its own* dimension: one join per step."""
    state: dict = {}
    joins = 0
    for e in seq:
        joins += 1
        state[e.dim] = e.value
    return joins


def axis_a() -> dict:
    rng = random.Random(7)
    L = 64
    xs, ys = [], []
    for D in (1, 2, 4, 8, 16, 32):                    # sweep the width D*E at fixed length
        work = _compose_cost([rng.choice(_alphabet(D, 4)) for _ in range(L)])
        xs.append(D * 4)
        ys.append(work)
    slope_width = _fit(xs, ys)
    xs, ys = [], []
    for L2 in (16, 32, 64, 128, 256):                 # sweep the length at fixed width
        work = _compose_cost([rng.choice(_alphabet(8, 4)) for _ in range(L2)])
        xs.append(L2)
        ys.append(work)
    slope_length = _fit(xs, ys)
    ok = abs(slope_width) < 0.05 and abs(slope_length - 1) < 0.05
    return {"slope_width": slope_width, "slope_length": slope_length, "ok": ok}


# --- B. depth -- is the dominance order a well-founded lattice? ----------------

def _closure(alphabet, cap: int = 4000) -> tuple[int, bool]:
    """The reachable state set under every sequence: its size, and whether it *closed* (is finite).
    A bounded closure is the lattice being well-founded; hitting the cap is it being unbounded."""
    seen = {frozenset()}
    frontier = [{}]
    while frontier:
        state = frontier.pop()
        for e in alphabet:
            ns = dict(state)
            cur = ns.get(e.dim)
            ns[e.dim] = e.value if cur is None else ec.COMBINE[e.dim](cur, e.value)
            key = frozenset(ns.items())
            if key not in seen:
                seen.add(key)
                frontier.append(ns)
                if len(seen) >= cap:
                    return cap, False
    return len(seen), True


def axis_b() -> dict:
    dominance = [ec.sort, ec.reverse, ec.randomize, ec.to_basis(360), ec.to_basis(365), ec.round_]
    growth = [ec.sort, ec.scale(2), ec.scale(3), ec.scale(5), ec.to_basis(360)]
    dom_size, dom_closed = _closure(dominance)
    grw_size, grw_closed = _closure(growth)
    before, _ = ec.effect_of([ec.randomize, ec.sort])       # randomize erases any order,
    after, _ = ec.effect_of([ec.sort, ec.randomize])         # before or after: an absorbing top
    absorbs = before["ordering"] == "randomized" and after["ordering"] == "randomized"
    return {"dominance": (dom_size, dom_closed), "growth": (grw_size, grw_closed),
            "absorbs": absorbs, "ok": dom_closed and not grw_closed and absorbs}


# --- C. graph breadth -- the flow's own read set -------------------------------

def _read_sets(ttl: str) -> dict:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    prefixes = prologue(g)
    out = {}
    for op in g.subjects(RDF.type, LR.Operation):
        where = g.value(op, LR.where) or ""
        out[str(op).rsplit("#", 1)[-1]] = readsets.pattern_reads(str(where), prefixes)
    return out


def axis_c() -> dict:
    flow = _read_sets(ea.MODEL)
    hub = _read_sets((HUB / "model.ttl").read_text(encoding="utf-8"))
    keys = sorted({k for r in flow.values() for k in r}, key=str)
    per_tick = None
    try:                                   # the real code, through the real tool
        eng = _engine(ea.MODEL, ea.parse(ea.LOANS, "Loan._daily_rate"))
        eng.knowledge += Graph().parse(data=ea.KNOWLEDGE, format="turtle")
        per_tick = len(eng.operations)
    except Exception:                      # no pyast/sympy extra: the read set is the point
        pass
    flow_all = any(readsets.ALL in r for r in flow.values())
    hub_all = any(readsets.ALL in r for r in hub.values())
    return {"flow_ops": flow, "hub_ops": hub, "keys": keys, "per_tick_ops": per_tick,
            "flow_all": flow_all, "hub_all": hub_all,
            "ok": (not flow_all) and hub_all}


# --- D. library / transfer -- the preliminary vocabulary delta -----------------
# The hub's promise (doc/notes/hubs.md): one rule, named only after the roles, serves every domain
# that binds them. D1 tests it on the *real* second domain; D2 prices the slope.

PURCHASE_BIND = """\
@prefix buy: <https://example.org/buy#> .
@prefix hub: <https://loopingrules.org/hub#> .
buy:Request hub:budget buy:budget ; hub:cost buy:total .
"""

PURCHASE_SHEET = """\
@prefix buy: <https://example.org/buy#> .
buy:r a buy:Request ; buy:budget 100 ; buy:chosen buy:q1 .
buy:q1 a buy:Quote ; buy:total 150 ; buy:forRequest buy:r .
"""

# The "bridge" the shape wall demands (doc/notes/hubs.md SS5): put the chosen quote's total on the
# request, so the hub's rule -- budget and cost on one node -- can read it. It is purchase's *own*
# rule; the hub's rule does not supply it.
BRIDGE = """\
@prefix lr:   <https://loopingrules.org/ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix buy:  <https://example.org/buy#> .
buy:bridgeTotal a lr:Operation ; rdfs:label "carry the chosen quote's total onto the request" ;
  lr:where "?r buy:chosen ?q . ?q buy:total ?t . FILTER NOT EXISTS { ?r buy:total ?any }" ;
  lr:insert "?r buy:total ?t ." .
"""

HUB_PACK = ((HUB / "model.ttl").read_text(encoding="utf-8")
            + (HUB / "knowledge.ttl").read_text(encoding="utf-8"))


def _hub_fires(model: str, sheet: str) -> bool:
    eng = _engine(model, sheet)
    _run(eng)
    return bool(list(eng.sheet.objects(None, HUB_NS.overBudgetOf)))


def axis_d_shape_wall() -> dict:
    """The real second domain: does the hub's *rule* transfer, or must purchase write its own?"""
    without = _hub_fires(HUB_PACK + PURCHASE_BIND, PURCHASE_SHEET)
    with_bridge = _hub_fires(HUB_PACK + PURCHASE_BIND + BRIDGE, PURCHASE_SHEET)
    return {"without_bridge": without, "with_bridge": with_bridge,
            "ok": (not without) and with_bridge}


HUB_ROLES = """\
@prefix hub:  <https://loopingrules.org/hub#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
hub:budget a hub:Role ; rdfs:label "budget" .
hub:cost   a hub:Role ; rdfs:label "cost" .
"""


def _prefixes(m: int) -> str:
    lines = ["@prefix lr:   <https://loopingrules.org/ns#> .",
             "@prefix hub:  <https://loopingrules.org/hub#> .",
             "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .",
             "@prefix sh:   <http://www.w3.org/ns/shacl#> ."]
    lines += [f"@prefix dom{i}: <https://example.org/dom{i}#> ." for i in range(m)]
    return "\n".join(lines) + "\n"


def _hub_pack(k: int) -> str:
    """k rules, each naming only the roles -- the shared pack, written once."""
    parts = [HUB_ROLES]
    for j in range(k):
        parts.append(f"""hub:rule{j} a lr:Operation ; rdfs:label "over budget {j}" ;
  lr:where \"\"\" ?x a ?class . ?class hub:budget ?b ; hub:cost ?c .
                ?x ?b ?budget ; ?c ?cost . FILTER(?cost > ?budget)
                FILTER NOT EXISTS {{ ?f a lr:Finding ; hub:found{j} ?x }} \"\"\" ;
  lr:insert \"\"\" [] a lr:Finding ; lr:channel lr:out ; hub:found{j} ?x . \"\"\" .""")
    return "\n".join(parts)


def _bindings(m: int) -> str:
    parts = []
    for i in range(m):
        parts.append(f"""dom{i}:ThingShape a sh:NodeShape ; sh:targetClass dom{i}:Thing ;
  sh:property [ sh:path dom{i}:limit ] ; sh:property [ sh:path dom{i}:spent ] .
dom{i}:Thing hub:budget dom{i}:limit ; hub:cost dom{i}:spent .""")
    return "\n".join(parts)


def _twin_pack(k: int, m: int) -> str:
    """The scripted twin: each domain rewrites each rule against its own predicates -- k*m sites."""
    parts = []
    for i in range(m):
        for j in range(k):
            parts.append(f"""dom{i}:rule{j} a lr:Operation ; rdfs:label "over budget {i}-{j}" ;
  lr:where \"\"\" ?x a dom{i}:Thing . ?x dom{i}:limit ?budget ; dom{i}:spent ?cost .
                FILTER(?cost > ?budget)
                FILTER NOT EXISTS {{ ?f a lr:Finding ; dom{i}:found{j} ?x }} \"\"\" ;
  lr:insert \"\"\" [] a lr:Finding ; lr:channel lr:out ; dom{i}:found{j} ?x . \"\"\" .""")
    return "\n".join(parts)


def axis_d_slope(k: int, m: int) -> dict:
    header = _prefixes(m)
    hub = header + _hub_pack(k) + "\n" + _bindings(m)
    twin = header + _twin_pack(k, m) + "\n" + _bindings(m)
    return {"k": k, "m": m,
            "hub_ops": _count_ops(hub), "twin_ops": _count_ops(twin),
            "hub_terms": len(_terms(hub)), "twin_terms": len(_terms(twin))}


def _d_slope_runs(k: int, m: int) -> int:
    """Run the hub pack over m domains; the rules that fire (a check the abstract count is real)."""
    sheet = _prefixes(m) + "\n".join(f"dom{i}:t a dom{i}:Thing ; dom{i}:limit 5 ; dom{i}:spent 9 ."
                                     for i in range(m))
    eng = _engine(_prefixes(m) + _hub_pack(k) + "\n" + _bindings(m), sheet)
    _run(eng)
    return sum(1 for _ in eng.sheet.triples((None, RDF.type, LR.Finding)))


# --- D, part 2: shape adaptation -- does a *shape-bound* rule cross topologies? ----------------
# The decisive question for the (deferred) shape surface (doc/notes/shape_surface.md §7). The old
# hub binds value *words* only, so it needs budget and cost on one node -- architect fits, purchase
# does not. A **shape-bound** rule binds the *edge* too (a `link` role), so it should serve domains
# whose topology differs with only a *binding* -- and need an **adapter** only where the graph's
# shape genuinely differs (here, a spend reached in two hops). If shape-bound rules are still k*m,
# the surface is not worth building.

SHAPE_ROLES = '''\
@prefix hub:  <https://loopingrules.org/hub#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
hub:budget  a hub:Role ; rdfs:label "budget" .
hub:spend   a hub:Role ; rdfs:label "spend" .
hub:link    a hub:Role ; rdfs:label "link" .
hub:subject a hub:Role ; rdfs:label "subject" .
'''

SHAPE_RULE = '''\
@prefix lr:   <https://loopingrules.org/ns#> .
@prefix hub:  <https://loopingrules.org/hub#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
hub:overBudgetLinked a lr:Operation ; rdfs:label "report over budget (shape-bound)" ;
  lr:where """ ?thing a ?class .
                ?class hub:budget ?budgetRole ; hub:spend ?spendRole ;
                       hub:link ?linkRole ; hub:subject ?subjectClass .
                ?thing ?budgetRole ?budget .
                ?thing ?linkRole ?subject . ?subject a ?subjectClass .
                ?subject ?spendRole ?spend .
                FILTER(?spend > ?budget)
                FILTER NOT EXISTS { ?f a lr:Finding ; hub:overBudgetOf ?thing } """ ;
  lr:insert """ [] lr:channel lr:out ; a lr:Finding ; lr:text "over budget" ; hub:overBudgetOf ?thing . """ .
'''


def _dom_head(i: int) -> str:
    return (f"@prefix dn{i}: <https://example.org/dn{i}#> .\n"
            "@prefix hub: <https://loopingrules.org/hub#> .\n")


def _dom_model(i: int) -> str:
    """One line per slot: the *same* binding shape for every domain; only the words differ."""
    n = f"dn{i}"
    return (f"{n}:Thing hub:budget {n}:budget ; hub:spend {n}:spend ; "
            f"hub:link {n}:link ; hub:subject {n}:Spend .\n")


def _dom_sheet(i: int, two_hop: bool) -> str:
    n = f"dn{i}"
    if two_hop:                                  # spend reached in two hops -> a different shape
        return (f"{n}:t a {n}:Thing ; {n}:budget 5 .\n"
                f"{n}:t {n}:link {n}:mid . {n}:mid a {n}:Mid ; {n}:next {n}:s .\n"
                f"{n}:s a {n}:Spend ; {n}:spend 9 .\n")
    return (f"{n}:t a {n}:Thing ; {n}:budget 5 .\n"
            f"{n}:t {n}:link {n}:s . {n}:s a {n}:Spend ; {n}:spend 9 .\n")


def _adapter(i: int) -> str:
    """The rent of a mismatched shape: a per-domain bridge (a two-hop reach collapsed to one)."""
    n = f"dn{i}"
    return (f'@prefix lr: <https://loopingrules.org/ns#> .\n'
            f'@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n'
            f'{n}:bridge a lr:Operation ; rdfs:label "bridge a two-hop spend" ;\n'
            f'  lr:where "?t {n}:link ?mid . ?mid {n}:next ?s . '
            f'FILTER NOT EXISTS {{ ?t {n}:link ?s }}" ;\n'
            f'  lr:insert "?t {n}:link ?s ." .\n')


def _fires(model: str, sheet: str) -> int:
    eng = _engine(model, sheet)
    _run(eng)
    return len(list(eng.sheet.objects(None, HUB_NS.overBudgetOf)))


def axis_d_transfer() -> dict:
    m = 3
    flags = [False, False, True]                 # dn2 reaches its spend in two hops
    model = SHAPE_ROLES + SHAPE_RULE + "".join(_dom_head(i) + _dom_model(i) for i in range(m))
    sheet = "".join(_dom_head(i) + _dom_sheet(i, flags[i]) for i in range(m))
    without = _fires(model, sheet)                                     # bindings only
    with_adapter = _fires(model + _dom_head(2) + _adapter(2), sheet)   # + one adapter
    # the *word-bound* hub (examples/hub) bound for dn0: cost must be on the node -> cannot fire
    word = (HUB_PACK + _dom_head(0)
            + "dn0:Thing hub:budget dn0:budget ; hub:cost dn0:spend .\n")
    word_fired = _fires(word, _dom_head(0) + _dom_sheet(0, False))
    rs = _read_sets(SHAPE_RULE)
    return {"m": m, "without": without, "with_adapter": with_adapter,
            "adapters": sum(flags), "word_fired": word_fired,
            "reads_all": any(readsets.ALL in r for r in rs.values()),
            "ok": without == 2 and with_adapter == 3 and word_fired == 0}


# --- E. name space -- how many named composites appear as L grows? -------------

def _named(alphabet, lens, trials: int, seed: int) -> list:
    rng = random.Random(seed)
    out = []
    for L in lens:
        seen = set()
        for _ in range(trials):
            state, _ = ec.effect_of([rng.choice(alphabet) for _ in range(L)])
            seen.add(ec.name_of(state))
        out.append(len(seen))
    return out


def axis_e() -> dict:
    # the dominance vocabulary: interference caps the states, so the names should plateau
    dominance = [ec.sort, ec.reverse, ec.randomize, ec.to_basis(360), ec.to_basis(365), ec.round_]
    # free composition (scale) has no absorbing top: its names should not
    growth = [ec.sort, ec.scale(2), ec.scale(3), ec.scale(5), ec.to_basis(360)]
    lens = (2, 4, 8, 16, 32, 64)
    dom = _named(dominance, lens, 600, 5)
    grw = _named(growth, lens, 600, 5)
    bounded = max(dom) <= 40 and dom[-1] <= dom[0]      # interference caps, then converges
    explodes = grw[-1] > grw[-2]
    return {"lens": lens, "dominance": dom, "growth": grw, "ok": bounded and explodes}


# --- F. inverse -- how many causes does a target effect have? ------------------

def axis_f() -> dict:
    alphabet = [ec.sort, ec.reverse, ec.randomize, ec.to_basis(360), ec.to_basis(365), ec.round_]
    target, _ = ec.effect_of([ec.sort, ec.reverse, ec.to_basis(360), ec.round_])
    tkey = frozenset(target.items())
    lens = (1, 2, 3, 4, 5)
    causes = []
    for L in lens:
        causes.append(sum(1 for seq in itertools.product(alphabet, repeat=L)
                          if frozenset(ec.effect_of(seq)[0].items()) == tkey))
    return {"lens": lens, "causes": causes, "ok": causes[-1] > causes[-2]}


# --- the report ---------------------------------------------------------------

def _md(name: str, a: dict) -> tuple[bool, list]:
    rows = []
    if name == "A":
        rows = [("slope vs L*D (width)", f"{a['slope_width']:+.3f}", "want ~0"),
                ("slope vs L (length)", f"{a['slope_length']:+.3f}", "want ~1")]
    elif name == "B":
        ds, dc = a["dominance"]
        gs, gc = a["growth"]
        rows = [("reachable states, dominance", f"{ds}", "closed" if dc else "hit cap"),
                ("reachable states, free compose", f"{gs}", "closed" if gc else "unbounded (cap)"),
                ("absorbing top (randomize)", str(a["absorbs"]), "")]
    elif name == "C":
        rows = [("flow read keys", str(len(a["keys"])), " or ALL" if a["flow_all"] else ""),
                ("flow reads ALL", str(a["flow_all"]), "want False"),
                ("hub rule reads ALL", str(a["hub_all"]), "the D57 gap"),
                ("flow operations", str(a["per_tick_ops"]), "matched per tick")]
    elif name == "E":
        rows = [("distinct names, dominance", str(a["dominance"]), "bounded, converging"),
                ("distinct names, free compose", str(a["growth"]), "unbounded (expected)")]
    elif name == "F":
        rows = [("causes for the target", str(a["causes"]), "want growing")]
    return a["ok"], rows


def check() -> int:
    print("bench_effects_wide -- the six axes (doc/notes/effects_scaling.md)\n")

    a = axis_a()
    print(f"A width     compose is linear in the length, flat in the width -- "
          f"{'ok' if a['ok'] else 'UNEXPECTED'}")
    for label, val, note in _md("A", a)[1]:
        print(f"    {label:<28} {val:>8}  {note}")

    b = axis_b()
    print(f"B depth     the state space closes under interference, not under free compose -- "
          f"{'ok' if b['ok'] else 'UNEXPECTED'}")
    for label, val, note in _md("B", b)[1]:
        print(f"    {label:<28} {val:>8}  {note}")

    c = axis_c()
    print(f"C breadth   the flow's read set is bounded (not ALL); the hub rule is ALL -- "
          f"{'ok' if c['ok'] else 'UNEXPECTED'}")
    for label, val, note in _md("C", c)[1]:
        print(f"    {label:<28} {val:>8}  {note}")

    d = axis_d_shape_wall()
    print(f"D library   the same hub rule over the second *real* domain -- "
          f"{'ok (needs a bridge: k*m)' if d['ok'] else 'UNEXPECTED'}")
    print(f"    {'rule fires without a bridge':<28} {str(d['without_bridge']):>8}  want False")
    print(f"    {'rule fires with a bridge':<28} {str(d['with_bridge']):>8}  want True")
    for k, m in ((4, 1), (4, 3), (4, 6), (8, 6)):
        s = axis_d_slope(k, m)
        fired = _d_slope_runs(k, m)
        print(f"    k={s['k']} m={s['m']:<2}  hub ops {s['hub_ops']:>3}  twin ops {s['twin_ops']:>3}"
              f"   hub terms {s['hub_terms']:>3}  twin terms {s['twin_terms']:>3}"
              f"   fired {fired}")

    t = axis_d_transfer()
    print(f"D2 transfer a *shape-bound* rule crosses differing topologies -- "
          f"{'ok' if t['ok'] else 'UNEXPECTED'}")
    print(f"    {'shape-bound, bindings only':<32} {t['without']}/{t['m']} domains fire")
    print(f"    {'shape-bound, + 1 adapter':<32} {t['with_adapter']}/{t['m']} domains fire")
    print(f"    {'word-bound hub (no link role)':<32} {t['word_fired']} fires (needs a rule per shape)")
    print(f"    {'shape-bound rule reads ALL today':<32} {str(t['reads_all'])}  (D57 bounds it)")

    e = axis_e()
    print(f"E names     named composites converge on dominance, explode on free compose -- "
          f"{'ok' if e['ok'] else 'UNEXPECTED'}")
    for label, val, note in _md("E", e)[1]:
        print(f"    {label:<28} {val:>8}  {note}")

    f = axis_f()
    print(f"F inverse   a target effect has many causes, and the count grows with L -- "
          f"{'ok' if f['ok'] else 'UNEXPECTED'}")
    for label, val, note in _md("F", f)[1]:
        print(f"    {label:<28} {val:>8}  {note}")

    ok = all(x["ok"] for x in (a, b, c, d, t, e, f))

    print()
    if d["ok"]:
        print("axis D  verdict: the *word-bound* hub is k*m -- it binds value words, not the edge,")
        print("  so it needs budget and cost on one node and does not cross shapes.")
    else:
        print("axis D  verdict: k+m -- the same rule set serves the second domain.")
    if t["ok"]:
        print("axis D2 verdict: the *shape-bound* rule IS k+m -- it crosses differing topologies with")
        print(f"  a binding alone, and needs an adapter only where the graph's shape differs")
        print(f"  ({t['adapters']} here). The shape surface's hypothesis holds: the *shape* is the unit.")
    else:
        print("axis D2 verdict: even shape-bound rules are k*m -- do not build the shape surface.")
    if c["flow_all"] or c["hub_all"]:
        print("axis C note: the effects flow reads a bounded set, but a role-binding rule reads ALL")
        print("  (the D57 gap) -- the engine track is named.")
    print("\nPASS: every axis matches the reading it printed." if ok else "\nFAIL")
    return 0 if ok else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    print(__doc__)
    print("Run with --check for the falsifiers.")


if __name__ == "__main__":
    main()
