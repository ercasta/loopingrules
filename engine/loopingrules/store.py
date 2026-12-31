"""Graph helpers. v0 uses rdflib Graphs directly; this module is the seam for swapping stores later."""

from __future__ import annotations

from functools import lru_cache
from typing import Callable, Iterator
from weakref import WeakKeyDictionary

from rdflib import Dataset, Graph, URIRef
from rdflib.paths import Path
from rdflib.plugins.sparql import prepareQuery
from rdflib.plugins.sparql.evaluate import evalPart
from rdflib.plugins.sparql.sparql import Query, QueryContext
from rdflib.plugins.stores.memory import Memory

Triple = tuple  # (s, p, o) of rdflib terms


def copy_graph(g: Graph) -> Graph:
    out = Graph()
    for prefix, ns in g.namespaces():
        out.bind(prefix, ns, override=True)
    out += g
    return out


class RecordingStore(Memory):
    """A memory store that records what changes in it (design D33).

    Every write goes through `add` and `remove` (bulk adds, parsing, `+=` included),
    so whoever writes (an operation, an edit, a tool, undo), the change is seen.
    `drain()` returns the net change since the last call: an add then a remove of
    the same triple cancels out.
    """

    def __init__(self):
        super().__init__()
        self._added: set = set()
        self._removed: set = set()

    def add(self, triple, context, quoted=False):  # type: ignore[override]
        if not quoted and not any(True for _ in super().triples(triple, None)):
            if triple in self._removed:
                self._removed.discard(triple)
            else:
                self._added.add(triple)
        super().add(triple, context, quoted)

    def remove(self, triple_pattern, context=None):  # type: ignore[override]
        for t, _ in list(super().triples(triple_pattern, None)):
            if t in self._added:
                self._added.discard(t)
            else:
                self._removed.add(t)
        super().remove(triple_pattern, context)

    def drain(self) -> tuple[set, set]:
        """(added, removed) since the last drain."""
        out = (self._added, self._removed)
        self._added, self._removed = set(), set()
        return out


def recording_copy(g: Graph) -> Graph:
    """`g`'s triples and prefixes in a graph whose store records changes; nothing recorded yet."""
    out = Graph(store=RecordingStore(), identifier=g.identifier)
    for prefix, ns in g.namespaces():
        out.bind(prefix, ns, override=True)
    out += g
    out.store.drain()
    return out


def apply_delta(g: Graph, deletes: set[Triple], inserts: set[Triple]) -> None:
    for t in deletes:
        g.remove(t)
    for t in inserts:
        g.add(t)


class Overlay(Graph):
    """`base` with some triples deleted and others added, without copying `base`.

    `base` must not change while the overlay is in use. Adding to or removing
    from the overlay only changes its own two sets, which always hold the net
    change: `deleted` ⊆ base, `added` ∩ base = ∅.
    """

    def __init__(self, base: Graph, deletes=(), inserts=()):
        super().__init__()
        self.namespace_manager = base.namespace_manager  # same prefixes in messages as the base
        self.base = base
        self.deleted: set[Triple] = set()
        self.added: set[Triple] = set()
        for t in deletes:
            self.remove(t)
        for t in inserts:
            self.add(t)

    def triples(self, pattern):  # type: ignore[override]
        s, p, o = pattern
        if isinstance(p, Path):
            for _s, _o in p.eval(self, s, o):
                yield _s, p, _o
            return
        deleted = self.deleted
        for t in self.base.triples(pattern):
            if t not in deleted:
                yield t
        for t in self.added:
            if (s is None or s == t[0]) and (p is None or p == t[1]) and (o is None or o == t[2]):
                yield t

    def __contains__(self, triple) -> bool:
        if None in triple:
            return any(True for _ in self.triples(triple))
        return triple in self.added or (triple not in self.deleted and triple in self.base)

    def __len__(self) -> int:
        return len(self.base) - len(self.deleted) + len(self.added)

    def __bool__(self) -> bool:
        # Without this, truthiness falls back to __len__, which costs O(base) on a Union;
        # pySHACL tests `if graph:` three times per validation.
        return bool(self.added) or any(True for _ in self.triples((None, None, None)))

    def add(self, triple):  # type: ignore[override]
        if triple in self.deleted:
            self.deleted.discard(triple)
        elif triple not in self.base:
            self.added.add(triple)
        return self

    def remove(self, triple):  # type: ignore[override]
        if None in triple:
            raise ValueError("Overlay.remove takes a concrete triple, not a pattern")
        if triple in self.added:
            self.added.discard(triple)
        elif triple in self.base:
            self.deleted.add(triple)
        return self


class DeltaStack:
    """A **stack of deltas** over a fixed base (doc/notes/interpretations.md §5).

    A search step is a delta -- `(deletes, inserts)` -- whether it comes from a *reading* (a
    translation) or from a *move* (an operation's application). The state at any depth is the base
    with the whole stack folded in, as an `Overlay`; the search **pushes** a step and a **surrender
    pops exactly the latest one** -- back to the immediate parent -- which is what makes the walk a
    tree. Nothing is written to the base, so the tree is virtual.
    """

    def __init__(self, base: Graph):
        self.base = base
        self.deltas: list[tuple[set, set]] = []

    def push(self, deletes=(), inserts=()) -> None:
        self.deltas.append((set(deletes), set(inserts)))

    def pop(self) -> None:
        if self.deltas:
            self.deltas.pop()

    def __len__(self) -> int:
        return len(self.deltas)

    def changes(self) -> tuple[set, set]:
        """The net (deleted, added) over the base, folding the stack in order."""
        deleted: set[Triple] = set()
        added: set[Triple] = set()
        for deletes, inserts in self.deltas:
            for t in deletes:
                if t in added:
                    added.discard(t)
                elif t in self.base:
                    deleted.add(t)
            for t in inserts:
                if t in deleted:
                    deleted.discard(t)
                elif t not in self.base:
                    added.add(t)
        return deleted, added

    def graph(self) -> Overlay:
        """The state now: an `Overlay` on the base, the base never copied."""
        deleted, added = self.changes()
        return Overlay(self.base, deleted, added)


