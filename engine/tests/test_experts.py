"""Experts and pools (doc/notes/experts.md): a hierarchical router over the owners of operations.

An expert owns a set of operations and raises a hand, by a cheap rule, when it might want
to intervene; each pool's controllers (summed, D34 one level up) rank the raised members,
and only the winning expert's operations are candidates. With no pool, everything is
D34/D36 unchanged.
"""

import shutil
from pathlib import Path

import pytest
from rdflib import Literal, Namespace, RDF

from loopingrules.engine import Engine, choose
from loopingrules.project import Project
from loopingrules.vocab import LR

AR = Namespace("https://example.org/architect#")
EX = Namespace("https://example.org/")
ARCHITECT = Path(__file__).resolve().parents[2] / "examples" / "architect"


def copy_architect(tmp_path, experts_layer: bool = True) -> Path:
    proj = tmp_path / ("with" if experts_layer else "without")
    shutil.copytree(ARCHITECT, proj, ignore=shutil.ignore_patterns(".lr"))
    if not experts_layer:
        shutil.rmtree(proj / "layers" / "experts")
    return proj


def run(eng: Engine, limit: int = 200) -> int:
    n = 0
    while n < limit and eng.step().status == "applied":
        n += 1
    return n


def chosen(eng: Engine) -> list:
    return sorted(str(c).split("#")[-1] for c in eng.sheet.objects(None, AR.selected))


def findings(eng: Engine) -> list:
    return sorted(str(t) for f in eng.sheet.subjects(RDF.type, LR.Finding)
                  for t in eng.sheet.objects(f, LR.text))


# --- the architect layer: a faithful wrap -------------------------------------------

def test_the_router_walks_the_pool_and_the_hand_prunes_a_branch(tmp_path):
    eng = Engine(Project.load(copy_architect(tmp_path), persist=False))
    assert eng.root_pool == AR.designPool and len(eng.experts) == 3 and eng.lint == []
    eng._begin()
    # repair hasn't settled or found anything: it doesn't raise a hand, its branch isn't walked
    assert eng._raises(AR.provideExpert) and not eng._raises(AR.repairExpert) and eng._raises(AR.tidyExpert)
    names = [[op.name for op in g] for g in eng._route()]
    assert names[0] == ["select a component"]                                          # trust 3
    assert names[1] == ["clear resolved findings", "default the constraints", "waive a constraint"]
    assert set(names[-1]) >= {"report: over budget"}   # operations no expert owns stay candidates


def test_the_experts_layer_changes_no_run(tmp_path):
    """Wrapping the operations as a pool reproduces the flat run exactly (the migration
    discipline of D34/D36, now through the router)."""
    without = Engine(Project.load(copy_architect(tmp_path, experts_layer=False), persist=False))
    n0 = run(without)
    with_ = Engine(Project.load(copy_architect(tmp_path), persist=False))
    n1 = run(with_)
    assert (chosen(without), findings(without), n0) == (chosen(with_), findings(with_), n1)


def test_with_a_pool_pick_still_matches_the_eager_choice(tmp_path):
    """The routed pick is still the flat winner: choose(applications()) (unrouted) agrees."""
    eng = Engine(Project.load(copy_architect(tmp_path), persist=False))
    ticks = 0
    while True:
        eager = choose(eng.applications())
        lazy = eng.pick()
        assert (lazy and lazy.id) == (eager and eager.id)
        if lazy is None:
            break
        eng.apply(lazy, run_tools=False)
        ticks += 1
    assert ticks > 3


