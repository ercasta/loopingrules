"""bench_changes -- the change library, first slice (doc/notes/domino.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_changes.py --check

The miner's first slice learns a rule's *condition*; this one learns its **change** -- the atomic
transformation -- by **anti-unification**. From a handful of observed diffs (the triples an operator's
edit added), it finds the most specific template: shared constant predicates kept as constants,
differing terms turned into variables, each variable *typed* by what it ranges over in the before
state, and the *join* that relates the variables recovered from the before state too. The result is
emitted as the ``lr:insert`` of a draft ``lr:ActionProposer`` the engine loads. *Which* instance is
chosen is the residue the scoring decides; the template is only the *structure* of the move.

  1. the diffs: a few edits that add the same kind of triple about different entities;
  2. the template: the shared predicate, the typed variables, the join;
  3. the draft: it emits as RDF the engine loads;
  4. the check: the template generalises every observed diff;
  5. the control: diffs with no shared predicate are *refused*, not generalised away.

Falsifier, in ``--check``: the mined predicate is not the shared one; a variable is not typed by the
before state; the recovered join does not hold; the draft does not load; or a shapeless set of diffs
is turned into a template anyway.
"""

from __future__ import annotations

import sys
from pathlib import Path

from rdflib import RDF, Graph, Literal, Namespace, URIRef

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules.actions import load_action_proposers  # noqa: E402

T = Namespace("https://example.org/train#")


class Refused(Exception):
    """The diffs do not form one template (a change that needs a new shape is an ask, not a guess)."""


def episode(i: int) -> tuple[Graph, tuple]:
    """A before state (a trip and its trains) and the diff an edit made (a chosen train)."""
    g = Graph()
    trip = T[f"trip{i}"]
    g.add((trip, RDF.type, T.Trip))
    g.add((trip, T.budget, Literal(60 + i)))
    train, other = T[f"train{i}"], T[f"other{i}"]
    for t in (train, other):
        g.add((t, RDF.type, T.Train))
        g.add((t, T.forTrip, trip))
    g.add((train, T.price, Literal(40 + 3 * i)))
    return g, (trip, T.chosenTrain, train)


def unify(values: list):
    """(the shared constant, None) when all equal, else (None, the values)."""
    first = values[0]
    return (first, None) if all(v == first for v in values) else (None, list(values))


def type_of(g: Graph, node) -> str | None:
    types = sorted({str(t) for t in g.objects(node, RDF.type)})
    return types[0] if len(types) == 1 else None


def common_type(episodes, values) -> str | None:
    types = {type_of(g, v) for (g, _d), v in zip(episodes, values)}
    return types.pop() if len(types) == 1 else None


def join_of(pairs: list[tuple[Graph, object, object]]):
    """A constant predicate relating the two varying terms in every before state, or None."""
    common = None
    for g, subj, obj in pairs:
        here = {(p, "o_s") for p in g.predicates(obj, subj)} | {(p, "s_o") for p in g.predicates(subj, obj)}
        common = here if common is None else common & here
    return min(common, key=str) if common else None


def anti_unify(episodes: list[tuple[Graph, tuple]]) -> dict:
    """The change template: a constant predicate, typed variables, and the join relating them."""
    triples = [diff for _g, diff in episodes]
    s_const, s_vals = unify([t[0] for t in triples])
    p_const, _p_vals = unify([t[1] for t in triples])
    o_const, o_vals = unify([t[2] for t in triples])
    if p_const is None:
        raise Refused("the diffs share no predicate: the change is not one template")
    subj_var, obj_var = s_const is None, o_const is None
    subj_type = common_type(episodes, s_vals) if subj_var else None
    obj_type = common_type(episodes, o_vals) if obj_var else None
    pattern, join = [], None
    if subj_var:
        pattern.append(f"?sub a <{subj_type}>")
    if obj_var:
        pattern.append(f"?obj a <{obj_type}>")
    if subj_var and obj_var:
        join = join_of([(g, s, o) for (g, _d), s, o in zip(episodes, s_vals, o_vals)])
        if join is None:
            raise Refused("no join relates the variables in every before state")
        pred, direction = join
        pattern.append(f"?obj <{pred}> ?sub" if direction == "o_s" else f"?sub <{pred}> ?obj")
    return {"predicate": p_const, "subj_var": subj_var, "obj_var": obj_var,
            "subj_type": subj_type, "obj_type": obj_type, "join": join,
            "anchor": " .\n".join(pattern)}