class Union(Graph):
    """A read-only view of any number of graphs, without copying them (D28: sheet + knowledge;
    D38 derived; D58 memory). Matching, scoring and validation read through it.

    Flattened rather than nested, because the engine reads through this view constantly and a
    chain of two-graph unions made every lookup walk the whole chain.
    """

    def __init__(self, *graphs: Graph):
        super().__init__()
        self.graphs = [g for g in graphs if g is not None]
        self.namespace_manager = (self.graphs[0].namespace_manager if self.graphs
                                  else Graph().namespace_manager)

    def triples(self, pattern):  # type: ignore[override]
        s, p, o = pattern
        if isinstance(p, Path):
            for _s, _o in p.eval(self, s, o):
                yield _s, p, _o
            return
        seen: set = set()
        for g in self.graphs:
            for t in g.triples(pattern):
                if t not in seen:
                    seen.add(t)
                    yield t

    def __contains__(self, triple) -> bool:
        if None in triple:
            return any(True for _ in self.triples(triple))
        return any(triple in g for g in self.graphs)

    def __len__(self) -> int:
        seen: set = set()
        for g in self.graphs:
            seen.update(g.triples((None, None, None)))
        return len(seen)

    def __bool__(self) -> bool:  # see Overlay.__bool__: len() of a big graph is costly
        return any(len(g) for g in self.graphs)

    def add(self, triple):  # type: ignore[override]
        raise TypeError("the combined view is read-only: write to the sheet")

    def remove(self, triple):  # type: ignore[override]
        raise TypeError("the combined view is read-only: write to the sheet")


_ns_cache: "WeakKeyDictionary[Graph, dict[str, str]]" = WeakKeyDictionary()
_prologue_cache: "WeakKeyDictionary[Graph, str]" = WeakKeyDictionary()


def _namespaces(g: Graph) -> dict[str, str]:
    """A graph's prefixes as an ordered dict, computed once per graph. rdflib rebuilds the
    namespace trie on every `namespaces()` walk, and the engine asks for the same block of
    `PREFIX` lines hundreds of times a tick, so this is the cheap seam (dev-loop speed)."""
    seen = _ns_cache.get(g)
    if seen is None:
        seen = {}
        for prefix, ns in g.namespaces():
            seen.setdefault(prefix, str(ns))
        _ns_cache[g] = seen
    return seen


def forget_prefixes(*graphs: Graph) -> None:
    """Drop cached prefixes for graphs whose bindings changed (the engine binds a few at load)."""
    for g in graphs:
        _ns_cache.pop(g, None)
        _prologue_cache.pop(g, None)


def prologue(*graphs: Graph) -> str:
    """SPARQL PREFIX declarations for every prefix bound in the given graphs."""
    if len(graphs) == 1:
        text = _prologue_cache.get(graphs[0])
        if text is None:
            text = "".join(f"PREFIX {p}: <{ns}>\n" for p, ns in _namespaces(graphs[0]).items())
            _prologue_cache[graphs[0]] = text
        return text
    seen: dict[str, str] = {}
    for g in graphs:
        for prefix, ns in _namespaces(g).items():
            seen.setdefault(prefix, ns)
    return "".join(f"PREFIX {p}: <{ns}>\n" for p, ns in seen.items())


class NamedView(Graph):
    """A read-only view of `base` under another name, without copying it."""

    def __init__(self, base: Graph, identifier: URIRef):
        super().__init__(identifier=identifier)
        self._base = base

    def triples(self, pattern):  # type: ignore[override]
        return self._base.triples(pattern)

    def __len__(self) -> int:
        return len(self._base)

    def __contains__(self, triple) -> bool:
        return triple in self._base


class NamedGraphs(Dataset):
    """The named graphs a query can reach with GRAPH; each is built on first use.

    A GRAPH with any other name sees an empty graph.
    """

    def __init__(self, makers: dict[URIRef, Callable[[], Graph]]):
        super().__init__()
        self._makers = makers
        self._made: dict[URIRef, Graph] = {}

    def get_context(self, identifier, quoted=False, base=None):  # type: ignore[override]
        if identifier not in self._made:
            make = self._makers.get(identifier)
            self._made[identifier] = make() if make else Graph(identifier=identifier)
        return self._made[identifier]

    def contexts(self, triple=None):  # type: ignore[override]
        return [self.get_context(name) for name in self._makers]


def graph_of(identifier: URIRef, triples) -> Graph:
    g = Graph(identifier=identifier)
    for t in triples:
        g.add(t)
    return g


def select(query: Query, default: Graph, named: NamedGraphs) -> Iterator:
    """Run a prepared SELECT with `default` as the default graph and `named` for GRAPH.

    rdflib can only do this through a Dataset that holds every graph, which would
    mean copying the sheet for each application, so this drives the evaluator
    directly.
    """
    ctx = QueryContext(named, initBindings={})
    ctx.graph = default
    ctx.prologue = query.prologue
    return evalPart(ctx, query.algebra)["bindings"]


@lru_cache(maxsize=2048)
def prepared(text: str) -> Query:
    """Parse a SPARQL query once; rdflib otherwise re-parses the string on every call.

    Parsing was ~80% of autopilot time before this cache (see engine/benchmarks).
    """
    return prepareQuery(text)
