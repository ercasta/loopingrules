"""Rules as data: a `when / then` pair (doc/notes/rule_triples.md).

A rule is a **condition** (a pattern: triple patterns joined by shared variables, and **comparisons**)
and an **action** (a bounded, flat sequence of graph edits). It is data, not a SPARQL string -- the
pattern is a set of triples whose variables are IRIs in a reserved namespace, and the edits are `add` /
`remove` (plain) or `swap` / `collapse` / `interpose` (the costed shape edits). The engine **matches**
the condition directly (a nested-loop join) and **applies** the edits; no query is rendered.

    @prefix rl: <https://loopingrules.org/rl#> .
    ex:inLine a rl:Rule ; rl:law rl:Judge ;
      rl:when ( [ rl:s rl:v:c ; rl:p rdf:type ; rl:o ex:Cell ]
                [ rl:s rl:v:c ; rl:p ex:onLine ; rl:o ex:L1 ]
                [ rl:s rl:v:n ; rl:op rl:ge ; rl:o 3 ] ) ;     # a **comparison**: ?n >= 3
      rl:then ( [ rl:add [ rl:s rl:v:c ; rl:p ex:inLine ; rl:o true ] ] ) .

A **comparison** is a condition item with `rl:op` (`rl:gt` / `rl:lt` / `rl:ge` / `rl:le` / `rl:eq` /
`rl:ne`) instead of `rl:p`; it reads `rl:s` and `rl:o` and, like a `FILTER`, is checked **after** the
triples bind. So a rule keeps the hub's `?s > ?b` *in the condition* (a match), where a *computation*
would be a tool (doc/notes/rule_triples.md section 5).

The first slice was the **reader**, the **direct matcher**, and the `add` / `remove` edits. This slice
adds the **comparison** and reads a rule as a **judge** the engine runs (`judges.py`): a `when / then`
pair whose law is `Judge` is an ordinary `lr:Judge` with no `lr:query`. The condition is **F0 by
construction** (only triple patterns), so every read set is bounded (a constant predicate, D57).
"""

from __future__ import annotations

import operator
from dataclasses import dataclass

from rdflib import Graph, RDF, URIRef
from rdflib.collection import Collection

from .readsets import ALL
from .vocab import RL

_VAR_PREFIX = str(RL) + "v:"           # a variable IRI: rl:v:c  ->  <...#v:c>
_PLAIN = ("add", "remove")
_SHAPE = ("swap", "collapse", "interpose")
# The comparison operators (`rl:op`): a condition item that filters, checked after the join.
_OPS = {"gt": operator.gt, "lt": operator.lt, "ge": operator.ge, "le": operator.le,
        "eq": operator.eq, "ne": operator.ne}


def _is_var(term) -> bool:
    return isinstance(term, URIRef) and str(term).startswith(_VAR_PREFIX)


is_var = _is_var   # the public name (a caller naming a variable term)


def var_name(term) -> str:
    return str(term)[len(_VAR_PREFIX):]


@dataclass(frozen=True)
class Edit:
    """One graph edit: `add` / `remove` carry a triple; `swap` / `collapse` / `interpose` carry a node
    (their parameters are open -- this slice reads them but applies only the plain edits)."""

    op: str
    triple: tuple = None
    node: object = None

    def __str__(self) -> str:
        if self.op in _PLAIN:
            return f"{self.op} {' '.join(str(x) for x in self.triple)}"
        return f"{self.op} {self.node}"


@dataclass(frozen=True)
class Pattern:
    """A condition: triple patterns joined by shared variables, plus **comparisons** (`rl:op`) checked
    after the join. `reads` is its D57 read set (the comparisons add no key -- their variables are
    bound by the triples)."""

    triples: tuple
    filters: tuple = ()      # ((op, left, right), ...) an `rl:op` item: "left <op> right"

    @property
    def variables(self) -> frozenset:
        return frozenset(x for t in self.triples for x in t if _is_var(x))

    @property
    def reads(self) -> frozenset:
        keys: set = set()
        for _s, p, o in self.triples:
            if _is_var(p):
                keys.add(ALL)
            elif p == RDF.type and not _is_var(o):
                keys.add((RDF.type, o))
            else:
                keys.add(p)
        return frozenset(keys)


