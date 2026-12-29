"""Experts and pools: a hierarchical router over the owners of operations.

An **expert** is a redistributable bundle that *owns* a set of operations and *raises a
hand* — by cheap triggers — when it might want to intervene. A **pool** has members
(experts or other pools) and **pool controllers** that rank the members that raised a hand:
each controller decides *who to trust* in this situation, **not which candidate**, and the
pool sums their weighted scores. A controller may also return a per-member **intensity** —
how strongly that member's hand rises — and a node's intensity (`lr:intensity`) rides its
hand up to its parent: trust is the pool's opinion, intensity is the demand from below. The
tick walks the tree top-down, in the controllers' order; the winning leaf's operations are
the candidates, and each is then checked, vetoed and applied exactly as before.

This generalizes D34 (rank the operations, then match only the winner) from operations to
their *owners*, and nests it. It reuses proposers' triggers (the "cheap rule", D35) and the
controller machinery (many weighted scorers, summed, D23/D34).

    ar:provideExpert a lr:Expert ; rdfs:label "provide" ;
      lr:owns ar:select ;
      lr:handRaise [ lr:predicate rdf:type ; lr:object ar:Design ; lr:on lr:state ] ;
      lr:weight 3 .                                  # a term a controller may read

    ar:designPool a lr:Pool ; lr:member ar:provideExpert , ar:repairExpert .

    # Controllers name the pool they score, so a pack adds one without editing the pool.
    ar:trustByWeight a lr:PoolController ; lr:pool ar:designPool ; lr:weight 1 ;
      lr:query \"\"\"SELECT ?expert ?score WHERE {
        GRAPH lr:hands { lr:this lr:expert ?expert . ?expert lr:weight ?score } }\"\"\" .
    ar:preferOnPrem a lr:PoolController ; lr:pool ar:designPool ; lr:weight 2 ;
      lr:query \"\"\"…\"\"\" .

GRAPH lr:hands carries `lr:this lr:pool <pool>` and, for every member that raised a hand,
`lr:this lr:expert <m>` plus the member's own triples (its *manifest*: label, weight,
capability, cost, ...), so a controller can score "who to trust" from the state and the
manifest. This is the one place definitions are readable by a controller, scoped to the
experts being ranked.

Nothing here changes a model without a pool: with no `lr:Pool` the tick is exactly D34/D36.

Design: doc/notes/experts.md (not a committed vocabulary yet).
"""

from __future__ import annotations

from dataclasses import dataclass

from rdflib import RDF, RDFS, Graph, URIRef
from rdflib.term import Node

from .security import check_query
from .store import prepared, prologue
from .vocab import LR

CHANGE = "change"
STATE = "state"


@dataclass(frozen=True)
class Trigger:
    """A cheap rule: a triple pattern with constants (lr:subject / lr:predicate / lr:object), fired
    when the tick's change touched it (lr:change, the default) or while it holds (lr:state)."""
    s: Node | None
    p: Node | None
    o: Node | None
    on: str = CHANGE

    def matches(self, t) -> bool:
        return all(x is None or x == y for x, y in zip((self.s, self.p, self.o), t))


def fires(trig: Trigger, view: Graph, change) -> bool:
    """Whether one hand-trigger fires: a triple matches the view (lr:state), or the tick's
    change touched a matching triple (lr:change; `change` None means unknown, so it fires)."""
    if trig.on == STATE:
        return next(iter(view.triples((trig.s, trig.p, trig.o))), None) is not None
    if change is None:
        return True
    return any(trig.matches(t) for t in change)


def _hands(g: Graph, iri, who: str) -> tuple:
    out = []
    for node in g.objects(iri, LR.handRaise):
        s, p, o = g.value(node, LR.subject), g.value(node, LR.predicate), g.value(node, LR.object)
        if s is p is o is None:
            raise ValueError(f"{who}: lr:handRaise needs a subject, a predicate or an object")
        if p is not None and not isinstance(p, URIRef):
            raise ValueError(f"{who}: lr:handRaise's predicate must be an IRI")
        on = g.value(node, LR.on)
        if on not in (None, LR.change, LR.state):
            raise ValueError(f"{who}: lr:on must be lr:change or lr:state")
        out.append(Trigger(s, p, o, STATE if on == LR.state else CHANGE))
    return tuple(sorted(out, key=repr))