def emit(tpl: dict) -> str:
    return (
        "@prefix lr: <https://loopingrules.org/ns#> .\n"
        "@prefix train: <https://example.org/train#> .\n"
        "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
        "@prefix mined: <https://example.org/mined#> .\n\n"
        '# mined change: the trip\'s chosen train (anti-unified from the observed diffs)\n'
        'mined:setChosenTrain a lr:ActionProposer ; rdfs:label "change: set the chosen train" ;\n'
        f'  lr:where """{tpl["anchor"]}""" ;\n'
        f'  lr:insert """?sub <{tpl["predicate"]}> ?obj""" .\n'
    )


def holds_join(g, subj, obj, join) -> bool:
    pred, direction = join
    return (obj, pred, subj) in g if direction == "o_s" else (subj, pred, obj) in g


def run() -> bool:
    episodes = [episode(i) for i in range(6)]
    print("Part 1 -- the diffs: a few edits that add the same kind of triple\n")
    for g, diff in episodes[:3]:
        print(f"    {diff[0].n3(g.namespace_manager)} {diff[1].n3()} {diff[2].n3(g.namespace_manager)}")
    print("    ... (6 episodes) -> the same predicate, different entities\n")

    print("Part 2 -- the template: shared predicate, typed variables, the join\n")
    tpl = anti_unify(episodes)
    print(f"    predicate (shared): {str(tpl['predicate']).rsplit('#', 1)[-1]}")
    print(f"    subject variable typed: {str(tpl['subj_type']).rsplit('#', 1)[-1]}   "
          f"object variable typed: {str(tpl['obj_type']).rsplit('#', 1)[-1]}")
    print(f"    anchor: {tpl['anchor']!r}")
    template_ok = (tpl["predicate"] == T.chosenTrain and tpl["subj_type"] == str(T.Trip)
                   and tpl["obj_type"] == str(T.Train))
    print(f"    -> a constant predicate and typed variables: {template_ok}\n")

    print("Part 3 -- the draft loads: a change template the engine reads\n")
    loaded = load_action_proposers(Graph().parse(data=emit(tpl), format="turtle"))
    print(f"    action proposers the engine loads: {len(loaded)}")
    print(f"    -> the mined change is ordinary RDF the engine reads: {len(loaded) == 1}\n")

    print("Part 4 -- the check: the template generalises every observed diff\n")
    pred_ok = all(diff[1] == tpl["predicate"] for _g, diff in episodes)
    join_ok = all(holds_join(g, diff[0], diff[2], tpl["join"]) for g, diff in episodes)
    print(f"    every diff uses the mined predicate: {pred_ok}")
    print(f"    the recovered join holds in every before state: {join_ok}")
    print(f"    -> the template is the *structure* of the edits, not the entities: {pred_ok and join_ok}\n")

    print("Part 5 -- the control: shapeless diffs are refused, not generalised\n")
    shapeless = [(g, (diff[0], T[f"p{i}"], diff[2])) for i, (g, diff) in enumerate(episodes)]
    try:
        anti_unify(shapeless)
        refused = False
    except Refused:
        refused = True
    print(f"    diffs with no shared predicate -> refused: {refused}")
    print(f"    -> a change that needs a new shape is an ask, not a guess: {refused}\n")

    good = template_ok and len(loaded) == 1 and pred_ok and join_ok and refused
    print("PASS: the change miner anti-unifies observed diffs into a template -- shared predicate, "
          "typed variables, the join -- emits it as a draft the engine loads, and refuses shapeless "
          "diffs." if good else "FAIL: the reading does not hold.")
    return good


def check() -> int:
    print("bench_changes -- the change library, first slice: anti-unify diffs into a template (domino.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
