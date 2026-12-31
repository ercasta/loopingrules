"""Matching operation patterns on a pyoxigraph mirror of sheet + knowledge (optional).

rdflib evaluates SPARQL in pure Python, and operation patterns (D23) with nested
FILTER NOT EXISTS over knowledge are where autopilot spends most of its time.
pyoxigraph evaluates the same patterns natively, 8-15x faster on the benchmarks.

- Only operation WHEREs run here. Postconditions (lr:ensures) and SHACL read
  per-application overlays and stay on rdflib.
- The mirror holds the knowledge, loaded once, and is synced with the sheet before
  each enumeration by diffing it against the last snapshot. That's O(sheet), but it
  can't miss a write path (edits, tools, undo, acks).
- Terms map back to the very rdflib terms they came from, so templates instantiate
  exactly what is in the sheet.
- Patterns are security-checked at load time (security.check_query) as before.

pyoxigraph is a native module: it is optional (`pip install loopingrules[fast]`),
and some builds are blocked by Windows Smart App Control. When it is missing or
can't load, `make_matcher` returns the rdflib matcher. LR_MATCHER=rdflib forces it.
"""

from __future__ import annotations

import os
from typing import Protocol

from rdflib import BNode, Graph, Literal, URIRef
from rdflib.term import Node

try:
    import pyoxigraph as ox
    _missing = ""
except ImportError as e:  # not installed, or its DLL blocked (Smart App Control raises ImportError too)
    ox = None
    _missing = ("pyoxigraph is not installed" if isinstance(e, ModuleNotFoundError)
                else f"pyoxigraph can't load ({e}); on Windows, try pyoxigraph==0.5.0")

_XSD_STRING = "http://www.w3.org/2001/XMLSchema#string"


class Matcher(Protocol):
    def solutions(self, where: str, prefixes: str) -> list[dict[str, Node]]: ...
    def holds(self, ask: str, bindings: dict[str, Node], prefixes: str) -> bool: ...


class RdflibMatcher:
    """Evaluates patterns on an rdflib graph (the sheet + knowledge view)."""

    def __init__(self, graph: Graph):
        self.graph = graph

    def solutions(self, where, prefixes):
        from .operations import _solutions
        return _solutions(self.graph, where, prefixes)

    def holds(self, ask, bindings, prefixes):
        from .operations import _holds
        return _holds(self.graph, ask, bindings, prefixes)

    def number(self, where, expression, bindings, prefixes):
        from .actions import _number
        return _number(self.graph, where, expression, bindings, prefixes)


