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

from rdflib import RDF, URIRef, Variable
from rdflib.paths import AlternativePath, InvPath, Path, SequencePath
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


def _triples(node, out: list) -> None:
    """Every triple pattern in an algebra tree, as `(s, p, o)`, skipping application graphs
    (a controller reading `lr:action` reads the application, not the sheet)."""
    if isinstance(node, CompValue):
        if node.name == "Graph" and node.get("term") in _APPLICATION_GRAPHS:
            return
        triples = node.get("triples")
        if isinstance(triples, list):
            for t in triples:
                if isinstance(t, (list, tuple)) and len(t) == 3:
                    out.append(tuple(t))
        for v in node.values():
            _triples(v, out)
        # rdflib translates a FILTER (NOT) EXISTS by setting the attribute `graph`, and
        # leaves the dict key `graph` holding the parse tree, which lacks nested filters:
        # evaluation reads the attribute, so the walk must too.
        for k, v in vars(node).items():
            if k != "name":
                _triples(v, out)
    elif isinstance(node, dict):
        for v in node.values():
            _triples(v, out)
    elif isinstance(node, (list, tuple, set, frozenset)):
        for v in node:
            _triples(v, out)


def _finite_path(path, out: set) -> bool:
    """A *finite* property path's read set (its edges): a sequence or an alternative of finite
    parts reads each edge; an inverse reads its inner path. False when the path is open -- a
    `*`/`+`/`?` (`MulPath`) or a negated path -- so the caller reads ALL."""
    if isinstance(path, (SequencePath, AlternativePath)):
        return all(_finite_path(part, out) for part in path.args)
    if isinstance(path, InvPath):
        return _finite_path(path.arg, out)
    if isinstance(path, URIRef):
        out.add(path)
        return True
    return False


def _merge(bounds: dict, var, keys, members) -> bool:
    """Add a finite bound for a variable; True if anything changed (drives the fixpoint). An
    empty universe is *no* bound -- a variable predicate over nothing declared still reads ALL."""
    if not members:
        return False
    got_keys, got_members = bounds.get(var, (set(), set()))
    new_keys = set(keys) - got_keys
    new_members = set(members) - got_members
    if not new_keys and not new_members:
        return False
    got_keys |= new_keys
    got_members |= new_members
    bounds[var] = (got_keys, got_members)
    return True


def _bounds(triples: list, knowledge) -> dict:
    """The finite universe of each *dynamic name*, as a fixpoint (D57), read off **knowledge**
    (immutable, D28). A **direct** bound is a class membership (`?var a C` -> the members of C,
    key `(rdf:type, C)`) or a binding (`?s P ?var` / `?var P ?o` -> objects/subjects of P, key
    `P`), with P declared in knowledge (a sheet predicate never narrows a name). A **chained**
    bound comes from a variable predicate whose own name is bounded -- the recipe's
    `?use ?role ?value`, where `?role` a role from a `cr:of` makes `?value` the role's objects.
    A name absent from the result reads ALL."""
    if knowledge is None:
        return {}
    bounds: dict = {}
    changed = True
    while changed:
        changed = False
        for s, p, o in triples:
            if isinstance(p, URIRef):
                if p == RDF.type:
                    if isinstance(o, URIRef) and isinstance(s, Variable):
                        changed |= _merge(bounds, s, {(RDF.type, o)},
                                          set(knowledge.subjects(RDF.type, o)))
                    continue
                if isinstance(o, Variable):
                    changed |= _merge(bounds, o, {p}, set(knowledge.objects(None, p)))
                if isinstance(s, Variable):
                    changed |= _merge(bounds, s, {p}, set(knowledge.subjects(p, None)))
            elif isinstance(p, Variable) and p in bounds:
                for pred in bounds[p][1]:               # the possible predicates (a chained name)
                    if not isinstance(pred, URIRef):
                        continue
                    if isinstance(o, Variable):
                        changed |= _merge(bounds, o, {pred}, set(knowledge.objects(None, pred)))
                    if isinstance(s, Variable):
                        changed |= _merge(bounds, s, {pred}, set(knowledge.subjects(pred, None)))
    return bounds


