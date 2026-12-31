"""bench_conflict -- prefer engineering to tuning: where does a machine's choice live?

    engine/.venv/Scripts/python engine/benchmarks/bench_conflict.py --check

The claim under test, written **before** the numbers (doc/notes/conflict.md, assembly.md §7):

    A machine's *run* decides far less than it looks. At each tick the choice is usually made
    **without comparing proposers** -- one proposer is enabled, or a bucket or a gate separates
    them, or two proposers tie where the order cannot matter -- and a genuine **preference** (two
    proposers whose scores must be compared) is rare. So a machine should be *engineered* at
    assembly time (a gate, a token) wherever the requirement already determines the choice, and
    left to *tune* only where it does not. The preference lives **before** the run, in how the
    machine is assembled and configured -- not in a score computed while it runs.

The probe measures the **real tic-tac-toe machine** (the m,n,k packs) on two crafted single-game
positions, so every fact is deterministic:

    PREF  Alice is two moves from a line and Bob is one (a blocking threat): the first *move* tick
          has block and develop both enabled -- two proposers, different scores (a real preference).
    WIN   Alice can complete a line this move: the first move tick has winNow (override) plus block
          and develop -- a bucket decides, not a score.

Every tick of each run is classified into four kinds:

    single          one applicable action: nothing to decide (structure);
    rank            one proposer ranking its own candidates (a preference, but *internal*);
    compete-tied    two proposers, **equal** scores: no preference -- the order is arbitrary;
    compete-scored  two proposers, **different** scores: a real preference, computed at run time.

The engineering move: state the forced part **structurally** -- no blocking or developing while the
mover can win, a `FILTER` (a gate) instead of `winNow`'s **override bucket** (a priority) -- and check
the decision sequence is **byte-identical** while the competition on that tick disappears.

Falsifiers, in `--check`:
  F1  the skeleton is not structural: `compete-scored` is not rare (the choice is not mostly decided
      before the run).                                     -> the claim fails.
  F2  the gate changes the outcome (a sequence differs): the choice was real, not a priority.
  F3  the gate removes the block-vs-develop preference too: it over-reached (engineered a *guess*).
  F4  the measurement disagrees with the tick's own decision (the measurement is not the tick).
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from collections import Counter
from pathlib import Path

from rdflib import Graph

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules import search as search_mod  # noqa: E402
from loopingrules.actions import BUCKETS  # noqa: E402
from loopingrules.engine import Engine  # noqa: E402
from loopingrules.mirror import RdflibMatcher  # noqa: E402
from loopingrules.project import Project  # noqa: E402
from loopingrules.store import Union, prologue  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
TTT = EXAMPLES / "tic-tac-toe"
EPS = 1e-9           # two scores closer than this are "equal": the winner is arbitrary
GATE = " FILTER NOT EXISTS { ?g gm:winningCell ?wc }"

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ttt: <https://example.org/ttt#> . "
       "@prefix gm: <https://loopingrules.org/game#> . @prefix tn: <https://loopingrules.org/turn#> . "
       "@prefix gd: <https://loopingrules.org/grid#> . "
       "@prefix req: <https://loopingrules.org/request#> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

PLAYERS_PREF = '''
ttt:alice a tn:Player ; rdfs:label "Alice" ;
  gm:caution 1 ; gm:likes ttt:c_2_0 , ttt:c_0_2 .
ttt:bob a tn:Player ; rdfs:label "Bob" ;
  gm:caution 0 ; gm:likes ttt:c_1_1 .
ttt:g a gm:Game ; gm:board ttt:board ; tn:player ttt:alice , ttt:bob ; tn:startWith ttt:alice .
'''

# PREF: 4 moves, so it is Alice's turn; Alice (c_1_1, c_2_2) has no line to complete, Bob
# (c_0_0, c_0_1) is one move from the top row, so Alice has a blocking cell (c_0_2). Two requests
# are open (the tie / concurrency case, answered before any move).
PREF_SHEET = PFX + PLAYERS_PREF + '''
ttt:m1 a tn:Move ; tn:game ttt:g ; tn:by ttt:alice ; gm:cell ttt:c_1_1 .
ttt:m2 a tn:Move ; tn:game ttt:g ; tn:by ttt:bob   ; gm:cell ttt:c_0_0 .
ttt:m3 a tn:Move ; tn:game ttt:g ; tn:by ttt:alice ; gm:cell ttt:c_2_2 .
ttt:m4 a tn:Move ; tn:game ttt:g ; tn:by ttt:bob   ; gm:cell ttt:c_0_1 .
ttt:q1 a req:Request ; req:wants tn:turnsPlayed ; req:over ttt:g ; lr:status lr:Pending .
ttt:q2 a req:Request ; req:wants gm:mostWins ; lr:status lr:Pending .
'''

# WIN: 4 moves, Alice's turn; Alice (c_1_1, c_2_2) can complete the diagonal at c_0_0 -- winNow
# applies -- and Bob (c_1_0, c_2_0) is one move from the first column, so block applies too.
WIN_SHEET = PFX + PLAYERS_PREF + '''
ttt:m1 a tn:Move ; tn:game ttt:g ; tn:by ttt:alice ; gm:cell ttt:c_1_1 .
ttt:m2 a tn:Move ; tn:game ttt:g ; tn:by ttt:bob   ; gm:cell ttt:c_1_0 .
ttt:m3 a tn:Move ; tn:game ttt:g ; tn:by ttt:alice ; gm:cell ttt:c_2_2 .
ttt:m4 a tn:Move ; tn:game ttt:g ; tn:by ttt:bob   ; gm:cell ttt:c_2_0 .
'''


# --- the state, and the enabled transitions at it ----------------------------------------------

def _graph(triples) -> Graph:
    g = Graph()
    for t in triples:
        g.add(t)
    return g


def _base(eng: Engine) -> Graph:
    graphs = [eng.sheet]
    if len(eng.knowledge):
        graphs.append(eng.knowledge)
    if len(eng.memory):
        graphs.append(eng.memory)
    return graphs[0] if len(graphs) == 1 else Union(*graphs)


def _view(eng: Engine) -> Graph:
    """The current state as a graph: the base plus the judges' output -- the search's own `node`
    (search.py), so a proposer's `lr:listensTo` sees this state's truth."""
    prefixes = prologue(eng.model, eng.sheet)
    judges = [d for d in eng.judges if not getattr(d, "algorithm", False)]
    base = _base(eng)
    derived, fired = search_mod.derive(base, judges, prefixes)
    view = Union(base, _graph(derived)) if derived else base
    view.fired_judges = fired
    return view


def _enabled(eng: Engine) -> list:
    """Every applicable action at the current state -- the enabled transitions (candidates)."""
    view = _view(eng)
    return eng._compete(view, RdflibMatcher(view), prefixes=prologue(eng.model, eng.sheet))


def _delta(candidate) -> set:
    """A candidate's transition: the triples it would add or remove."""
    app = candidate.application
    return set(app.inserts) | set(app.deletes)


