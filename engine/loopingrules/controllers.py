"""Controllers: SPARQL SELECT queries that score (designs D20, D34, D36).

Scoring has two steps (D34):
1. Operation controllers (lr:OperationController) score operations. GRAPH lr:action
   holds only `lr:this lr:operation <op>`; they may not read lr:binds (refused at load).
2. Controllers (lr:Controller) rank the candidates of the operation step 1 chose.

Every controller reads only the current state (D36), never an application's effects:
- the default graph and GRAPH lr:before are the sheet plus knowledge;
- GRAPH lr:action describes the action:
      lr:this lr:operation <op> ; lr:binds [ lr:var "name" ; lr:value <node> ] .
GRAPH lr:inserted / lr:deleted (D20) are retired: load refuses a controller that reads
them. Named graphs are built only if a query reaches them.
"""

from __future__ import annotations

from dataclasses import dataclass

from rdflib import RDF, RDFS, BNode, Graph, Literal, URIRef, Variable

from .operations import Application
from .readsets import controller_problems
from .security import check_query
from .store import NamedGraphs, NamedView, prepared, prologue, select
from .vocab import LR

_SCORE = Variable("score")


def scoring_view(sheet: Graph, app: Application) -> NamedGraphs:
    """The named graphs every controller sees for one application."""
    def action() -> Graph:
        g = Graph(identifier=LR.action)
        g.add((LR.this, LR.operation, app.operation.iri))
        for name, value in sorted(app.bindings.items()):
            b = BNode()
            g.add((LR.this, LR.binds, b))
            g.add((b, LR.var, Literal(name)))
            g.add((b, LR.value, value))
        return g

    return NamedGraphs({
        LR.before: lambda: NamedView(sheet, LR.before),
        LR.action: action,
    })


def operation_view(sheet: Graph, op: URIRef) -> NamedGraphs:
    """The named graphs an operation controller sees for one operation (D34)."""
    def action() -> Graph:
        g = Graph(identifier=LR.action)
        g.add((LR.this, LR.operation, op))
        return g
    return NamedGraphs({LR.before: lambda: NamedView(sheet, LR.before), LR.action: action})


OPERATION = "operation"
APPLICATION = "application"


@dataclass
class Controller:
    iri: URIRef
    name: str
    query: str
    active: bool = True
    layer: str | None = None  # the controller pack it comes from, None for the project's own
    weight: float = 1.0  # lr:weight; an application's total is the sum of weight * score (D23)
    kind: str = APPLICATION  # OPERATION: an lr:OperationController (D34)

    def score(self, state: Graph, view: NamedGraphs, prefixes: str) -> float:
        """The ?score of the first row, or 0 when there is no row or no ?score."""
        row = next(iter(select(prepared(prefixes + self.query), state, view)), None)
        value = row.get(_SCORE) if row is not None else None
        if value is None:
            return 0.0
        try:
            return float(value.toPython())
        except (TypeError, ValueError, AttributeError) as e:
            raise ValueError(f"Controller {self.name}: ?score is not numeric: {value!r}") from e


def _weight(value, name: str) -> float:
    if value is None:
        return 1.0
    try:
        w = float(value.toPython())
    except (TypeError, ValueError, AttributeError):
        w = float("nan")
    if w != w or w in (float("inf"), float("-inf")):
        raise ValueError(f"Controller {name}: lr:weight must be a finite number, got {value!r}")
    return w


def load_controllers(g: Graph, layer: str | None = None) -> list[Controller]:
    out = []
    kinds = {LR.Controller: APPLICATION, LR.OperationController: OPERATION}
    for iri in sorted({s for t in kinds for s in g.subjects(RDF.type, t)}, key=str):
        both = [t for t in kinds if (iri, RDF.type, t) in g]
        label = g.value(iri, RDFS.label)
        name = str(label) if label else g.namespace_manager.normalizeUri(iri)
        if len(both) > 1:
            raise ValueError(f"Controller {name} is both an lr:Controller and an lr:OperationController")
        kind = kinds[both[0]]
        q = g.value(iri, LR.query)
        if q is None:
            raise ValueError(f"Controller {name} has no lr:query")
        active = g.value(iri, LR.active)
        check_query(prologue(g) + str(q), f"controller {name}")
        if prepared(prologue(g) + str(q)).algebra.name != "SelectQuery":
            raise ValueError(f"Controller {name}: lr:query must be a SELECT returning ?score")
        bad = controller_problems(prologue(g) + str(q), operation=kind == OPERATION)
        if bad and kind == OPERATION and bad == "reads lr:binds":
            raise ValueError(f"Operation controller {name} {bad}: it scores operations, "
                             "not applications (D34); use an lr:Controller")
        if bad:
            raise ValueError(f"Controller {name} {bad}: controllers read only the current state "
                             "and GRAPH lr:action (D36)")
        out.append(Controller(
            iri=iri,
            name=name,
            query=str(q),
            active=True if active is None else bool(active.toPython()),
            layer=layer,
            weight=_weight(g.value(iri, LR.weight), name),
            kind=kind,
        ))
    return out
