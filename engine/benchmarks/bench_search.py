"""bench_search -- the engine searches *readings* (doc/notes/interpretations.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_search.py --check

A pack's rules are stated over the concepts it **requires**, never over another pack's material; a
pack supplies the **translations** that read its material onto those concepts. The engine does not
rely on a role binding -- it **searches** the readings: fork, explore, back out. The mechanism is a
**delta stack** over an overlay, a **per-node cursor** (each alternative tried once), a **visited set**
(no state walked twice), and a **one-step surrender** (the pop that makes it a tree walk).

This probe runs the mechanism on a tiny toy: a `geometry` and a `games` framework pack, and two
**instance** packs -- `tic-tac-toe` (a token on a cell) and `cow-game` (a cow eats the grass) -- that
share the framework's concepts and each supply their own rules and their own translations. Neither
instance binds anything: the rule fires only once the search has applied the instance's translations.

Read it with doc/notes/interpretations.md; the pieces it leans on are `translations.py` (a reading is
a CONSTRUCT into an overlay), `fragments.py` (the composable fragment) and `store.Overlay`.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field

from rdflib import BNode, Graph, Namespace

from loopingrules import fragments
from loopingrules.store import prepared

GEO = Namespace("urn:ex:geo#")
GM = Namespace("urn:ex:gm#")
TTT = Namespace("urn:ex:ttt#")
COW = Namespace("urn:ex:cow#")

PREFIXES = ("PREFIX geo: <urn:ex:geo#> "
            "PREFIX gm:  <urn:ex:gm#> "
            "PREFIX ttt: <urn:ex:ttt#> "
            "PREFIX cow: <urn:ex:cow#> "
            "PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> ")


# --- a pack: concepts (provides/requires), rules (judges) and translations ------------------

@dataclass
class Rule:
    name: str
    query: str          # a CONSTRUCT: the derived fact (a judge)


@dataclass
class Translation:
    name: str
    query: str          # a CONSTRUCT: a reading, into an overlay (never the sheet)
    cost: int = 1
    fidelity: str = "exact"   # exact | lossy


@dataclass
class Pack:
    name: str
    provides: tuple
    requires: tuple
    rules: list = field(default_factory=list)
    translations: list = field(default_factory=list)
    knowledge: str = ""


# --- the framework packs ---------------------------------------------------------------------

GEOMETRY = Pack(
    "geometry",
    provides=("geo:onBoard", "geo:hasCell", "geo:cell"),
    requires=(),
    rules=[Rule("geo:inLine",
                "CONSTRUCT { ?cell geo:inLine ?line } WHERE { ?line geo:hasCell ?cell }")],
)

GAMES = Pack(
    "games",
    provides=("gm:board", "gm:mark", "gm:winner", "gm:over"),
    requires=("geo:onBoard", "geo:hasCell", "geo:cell"),
    rules=[Rule("gm:overWhenWon",
                "CONSTRUCT { ?g gm:over true } WHERE { ?g gm:winner ?p }")],
)

# --- the instance pack: tic-tac-toe ----------------------------------------------------------

TTT_RULE = """CONSTRUCT { ?g gm:winner ?p }
WHERE {
  ?g gm:board ?b .
  ?line geo:onBoard ?b ; geo:hasCell ?c .
  ?c gm:mark ?p .
  FILTER NOT EXISTS {
    ?line geo:hasCell ?c2 . FILTER(?c2 != ?c)
    FILTER NOT EXISTS { ?c2 gm:mark ?p }
  }
}"""

TTT_TRANSLATIONS = [
    # a dead end first (sorts first), so the search must try it and back out
    Translation("ttt:00BoardCells", "CONSTRUCT { ?b geo:cell ?c } WHERE { ?b ttt:square ?c }"),
    Translation("ttt:01Board", "CONSTRUCT { ?g gm:board ?b } WHERE { ?g ttt:board ?b }"),
    Translation("ttt:02RowOn", "CONSTRUCT { ?r geo:onBoard ?b } WHERE { ?r ttt:on ?b }"),
    Translation("ttt:03RowCells", "CONSTRUCT { ?r geo:hasCell ?c } WHERE { ?r ttt:square ?c }"),
    Translation("ttt:04Token", "CONSTRUCT { ?c gm:mark ?p } "
                               "WHERE { ?t a ttt:Token ; ttt:on ?c ; ttt:by ?p }"),
]

TTT = Pack(
    "tic-tac-toe",
    provides=("ttt:Token", "ttt:by", "ttt:on", "ttt:square", "ttt:board"),
    requires=GAMES.provides,
    rules=[Rule("ttt:wonByLine", TTT_RULE)],
    translations=TTT_TRANSLATIONS,
    knowledge="""
