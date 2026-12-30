"""The per-tick selection report: what was consulted, and each candidate's fate (D35's shape).

Kept small and shared. The action-proposer tick (`Engine.decide_actions`, doc/notes/domino.md)
returns one, and `StepResult` carries it to the UI and the activity log.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Record:
    """One candidate reaching the selection, for provenance: who proposed it, what, and its fate.

    The last three fields are the *explanation* (doc/notes/domino.md): the proposer's authored gloss,
    the judges whose firing woke it, and the score pointed at piece by piece. They are structured, so
    the same evidence reaches the UI, the activity log and (later) the authoring pipeline.
    """

    proposer: str
    operation: str
    bindings: dict
    score: float
    probability: float = 1.0
    status: str = "not checked"  # chosen / not checked / invalid: <why>
    comment: str = ""                      # the proposer's rdfs:comment
    woken_by: list = field(default_factory=list)  # (judge name, judge comment) that had output
    reasons: list = field(default_factory=list)   # (consideration label, contribution)


@dataclass
class TickReport:
    consulted: list[str] = field(default_factory=list)
    records: list[Record] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    # the fallback's chain (doc/notes/translations.md): the translations a stalled tick read through,
    # in order. Empty when the tick matched exactly. The decision's explanation, not a triple's.
    translated: list[str] = field(default_factory=list)
    # the search that found that chain (doc/notes/interpretations.md §5): how many states it explored
    # and pruned. The winning chain is kept; the speculative tree is not. Zero when no search ran.
    explored: int = 0
    pruned: int = 0