# --- what decided a tick ------------------------------------------------------------------------

def _classify(eng: Engine, candidates: list) -> tuple[str, dict, object]:
    """What decided this tick: the kind, the best score per proposer in the winning bucket, and the
    winner (the same rule the engine's `select` uses: the highest bucket, the best score within)."""
    thresholds = eng._bucket_thresholds
    for bucket in BUCKETS:
        above = [c for c in candidates
                 if c.proposer.priority == bucket
                 and c.score > (c.proposer.threshold if c.proposer.threshold is not None
                                else thresholds.get(bucket, 0.0))]
        if not above:
            continue
        best: dict = {}
        for c in above:
            best[c.proposer.name] = max(best.get(c.proposer.name, float("-inf")), c.score)
        winner = max(above, key=lambda c: c.score)
        if len(best) >= 2:
            lo, hi = min(best.values()), max(best.values())
            return ("compete-tied" if hi - lo < EPS else "compete-scored"), best, winner
        if len(above) >= 2:
            return "rank", best, winner        # one proposer, ranking its *own* candidates
        return "single", best, winner          # one applicable action: nothing to decide
    return "none", {}, None


def _play(eng: Engine, limit: int = 200) -> dict:
    """Run the machine to rest, measuring every tick. Returns the ticks and the run's status."""
    kinds: Counter = Counter()
    ticks: list = []
    for index in range(limit):
        candidates = _enabled(eng)                       # the state the tick will decide on
        if not candidates:
            return {"kinds": kinds, "ticks": ticks, "status": "done"}
        kind, best, winner = _classify(eng, candidates)
        result = eng.step()
        if result.status != "applied":
            return {"kinds": kinds, "ticks": ticks, "status": result.status}
        chosen = next((r for r in result.report.records if r.status == "chosen"), None)
        # F4: the measurement must be the tick's own decision
        assert chosen is not None and chosen.proposer == winner.proposer.name, (
            f"tick {index}: measured {winner.proposer.name}, "
            f"the engine chose {chosen.proposer if chosen else None}")
        kinds[kind] += 1
        ticks.append({"index": index, "kind": kind, "best": best,
                      "chosen": winner.proposer.name, "candidates": candidates,
                      "props": len({c.proposer.name for c in candidates}),
                      "apps": len(candidates),
                      "ref": (chosen.proposer, str(chosen.bindings.get("cell")),
                              str(chosen.bindings.get("p")), str(chosen.bindings.get("g")))})
    return {"kinds": kinds, "ticks": ticks, "status": "limit"}


