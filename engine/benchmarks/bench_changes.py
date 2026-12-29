"""bench_changes -- the change library on *real* edit traces (doc/notes/domino.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_changes.py --check

The miner's first slice learns a rule's *condition*; this one learns its **change** -- the atomic
transformation -- by **anti-unification**. From observed diffs (the triples an operator's edit
*added*) it finds the most specific template: shared constant predicates kept as constants,
differing terms turned into variables, each variable *typed* by what it ranges over in the before
state. The result is emitted as the ``lr:insert`` of a draft ``lr:ActionProposer`` the engine loads.
*Which* instance is chosen is the residue the scoring decides; the template is only the *structure*
of the move.

The diffs are no longer synthetic: they are read from a **real journal** (``examples/architect/.lr``),
the changes a session actually made. An edit is a *set* of added triples about one node (a review,
say), so the miner groups each transaction by its subject and anti-unifies across observations:

  1. the traces: the real ``edit`` transactions, grouped by the shape of their change;
  2. the template: the shared predicates, the typed variables, the node they are about;
  3. the draft: it emits as RDF the engine loads;
  4. the check: the template generalises every observed edit of its shape;
  5. the control: a mixed or one-off set of diffs is *refused*, not generalised away.

Falsifier, in ``--check``: the mined predicate set is not the shared one; a variable is not typed by
the before state; the draft does not load; the template misses an observed edit of its shape; or a
shapeless set of diffs is turned into a template anyway.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

from rdflib import RDF, Graph, Literal, Namespace, URIRef

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
EXAMPLES = ENGINE.parent / "examples"
sys.path.insert(0, str(ENGINE))

from loopingrules.actions import load_action_proposers  # noqa: E402
from loopingrules.project import Project  # noqa: E402
from loopingrules.vocab import LR  # noqa: E402

AR = Namespace("https://example.org/architect#")
REV = Namespace("https://example.org/review#")
T = Namespace("https://example.org/train#")
MINED = Namespace("https://example.org/mined#")

ARCHITECT = EXAMPLES / "architect"
TRAIN = EXAMPLES / "train-trip"


class Refused(Exception):
    """The diffs do not form one template (a change that needs a new shape is an ask, not a guess)."""


@dataclass
class Sample:
    """One observed change: the added triples about one node, and the state *before* it."""

    before: Graph
    triples: list


# --- reading the real traces ----------------------------------------------------------------

def _state(sheet: Graph, background: Graph) -> Graph:
    """The state a term is measured against: the sheet before the edit, plus the authored model
    (the knowledge holds the types, e.g. `rev:Enterprise a rev:Lens`)."""
    g = Graph()
    g.bind("ar", AR)
    g.bind("rev", REV)
    g.bind("train", T)
    g.bind("lr", LR)
    for prefix, ns in background.namespaces():
        g.bind(prefix, ns, override=False)
    g += sheet
    g += background
    return g


def read_edits(path: Path) -> list[Sample]:
    """The change events of a real journal: each ``edit`` transaction's added triples, grouped by
    the subject they are about (a fresh node, usually), against the state before it."""
    proj = Project.load(path)  # persist reads .lr/history.rdfp
    background = Graph()  # the authored model *and the layers* (the lens types live in a layer)
    background += proj.model
    for layer in proj.layers:
        background += layer.graph
    out = []
    for i, tx in enumerate(proj.journal):
        if tx.headers.get("kind") != "edit":
            continue
        adds = [t for t in tx.added if not isinstance(t[0], Literal)]
        if not adds:
            continue
        before = _state(proj.sheet_at(i), background)
        groups: dict = {}
        for t in adds:
            groups.setdefault(t[0], []).append(t)
        for _subj, ts in sorted(groups.items(), key=lambda kv: str(kv[0])):
            out.append(Sample(before, list(ts)))
    return out


def shape_of(s: Sample) -> tuple:
    """A change's shape: the predicates it uses, whatever the values."""
    return tuple(sorted({str(p) for _s, p, _o in s.triples}))


def clusters(samples: list[Sample]) -> dict:
    """The observed edits grouped by shape: one change per cluster."""
    out: dict = {}
    for s in samples:
        out.setdefault(shape_of(s), []).append(s)
    return out