class Mirror:
    """A pyoxigraph store kept equal to sheet + knowledge + derived triples (D38)."""

    def __init__(self, knowledge: Graph):
        self.store = ox.Store()
        self.knowledge = set(knowledge)
        self.back: dict = {}  # oxigraph term (as stored) -> the rdflib term it came from
        self.to: dict = {}  # rdflib literal -> its oxigraph term, as stored
        self._canon = ox.Store()  # to learn how the store writes a typed literal
        self.store.bulk_extend(ox.Quad(*map(self._to, t)) for t in self.knowledge)
        self.snapshot: set = set()
        self.synced = False  # the first sync diffs the whole sheet
        self.unsupported: set[str] = set()  # queries oxigraph can't parse: they run on rdflib
        self.scope: dict[str, set[str]] = {}  # pattern -> its in-scope variables
        self._fallback: RdflibMatcher | None = None
        self.derived: set = set()  # the derived triples it holds (D38)
        self.memory: set = set()  # the memory triples it holds (D58)

    # --- terms ---------------------------------------------------------------
    def _to(self, t: Node):
        if isinstance(t, URIRef):
            o = ox.NamedNode(str(t))
        elif isinstance(t, BNode):
            o = ox.BlankNode(str(t))
        elif isinstance(t, Literal):
            if t.language:
                o = ox.Literal(str(t), language=t.language)
            elif t.datatype is not None:
                o = self.to.get(t)
                if o is None:
                    o = self.to[t] = self._canonical(ox.Literal(str(t), datatype=ox.NamedNode(str(t.datatype))))
            else:
                o = ox.Literal(str(t))
        else:
            raise TypeError(f"unsupported term {t!r}")
        self.back.setdefault(o, t)
        return o

    def _canonical(self, lit):
        """The store writes some typed literals in canonical form ("1.50"^^xsd:decimal as
        "1.5"), so the term it returns is not the one it was given. Two sheet literals
        with the same canonical form are one term in the mirror (rare: not handled)."""
        x = ox.NamedNode("urn:lr:canon")
        self._canon.add(ox.Quad(x, x, lit))
        (q,) = list(self._canon)
        self._canon.remove(q)
        return q.object

    def _from(self, o) -> Node:
        t = self.back.get(o)
        if t is not None:
            return t
        # A term a query produced (a GROUP BY value, a fresh literal) is not in `back` yet:
        # memoize it, or every construct that returns it builds a fresh rdflib term (the
        # conversion dwarfs the query itself -- dev-loop speed).
        if isinstance(o, ox.NamedNode):
            t = URIRef(o.value)
        elif isinstance(o, ox.BlankNode):
            t = BNode(o.value)
        elif o.language:
            t = Literal(o.value, lang=o.language)
        else:
            dt = o.datatype.value
            t = Literal(o.value, datatype=None if dt == _XSD_STRING else URIRef(dt))
        self.back[o] = t
        return t

    # --- sync ----------------------------------------------------------------
    def sync(self, sheet: Graph, view: Graph, change: tuple[set, set] | None = None) -> "Mirror":
        """Bring the mirror up to the sheet: from `change` (added, removed) since the last
        sync when the engine recorded it (D33), else by diffing the whole sheet."""
        if change is None or not self.synced:
            current = set(sheet)
            added, removed = current - self.snapshot, self.snapshot - current
            self.snapshot = current
        else:
            added, removed = change
            self.snapshot |= added
            self.snapshot -= removed
        for t in added:
            self.store.add(ox.Quad(*map(self._to, t)))
        for t in removed:
            if t not in self.knowledge and t not in self.derived and t not in self.memory:
                self.store.remove(ox.Quad(*map(self._to, t)))
        self.synced = True
        self._fallback = RdflibMatcher(view)
        return self

    def sync_derived(self, added: set, removed: set) -> None:
        """Derived triples that appeared or disappeared (D38). One also in the sheet or the
        knowledge stays."""
        for t in added:
            self.derived.add(t)
            self.store.add(ox.Quad(*map(self._to, t)))
        for t in removed:
            self.derived.discard(t)
            if t not in self.knowledge and t not in self.snapshot and t not in self.memory:
                self.store.remove(ox.Quad(*map(self._to, t)))

    def sync_memory(self, added: set, removed: set) -> None:
        """Memory triples that appeared or disappeared (D58). Like the derived ones, but from
        the journal rather than a query; a triple the sheet or a judge also holds stays."""
        for t in added:
            self.memory.add(t)
            self.store.add(ox.Quad(*map(self._to, t)))
        for t in removed:
            self.memory.discard(t)
            if t not in self.knowledge and t not in self.snapshot and t not in self.derived:
                self.store.remove(ox.Quad(*map(self._to, t)))

    def construct(self, text: str) -> set | None:
        """A CONSTRUCT's triples, as rdflib terms; None if oxigraph can't run it."""
        result = self._query(text)
        if result is None:
            return None
        return {(self._from(t.subject), self._from(t.predicate), self._from(t.object)) for t in result}

    # --- queries -------------------------------------------------------------
    def _query(self, text: str, **kw):
        if text in self.unsupported:
            return None
        try:
            return self.store.query(text, **kw)
        except SyntaxError:
            self.unsupported.add(text)
            return None

    def _bind(self, pattern: str, prefixes: str, bindings: dict,
              scope: set | None = None) -> tuple[str, dict] | None:
        """How to bind `bindings` in `pattern`, as rdflib's initBindings do: everywhere.

        - Variables in scope go in as oxigraph substitutions, which bind them inside
          UNION branches too. (A VALUES join is evaluated after the union: a step with a
          UNION took 31 ms instead of 0.4.)
        - oxigraph refuses substitutions for variables not in scope, e.g. ones that only
          appear inside FILTER NOT EXISTS: those are joined in with VALUES, which reaches
          the filters.
        `scope` overrides what "in scope" means: a query whose projection names none of the
        pattern's variables (the consideration's `lr:value`) binds them all with VALUES.
        Returns (VALUES text, substitutions), or None if a blank node would need VALUES.
        """
        if not bindings:
            return "", {}
        if scope is None:
            if pattern not in self.scope:
                res = self._query(f"{prefixes}SELECT * WHERE {{ {pattern} }} LIMIT 0")
                self.scope[pattern] = {v.value for v in res.variables} if res is not None else set()
            scope = self.scope[pattern]
        subs = {ox.Variable(k): self._to(v) for k, v in bindings.items() if k in scope}
        rest = sorted(k for k in bindings if k not in scope)
        if any(isinstance(bindings[k], BNode) for k in rest):
            return None
        values = ""
        if rest:
            row = " ".join(str(self._to(bindings[k])) for k in rest)
            values = f"VALUES ({' '.join('?' + k for k in rest)}) {{ ({row}) }}\n"
        return values, subs

    def solutions(self, where, prefixes, bindings=None):
        """With `bindings` (a step), None when oxigraph can't answer: the caller falls back."""
        bound = self._bind(where, prefixes, bindings or {})
        res = None
        if bound is not None:
            res = self._query(f"{prefixes}SELECT * WHERE {{ {bound[0]}{where} }}", substitutions=bound[1])
        if res is None:
            return None if bindings is not None else self._fallback.solutions(where, prefixes)
        names = [v.value for v in res.variables]
        out = []
        for sol in res:
            row = {}
            for n in names:
                v = sol[n]
                if v is not None:
                    row[n] = self._from(v)
            out.append(row)
        return out

    def holds(self, ask, bindings, prefixes):
        if not self.synced:  # before the first sync the mirror holds only the knowledge
            return self._fallback.holds(ask, bindings, prefixes)
        bound = self._bind(ask, prefixes, bindings)
        res = None
        if bound is not None:
            res = self._query(f"{prefixes}ASK {{ {bound[0]}{ask} }}", substitutions=bound[1])
        if res is None:
            return self._fallback.holds(ask, bindings, prefixes)
        return bool(res)

    def number(self, where, expression, bindings, prefixes):
        """The value of a numeric expression where its pattern matches (`lr:value`), evaluated
        natively: 0.0 when it does not match or the value is not a number; None when oxigraph
        can't answer (or the mirror is not synced yet), so the caller falls back to rdflib. One
        consideration's score is then a single indexed query, not an rdflib evaluation -- the
        scoring hot spot."""
        if not self.synced:
            return None
        bound = self._bind(where, prefixes, bindings, scope=set())
        if bound is None:
            return None
        res = self._query(f"{prefixes}SELECT (({expression}) AS ?lr_value) WHERE {{ {bound[0]}{where} }}",
                          substitutions=bound[1])
        if res is None:
            return None
        for sol in res:
            v = sol["lr_value"]
            if v is None:
                return 0.0
            try:
                return float(self._from(v).toPython())
            except (TypeError, ValueError, AttributeError):
                return 0.0
        return 0.0


def available() -> bool:
    return ox is not None and os.environ.get("LR_MATCHER", "").lower() != "rdflib"


def describe() -> str:
    """Which matcher the engine uses, and why: for `lr` to print and for bug reports."""
    if available():
        return f"oxigraph {ox.__version__}"
    return "rdflib (" + (_missing or "LR_MATCHER=rdflib") + ")"


def make_mirror(knowledge: Graph) -> Mirror | None:
    return Mirror(knowledge) if available() else None