# --- the app, and the engineering move: a gate instead of a bucket ------------------------------

def _app(root: Path, sheet: str, *, gate: bool = False) -> Engine:
    """A copy of tic-tac-toe with a crafted sheet -- the real packs, one game. `gate` states the
    override bucket as a **gate** (a data edit): while the mover can win (`gm:winningCell`), only
    `winNow` is enabled -- blocking and developing are not even enabled."""
    shutil.copytree(TTT, root)
    (root / "sheet.ttl").write_text(sheet, encoding="utf-8")
    if gate:
        model = root / "layers" / "game" / "model.ttl"
        text = model.read_text(encoding="utf-8")
        for anchor in ("?g tn:turnOf ?p . ?g gm:blockingCell ?cell .",
                       "?g tn:turnOf ?p . ?g gm:playable ?cell ."):
            assert text.count(anchor) == 1, f"the anchor for the gate is not unique: {anchor!r}"
            text = text.replace(anchor, anchor + GATE)
        model.write_text(text, encoding="utf-8")
    return Engine(Project.load(root, persist=False))


def _props_for_game(tick: dict) -> int:
    """The proposers enabled **for the game this tick decided in** (the rest are other games: a
    shared board runs several, and their moves are a different thing)."""
    game = tick["ref"][3]
    return len({c.proposer.name for c in tick["candidates"]
                if str(c.application.bindings.get("g")) == game})


# --- the run ------------------------------------------------------------------------------------

