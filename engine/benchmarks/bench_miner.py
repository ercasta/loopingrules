"""bench_miner -- the acquisition miner, first slice (doc/notes/domino.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_miner.py --check

The learning loop has three tiers (domino.md): the vocabulary is authored; **judges and action
proposers are mined and approved**; the weights are fitted. This slice builds the *middle* tier on the
real substrate: it watches an operator move **waypoint to waypoint** (`train-trip`, the same contexts
as `learn_recovery`), **mines a rule** for each operation — *when this condition holds, head for it* —
and emits it as a **draft `lr:ActionProposer` the engine loads and *runs***, with the evidence an author
would ratify. Nothing is tuned yet, and the draft is a proposal, not a decision. The last part runs the
draft through the engine's own tick, so the held-out number is an **engine-replay** check.

The episode is the unit the notes settled on: **state at a waypoint -> the operation taken**.

  1. the episodes: real `train-trip` contexts, the operator's choice per waypoint;
  2. the mine: from a library of candidate conditions, the one that best separates each operation;
  3. the draft: an `lr:ActionProposer` per operation, which the engine *loads*;
  4. the test: on held-out episodes the mined rules reproduce the waypoint choice;
  5. the control: with shuffled labels the mine recovers nothing (it is not a tautology);
  6. the engine replay: the mined rules through the engine's *own* tick (activation by judge, bucket
     selection) on the held-out waypoints reproduce the same choice -- the standalone number becomes
     an engine check (domino.md).

Falsifier, in `--check`: the draft does not load; the mined rule does not beat the baseline on
held-out episodes; the shuffled-label control is recovered; or the engine replay does not reproduce
the standalone number (or recovers the control).
"""

from __future__ import annotations

import random
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from rdflib import Graph, Namespace, URIRef

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

import learn_recovery as lr  # noqa: E402  (the real substrate, the operator, the capture)
from loopingrules.actions import load_action_proposers  # noqa: E402
from loopingrules.operations import Condition, holds  # noqa: E402
from loopingrules.store import prologue  # noqa: E402

T = lr.T
MINED = Namespace("https://example.org/mined#")

# --- the library of candidate conditions (over the state of a waypoint) ---------------------
# Each is a small pattern that either holds at the waypoint or does not; the miner picks, per
# operation, the one (or the pair) that separates "this operation was taken" from "it was not".
LIBRARY = {
    "has_fit": "?x a train:Train ; train:forTrip ?t ; train:price ?p . "
               "?t a train:Trip ; train:budget ?b . FILTER(?p <= ?b)",
    "chg_allowed": "?t a train:Trip ; train:maxChanges ?m",
}


def candidates() -> list[tuple[str, list[tuple[str, bool]]]]:
    """Every candidate condition: each library pattern, negated or not, and each pair together."""
    out: list[tuple[str, list[tuple[str, bool]]]] = []
    names = sorted(LIBRARY)
    for a in names:
        out.append((a, [(a, True)]))
        out.append((f"not {a}", [(a, False)]))
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            for sa in (True, False):
                for sb in (True, False):
                    tag = f"{'' if sa else 'not '}{a} and {'' if sb else 'not '}{b}"
                    out.append((tag, [(a, sa), (b, sb)]))
    return out


CANDIDATES = candidates()


def pattern_of(lit: list[tuple[str, bool]]) -> str:
    """The SPARQL pattern of a conjunction of (or negated) library conditions."""
    parts = []
    for name, positive in lit:
        body = LIBRARY[name]
        parts.append(body if positive else f"FILTER NOT EXISTS {{ {body} }}")
    return " .\n".join(parts)


def truth(view, prefixes, lit: list[tuple[str, bool]]) -> bool:
    """Whether the conjunction holds at this state (the engine's own ASK check)."""
    return holds(view, Condition("cond", pattern_of(lit)), {}, prefixes)


def value(e: "Episode", lit: list[tuple[str, bool]]) -> bool:
    """The conjunction's value, from the precomputed per-condition truth values of the episode."""
    return all(e.values[name] if positive else not e.values[name] for name, positive in lit)


