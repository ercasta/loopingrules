"""Read sets: what a pattern or a controller can read in the sheet (design D33).

A read set is a set of keys:
- a constant predicate `p` reads key `p`;
- `?x a C`, with a constant class, reads `(rdf:type, C)`; `?x a ?c` reads key rdf:type;
- a variable predicate, or a property path, reads everything (ALL).
Every triple pattern counts, wherever it is: in FILTER (NOT) EXISTS, OPTIONAL, UNION,
subqueries. For controllers, patterns inside GRAPH lr:inserted / lr:deleted / lr:action
read the application, not the sheet, and don't count (GRAPH lr:before, or a variable
graph, reads the sheet).

A changed triple `(s, p, o)` touches key `p`, and `(rdf:type, o)` when `p` is rdf:type.
If a change touches nothing in a read set, whatever was computed from that read set
before the change still holds.
"""

from __future__ import annotations

from rdflib import RDF, URIRef
from rdflib.paths import Path
from rdflib.plugins.sparql.parserutils import CompValue

from .store import prepared
from .vocab import LR

ALL = "*"  # reads everything
_APPLICATION_GRAPHS = {LR.inserted, LR.deleted, LR.action}


def _add_triple(out: set, s, p, o) -> None:
    if isinstance(p, Path) or not isinstance(p, URIRef):
        out.add(ALL)
    elif p == RDF.type and isinstance(o, URIRef):
        out.add((RDF.type, o))
    else:
        out.add(p)


def _walk(node, out: set) -> None:
    if isinstance(node, CompValue):
        if node.name == "Graph" and node.get("term") in _APPLICATION_GRAPHS:
            return  # a controller reading the application, not the sheet
        triples = node.get("triples")
        if isinstance(triples, list):
            for t in triples:
                if isinstance(t, (list, tuple)) and len(t) == 3:
                    _add_triple(out, *t)
        for v in node.values():
            _walk(v, out)
        # rdflib translates a FILTER (NOT) EXISTS by setting the attribute `graph`, and
        # leaves the dict key `graph` holding the parse tree, which lacks nested filters:
        # evaluation reads the attribute, so the walk must too.
        for k, v in vars(node).items():
            if k != "name":
                _walk(v, out)
    elif isinstance(node, dict):
        for v in node.values():
            _walk(v, out)
    elif isinstance(node, (list, tuple, set, frozenset)):
        for v in node:
            _walk(v, out)


def reads(query: str) -> frozenset:
    """The read set of a SPARQL query (the full text, prefixes included)."""
    out: set = set()
    _walk(prepared(query).algebra, out)
    return frozenset(out)


def pattern_reads(pattern: str, prefixes: str) -> frozenset:
    if not pattern.strip():
        return frozenset()
    return reads(f"{prefixes}SELECT * WHERE {{ {pattern} }}")


def touched(changed) -> set:
    """The keys a set of changed triples touches."""
    out: set = set()
    for _, p, o in changed:
        out.add(p)
        if p == RDF.type:
            out.add((RDF.type, o))
    return out


def affected(read_set: frozenset, keys: set) -> bool:
    """Could a change that touches `keys` alter what was read through `read_set`?"""
    if not keys:
        return False
    if ALL in read_set:
        return True
    return not read_set.isdisjoint(keys)



def _nodes(node, seen=None):
    """Every CompValue in an algebra tree, following attributes too (see _walk)."""
    if seen is None:
        seen = set()
    if isinstance(node, CompValue):
        if id(node) in seen:
            return
        seen.add(id(node))
        yield node
        for v in list(node.values()) + [v for k, v in vars(node).items() if k != "name"]:
            yield from _nodes(v, seen)
    elif isinstance(node, dict):
        for v in node.values():
            yield from _nodes(v, seen)
    elif isinstance(node, (list, tuple, set, frozenset)):
        for v in node:
            yield from _nodes(v, seen)


def operation_controller_problems(query: str) -> str | None:
    """Why a query can't be an operation controller (D34), or None: it may read the state
    and GRAPH lr:action's operation, but not lr:binds, lr:inserted, lr:deleted, or a
    graph it names with a variable."""
    for node in _nodes(prepared(query).algebra):
        if node.name == "Graph":
            term = node.get("term")
            if term in (LR.inserted, LR.deleted):
                return f"reads GRAPH lr:{term[len(LR):]}"
            if not isinstance(term, URIRef):
                return "reads a graph named by a variable"
        triples = node.get("triples")
        if isinstance(triples, list) and any(
                isinstance(t, (list, tuple)) and len(t) == 3 and t[1] == LR.binds for t in triples):
            return "reads lr:binds"
    return None