ttt:g a ttt:Game ; ttt:board ttt:b .
ttt:b a ttt:Board ;
  ttt:square ttt:c00 , ttt:c01 , ttt:c02 , ttt:c10 , ttt:c11 , ttt:c12 , ttt:c20 , ttt:c21 , ttt:c22 .
ttt:r0 a ttt:Row ; ttt:on ttt:b ; ttt:square ttt:c00 , ttt:c01 , ttt:c02 .
ttt:r1 a ttt:Row ; ttt:on ttt:b ; ttt:square ttt:c10 , ttt:c11 , ttt:c12 .
ttt:r2 a ttt:Row ; ttt:on ttt:b ; ttt:square ttt:c20 , ttt:c21 , ttt:c22 .
ttt:r3 a ttt:Row ; ttt:on ttt:b ; ttt:square ttt:c00 , ttt:c10 , ttt:c20 .
ttt:r4 a ttt:Row ; ttt:on ttt:b ; ttt:square ttt:c01 , ttt:c11 , ttt:c21 .
ttt:r5 a ttt:Row ; ttt:on ttt:b ; ttt:square ttt:c02 , ttt:c12 , ttt:c22 .
ttt:r6 a ttt:Row ; ttt:on ttt:b ; ttt:square ttt:c00 , ttt:c11 , ttt:c22 .
ttt:r7 a ttt:Row ; ttt:on ttt:b ; ttt:square ttt:c02 , ttt:c11 , ttt:c20 .
ttt:m1 a ttt:Token ; ttt:on ttt:c00 ; ttt:by ttt:alice .
ttt:m2 a ttt:Token ; ttt:on ttt:c10 ; ttt:by ttt:alice .
ttt:m3 a ttt:Token ; ttt:on ttt:c20 ; ttt:by ttt:alice .
ttt:m4 a ttt:Token ; ttt:on ttt:c01 ; ttt:by ttt:bob .
ttt:m5 a ttt:Token ; ttt:on ttt:c11 ; ttt:by ttt:bob .
""",
)

# --- the instance pack: cow-game -------------------------------------------------------------

COW_RULE = TTT_RULE   # a line of same-marks: the same shape, so it too could lift to `games` on rent

COW = Pack(
    "cow-game",
    provides=("cow:Bite", "cow:ate", "cow:owner", "cow:plot", "cow:field"),
    requires=GAMES.provides,
    rules=[Rule("cow:wonByFurrow", COW_RULE)],
    translations=[
        Translation("cow:00FieldPlots", "CONSTRUCT { ?f geo:cell ?c } WHERE { ?f cow:plot ?c }"),
        Translation("cow:01Field", "CONSTRUCT { ?g gm:board ?b } WHERE { ?g cow:field ?b }"),
        Translation("cow:02FurrowOn", "CONSTRUCT { ?s geo:onBoard ?b } WHERE { ?s cow:around ?b }"),
        Translation("cow:03FurrowPlots", "CONSTRUCT { ?s geo:hasCell ?c } WHERE { ?s cow:plot ?c }"),
        Translation("cow:04Bite", "CONSTRUCT { ?c gm:mark ?p } "
                                 "WHERE { ?e a cow:Bite ; cow:ate ?c ; cow:owner ?p }"),
    ],
    knowledge="""
cow:g a cow:Game ; cow:field cow:f .
cow:f a cow:Field ;
  cow:plot cow:p00 , cow:p01 , cow:p02 , cow:p10 , cow:p11 , cow:p12 , cow:p20 , cow:p21 , cow:p22 .
