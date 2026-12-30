"""Compiling translation *pipelines* into direct translations (doc/notes/translations.md §9, D60).

When two authored translations only work **in a chain** (`A` then `B`), a stalled tick has to *find*
the chain by search. A **macro** is one direct translation that does the chain's work in a single hop.
Building the macros is an **offline build step** (D60): compose the authored translations pairwise,
keep the cheapest composite for each (read-shape, write-shape) pair, **verify** each against the chain
it replaces (a differential test), and keep the table tied to the model version. At runtime the tick
**looks up** a macro first, then falls to the bounded walk and the search.

Only the **conjunctive, BGP-only** subset is composed (a subset of F0, `rule_ir.md`): a body of plain
triple patterns -- no FILTER, BIND, UNION, OPTIONAL, path, or aggregate. There the join is a plain
unification; anything else is **refused**, with the reason, never guessed. The differential test is the
net: a macro that does not derive what its chain derives on a sample is dropped.

    # a chain the tick would otherwise have to search for
    ex:rawIsMid a lr:Translation ; lr:query "CONSTRUCT { ?x ex:mid ?v } WHERE { ?x ex:raw ?v }" .
    ex:midIsValue a lr:Translation ; lr:query "CONSTRUCT { ?x ex:value ?v } WHERE { ?x ex:mid ?v }" .
    lr:translations lr:macros true .   # ask the engine to compile the lookup
"""

from __future__ import annotations

from dataclasses import dataclass

from rdflib import Graph, URIRef, Variable
from rdflib.paths import Path
from rdflib.plugins.sparql.parserutils import CompValue

from .store import prepared
from .vocab import LR

# The algebra node names a composable body may contain: a plain BGP (a Join of BGPs), under a Project.
_ALLOWED_BODY = {"Project", "BGP", "Join"}


@dataclass
class Macro:
    """One direct translation standing for a chain: a CONSTRUCT whose single hop covers the chain's
    hops. `chain` is the ordered list of authored translations it stands for (the definition; the
    macro is the cache)."""

    iri: URIRef
    name: str
    heads: tuple
    bodies: tuple
    query: str
    cost: int = 1
    chain: tuple = ()


def enabled(graph) -> bool:
    """Has the model asked for the compiled lookup? `lr:translations lr:macros true`. Off by default,
    so every existing model is unchanged."""
    value = graph.value(LR.translations, LR.macros)
    return value is not None and str(value.toPython()).lower() not in ("false", "0")


# --- reading a translation as (heads, bodies) -------------------------------------------------

def _vars(triples) -> set:
    return {x for t in triples for x in t if isinstance(x, Variable)}


def _body_triples(node, out: list) -> None:
    if isinstance(node, CompValue):
        triples = node.get("triples")
        if isinstance(triples, list):
            out.extend(triples)
        for k, v in node.items():
            if k != "triples":
                _body_triples(v, out)
    elif isinstance(node, (list, tuple, set)):
        for v in node:
            _body_triples(v, out)


def extract(query_text: str):
    """A translation as `(heads, bodies)` when its body is in the composable BGP-only subset, else
    `(None, reason)`. Constant predicates only (a variable predicate reads everything, and cannot be
    joined by name)."""
    try:
        q = prepared(query_text)
    except Exception as e:  # noqa: BLE001 -- a malformed query is simply not composable
        return None, f"will not parse ({e.__class__.__name__})"
    if q.algebra.name != "ConstructQuery":
        return None, "not a CONSTRUCT"
    heads = list(q.algebra.get("template") or ())
    bodies: list = []
    bad = []

    def walk(node):
        if isinstance(node, CompValue):
            if node.name not in _ALLOWED_BODY and node.name not in ("", None):
                bad.append(node.name)
            walk(node.get("triples"))
            for k, v in node.items():
                if k != "triples":
                    walk(v)
        elif isinstance(node, (list, tuple, set)):
            for v in node:
                walk(v)

    walk(q.algebra.get("p"))
    _body_triples(q.algebra.get("p"), bodies)
    if bad:
        return None, f"body uses {bad[0]} (not in the BGP-only fragment)"
    if not heads or not bodies:
        return None, "no head or no body"
    for t in heads + bodies:
        if isinstance(t[1], (Variable, Path)):
            return None, "a variable or path predicate cannot be joined by name"
    return (tuple(heads), tuple(bodies)), ""


# --- compose, and the all-pairs cheapest macro -----------------------------------------------

def _unify(a, b, sub):
    for x, y in zip(a, b):
        x = sub.get(x, x) if isinstance(x, Variable) else x
        y = sub.get(y, y) if isinstance(y, Variable) else y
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


def _sub(triples, sub) -> tuple:
    return tuple(tuple(sub.get(x, x) if isinstance(x, Variable) else x for x in t) for t in triples)


def _rename(triples, tag: int, banned: set) -> tuple:
    """Rename every variable apart from `banned` (one consistent mapping), so a composite's two parts
    share only the variables the join binds."""
    m: dict = {}
    out = []
    for t in triples:
        nt = []
        for x in t:
            if not isinstance(x, Variable):
                nt.append(x)
                continue
            if x not in m:
                new = x
                while new in banned or new in m.values():
                    new = Variable(f"{new}_{tag}")
                m[x] = new
            nt.append(m[x])
        out.append(tuple(nt))
    return tuple(out)


def _render(heads, bodies) -> str:
    def term(x) -> str:
        if isinstance(x, Variable):
            return f"?{x}"
        if isinstance(x, URIRef):
            return f"<{x}>"
        return x.n3()
    h = " .\n    ".join(" ".join(term(x) for x in t) for t in heads)
    b = " .\n    ".join(" ".join(term(x) for x in t) for t in bodies)
    return f"CONSTRUCT {{\n    {h}\n}} WHERE {{\n    {b}\n}}"