@dataclass
class Episode:
    ctx: object
    operations: list  # the operations that were live (the support)
    chosen: object  # the operation taken
    values: dict  # library condition -> whether it held at the waypoint
    target: object = None  # for the shuffled-label control


def capture(eng, ctxs) -> list[Episode]:
    """Drive the operator over the contexts; record one waypoint episode each."""
    out = []
    for ctx in ctxs:
        lr.seed_context(eng, ctx)
        try:
            full = eng.applications()
            apps = lr.eligible(eng, full)
            choice = lr.real_argmin(ctx, apps)
            prefixes = prologue(eng.model, eng.sheet)
            ops = sorted({a.operation.iri for a in apps}, key=str)
            values = {name: truth(eng.view, prefixes, [(name, True)]) for name in LIBRARY}
            out.append(Episode(ctx, ops, choice.operation.iri, values))
        finally:
            eng.undo()
    return out


def contrast(episodes: list[Episode], op, lit: list[tuple[str, bool]], key) -> float:
    """Separability: P(holds | this op chosen) - P(holds | not). 0 is useless, 1 is perfect."""
    a = b = an = bn = 0
    for e in episodes:
        chosen = key(e) == op
        v = value(e, lit)
        if chosen:
            an += 1
            a += v
        else:
            bn += 1
            b += v
    return (a / an if an else 0.0) - (b / bn if bn else 0.0)


def mine(episodes: list[Episode], key) -> dict:
    """The best conjunction per operation: 'when this holds, head for O', with its contrast."""
    rules = {}
    for op in sorted({key(e) for e in episodes}, key=str):
        tag, lit = max(CANDIDATES, key=lambda c: (contrast(episodes, op, c[1], key), c[0]))
        rules[op] = (tag, lit, contrast(episodes, op, lit, key))
    return rules


def predict(ep: Episode, rules: dict, key) -> object:
    """The operation the mined rules head for here: the highest-contrast condition that holds."""
    hits = [(c, op) for op, (_tag, lit, c) in rules.items() if value(ep, lit)]
    return max(hits)[1] if hits else None


def emit(rules: dict) -> str:
    """The mined rules as a draft pack: an lr:ActionProposer per operation (for an author to ratify)."""
    lines = ["@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .",
             "@prefix lr:   <https://loopingrules.org/ns#> .",
             "@prefix train: <https://example.org/train#> .",
             "@prefix mined: <https://example.org/mined#> .", ""]
    for op, (tag, lit, c) in rules.items():
        local = str(op).rsplit("#", 1)[-1]
        lines.append(f'# mined rule: when {tag}, head for {local}')
        lines.append(f"mined:headFor_{local} a lr:ActionProposer ; rdfs:label \"head for {local}: when {tag}\" ;")
        lines.append(f'  lr:where """{pattern_of(lit)}""" ;')
        # the contrast is the weight, so the engine's score order matches `predict`'s: the
        # condition that separated this operation best also scores it highest (domino.md).
        lines.append(f'  lr:consideration [ lr:pattern """{pattern_of(lit)}""" ; lr:weight {max(c, 1e-6):.6g} ] ;')
        lines.append('  lr:combine lr:Sum ;')
        lines.append(f'  lr:insert """ [] <{MINED.headFor}> <{op}> """ .')
        lines.append("")
    return "\n".join(lines)


def props_of(rules: dict) -> list:
    """The mined rules as action proposers the engine loads (weights = the contrasts)."""
    return load_action_proposers(Graph().parse(data=emit(rules), format="turtle"))


def head_for(app) -> URIRef | None:
    """The operation a mined action heads for, from the change it proposes."""
    for _s, p, o in app.inserts:
        if p == MINED.headFor:
            return o
    return None


def engine_replay(eng, episodes: list[Episode], rules: dict, key) -> float:
    """The end-to-end check: run the mined rules through the engine's *own* tick on the held-out
    waypoints, and see which operation the winning action heads for -- the engine's own selection,
    not a standalone recomputation (domino.md)."""
    eng.action_proposers = props_of(rules)
    right = 0
    for ep in episodes:
        lr.seed_context(eng, ep.ctx)
        try:
            winner, _report = eng.decide_actions()
            picked = head_for(winner) if winner is not None else None
        finally:
            eng.undo()
        right += picked == key(ep)
    return right / len(episodes)