# --- the level a controller's score needs, per operation (D34) ------------------------
# Used by the lint (lint.py) and benchmarks/survey_controllers.py.

GATED = "gated"          # a required `lr:this lr:operation X` excludes the operation
OPERATION = "operation"  # the same for every candidate of the operation
PARAMS = "params"        # depends on the parameters (lr:binds) and the current state
DELTA = "delta"          # reads lr:inserted / lr:deleted for keys the operation writes
STATE = "state"          # reads the resulting state for keys the operation writes
LEVELS = [GATED, OPERATION, PARAMS, DELTA, STATE]

_CONTEXTS = {LR.before: "before", LR.inserted: "inserted", LR.deleted: "deleted", LR.action: "action"}
_OPTIONAL = {"LeftJoin", "Union", "Minus", "AggregateJoin", "Group", "Filter"}


def _patterns(node, ctx: str, required: bool, out: list, values: dict) -> None:
    """Collect (context, required, s, p, o) for every triple pattern, and VALUES rows.
    `required`: every solution must match it (not under OPTIONAL, UNION, MINUS, a
    filter, or an aggregate, which yields a row even when nothing matches)."""
    if isinstance(node, CompValue):
        name = node.name
        if name == "Graph":
            t = node.get("term")
            sub = _CONTEXTS.get(t, "var" if not isinstance(t, URIRef) else "state")
            _patterns(node.get("p"), sub, required, out, values)
            return
        if name in ("values", "ToMultiSet"):
            for row in node.get("res") or []:
                if isinstance(row, dict):
                    for k, v in row.items():
                        values.setdefault(k, set()).add(v)
        triples = node.get("triples")
        if isinstance(triples, list):
            for t in triples:
                if isinstance(t, (list, tuple)) and len(t) == 3:
                    out.append((ctx, required, *t))
        if name == "Filter":  # the pattern stays required; the expression (EXISTS) doesn't
            _patterns(node.get("p"), ctx, required, out, values)
            _patterns(node.get("expr"), ctx, False, out, values)
        elif name == "LeftJoin":
            _patterns(node.get("p1"), ctx, required, out, values)
            _patterns(node.get("p2"), ctx, False, out, values)
            _patterns(node.get("expr"), ctx, False, out, values)
        else:
            sub = required and name not in _OPTIONAL
            for k, v in node.items():
                if k != "triples":
                    _patterns(v, ctx, sub, out, values)
        for k, v in vars(node).items():  # translated EXISTS bodies (see _walk)
            if k != "name":
                _patterns(v, ctx, False, out, values)
    elif isinstance(node, dict):
        for v in node.values():
            _patterns(v, ctx, required, out, values)
    elif isinstance(node, (list, tuple, set, frozenset)):
        for v in node:
            _patterns(v, ctx, required, out, values)


def controller_shape(query: str) -> dict:
    """What a controller query reads: `gate`, the operations a required
    `lr:this lr:operation` allows (None: any); `reads`, keys per context (state, before,
    inserted, deleted, action, var); `binds`, whether it reads the parameters."""
    out: list = []
    values: dict = {}
    _patterns(prepared(query).algebra, "state", True, out, values)
    gate = None
    for ctx, required, s, p, o in out:
        if ctx == "action" and required and s == LR.this and p == LR.operation:
            ops = {o} if isinstance(o, URIRef) else values.get(o)
            if ops:
                gate = set(ops) if gate is None else gate & set(ops)
    reads: dict = {c: set() for c in ("state", "before", "inserted", "deleted", "action", "var")}
    for ctx, _, s, p, o in out:
        _add_triple(reads[ctx], s, p, o)
    binds = any(ctx == "action" and p == LR.binds for ctx, _, s, p, o in out)
    return {"gate": gate, "reads": reads, "binds": binds}


def op_writes(op, prefixes: str) -> frozenset:
    """The keys an operation's templates (its own and its steps') can write."""
    keys: set = set()
    for tpl in [op.delete, op.insert] + [x for st in op.steps for x in (st.delete, st.insert)]:
        keys |= pattern_reads(tpl, prefixes)
    return frozenset(keys)


def _hits(read: set, writes: frozenset) -> bool:
    return bool(read) and (ALL in read or ALL in writes or not read.isdisjoint(writes))


def level(shape: dict, op, writes: frozenset) -> str:
    """The cheapest level a controller's score needs for one operation. Conservative:
    when unsure, the more expensive level."""
    if shape["gate"] is not None and op.iri not in shape["gate"]:
        return GATED
    r = shape["reads"]
    if r["var"] or _hits(r["state"], writes):
        return STATE
    if _hits(r["inserted"] | r["deleted"], writes):
        return DELTA
    if shape["binds"]:
        return PARAMS
    return OPERATION
