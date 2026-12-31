"""bench_rule_action -- a `when / then` **move**, with its score (doc/notes/rule_triples.md §6).

    engine/.venv/Scripts/python engine/benchmarks/bench_rule_action.py --check

A **judge** derives facts (add-only, never competes). A **move** *changes* the state (add and remove),
*competes* on a score, and if it wins is **committed**. Written as `when / then` it is the same shape as
a judge -- the condition matches directly, the score is read off the same bindings -- and the engine's
judge machine runs it: the same winner as the SPARQL proposer it replaces.

The **value** of a consideration is a small `math:` **expression** (`A = a - b`), evaluated by a small
evaluator over the bindings -- no query, no tool call, but the `math:` vocabulary the `math` pack will
own. And a move often **creates a node** (its move): `rl:introduces` names the head variables the engine
**mints** (D8) -- the language refuses minted names, so the engine provides them.

Falsifiers, in `--check`:
  F1  the action does not read into data (its condition, its considerations, its introduces).
  F2  the engine does not run it: no candidate, or the wrong winner.
  F3  the node is not minted, or the change is not committed.
  F4  the rule action's decision differs from the SPARQL proposer it replaces.
  F5  the value is not evaluated (the score ignores its `math:` expression).
"""

from __future__ import annotations

import sys
from pathlib import Path

from rdflib import Literal, Namespace, RDF  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import GEN, Project  # noqa: E402
from loopingrules.vocab import RL  # noqa: E402

EX = Namespace("urn:ex:")
PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix math: <https://loopingrules.org/math#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix ex: <urn:ex:> .\n')

# A `when / then` move: mark an open thing, scored by `weight - 1` (a small math: expression); it mints
# the mark (a fresh node, D8).
MOVE = PFX + """
ex:mark a lr:ActionProposer ; rdfs:label "mark" ; rl:law rl:Action ;
  rl:when ( [ rl:s rl:v:t ; rl:p ex:open ; rl:o true ] ) ;
  rl:consideration [ rdfs:label "how heavy it is" ;
                     rl:when ( [ rl:s rl:v:t ; rl:p ex:weight ; rl:o rl:v:w ] ) ;
                     rl:weight 1 ;
                     rl:value [ math:op math:sub ; math:left rl:v:w ; math:right 1 ] ] ;
  rl:combine rl:Sum ; rl:priority rl:Normal ; rl:params "t" ;
  rl:introduces ( rl:v:m ) ;
  rl:then ( [ rl:add [ rl:s rl:v:m ; rl:p rdf:type ; rl:o ex:Mark ] ]
            [ rl:add [ rl:s rl:v:t ; rl:p ex:done ; rl:o true ] ] ) .
"""

# The SPARQL proposer it replaces: the same decision.
TWIN = PFX + """
ex:mark a lr:ActionProposer ; rdfs:label "mark" ;
  lr:where "?t ex:open true" ;
  lr:consideration [ rdfs:label "how heavy it is" ;
                     lr:pattern "?t ex:weight ?w" ; lr:value "?w - 1" ; lr:weight 1 ] ;
  lr:combine lr:Sum ; lr:priority lr:Normal ; lr:params "t" ;
  lr:insert "?t ex:done true . [] a ex:Mark ." .
"""

SHEET = PFX + "ex:t1 ex:open true ; ex:weight 2 . ex:t2 ex:open true ; ex:weight 5 ."
# a rotated control: the weights swapped, so the *other* thing should win
SWAPPED = PFX + "ex:t1 ex:open true ; ex:weight 5 . ex:t2 ex:open true ; ex:weight 2 ."


def _engine(root: Path, model: str = MOVE, sheet: str = SHEET) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    (root / "model.ttl").write_text(model, encoding="utf-8")
    (root / "sheet.ttl").write_text(sheet, encoding="utf-8")
    return Engine(Project.load(root, persist=False))