def test_a_pool_sums_its_own_controllers(tmp_path):
    """Several controllers on one pool add up; a controller on a sibling pool does not apply."""
    eng = Engine(Project.load(copy_architect(tmp_path), persist=False))
    eng.edit(add=[(AR.proj, RDF.type, LR.Finding)])   # a finding: repairOnDrift would fire
    eng._begin()
    members = [AR.provideExpert, AR.repairExpert, AR.tidyExpert]
    order = lambda: [m.split("#")[-1] for m in eng._pool_order(eng.pools[AR.designPool], members)]
    assert order()[0] == "provideExpert"              # only tierTrust: 3 > 2 > 1
    eng.pool_controllers[AR.repairOnDrift].active = True
    assert order()[0] == "repairExpert"               # +5: repair sums to 7 > provide 3


def test_without_a_pool_nothing_changes(tmp_path):
    eng = Engine(Project.load(copy_architect(tmp_path, experts_layer=False), persist=False))
    assert eng.root_pool is None and eng.experts == {} and eng._route() is None


def test_the_sheet_steers_the_pool_live(tmp_path):
    """The state lifts a member's trust (`lr:trust`) — no model edit, no engine change."""
    eng = Engine(Project.load(copy_architect(tmp_path), persist=False))
    eng._begin()
    members = [AR.provideExpert, AR.repairExpert, AR.tidyExpert]   # repair hasn't raised yet
    first = lambda: eng._pool_order(eng.pools[AR.designPool], members)[0]
    assert first() == AR.provideExpert
    eng.edit(add=[(AR.tidyExpert, LR.trust, Literal(5))])   # the user steers: trust tidy now
    eng._begin()
    assert first() == AR.tidyExpert                          # 1 + 5 > provide's 3


# --- a synthetic tree: hierarchy, hand-raise, summation and who-wins ---------------

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/> . "
       "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

MODEL = PFX + '''
ex:early a lr:Operation ; rdfs:label "early" ; lr:params "x" ;
  lr:where "?x a ex:Item . FILTER NOT EXISTS { ?x ex:one true }" ; lr:insert "?x ex:one true" .
ex:late a lr:Operation ; rdfs:label "late" ; lr:params "x" ;
  lr:where "?x a ex:Item . FILTER NOT EXISTS { ?x ex:two true }" ; lr:insert "?x ex:two true" .
ex:third a lr:Operation ; rdfs:label "third" ; lr:params "x" ;
  lr:where "?x a ex:Item . FILTER NOT EXISTS { ?x ex:three true }" ; lr:insert "?x ex:three true" .

# e1 always raises (no hand); e2 raises only when ex:go holds; e3 always raises.
ex:e1 a lr:Expert ; rdfs:label "e1" ; lr:owns ex:early ; lr:weight 2 .
ex:e2 a lr:Expert ; rdfs:label "e2" ; lr:owns ex:late ;
  lr:handRaise [ lr:predicate ex:go ; lr:on lr:state ] ; lr:weight 1 .
ex:e3 a lr:Expert ; rdfs:label "e3" ; lr:owns ex:third ; lr:weight 1 .

# a two-level tree: root -> {sub -> {e1, e2}, e3}
ex:sub a lr:Pool ; rdfs:label "sub" ; lr:member ex:e1 , ex:e2 ; lr:weight 5 .
ex:root a lr:Pool ; rdfs:label "root" ; lr:member ex:sub , ex:e3 .

# one controller names both pools; each pool sums its own controllers.
ex:pick a lr:PoolController ; lr:pool ex:sub , ex:root ; lr:query """SELECT ?expert ?score WHERE {
  GRAPH lr:hands { lr:this lr:expert ?expert . ?expert lr:weight ?score } }""" .
'''
SHEET = PFX + "ex:a a ex:Item . ex:b ex:go ex:c ."


def make(tmp_path, model=MODEL, sheet=SHEET, extra="") -> Engine:
    (tmp_path / "model.ttl").write_text(model + extra)
    (tmp_path / "sheet.ttl").write_text(sheet)
    return Engine(Project.load(tmp_path, persist=False))


def groups(eng: Engine) -> list:
    eng._begin()
    return [[op.name for op in g] for g in eng._route()]


