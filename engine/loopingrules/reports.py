"""The per-tick selection report: what was consulted, and each candidate's fate (D35's shape).

Kept small and shared. The action-proposer tick (`Engine.decide_actions`, doc/notes/domino.md)
returns one, and `StepResult` carries it to the UI and the activity log.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Record:
    """One candidate reaching the selection, for provenance: who proposed it, what, and its fate."""
    proposer: str
    operation: str
    bindings: dict
    score: float
    probability: float = 1.0
    status: str = "not checked"  # chosen / not checked / invalid: <why>


@dataclass
class TickReport:
    consulted: list[str] = field(default_factory=list)
    records: list[Record] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