def _number(g: Graph, iri, who: str, default: float, prop=None):
    v = g.value(iri, prop if prop is not None else LR.weight)
    if v is None:
        return default
    try:
        return float(v.toPython())
    except (TypeError, ValueError, AttributeError):
        raise ValueError(f"{who}: {g.namespace_manager.normalizeUri(prop if prop is not None else LR.weight)} "
                         "must be a number")


def _active(g: Graph, iri) -> bool:
    v = g.value(iri, LR.active)
    return True if v is None else bool(v.toPython())


@dataclass
class Expert:
    iri: URIRef
    name: str
    owns: tuple = ()       # the operation IRIs it owns
    hands: tuple = ()      # Trigger: the cheap rules that raise its hand
    weight: float = 0.0    # its default trust (a pool controller may read it)
    intensity: float = 1.0  # its declared hand intensity (lr:intensity; what its parent reads)
    layer: str | None = None

    def raises(self, view: Graph, change) -> bool:
        # No hand declared: always willing (the pool controllers still decide).
        return True if not self.hands else any(fires(h, view, change) for h in self.hands)


@dataclass
class Pool:
    iri: URIRef
    name: str
    members: tuple = ()    # expert or pool IRIs
    hands: tuple = ()      # optional: an author-declared hand on the pool itself
    weight: float = 0.0
    intensity: float = 1.0
    layer: str | None = None


@dataclass
class PoolController:
    iri: URIRef
    name: str
    query: str             # SELECT ?expert ?score over the state and GRAPH lr:hands
    pools: tuple = ()      # the pool IRIs it scores (lr:pool)
    weight: float = 1.0
    active: bool = True
    layer: str | None = None


def load_experts(g: Graph, layer: str | None = None):
    """(experts, pools, controllers) declared in one source, keyed by IRI. Names that
    reference other sources are resolved by the engine, which sees them all."""
    def label(iri) -> str:
        l = g.value(iri, RDFS.label)
        return str(l) if l else g.namespace_manager.normalizeUri(iri)

    controllers: dict = {}
    for iri in sorted(set(g.subjects(RDF.type, LR.PoolController)), key=str):
        who = f"pool controller {label(iri)}"
        q = g.value(iri, LR.query)
        if q is None:
            raise ValueError(f"{who} has no lr:query")
        text = prologue(g) + str(q)
        check_query(text, who)
        if prepared(text).algebra.name != "SelectQuery":
            raise ValueError(f"{who}: lr:query must be a SELECT returning ?expert ?score")
        controllers[iri] = PoolController(
            iri, who, str(q), tuple(sorted(set(g.objects(iri, LR.pool)), key=str)),
            _number(g, iri, who, 1.0), _active(g, iri), layer)

    pool_iris = set(g.subjects(RDF.type, LR.Pool))
    experts: dict = {}
    for iri in sorted(set(g.subjects(RDF.type, LR.Expert)) - pool_iris, key=str):
        who = f"expert {label(iri)}"
        experts[iri] = Expert(iri, who, tuple(sorted(set(g.objects(iri, LR.owns)), key=str)),
                              _hands(g, iri, who), _number(g, iri, who, 0.0),
                              _number(g, iri, who, 1.0, LR.intensity), layer)

    pools: dict = {}
    for iri in sorted(pool_iris, key=str):
        who = f"pool {label(iri)}"
        pools[iri] = Pool(iri, who, tuple(sorted(set(g.objects(iri, LR.member)), key=str)),
                          _hands(g, iri, who), _number(g, iri, who, 0.0),
                          _number(g, iri, who, 1.0, LR.intensity), layer)
    return experts, pools, controllers


def root_of(pools: dict) -> URIRef | None:
    """The one pool that isn't a member of another pool (a tree has exactly one root)."""
    if not pools:
        return None
    nested = {m for p in pools.values() for m in p.members if m in pools}
    roots = sorted((iri for iri in pools if iri not in nested), key=str)
    if not roots:
        raise ValueError("the expert pools form a cycle: "
                         + ", ".join(p.name for p in sorted(pools.values(), key=lambda p: p.name)))
    if len(roots) > 1:
        raise ValueError("more than one root pool (a pool may not be both a root and a member): "
                         + ", ".join(pools[r].name for r in roots))
    return roots[0]