def test_the_tree_nests_and_orders_by_the_pool_controllers(tmp_path):
    eng = make(tmp_path)
    assert groups(eng) == [["early"], ["late"], ["third"]]  # sub (5) before e3 (1); e1 (2) before e2 (1)
    assert eng.pick().operation.name == "early"


def test_a_hand_prunes_a_branch(tmp_path):
    eng = make(tmp_path, sheet=PFX + "ex:a a ex:Item .")   # no ex:go: e2 can't raise
    assert groups(eng) == [["early"], ["third"]]
    assert eng.pick().operation.name == "early"


def test_flipping_an_experts_trust_moves_the_winner(tmp_path):
    eng = make(tmp_path)
    # the controller reads the manifest in GRAPH lr:hands, taken from the model's own triples
    eng.model.remove((EX.e2, LR.weight, None))
    eng.model.add((EX.e2, LR.weight, Literal(3)))
    assert groups(eng) == [["late"], ["early"], ["third"]]   # e2 (3) now before e1 (2)
    assert eng.pick().operation.name == "late"


def test_summed_controllers_on_one_pool(tmp_path):
    extra = '''
ex:boost a lr:PoolController ; lr:pool ex:sub ; lr:weight 1 ; lr:query """SELECT ?expert ?score WHERE {
  GRAPH lr:hands { lr:this lr:expert ?expert } VALUES (?expert ?score) { (ex:e2 10) } }""" .
'''
    eng = make(tmp_path, extra=extra)
    # sub now sums ex:pick (e1 2, e2 1) + ex:boost (e1 0, e2 10): e2 (11) before e1 (2)
    assert groups(eng) == [["late"], ["early"], ["third"]]
    # the root is unaffected: ex:boost only names ex:sub
    assert groups(eng)[2] == ["third"]


def test_a_pool_controller_can_be_toggled(tmp_path):
    extra = '''
ex:boost a lr:PoolController ; lr:pool ex:sub ; lr:weight 1 ; lr:active false ; lr:query """SELECT ?expert ?score WHERE {
  GRAPH lr:hands { lr:this lr:expert ?expert } VALUES (?expert ?score) { (ex:e2 10) } }""" .
'''
    eng = make(tmp_path, extra=extra)
    assert groups(eng) == [["early"], ["late"], ["third"]]   # off: ex:pick alone
    eng.pool_controllers[EX.boost].active = True
    assert groups(eng) == [["late"], ["early"], ["third"]]


# --- intensity: how strongly a hand rises, passed up the tree ----------------------

INT_MODEL = PFX + '''
ex:opA a lr:Operation ; rdfs:label "A" ; lr:params "x" ;
  lr:where "?x a ex:Item . FILTER NOT EXISTS { ?x ex:a true }" ; lr:insert "?x ex:a true" .
ex:opB a lr:Operation ; rdfs:label "B" ; lr:params "x" ;
  lr:where "?x a ex:Item . FILTER NOT EXISTS { ?x ex:b true }" ; lr:insert "?x ex:b true" .
ex:expA a lr:Expert ; lr:owns ex:opA ; lr:weight 1 .
ex:expB a lr:Expert ; lr:owns ex:opB ; lr:weight 1 .
ex:p a lr:Pool ; lr:member ex:expA , ex:expB .
# order by the *intensity* of the hand, not by weight
ex:byDemand a lr:PoolController ; lr:pool ex:p ; lr:query """SELECT ?expert ?score WHERE {
  GRAPH lr:hands { lr:this lr:expert ?expert . ?expert lr:intensity ?score } }""" .
'''
INT_SHEET = PFX + "ex:a a ex:Item ."


def reload(tmp_path, model, sheet=INT_SHEET) -> Engine:
    (tmp_path / "model.ttl").write_text(model)
    (tmp_path / "sheet.ttl").write_text(sheet)
    return Engine(Project.load(tmp_path, persist=False))