@dataclass(frozen=True)
class Rule:
    iri: URIRef
    name: str
    law: str
    when: Pattern
    then: tuple


def _read_triple(g: Graph, node) -> tuple:
    return (g.value(node, RL.s), g.value(node, RL.p), g.value(node, RL.o))


def _sequence(g: Graph, head) -> list:
    """The items of an RDF list (`rl:when ( ... )`). A bare node is a one-item list."""
    if head is None:
        return []
    if (head, RDF.first, None) in g:
        return list(Collection(g, head))
    return [head]


def _read_pattern(g: Graph, head) -> Pattern:
    """A condition: the `rl:when` list, split into **triples** (`rl:s`/`rl:p`/`rl:o`) and
    **comparisons** (`rl:s`/`rl:op`/`rl:o`)."""
    triples, filters = [], []
    for node in _sequence(g, head):
        op = g.value(node, RL.op)
        if op is not None:
            filters.append((str(op).rsplit("#", 1)[-1], g.value(node, RL.s), g.value(node, RL.o)))
        else:
            triples.append(_read_triple(g, node))
    return Pattern(tuple(sorted(triples, key=lambda t: tuple(str(x) for x in t))), tuple(filters))


def read_rule(g: Graph, iri) -> Rule:
    """One rule read into data (a `rl:Rule`, or an `lr:Judge` written as `when / then`). Refuses a
    malformed one: no condition, an unknown comparison, an unsafe head (an `add` variable the condition
    never binds), or a variable predicate (it would read ALL)."""
    label = g.value(iri, RL.label)
    name = str(label) if label else g.namespace_manager.normalizeUri(iri)
    law = g.value(iri, RL.law)
    law = str(law).rsplit("#", 1)[-1] if law is not None else "Judge"
    when = _read_pattern(g, g.value(iri, RL.when))
    if not when.triples:
        raise ValueError(f"rule {name}: no rl:when condition")
    if ALL in when.reads:
        raise ValueError(f"rule {name}: a variable predicate reads everything (D57); name it")
    for op, _left, _right in when.filters:
        if op not in _OPS:
            raise ValueError(f"rule {name}: unknown comparison rl:{op}")
    then = []
    for node in _sequence(g, g.value(iri, RL.then)):
        for op in _PLAIN + _SHAPE:
            value = g.value(node, RL[op])
            if value is None:
                continue
            then.append(Edit(op, triple=_read_triple(g, value)) if op in _PLAIN
                        else Edit(op, node=value))
    if not then:
        raise ValueError(f"rule {name}: no rl:then edits")
    for e in then:
        if e.op == "add" and not {x for x in e.triple if _is_var(x)} <= when.variables:
            raise ValueError(f"rule {name}: an `add` variable the condition never binds "
                             "(the head would not be safe)")
    return Rule(iri, name, law, when, tuple(then))


def load_rules(g: Graph) -> list[Rule]:
    """Every `rl:Rule` in a graph, read into data."""
    return [read_rule(g, iri) for iri in sorted(set(g.subjects(RDF.type, RL.Rule)), key=str)]


# --- the direct matcher (a nested-loop join) ---------------------------------------------------

def _wild(x, binding):
    """A term for the graph pattern: a bound variable becomes its term, an unbound one `None`."""
    return binding.get(x) if _is_var(x) else x


def _bind(binding, pattern, term) -> bool:
    if _is_var(pattern):
        if pattern in binding and binding[pattern] != term:
            return False
        binding[pattern] = term
        return True
    return pattern == term