def _canon(triples) -> tuple:
    """Variable names canonicalised by first appearance, so two macros of the same *shape* (however
    their variables were named) share a key."""
    m: dict = {}
    out = []
    for t in triples:
        nt = []
        for x in t:
            if isinstance(x, Variable):
                if x not in m:
                    m[x] = Variable(f"v{len(m)}")
                nt.append(m[x])
            else:
                nt.append(x)
        out.append(tuple(nt))
    return tuple(out)


def _key(bodies, heads) -> tuple:
    c = _canon(tuple(bodies) + tuple(heads))
    return (c[:len(bodies)], c[len(bodies):])


def compose(a: Macro, b: Macro, tag: int):
    """`a` then `b`: join them at a shared predicate (a's head is b's body), giving one hop from a's
    start shape to b's end shape. The joined b-body triples are **produced** by a, so they are *not*
    part of the composite's input. None when they do not compose."""
    banned = _vars(a.heads) | _vars(a.bodies)
    renamed = _rename(b.heads + b.bodies, tag, banned)
    b_heads = list(renamed[:len(b.heads)])
    b_bodies = list(renamed[len(b.heads):])
    sub: dict = {}
    joined: set = set()
    for i, tb in enumerate(b_bodies):
        for ta in a.heads:
            if ta[1] == tb[1]:
                s = _unify(ta, tb, dict(sub))
                if s is not None:
                    sub = s
                    joined.add(i)
                    break
    if not joined:
        return None
    # the composite reads a's input and writes b's output: a's head is *internal* (consumed by b), so
    # it is not part of the result -- the intermediates get their own macros (the closure, §9).
    heads = tuple(dict.fromkeys(_sub(b_heads, sub)))
    rest = [t for i, t in enumerate(b_bodies) if i not in joined]
    bodies = tuple(dict.fromkeys(_sub(a.bodies, sub) + _sub(rest, sub)))
    if not _vars(heads) <= _vars(bodies):     # the head would not be bound by the input
        return None
    return heads, bodies


def macros(rules: list, depth: int, prefixes: str) -> list[Macro]:
    """The cheapest composite of **2..depth** authored translations for each (bodies, heads) pair.
    An authored direct edge seeds the table at cost 1, so a longer chain for the same pair never wins.
    Rules that cannot be read as the BGP-only fragment are skipped."""
    parsed = []
    for r in rules:
        got, _why = extract(prefixes + r.query)
        if got is None:
            continue
        heads, bodies = got
        parsed.append(Macro(r.iri, r.name, heads, bodies, _render(heads, bodies), 1, (r,)))
    parsed.sort(key=lambda m: str(m.iri))
    best: dict = {}
    for m in parsed:
        key = _key(m.bodies, m.heads)
        if key not in best or m.cost < best[key].cost:
            best[key] = m
    level = list(parsed)
    counter = [0]
    tag = 0
    for _ in range(max(0, depth - 1)):
        nxt = []
        for m in level:
            for r in parsed:
                tag += 1
                c = compose(m, r, tag)
                if c is None:
                    continue
                heads, bodies = c
                counter[0] += 1
                mac = Macro(URIRef(f"urn:lr:macro:{counter[0]}"), f"{m.name} then {r.name}",
                            heads, bodies, _render(heads, bodies), m.cost + 1, m.chain + (r,))
                key = _key(mac.bodies, mac.heads)
                if key not in best or mac.cost < best[key].cost:
                    best[key] = mac
                nxt.append(mac)
        level = nxt
    return sorted((m for m in best.values() if len(m.chain) > 1), key=lambda m: m.name)


# --- the differential test ---------------------------------------------------------------------

def _minimal_sample(bodies) -> set:
    sub: dict = {}
    for t in bodies:
        for x in t:
            if isinstance(x, Variable) and x not in sub:
                sub[x] = URIRef(f"urn:lr:sample:{len(sub)}")
    return set(_sub(bodies, sub))


def _run(query_text: str, g: Graph, prefixes: str) -> set:
    return set(g.query(prepared(prefixes + query_text)).graph)


def verify(macro: Macro, prefixes: str) -> bool:
    """Does `macro` derive on a sample exactly what its chain derives there, at the macro's target
    shape? The sample is the macro's own body, instantiated (its start shape); the chain is run in
    order. A disagreement drops the macro -- the path stays the definition."""
    preds = {t[1] for t in macro.heads}
    sample = _minimal_sample(macro.bodies)
    got = {t for t in _run(macro.query, _graph(sample), prefixes) if t[1] in preds} - sample
    g = _graph(sample)
    chain = [extract(prefixes + r.query)[0] for r in macro.chain]
    for _ in range(len(chain) + 2):
        grew = False
        for heads, bodies in chain:
            out = _run(_render(heads, bodies), g, prefixes)
            new = out - set(g)
            if new:
                for t in new:
                    g.add(t)
                grew = True
        if not grew:
            break
    want = {t for t in set(g) - sample if t[1] in preds}
    return got == want


def _graph(triples) -> Graph:
    g = Graph()
    for t in triples:
        g.add(t)
    return g


# --- the build ---------------------------------------------------------------------------------

def build(rules: list, depth: int, prefixes: str) -> tuple[list, list]:
    """The compiled lookup: verify every macro and keep the ones that hold. Returns
    `(macros, dropped)` -- `dropped` names the macros the differential test refused."""
    kept, dropped = [], []
    for m in macros(rules, depth, prefixes):
        if verify(m, prefixes):
            kept.append(m)
        else:
            dropped.append(m.name)
    return kept, dropped