# --- the anti-unifier -----------------------------------------------------------------------

def unify(values: list):
    """(the shared constant, None) when all equal, else (None, the values)."""
    first = values[0]
    return (first, None) if all(v == first for v in values) else (None, list(values))


def local(iri) -> str:
    return str(iri).rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def type_of(g: Graph, node) -> str | None:
    types = sorted({str(t) for t in g.objects(node, RDF.type)})
    return types[0] if len(types) == 1 else None


def common_type(samples: list[Sample], values) -> str | None:
    types = {type_of(s.before, v) for s, v in zip(samples, values)}
    return types.pop() if len(types) == 1 else None


def is_var(expr) -> bool:
    return isinstance(expr, str) and expr.startswith("?")


def anti_unify(samples: list[Sample]) -> dict:
    """The change template: the node the change is about, the shared predicates kept as constants,
    the differing objects turned into variables, and each variable typed by the before state."""
    if len(samples) < 2:
        raise Refused("a change needs at least two observations to generalise (one is an example)")
    for s in samples:
        if len({t[0] for t in s.triples}) != 1:
            raise Refused("a sample changes more than one subject")
    subj_const, _subs = unify([s.triples[0][0] for s in samples])
    focus = subj_const if subj_const is not None else "?sub"
    objects: dict = {}
    var_types: dict = {}
    for p in sorted({str(p) for s in samples for _s, p, _o in s.triples}):
        hits = []
        for s in samples:
            here = [o for (_s, pp, o) in s.triples if str(pp) == p]
            if len(here) != 1:
                raise Refused(f"the diffs share no single <{local(p)}> shape")
            hits.append(here[0])
        o_const, vals = unify(hits)
        if o_const is None:
            var = "?" + local(p)
            objects[p] = var
            var_types[var] = common_type(samples, vals)
        else:
            objects[p] = o_const
    return {"focus": focus, "subj_const": subj_const, "objects": objects, "var_types": var_types}


def covers(tpl: dict, s: Sample) -> bool:
    """Whether the template is general enough for one observed edit: same shape, same constants,
    the variables where the observed values were."""
    if len({t[0] for t in s.triples}) != 1:
        return False
    if tpl["subj_const"] is not None and s.triples[0][0] != tpl["subj_const"]:
        return False
    if len(s.triples) != len(tpl["objects"]):
        return False
    for _s, p, o in s.triples:
        expr = tpl["objects"].get(str(p))
        if expr is None or (not is_var(expr) and expr != o):
            return False
    return True


def typed(tpl: dict, s: Sample) -> bool:
    """Every variable's observed value is of the type the template declared for it."""
    by_pred = {str(p): o for _s, p, o in s.triples}
    for p, expr in tpl["objects"].items():
        if is_var(expr):
            want = tpl["var_types"].get(expr)
            got = {str(t) for t in s.before.objects(by_pred[p], RDF.type)}
            if want is None or want not in got:
                return False
    return True


# --- the artifact ---------------------------------------------------------------------------

def name_of(tpl: dict) -> str:
    t = tpl["objects"].get(str(RDF.type))
    return local(t) if isinstance(t, URIRef) else "change"


def term(expr) -> str:
    return expr if is_var(expr) else expr.n3()


def emit(tpl: dict) -> str:
    """The mined change as a draft ``lr:ActionProposer``: the typed variables in ``lr:where``, the
    anti-unified triples in ``lr:insert``."""
    where = " .\n".join(f"{v} a <{typ}>" for v, typ in tpl["var_types"].items() if typ)
    insert = " .\n".join(
        (f"{tpl['focus']} a {term(o)}" if p == str(RDF.type) else f"{tpl['focus']} <{p}> {term(o)}")
        for p, o in tpl["objects"].items())
    return (
        "@prefix lr: <https://loopingrules.org/ns#> .\n"
        "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
        "@prefix mined: <https://example.org/mined#> .\n\n"
        f'# mined change: {name_of(tpl)} (anti-unified from the observed edits)\n'
        f'mined:create_{name_of(tpl)} a lr:ActionProposer ; rdfs:label "change: create {name_of(tpl)}" ;\n'
        + (f'  lr:where """{where}""" ;\n' if where else "")
        + f'  lr:insert """{insert}""" .\n'
    )