def test_a_declared_intensity_lifts_a_hand(tmp_path):
    assert groups(reload(tmp_path, INT_MODEL)) == [["A"], ["B"]]              # equal: IRI order
    louder = INT_MODEL + "ex:expB lr:intensity 5 ."
    assert groups(reload(tmp_path, louder)) == [["B"], ["A"]]                 # B's hand rises harder


def test_a_pool_intensity_is_the_loudest_member_and_propagates(tmp_path):
    eng = make(tmp_path, extra="ex:e1 lr:intensity 1 . ex:e2 lr:intensity 7 .")
    eng._begin()
    assert eng._intensity(EX.sub) == 7     # max of its members
    assert eng._intensity(EX.root) == 7    # and it propagates up (sub 7 > e3 1)


def test_a_controller_can_compute_the_intensity_it_passes_up(tmp_path):
    extra = '''
ex:boost a lr:PoolController ; lr:pool ex:sub ; lr:weight 1 ; lr:query """SELECT ?expert ?intensity WHERE {
  GRAPH lr:hands { lr:this lr:expert ?expert } VALUES (?expert ?intensity) { (ex:e1 10) } }""" .
'''
    eng = make(tmp_path, extra=extra)
    eng._begin()
    assert eng._intensity(EX.sub) == 10    # e1's contribution (10) raised the pool above its members


def test_a_parent_controller_reads_a_sub_pools_intensity(tmp_path):
    extra = '''
ex:e2 lr:intensity 9 .
ex:byDemand a lr:PoolController ; lr:pool ex:sub , ex:root ; lr:query """SELECT ?expert ?score WHERE {
  GRAPH lr:hands { lr:this lr:expert ?expert . ?expert lr:intensity ?score } }""" .
'''
    # at sub, e2 (9) beats e1 (1); at root, sub's propagated intensity (9) beats e3's (1)
    assert groups(make(tmp_path, extra=extra)) == [["late"], ["early"], ["third"]]


# --- inertia: decaying momentum damps the swap between experts ---------------------

INERTIA = PFX + '''
ex:opA a lr:Operation ; rdfs:label "A" ; lr:where "?x a ex:Item" ;
  lr:delete "?x ex:last ex:expA . ?x ex:last ex:expB" ;
  lr:insert "[] ex:by ex:expA . ?x ex:last ex:expA" .
ex:opB a lr:Operation ; rdfs:label "B" ; lr:where "?x a ex:Item" ;
  lr:delete "?x ex:last ex:expA . ?x ex:last ex:expB" ;
  lr:insert "[] ex:by ex:expB . ?x ex:last ex:expB" .
ex:expA a lr:Expert ; lr:owns ex:opA .
ex:expB a lr:Expert ; lr:owns ex:opB .
ex:p a lr:Pool ; lr:member ex:expA , ex:expB .
# a controller whose preference flips each tick: reward whichever expert did NOT run last
ex:flip a lr:PoolController ; lr:pool ex:p ; lr:query """SELECT ?expert ?score WHERE {
  GRAPH lr:hands { lr:this lr:expert ?expert }
  OPTIONAL { ?x ex:last ?expert }
  BIND(IF(BOUND(?x), -1, 1) AS ?score) }""" .
'''
INERTIA_INERTIA = INERTIA + '''
ex:inertia a lr:PoolController ; lr:pool ex:p ; lr:weight 3 ; lr:query """SELECT ?expert ?score WHERE {
  GRAPH lr:hands { lr:this lr:expert ?expert . ?expert lr:momentum ?score } }""" .
'''
INERTIA_SHEET = PFX + "ex:a a ex:Item ."


def applied(eng: Engine, n: int) -> list:
    out = []
    for _ in range(n):
        s = eng.step()
        if s.status != "applied":
            break
        out.append(s.application.operation.name)
    return out