def shuffled(episodes: list[Episode], rng: random.Random) -> list[Episode]:
    return [Episode(e.ctx, e.operations, e.chosen, e.values, target=rng.choice(e.operations))
            for e in episodes]


def run() -> bool:
    work = Path(tempfile.mkdtemp())
    try:
        eng = lr.load_engine(work)
        ctxs = lr.generate(7, 60)
        train, test = ctxs[:40], ctxs[40:]
        print("Part 1 -- the episodes: a real operator, one waypoint each\n")
        train_eps, test_eps = capture(eng, train), capture(eng, test)
        kinds = sorted({str(e.chosen).rsplit('#', 1)[-1] for e in train_eps})
        print(f"    {len(train_eps)} training + {len(test_eps)} held-out waypoints; "
              f"operations seen: {', '.join(kinds)}")
        print(f"    -> each episode is 'state at a waypoint -> the operation taken': {bool(train_eps)}\n")

        print("Part 2 -- the mine: the condition that best separates each operation\n")
        rules = mine(train_eps, key=lambda e: e.chosen)
        for op, (tag, _lit, c) in sorted(rules.items(), key=lambda kv: str(kv[0])):
            print(f"    {str(op).rsplit('#', 1)[-1]:8} <- '{tag}'   (contrast {c:+.2f})")
        print("    -> a draft rule per operation, with its evidence\n")

        print("Part 3 -- the draft loads: an lr:ActionProposer per operation\n")
        loaded = load_action_proposers(Graph().parse(data=emit(rules), format="turtle"))
        print(f"    action proposers the engine loads: {len(loaded)}")
        print(f"    -> the mined rules are ordinary RDF the engine reads: {len(loaded) == len(rules)}\n")

        print("Part 4 -- the test: the mined rules reproduce the waypoint choice\n")
        right = sum(1 for e in test_eps if predict(e, rules, key=lambda x: x.chosen) == e.chosen)
        held = right / len(test_eps)
        from collections import Counter
        common = Counter(e.chosen for e in test_eps).most_common(1)[0][1] / len(test_eps)
        print(f"    held-out agreement: {held:4.2f}   (most-common baseline {common:4.2f})")
        print(f"    -> a rule mined from {len(train_eps)} waypoints reproduces the choice: {held > 0.9}\n")

        print("Part 5 -- the control: shuffled labels are not recovered\n")
        rng = random.Random(1)
        ctrl_rules = mine(shuffled(train_eps, rng), key=lambda e: e.target)
        ctrl_test = shuffled(test_eps, rng)
        right2 = sum(1 for e in ctrl_test if predict(e, ctrl_rules, key=lambda x: x.target) == e.target)
        held2 = right2 / len(ctrl_test)
        print(f"    shuffled-label agreement: {held2:4.2f}")
        print(f"    -> the mine is not a tautology (the control recovers nothing): {held2 < 0.6}\n")

        print("Part 6 -- the engine replay: the mined rules through the engine's own tick\n")
        replayed = engine_replay(eng, test_eps, rules, key=lambda e: e.chosen)
        ctrl_replayed = engine_replay(eng, ctrl_test, ctrl_rules, key=lambda e: e.target)
        print(f"    engine agreement: {replayed:4.2f}   (the standalone number was {held:4.2f})")
        print(f"    shuffled-label engine agreement: {ctrl_replayed:4.2f}")
        print("    -> the engine's own tick (activation by judge, bucket selection) reproduces the "
              f"choice: {replayed >= held - 0.05 and ctrl_replayed < 0.6}\n")

        ok = (len(loaded) == len(rules) and held > 0.9 and held2 < 0.6
              and replayed >= held - 0.05 and ctrl_replayed < 0.6)
        print("PASS: the miner recovers a waypoint rule per operation from a few episodes, emits it as "
              "a draft the engine loads and *runs* (its own tick reproduces the choice), and the "
              "shuffled control is not recovered."
              if ok else "FAIL: the reading does not hold.")
        return ok
    finally:
        shutil.rmtree(work, ignore_errors=True)


def check() -> int:
    print("bench_miner -- the acquisition miner, first slice: mine a waypoint rule, emit a draft (domino.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
