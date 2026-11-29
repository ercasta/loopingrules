"""The solver's code: an external proposer (design D35) for rs:solver (solver.ttl).

solver.ttl declares it (`lr:implementation "proposer.py#Solver"`, design D37): `lr run`
and `lr serve` load it once you approve it. A Python caller can also register it:
    from proposer import Solver
    Engine(project, proposers={"https://example.org/rubik/solver#solver": Solver()})

It doesn't use SPARQL: it's given only the triples its lr:reads declare (the 54
`rk:colour` triples and the faces' `rk:homeColour`),
plans the whole solve with the beginner method (examples/rubik/method.py, followed by
simulate.py), and proposes one move per tick. It keeps its plan
while the cube is where the plan expects it; otherwise (someone else turned the cube)
it plans again. A move that wasn't made (a pacer held it back) is proposed again. Once
the cube is solved it proposes rs:done.
"""

from __future__ import annotations

import sys
from pathlib import Path

from rdflib import Namespace

# simulate.py and method.py are examples/rubik's: next to this folder (examples/), or
# the project's own folder when this pack is installed in its layers/ (D37).
_here = Path(__file__).resolve().parent
RUBIK = next((d for d in (_here.parent / "rubik", _here.parent.parent) if (d / "simulate.py").is_file()),
             _here.parent / "rubik")
if str(RUBIK) not in sys.path:
    sys.path.insert(0, str(RUBIK))

import simulate  # noqa: E402  (examples/rubik)
from loopingrules.proposers import Proposal  # noqa: E402

RK = Namespace("https://example.org/rubik#")
RS = Namespace("https://example.org/rubik/solver#")
MV = Namespace("https://example.org/rubik/move#")
IRI = str(RS.solver)


class Solver:
    def __init__(self):
        self.method = simulate.stages()
        self.letter: dict | None = None  # colour -> the letter of its home face
        self.plan: list[str] = []         # moves still to make, from `at`
        self.at: dict | None = None       # the state the plan starts from
        self.expect: dict | None = None   # the state after the move it proposed last
        self.plans = 0                    # how many times it planned (for reports)

    def read(self, view) -> dict:
        if self.letter is None:
            self.letter = {c: str(f).rsplit("#", 1)[1] for f, c in view.subject_objects(RK.homeColour)}
        return {str(p).rsplit("#", 1)[1]: self.letter[c] for p, c in view.subject_objects(RK.colour)}

    def __call__(self, view):
        state = self.read(view)
        if state == simulate.SOLVED:
            self.plan, self.at, self.expect = [], None, None
            return [Proposal(RS.done, {}, 1.0)]
        if self.plan and state == self.expect:  # the move it proposed last was made
            self.plan.pop(0)
            self.at = state
        if not self.plan or state != self.at:  # new, or turned by someone else: plan again
            log: list[str] = []
            ok, why, _, _ = simulate.solve(state, self.method, log=log)
            if not ok:
                raise RuntimeError(f"the beginner method can't solve this cube: {why}")
            self.plan, self.plans, self.at = log, self.plans + 1, state
        # Propose the next move. If it isn't made (another proposer won, or a pacer held it
        # back), the cube is still at `self.at`, and the same move is proposed again.
        move = self.plan[0]
        self.expect = simulate.turn(state, move)
        return [Proposal(RS.move, {"mv": MV[move]}, 1.0)]