def test_momentum_decays_and_awards_the_winning_path(tmp_path):
    eng = reload(tmp_path, INERTIA, INERTIA_SHEET)
    assert eng._momentum[EX.expA] == 0.0
    eng.step()  # A
    assert eng._momentum[EX.expA] == 1.0 and eng._momentum[EX.p] == 1.0
    eng.step()  # B
    assert eng._momentum[EX.expA] == 0.5 == eng.momentum_decay     # decayed
    assert eng._momentum[EX.expB] == 1.0 and eng._momentum[EX.p] == 1.5


def test_inertia_holds_the_incumbent_against_a_flipper(tmp_path):
    flipping = reload(tmp_path, INERTIA, INERTIA_SHEET)
    assert applied(flipping, 6) == ["A", "B", "A", "B", "A", "B"]   # the flipper swaps every tick
    holding = reload(tmp_path, INERTIA_INERTIA, INERTIA_SHEET)
    assert applied(holding, 6) == ["A"] * 6                          # momentum holds the incumbent


# --- lints --------------------------------------------------------------------------

def test_a_pool_controller_that_names_no_pool_is_linted(tmp_path):
    (tmp_path / "model.ttl").write_text(PFX + '''
ex:o a lr:Operation ; lr:where "" .
ex:e a lr:Expert ; lr:owns ex:o ; lr:weight 1 .
ex:p a lr:Pool ; lr:member ex:e .
ex:c a lr:PoolController ; lr:query """SELECT ?expert ?score WHERE {
  GRAPH lr:hands { lr:this lr:expert ?expert . ?expert ex:w ?score } }""" .''')
    (tmp_path / "sheet.ttl").write_text(PFX)
    assert any("names no pool" in w for w in Engine(Project.load(tmp_path, persist=False)).lint)


def test_a_pool_controller_that_cannot_tell_members_apart_is_linted(tmp_path):
    (tmp_path / "model.ttl").write_text(PFX + '''
ex:o a lr:Operation ; lr:where "" .
ex:e a lr:Expert ; lr:owns ex:o .
ex:p a lr:Pool ; lr:member ex:e .
ex:c a lr:PoolController ; lr:pool ex:p ; lr:query """SELECT (1 AS ?score) WHERE {
  GRAPH lr:hands { lr:this lr:expert ?expert } }""" .''')
    (tmp_path / "sheet.ttl").write_text(PFX)
    lint = Engine(Project.load(tmp_path, persist=False)).lint
    assert any("can't tell its members apart" in w for w in lint)


# --- loading checks -----------------------------------------------------------------

def test_an_operation_owned_by_two_experts_is_refused(tmp_path):
    (tmp_path / "model.ttl").write_text(PFX + '''
ex:o a lr:Operation ; lr:where "" .
ex:e1 a lr:Expert ; lr:owns ex:o .
ex:e2 a lr:Expert ; lr:owns ex:o .
ex:p a lr:Pool ; lr:member ex:e1 , ex:e2 .''')
    (tmp_path / "sheet.ttl").write_text(PFX)
    with pytest.raises(ValueError, match="owned by two experts"):
        Engine(Project.load(tmp_path, persist=False))


def test_a_pool_member_must_be_an_expert_or_a_pool(tmp_path):
    (tmp_path / "model.ttl").write_text(PFX + 'ex:p a lr:Pool ; lr:member ex:nobody .')
    (tmp_path / "sheet.ttl").write_text(PFX)
    with pytest.raises(ValueError, match="not an expert or a pool"):
        Engine(Project.load(tmp_path, persist=False))


def test_a_pool_cycle_is_refused(tmp_path):
    (tmp_path / "model.ttl").write_text(PFX + '''
ex:a a lr:Pool ; lr:member ex:b .
ex:b a lr:Pool ; lr:member ex:a .
ex:root a lr:Pool ; lr:member ex:a .''')
    (tmp_path / "sheet.ttl").write_text(PFX)
    with pytest.raises(ValueError, match="cycle"):
        Engine(Project.load(tmp_path, persist=False))