def _add(out: set, s, p, o, bounds: dict) -> None:
    """The keys a triple pattern reads. A dynamic name -- a variable predicate, a variable
    class, a path -- reads its universe's members when D57 can bound it, else ALL (or, for a
    variable class, the whole `rdf:type` key)."""
    if isinstance(p, Path):
        if not _finite_path(p, out):
            out.add(ALL)
        return
    if isinstance(p, URIRef):
        if p == RDF.type and isinstance(o, Variable):
            b = bounds.get(o)
            if b is None:
                out.add(RDF.type)                       # a variable class, unbounded: the type key
            else:
                out |= b[0]                             # the binding keys
                out |= {(RDF.type, c) for c in b[1]}    # the classes in its universe
            return
        out.add((RDF.type, o) if (p == RDF.type and isinstance(o, URIRef)) else p)
        return
    b = bounds.get(p)                                   # a variable predicate
    if b is None:
        out.add(ALL)
    else:
        out |= b[0]                                     # the bounding keys
        out |= b[1]                                     # the candidate predicates (the universe)


def reads(query: str, universe=None) -> frozenset:
    """The read set of a SPARQL query (the full text, prefixes included). `universe` (the
    knowledge graph) bounds a dynamic name (D57); without it, a variable predicate reads ALL."""
    triples: list = []
    _triples(prepared(query).algebra, triples)
    bounds = _bounds(triples, universe)
    out: set = set()
    for s, p, o in triples:
        _add(out, s, p, o, bounds)
    return frozenset(out)


def pattern_reads(pattern: str, prefixes: str, universe=None) -> frozenset:
    if not pattern.strip():
        return frozenset()
    return reads(f"{prefixes}SELECT * WHERE {{ {pattern} }}", universe)


def unbounded_names(pattern: str, prefixes: str = "", universe=None) -> frozenset:
    """The dynamic names of a pattern that D57 cannot bound -- the lint (a variable predicate
    not joined to a declared class or an immutable binding, so it reads ALL)."""
    if not pattern or not pattern.strip():
        return frozenset()
    triples: list = []
    _triples(prepared(f"{prefixes}SELECT * WHERE {{ {pattern} }}").algebra, triples)
    bounds = _bounds(triples, universe)
    out: set = set()
    for _, p, _ in triples:
        if isinstance(p, Variable) and p not in bounds:
            out.add(p.n3())
        elif isinstance(p, Path) and not _finite_path(set(), p):
            out.add("<path>")
    return frozenset(out)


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


def controller_problems(query: str, operation: bool = False) -> str | None:
    """Why a query can't be a controller, or None. Every controller reads only the current
    state and GRAPH lr:action (D36): not lr:inserted, lr:deleted, or a graph named by a
    variable. An operation controller (D34) can't read lr:binds either."""
    for node in _nodes(prepared(query).algebra):
        if node.name == "Graph":
            term = node.get("term")
            if term in (LR.inserted, LR.deleted):
                return f"reads GRAPH lr:{term[len(LR):]}"
            if not isinstance(term, URIRef):
                return "reads a graph named by a variable"
        triples = node.get("triples")
        if operation and isinstance(triples, list) and any(
                isinstance(t, (list, tuple)) and len(t) == 3 and t[1] == LR.binds for t in triples):
            return "reads lr:binds"
    return None


def operation_controller_problems(query: str) -> str | None:
    return controller_problems(query, operation=True)


# --- the level a controller's score needs, per operation (D34) ------------------------
# Used by the lint (lint.py) and benchmarks/survey_controllers.py.

GATED = "gated"          # a required `lr:this lr:operation X` excludes the operation
OPERATION = "operation"  # the same for every candidate of the operation
PARAMS = "params"        # depends on the parameters (lr:binds), and the current state
LEVELS = [GATED, OPERATION, PARAMS]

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


def level(shape: dict, op) -> str:
    """The cheapest level a controller's score needs for one operation. Since D36 a
    controller reads only the current state and GRAPH lr:action, so its score can vary
    within an operation only through the parameters."""
    if shape["gate"] is not None and op.iri not in shape["gate"]:
        return GATED
    return PARAMS if shape["binds"] else OPERATION