# --- the experiment -------------------------------------------------------------------------

def _print_sample(s: Sample) -> None:
    subj = s.triples[0][0]
    for _ss, p, o in s.triples:
        print(f"    {subj.n3(s.before.namespace_manager)} {p.n3(s.before.namespace_manager)} "
              f"{o.n3(s.before.namespace_manager)}")


def run() -> bool:
    edits = read_edits(ARCHITECT)
    print("Part 1 -- the real traces: the edit transactions of examples/architect\n")
    groups = clusters(edits)
    for shape, members in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        names = ", ".join(sorted({local(p) for p in shape}))
        print(f"    a change using {{{names}}}  -- {len(members)} observation(s)")
    recurring = max(groups.values(), key=len)
    for s in recurring[:2]:
        _print_sample(s)
    print(f"    ... ({len(recurring)} of the same shape) -> the diffs are one recurring change\n")

    print("Part 2 -- the template: shared predicates, typed variables, the node\n")
    tpl = anti_unify(recurring)
    create_type = tpl["objects"].get(str(RDF.type))
    template_ok = (create_type == REV.Review
                   and tpl["objects"].get(str(REV.lens)) == "?lens"
                   and tpl["var_types"].get("?lens") == str(REV.Lens))
    print(f"    the change is about {tpl['focus']}, a <{local(create_type)}>")
    constants = {local(p): (o if is_var(o) else local(o)) for p, o in tpl["objects"].items()}
    print(f"    shared constants and a variable: {constants}")
    print(f"    the variable typed by the before state: "
          f"{ {v: local(t) for v, t in tpl['var_types'].items()} }")
    print(f"    -> a constant type, a typed variable, one node they are about: {template_ok}\n")

    print("Part 3 -- the draft loads: a change template the engine reads\n")
    ttl = emit(tpl)
    loaded = load_action_proposers(Graph().parse(data=ttl, format="turtle"))
    print(ttl.rstrip())
    print(f"    action proposers the engine loads: {len(loaded)}")
    print(f"    -> the mined change is ordinary RDF the engine reads: {len(loaded) == 1}\n")

    print("Part 4 -- the check: the template generalises every observed edit\n")
    covers_ok = all(covers(tpl, s) for s in recurring)
    typed_ok = all(typed(tpl, s) for s in recurring)
    print(f"    every observed edit matches the template's shape and constants: {covers_ok}")
    print(f"    every variable's observed value is of its declared type: {typed_ok}")
    print(f"    -> the template is the *structure* of the edits, not the entities: "
          f"{covers_ok and typed_ok}\n")

    print("Part 5 -- the control: a mixed or one-off set is refused, not generalised\n")
    try:
        anti_unify(edits)
        mixed_refused = False
    except Refused:
        mixed_refused = True
    try:
        anti_unify(recurring[:1])
        one_refused = False
    except Refused:
        one_refused = True
    train_groups = clusters(read_edits(TRAIN))
    train_ok = max(len(m) for m in train_groups.values()) == 1  # no shape recurs: nothing to mine
    print(f"    the mixed shapes of architect -> refused: {mixed_refused}")
    print(f"    a single observation -> refused (an example, not a rule): {one_refused}")
    print(f"    train-trip's two edits share no shape -> nothing recurs: {train_ok}")
    print(f"    -> a change that needs a new shape is an ask, not a guess: "
          f"{mixed_refused and one_refused and train_ok}\n")

    good = (template_ok and len(loaded) == 1 and covers_ok and typed_ok
            and mixed_refused and one_refused and train_ok)
    print("PASS: the change miner reads real edit traces, anti-unifies a recurring change into a "
          "template -- shared\n  predicates, typed variables, the node they are about -- emits it as "
          "a draft the engine loads, and\n  refuses a mixed or one-off set."
          if good else "FAIL: the reading does not hold.")
    return good


def check() -> int:
    print("bench_changes -- the change library on real edit traces: anti-unify diffs into a template (domino.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