cow:s0 a cow:Furrow ; cow:around cow:f ; cow:plot cow:p00 , cow:p01 , cow:p02 .
cow:s1 a cow:Furrow ; cow:around cow:f ; cow:plot cow:p10 , cow:p11 , cow:p12 .
cow:s2 a cow:Furrow ; cow:around cow:f ; cow:plot cow:p20 , cow:p21 , cow:p22 .
cow:s3 a cow:Furrow ; cow:around cow:f ; cow:plot cow:p00 , cow:p10 , cow:p20 .
cow:s4 a cow:Furrow ; cow:around cow:f ; cow:plot cow:p01 , cow:p11 , cow:p21 .
cow:s5 a cow:Furrow ; cow:around cow:f ; cow:plot cow:p02 , cow:p12 , cow:p22 .
cow:s6 a cow:Furrow ; cow:around cow:f ; cow:plot cow:p00 , cow:p11 , cow:p22 .
cow:s7 a cow:Furrow ; cow:around cow:f ; cow:plot cow:p02 , cow:p11 , cow:p20 .
cow:e1 a cow:Bite ; cow:ate cow:p00 ; cow:owner cow:bob .
cow:e2 a cow:Bite ; cow:ate cow:p10 ; cow:owner cow:bob .
cow:e3 a cow:Bite ; cow:ate cow:p20 ; cow:owner cow:bob .
cow:e4 a cow:Bite ; cow:ate cow:p01 ; cow:owner cow:alice .
cow:e5 a cow:Bite ; cow:ate cow:p11 ; cow:owner cow:alice .
""",
)

# A spurious shortcut: any player who moved "wins" (lossy, cost 3 -- past the ask threshold).
CHEAT = Translation("ttt:99Cheat", "CONSTRUCT { ?g gm:winner ?p } "
                                   "WHERE { ?g ttt:board ?b . ?t a ttt:Token ; ttt:by ?p }",
                    cost=3, fidelity="lossy")

THRESHOLD = 2   # a reading past this cost is refused (matching.md §5: the ask threshold)
N = 4           # the per-fork step bound


# --- the engine: a view (the derived layer) over a state, and the search ---------------------

def graph_of(triples) -> Graph:
    g = Graph()
    for t in triples:
        g.add(t)
    return g


def _construct(g: Graph, query: str) -> set:
    return set(g.query(PREFIXES + query))


def view(state, rules) -> set:
    """The state plus the derived facts (the judges), to a fixpoint -- the engine's derived layer."""
    cur = set(state)
    for _ in range(8):
        g = graph_of(cur)
        add: set = set()
        for r in rules:
            add |= _construct(g, r.query)
        if add <= cur:
            break
        cur |= add
    return cur


def winners(state, rules) -> list:
    return sorted(str(o) for (_, p, o) in view(state, rules) if p == GM.winner)


def search(initial, translations, rules, n=N, threshold=THRESHOLD, *, visited=True):
    """DFS with chronological backtracking over the readings.

    The tree is **virtual**: every step is a delta added to an overlay, and a surrender **pops exactly
    the latest delta** (the immediate parent), so the walk is a tree and nothing touches the sheet.
    The **cursor** (the ordered candidate list, each taken once) is what stops a path being re-chosen;
    the **visited set** stops a *state* being walked twice (reconvergent and cyclic paths)."""
    stats = {"nodes": 0, "repeats": 0, "steps": 0, "pruned": 0}
    seen: set = set()

    def fresh(state, t):
        return _construct(graph_of(state), t.query) - state

    def candidates(state):
        out = []
        for t in translations:
            if t.cost > threshold:        # past the ask threshold: not a candidate
                continue
            f = fresh(state, t)
            if f:                          # only a reading that says something new
                out.append((t, f))
        return sorted(out, key=lambda tf: (tf[0].cost, tf[0].name))

    def dfs(state, chain, depth):
        stats["nodes"] += 1
        key = frozenset(state)
        repeat = key in seen
        if repeat:
            stats["pruned" if visited else "repeats"] += 1
            if visited:
                return None
        seen.add(key)
        if winners(state, rules):
            return chain
        if depth >= n:
            return None
        for t, f in candidates(state):
            stats["steps"] += 1
            res = dfs(state | f, chain + (t.name,), depth + 1)
            if res is not None:
                return res
            # surrender: this branch dead-ended -- drop the delta and take the next alternative
        return None

    chain = dfs(frozenset(initial), (), 0)
    return chain, stats


def _knowledge(pack: Pack) -> set:
    if not pack.knowledge.strip():
        return set()
    return set(Graph().parse(data=PREFIXES + pack.knowledge, format="turtle"))


def _apply_chain(state, chain, translations) -> set:
    by = {t.name: t for t in translations}
    cur = set(state)
    for name in chain:
        t = by.get(name)
        if t is not None:
            cur |= _construct(graph_of(cur), t.query)
    return cur


# --- the run ---------------------------------------------------------------------------------