def match(pattern: Pattern, graph: Graph) -> list[dict]:
    """Every binding of the condition's variables to terms of `graph` (a nested-loop join, left to
    right). No SPARQL: `graph.triples` with the bound parts, a check per component. The **comparisons**
    (`rl:op`) are applied after the join, like a `FILTER`."""
    solutions: list[dict] = [{}]
    for (s, p, o) in pattern.triples:
        nxt: list[dict] = []
        for binding in solutions:
            for t in graph.triples((_wild(s, binding), _wild(p, binding), _wild(o, binding))):
                b = dict(binding)
                if _bind(b, s, t[0]) and _bind(b, p, t[1]) and _bind(b, o, t[2]):
                    nxt.append(b)
        solutions = nxt
        if not solutions:
            break
    if pattern.filters:
        solutions = [b for b in solutions if all(_holds(f, b) for f in pattern.filters)]
    return solutions


def _holds(comparison, binding) -> bool:
    """Whether a comparison (`rl:op`) holds under a binding. A term is compared by its Python value
    (so `5 >= 3` is numeric); an unbound operand, or an incomparable pair, simply does not match."""
    op, left, right = comparison
    a, b = _wild(left, binding), _wild(right, binding)
    if a is None or b is None:
        return False
    try:
        return _OPS[op](a.toPython(), b.toPython())
    except (TypeError, AttributeError, ValueError):
        return False


def _instantiate(triple, binding) -> tuple | None:
    out = []
    for x in triple:
        if _is_var(x):
            if x not in binding:
                return None
            out.append(binding[x])
        else:
            out.append(x)
    return tuple(out)


def derive(rule: Rule, graph: Graph) -> set:
    """The facts a rule derives: match the condition, then apply the `add` edits (the `remove` and
    shape edits are an action's -- a judge is add-only, doc/notes/rule_triples.md §6)."""
    inserts, _deletes = apply(rule, graph)
    return inserts


def apply(rule: Rule, graph: Graph) -> tuple[set, set]:
    """Every delta a rule would make on `graph`: `(inserts, deletes)`, over all its matches. A judge is
    add-only; a rule with `remove` edits is an action (doc/notes/rule_triples.md §6)."""
    inserts: set = set()
    deletes: set = set()
    for binding in match(rule.when, graph):
        for e in rule.then:
            t = _instantiate(e.triple, binding)
            if t is None:
                continue
            if e.op == "add":
                inserts.add(t)
            elif e.op == "remove":
                deletes.add(t)
    return inserts, deletes


def step(rules: list, facts) -> set:
    """One **pass** over the rules, in order: each rule's deltas applied to the state as the previous
    rule left it. The order is the **schedule** -- a machine reacts internally *before* it ships -- and
    one pass is the **hour** of a timed run (doc/notes/assembly.md)."""
    state = set(facts)
    for rule in rules:
        inserts, deletes = apply(rule, _graph(state))
        state |= inserts
        state -= deletes
    return state


def run(rules: list, facts, rounds: int = 64) -> set:
    """The **run** verb: `step` to a **fixpoint**; returns the new triples.

    A machine with **flow** -- one rule's output feeding another's input -- is a **fixpoint**, not a DAG;
    the engine's ordered judge layer (D38) refuses a rule that reads what it writes (`has` -> `has`), so a
    flow rule is not a judge. Where a flow must be exact and unbounded that is a **tool** (D59); where
    *time* matters, the fixpoint is replaced by **N steps** (an hour each) -- the same rules, a different
    run."""
    original = set(facts)
    state = set(facts)
    for _ in range(rounds):
        nxt = step(rules, state)
        if nxt == state:
            break
        state = nxt
    return state - original


def _graph(triples) -> Graph:
    g = Graph()
    for t in triples:
        g.add(t)
    return g


def tier(rule: Rule) -> str:
    """The rule's composable fragment (doc/notes/rule_ir.md §3). A condition of plain triple patterns
    is **F0** -- the whole point of building the rule from triples is that the tier is a property of the
    pattern, not a guess about a string."""
    return "F0"