def run() -> bool:
    ok = True
    with tempfile.TemporaryDirectory() as d:
        pref = _play(_app(Path(d) / "pref", PREF_SHEET))

        print("Part 1 -- what decided each tick (a real tic-tac-toe position, the m,n,k packs)\n")
        print(f"    ticks                 {len(pref['ticks'])}   (the run: {pref['status']})")
        label = {
            "single": "one action applies -- nothing to decide",
            "rank": "one proposer ranking its own candidates",
            "compete-tied": "two proposers, equal scores -- order is arbitrary",
            "compete-scored": "two proposers, different scores -- a real preference",
        }
        for kind in ("single", "rank", "compete-tied", "compete-scored"):
            print(f"    {kind:15s} {pref['kinds'].get(kind, 0):3d}   {label[kind]}")
        structural = pref["kinds"].get("single", 0) + pref["kinds"].get("rank", 0)
        tied_n = pref["kinds"].get("compete-tied", 0)
        scored_n = pref["kinds"].get("compete-scored", 0)
        no_pref = structural + tied_n
        total = len(pref["ticks"])
        print(f"\n    decided without comparing proposers (structure, or a tie that cannot matter):")
        print(f"        {no_pref}/{total}")
        print(f"    a real preference had to be computed (two proposers, different scores):")
        print(f"        {scored_n}/{total}")

        tied = [t for t in pref["ticks"] if t["kind"] == "compete-tied"]
        if tied:
            pair = sorted(tied[0]["candidates"], key=lambda c: -c.score)[:2]
            disjoint = not (_delta(pair[0]) & _delta(pair[1]))
            print("\n    the tied ticks are the two *requests* (who-is-winning / how-many-turns):")
            print(f"    the tied proposers write disjoint triples: {disjoint} -- the order among them")
            print("    cannot change the result, so an equal score is not a missing preference; it is")
            print("    a choice that does not matter (concurrency, not contention).")

        print("\nPart 2 -- the two widths (they are not the same thing)\n")
        apps_max = max((t["apps"] for t in pref["ticks"]), default=0)
        props_max = max((t["props"] for t in pref["ticks"]), default=0)
        print(f"    most candidates in one tick   {apps_max}   (the search's branching)")
        print(f"    most distinct proposers        {props_max}   (the competition)")
        print("    the wide ticks are *one* proposer (`develop`) enumerating its cells -- engineering")
        print("    silence among proposers would not shrink that; only a gate on the cells would.")

        print("\nPart 3 -- the one real preference: two proposers in one bucket, decided by score\n")
        scored = [t for t in pref["ticks"] if t["kind"] == "compete-scored"]
        for t in scored[:3]:
            print(f"    tick {t['index']:3d}: "
                  f"{ {n: round(s, 3) for n, s in t['best'].items()} }  -> winner {t['chosen']}")
        pref_ok = bool(scored) and all(set(t["best"]) == {"block", "develop"} for t in scored)
        print(f"    the preference is block vs develop, by score: {pref_ok}")
        print("    (block scores the mover's caution, develop the cell's centrality -- a *value*.)")

        print("\nPart 4 -- the engineering move: state the priority as a gate\n")
        with tempfile.TemporaryDirectory() as d2:
            win = _play(_app(Path(d2) / "win", WIN_SHEET))
            win_gated = _play(_app(Path(d2) / "wing", WIN_SHEET, gate=True))
        same = [t["ref"] for t in win["ticks"]] == [t["ref"] for t in win_gated["ticks"]]
        before = _props_for_game(win["ticks"][0])
        after = _props_for_game(win_gated["ticks"][0])
        print("    the gate: `FILTER NOT EXISTS { ?g gm:winningCell ?wc }` on block and develop,")
        print("    so while the mover can win only `winNow` is enabled (the bucket, made structural).")
        print(f"    the first tick (Alice wins): winner {win['ticks'][0]['chosen']!r}"
              f"   proposers for that game  before {before}  after {after}")
        print(f"    real preferences in the WIN run  {win['kinds'].get('compete-scored', 0)}"
              f"   (the bucket decides; the gate just makes it explicit)")
        print(f"    mean proposers per tick     before {_mean(win['ticks']):.2f}"
              f"   after {_mean(win_gated['ticks']):.2f}")
        gate_ok = same and before >= 2 and after == 1

        print("\nPart 5 -- the honest limit: the gate must not over-reach\n")
        with tempfile.TemporaryDirectory() as d3:
            pref_gated = _play(_app(Path(d3) / "prefg", PREF_SHEET, gate=True))
        scored2 = [t for t in pref_gated["ticks"] if t["kind"] == "compete-scored"]
        survives = ([t["ref"] for t in pref["ticks"]] == [t["ref"] for t in pref_gated["ticks"]]
                    and len(scored2) == len(scored)
                    and all(set(t["best"]) == {"block", "develop"} for t in scored2))
        print(f"    the block-vs-develop preference survives the gate: {survives}"
              f"   ({len(scored2)} tick(s), unchanged)")
        print("    it is a real preference -- a cautious mover vs a central cell -- so it stays a")
        print("    score (or moves to *configuration*, a value set before the run), never a gate.")

        ok = ok and no_pref > scored_n and scored_n <= 1 and pref_ok and gate_ok and survives
        print()
        if ok:
            print("PASS: on the real machine, almost every tick is decided without comparing proposers")
            print("  (structure, or a tie that cannot matter); the one genuine preference (block vs")
            print("  develop) is rare and named; and stating the override bucket as a gate leaves the run")
            print("  byte-identical and silences the competition -- engineering the choice where the")
            print("  requirement already makes it, tuning only where it does not.")
        else:
            print("FAIL: the choice was not where the claim says it is.")
        return ok


def _mean(ticks: list) -> float:
    return sum(t["props"] for t in ticks) / len(ticks) if ticks else 0.0


def check() -> int:
    print("bench_conflict -- prefer engineering to tuning: where does the choice live? "
          "(doc/notes/conflict.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