def run() -> bool:
    import tempfile
    ok = True
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        eng = _engine(root / "rule")
        p = eng.action_proposers[0]

        print("A move is `when / then` code; the judge machine runs it -- the same decision as SPARQL.\n")
        print("Part 1 -- the reader: a move read into data [F1]\n")
        c = p.rule.considerations[0]
        print(f"    condition {len(p.rule.when.triples)} triple(s);  edits "
              f"{[e.op for e in p.rule.then]};  introduces "
              f"{[str(v).rsplit('#', 1)[-1] for v in p.rule.introduces]}")
        print(f"    a consideration: weight {c.weight}, value a math: expression "
              f"({str(c.expr).rsplit('#', 1)[-1]} of two leaves)")
        read = p.is_rule and len(p.rule.when.triples) == 1 and len(p.rule.then) == 2
        print(f"    -> the condition, the score and the change are all data [F1]: {read}\n")
        ok = ok and read

        print("Part 2 -- the engine runs it: the higher value wins, the node is minted [F2, F3]\n")
        app, report = eng.decide_actions()
        scores = [(r.bindings.get("t"), round(r.score, 3), r.status)
                  for r in report.records if r.bindings]
        print(f"    candidates (thing, score, fate): {[(str(t).rsplit(':', 1)[-1], s, f) for t, s, f in scores]}")
        print(f"    winner: {str(app.bindings['t']).rsplit(':', 1)[-1]}   (weight 5 -> 5-1 = 4)")
        minted = [s for s, _p, o in app.inserts if o == EX.Mark]
        eng.apply(app)
        committed = (EX.t2, EX.done, Literal(True)) in eng.sheet and any(
            (m, RDF.type, EX.Mark) in eng.sheet for m in minted)
        won = app.bindings["t"] == EX.t2 and len(minted) == 1
        print(f"    the move is built with a minted node ({str(minted[0]).startswith(str(GEN))}) and "
              f"committed: {committed}")
        print(f"    -> the engine ran the move and committed it [F2, F3]: {won and committed}\n")
        ok = ok and won and committed

        print("Part 3 -- the behavioural control: the same decision as its SPARQL twin [F4]\n")
        twin = _engine(root / "sparql", TWIN)
        ta, _ = twin.decide_actions()
        swapped = _engine(root / "swapped", MOVE, SWAPPED)
        sa, _ = swapped.decide_actions()
        same = (app.bindings["t"] == ta.bindings["t"] == EX.t2)
        rotated = sa.bindings["t"] == EX.t1
        print(f"    rule {str(app.bindings['t']).rsplit(':', 1)[-1]} == sparql "
              f"{str(ta.bindings['t']).rsplit(':', 1)[-1]}: {same}")
        print(f"    rotated control (weights swapped) picks the other thing: {rotated} -- not vacuous")
        print(f"    -> a `when / then` move makes the same decision as the SPARQL it replaces [F4]: "
              f"{same and rotated}\n")
        ok = ok and same and rotated

        print("Part 4 -- the value is a small `math:` expression, read off the binding [F5]\n")
        # t2: weight 5 -> the expression `w - 1` = 4 -> squeeze(4) = 0.8; a boolean would give squeeze(1)
        from math import isclose
        score = p.rule_score(eng.view, {RL["v:t"]: EX.t2}, eng.model)
        value_ok = isclose(score, 4 / 5, rel_tol=1e-9)
        print(f"    the score for weight 5 is squeeze(5 - 1) = {round(score, 3)}; "
              f"a boolean consideration would give 0.5")
        print(f"    -> a consideration's value is a `math:` expression evaluated over the binding "
              f"[F5]: {value_ok}\n")
        ok = ok and value_ok

        print("Part 5 -- the ledger\n")
        print("    a move is `when / then` code; the judge machine runs it in the sheet -- the condition")
        print("    matches directly, the score is read off the same bindings, the change is committed.")
        print("    Its value is a small `math:` expression (`a - b`), and a move that creates a node")
        print("    names it in rl:introduces, which the engine mints (D8). `math:` is a *vocabulary the")
        print("    math pack will own* -- this is the first stacking: the rule language reuses it.\n")

    print("PASS: a move is `when / then` code; the judge machine runs it and commits the change, the"
          if ok else "FAIL: the action form did not read, run, mint, or match its twin.")
    if ok:
        print("  same decision as the SPARQL proposer it replaces, its value a small `math:` expression.")
    return ok


def check() -> int:
    print("bench_rule_action -- a `when / then` move, with its score (doc/notes/rule_triples.md §6)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
