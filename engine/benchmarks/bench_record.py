"""bench_record -- the acquisition record, the shared object (doc/notes/domino.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_record.py --check

The learning loop's pieces already exist; what was missing is the **one object they share**, the
*acquisition record*: a durable note of a decision -- the state's reference, the choice, and the full
**support** (every competing action). This bench shows the tick **writes** it, the miner **reads** it,
and the replay **re-runs** it, all from the record alone on the real `train-trip` substrate.

  1. the tick writes: the autopilot's action decisions land in the log, with their support;
  2. the miner reads: from the operator's records alone (no live state) the candidate weights are
     rebuilt from the journal and fit -- the support gives the not-chosen side for free;
  3. the replay re-runs: the fitted proposer, on the *reconstructed* context of each record,
     reproduces the recorded choice; a shuffled fit does not.

Falsifier, in ``--check``: the tick writes nothing; the records cannot be rebuilt from the journal; the
fit from the records does not recover the penalties; or the replay does not reproduce the choice (or a
shuffled fit does).
"""

from __future__ import annotations

import random
import shutil
import sys
import tempfile
from pathlib import Path

from rdflib import Graph, URIRef

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(HERE))

import bench_fit as bf  # noqa: E402  (the fitted action proposer, reused)
import learn_recovery as lr  # noqa: E402  (the substrate, the operator, the learner)
from loopingrules import activity  # noqa: E402
from loopingrules.actions import load_action_proposers  # noqa: E402
from loopingrules.store import prologue  # noqa: E402


def local(iri) -> str:
    return str(iri).rsplit("#", 1)[-1]


def records_of(eng, source: str) -> list[dict]:
    return [r for r in activity.read(eng.activity_path, project=eng.project) if r["source"] == source]


def fit_in_memory(eng, ctxs) -> str:
    """A proposer fit from the live episodes, to give the autopilot something sensible to do."""
    return bf.emit(lr.learn_rows(bf.rows(bf.episodes(eng, ctxs)))[len(lr.OP_FEATURES):])


def tick_writes(eng, ctxs) -> None:
    """Drive the engine's own tick over the contexts; it records each action decision."""
    for ctx in ctxs:
        lr.seed_context(eng, ctx)
        try:
            eng.decide_actions(record=True)
        finally:
            eng.undo()


def operator_writes(eng, ctxs) -> None:
    """The operator decides through the app path (D50); the same record object is written."""
    for ctx in ctxs:
        lr.seed_context(eng, ctx)
        try:
            apps = lr.eligible(eng, eng.applications())
            eng.record_decision(lr.real_argmin(ctx, apps), apps, source="manual")
        finally:
            eng.undo()


def fit_from_records(eng, records: list[dict], rng: random.Random | None = None) -> list[float]:
    """The miner's reading: rebuild every context from its record (journal replay, hash-verified),
    recompute the support's features, and fit. `rng` shuffles the choice (the control)."""
    sheet = eng.project.sheet
    rows = []
    try:
        for rec in records:
            eng.project.sheet = activity.reconstruct(eng.project, rec)  # the record is the state
            prefixes = prologue(eng.model, eng.sheet)
            support = lr.eligible_support(eng, rec["support"])
            X = lr.features_of_support(eng, prefixes, support)
            ops = [URIRef(c["operation"]) for c in support]
            y = next(i for i, c in enumerate(support)
                     if c["operation"] == rec["choice"]["operation"]
                     and c["bindings"] == rec["choice"]["bindings"])
            rows.append((ops, X, (rng.randrange(len(support)) if rng is not None else y)))
    finally:
        eng.project.sheet = sheet
    return lr.learn_rows(rows)


def replay_records(eng, records: list[dict]) -> tuple[float, int]:
    """The replay: rebuild each record's context and run the engine's tick over the fitted proposer,
    comparing the choice with the record's."""
    sheet = eng.project.sheet
    choose = [r for r in records if "train" in (r["choice"].get("bindings") or {})]
    right = 0
    try:
        for rec in choose:
            eng.project.sheet = activity.reconstruct(eng.project, rec)
            win, _report = eng.decide_actions()
            pick = bf.chosen_of(win) if win is not None else None
            right += pick is not None and f"<{pick}>" == rec["choice"]["bindings"]["train"]
    finally:
        eng.project.sheet = sheet
    return right / len(choose), len(choose)


def run() -> bool:
    work = Path(tempfile.mkdtemp())
    try:
        eng = lr.load_engine(work)
        ctxs = lr.generate(7, 60)
        train_ctx, test_ctx = ctxs[:40], ctxs[40:]

        print("Part 1 -- the tick writes: the autopilot's decisions land in the log\n")
        eng.action_proposers = load_action_proposers(
            Graph().parse(data=fit_in_memory(eng, train_ctx), format="turtle"))
        tick_writes(eng, test_ctx)
        auto = records_of(eng, "autopilot")
        one = auto[0]
        print(f"    the tick wrote {len(auto)} records over {len(test_ctx)} contexts")
        print(f"    one record: source {one['source']!r}, context tx {one['journal_tx']}, "
              f"choice {local(one['choice']['operation'])} via {one['choice'].get('proposer')!r}")
        print(f"    its support (the not-chosen side): {len(one['support'])} action(s)")
        print(f"    -> the record captures the context, the choice and the full support: {len(auto) > 0}\n")

        print("Part 2 -- the miner reads: fit from the operator's records alone\n")
        operator_writes(eng, train_ctx)
        manual_train = records_of(eng, "manual")
        weights = fit_from_records(eng, manual_train)
        cand = weights[len(lr.OP_FEATURES):]
        recovered = {f.name: cand[i] for i, f in enumerate(lr.CAND_FEATURES) if f.name in bf.USED}
        print(f"    {len(manual_train)} operator records; each context rebuilt from the journal "
              f"(hash-verified)")
        print(f"    weights fit from the records alone: { {k: round(v, 3) for k, v in recovered.items()} }")
        print(f"    -> the record is enough to fit, and the penalties come out negative: "
              f"{all(v < 0 for v in recovered.values())}\n")

        print("Part 3 -- the replay re-runs: the recorded decisions are reproduced\n")
        operator_writes(eng, test_ctx)
        manual_test = records_of(eng, "manual")[len(manual_train):]
        eng.action_proposers = load_action_proposers(
            Graph().parse(data=bf.emit(cand), format="turtle"))
        rep, n = replay_records(eng, manual_test)
        ctrl_w = fit_from_records(eng, manual_train, random.Random(1))
        eng.action_proposers = load_action_proposers(
            Graph().parse(data=bf.emit(ctrl_w[len(lr.OP_FEATURES):]), format="turtle"))
        held2, _ = replay_records(eng, manual_test)
        print(f"    the replay over {n} held-out records reproduces the choice: {rep:4.2f}")
        print(f"    a shuffled fit, replayed the same way: {held2:4.2f}")
        print(f"    -> the record is enough to re-run, and the control is not recovered: "
              f"{rep > 0.9 and held2 < 0.6}\n")

        ok = (len(auto) > 0 and all(v < 0 for v in recovered.values())
              and rep > 0.9 and held2 < 0.6)
        print("PASS: the tick writes the acquisition record; the miner reads the choice and the "
              "support from it\n  (fit from the log alone); and the replay re-runs the recorded "
              "decision, the shuffled control failing."
              if ok else "FAIL: the reading does not hold.")
        return ok
    finally:
        shutil.rmtree(work, ignore_errors=True)


def check() -> int:
    print("bench_record -- the acquisition record: the tick writes, the miner reads, the replay re-runs (domino.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