def run() -> bool:
    ok = True

    print("Part 1 -- the packs (no binding: the instances require the framework's concepts)\n")
    for p in (GEOMETRY, GAMES, TTT, COW):
        print(f"    {p.name:<12} provides {', '.join(p.provides)}")
        if p.requires:
            print(f"    {'':<12} requires {', '.join(p.requires)}")
        print(f"    {'':<12} {len(p.rules)} rule(s), {len(p.translations)} translation(s)")
    print("    -> tic-tac-toe and cow-game share `games`+`geometry`; each owns its own rule and its\n"
          "       own readings. The two rules are the same *shape* (a line of same-marks), so that\n"
          "       shape could lift to `games` on rent -- but the games differ only in the readings,\n"
          "       which is what the search runs")

    # --- Part 2/3: the search finds the reading ---------------------------------------------
    for pack in (TTT, COW):
        state = _knowledge(pack) | _knowledge(GAMES) | _knowledge(GEOMETRY)
        rules = GAMES.rules + GEOMETRY.rules + pack.rules
        chain, stats = search(state, pack.translations, rules)
        read = _apply_chain(state, chain, pack.translations) if chain else state
        found = winners(read, rules)
        print(f"\nPart -- the search reads the {pack.name} board (rule over the required concepts)\n")
        print(f"    with no reading applied, winners = {winners(state, rules) or 'none'}")
        print(f"    found chain        {list(chain) if chain else None}")
        print(f"    winners after      {found}")
        print(f"    states explored    {stats['nodes']}   (surrender pops one step at a time)")
        ok = ok and bool(chain) and len(found) == 1

    # --- Part 4: no repeated path ----------------------------------------------------------
    state = _knowledge(TTT) | _knowledge(GAMES) | _knowledge(GEOMETRY)
    rules = GAMES.rules + GEOMETRY.rules + TTT.rules
    with_v, s_v = search(state, TTT.translations, rules, visited=True)
    without_v, s_n = search(state, TTT.translations, rules, visited=False)
    again, _ = search(state, TTT.translations, rules, visited=True)
    print("\nPart -- no repeated path (the cursor + the visited set)\n")
    print(f"    visited set on:    {s_v['nodes']} states, {s_v['pruned']} repeat entries pruned")
    print(f"    visited set off:   {s_n['nodes']} states, {s_n['repeats']} states walked again")
    print(f"    deterministic:     {'yes' if with_v == again else 'no'}  (same chain on a second run)")
    ok = ok and s_v["pruned"] > 0 and s_v["repeats"] == 0 and s_n["repeats"] > 0 and with_v == again

    # --- Part 5: the safe fragment and finiteness ------------------------------------------
    print("\nPart -- the safe fragment (a reading that composes) and finiteness\n")
    tiers = []
    for t in TTT.translations + COW.translations:
        tier = fragments.tier_of_query(PREFIXES + t.query)
        tiers.append(tier)
        print(f"    {t.name:<20} {tier:<3} cost {t.cost}  {t.fidelity}")
    blanks = [t.name for t in TTT.translations + COW.translations
              if _has_blank(PREFIXES + t.query)]
    print(f"    -> every reading is in the composable fragment (F0-F2): "
          f"{all(fragments.composes(x) for x in tiers)}")
    bad = Translation("control:blank", "CONSTRUCT { ?c a geo:Cell . [] geo:weight 1 } "
                                       "WHERE { ?b ttt:square ?c }")
    refused = _has_blank(PREFIXES + bad.query)
    print(f"    control: a reading that mints a blank node is refused = {refused} "
          f"(translations.py forbids it -- that is what keeps the reading space finite)")
    ok = ok and all(fragments.composes(x) for x in tiers) and not blanks and refused

    # --- Part 6: the cost bound ------------------------------------------------------------
    cheat = TTT.translations + [CHEAT]
    capped, _ = search(state, cheat, rules, n=2, threshold=2)
    open_, _ = search(state, cheat, rules, n=2, threshold=3)
    fake = winners(_apply_chain(state, open_, cheat), rules) if open_ else []
    print("\nPart -- the bound (a spurious reading must not win)\n")
    print(f"    the true reading needs {N} steps; with N=2 it cannot be reached:")
    print(f"      threshold 2 (the lossy shortcut refused): reading = {capped}  "
          f"-> winners {'none (the honest stall)' if capped is None else 'n/a'}")
    print(f"      threshold 3 (the lossy shortcut admitted): reading = {open_}  "
          f"-> winners {fake}  (a player wins for having moved at all)")
    ok = ok and capped is None and open_ is not None and len(fake) > 1

    print("\nPASS: with no binding, the engine *finds* the reading on both instances by search alone;\n"
          "  the cursor and the visited set stop a path being walked twice; every reading is in the\n"
          "  composable fragment and mints no names (so the space is finite); and a spurious lossy\n"
          "  reading is refused by the cost bound -- the honest fallback is a stall, never a guess."
          if ok else "FAIL: a reading was not found, a path repeated, or a spurious reading won.")
    return ok


def _has_blank(text: str) -> bool:
    q = prepared(text)
    return any(isinstance(x, BNode) for t in (q.algebra.template or ()) for x in t)


def check() -> int:
    print("bench_search -- the engine searches readings (doc/notes/interpretations.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
