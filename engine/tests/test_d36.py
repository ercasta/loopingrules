"""Design D36: choosing reads only the current state; effects only for the winner; a net
of proposers (each names its inputs; only outputs nobody reads reach the selection)."""

import re
import shutil

import pytest
from rdflib import URIRef

from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.proposers import Proposal

from test_lazy_pick import ROOT, project as folder_project, stub_shell

EX = "https://example.org/"
PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/> . "
       "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

# Pass the input proposals through unchanged.
PASS = """CONSTRUCT { ?p ?x ?y . ?b ?u ?v }
          WHERE { GRAPH lr:proposals { ?p a lr:Proposal ; ?x ?y . OPTIONAL { ?p lr:binds ?b . ?b ?u ?v } } }"""


def add_pack(project_dir, name: str, ttl: str) -> None:
    d = project_dir / "layers" / name
    d.mkdir(parents=True)
    pfx = "@prefix lr: <https://loopingrules.org/ns#> . @prefix pz: <https://example.org/pass#> .\n"
    (d / "package.ttl").write_text(pfx + f'<urn:lr:package> a lr:Package ; lr:version "0.1.0" ; '
                                         f'<http://purl.org/dc/terms/title> "{name}" .')
    (d / "net.ttl").write_text(pfx + ttl)


def trace(eng, limit=500):
    out = []
    for _ in range(limit):
        r = eng.step()
        if r.application is not None:
            b = " ".join(f"{k}={v.n3()}" for k, v in sorted(r.application.bindings.items()))
            out.append(re.sub(r"<urn:lr:gen[^>]*>|<[^>]*/gen/[^>]*>", "<gen>", f"{r.application.operation.name} {b}"))
        if r.status != "applied":
            out.append(r.status)
            return out
    return out


@pytest.mark.parametrize("example, layer", [("folder-scan", False), ("folder-scan", True),
                                            ("folder-scan-goal", False)])
def test_passing_the_built_in_through_changes_nothing(tmp_path, example, layer):
    """Read by a proposer, the built-in proposes every candidate in D34's order; passed
    through unchanged, the selection makes D34's choices."""
    plain = Engine(folder_project(tmp_path / "a", example, layer), shell=stub_shell(), approver=lambda c: True)
    proj = folder_project(tmp_path / "b", example, layer)
    add_pack(proj.path, "pass", f'pz:pass a lr:Proposer ; lr:input lr:builtinProposer ; lr:query """{PASS}""" .')
    reloaded = Project.load(proj.path, persist=False)
    for t in proj.sheet - Project.load(proj.path, persist=False).sheet:  # e.g. the goal it adds
        reloaded.sheet.add(t)
    netted = Engine(reloaded, shell=stub_shell(), approver=lambda c: True)
    assert netted._net.builtin_consumed and netted.lint == []
    assert trace(netted) == trace(plain)


# --- a small model for the net --------------------------------------------------------

MODEL = PFX + '''
ex:pick a lr:Operation ; rdfs:label "pick" ; lr:params "x" ;
  lr:where "?x a ex:Item . FILTER NOT EXISTS { ?x ex:done true }" ; lr:insert "?x ex:done true" .
ex:take a lr:Operation ; rdfs:label "take" ; lr:params "x" ;
  lr:where "?x a ex:Item . FILTER NOT EXISTS { ?x ex:done true }" ; lr:insert "?x ex:done true . ?x ex:by ex:taker" .
ex:wait a lr:Operation ; rdfs:label "wait" ; lr:where "ex:hold ex:on true" .
'''
SHEET = PFX + "ex:a a ex:Item . ex:b a ex:Item . ex:c a ex:Item ."

TAKER = 'ex:taker a lr:Proposer ; rdfs:label "taker" ; lr:proposes ex:take ; lr:trigger [ lr:predicate rdf:type ; lr:on lr:state ] .\n'
# While ex:hold ex:on true: propose ex:wait instead of its input; otherwise pass it through.
# (A CONSTRUCT template's constant triples are made for every solution: the wait proposal
# needs a variable that only the holding branch binds.)
GATE = '''ex:gate a lr:Proposer ; rdfs:label "gate" ; lr:input {inputs} ; lr:query """
  CONSTRUCT {{ ?p ?x ?y . ?b ?u ?v . ?w a lr:Proposal ; lr:operation ex:wait ; lr:probability 1.0 . }}
  WHERE {{ {{ FILTER NOT EXISTS {{ ex:hold ex:on true }}
             GRAPH lr:proposals {{ ?p a lr:Proposal ; ?x ?y . OPTIONAL {{ ?p lr:binds ?b . ?b ?u ?v }} }} }}
          UNION {{ ex:hold ex:on true BIND(ex:waiting AS ?w) }} }}""" .
'''


def make(tmp_path, ttl, impls=None):
    (tmp_path / "model.ttl").write_text(MODEL + PFX + ttl)
    (tmp_path / "sheet.ttl").write_text(SHEET)
    return Engine(Project.load(tmp_path, persist=False), proposers={EX + k: v for k, v in (impls or {}).items()})


def take(x):
    return Proposal(URIRef(EX + "take"), {"x": URIRef(EX + x)}, 1.0)


def hold(eng, on=True):
    t = (URIRef(EX + "hold"), URIRef(EX + "on"), URIRef("true"))
    from rdflib import Literal
    t = (t[0], t[1], Literal(True))
    eng.edit(add=[t] if on else [], remove=[] if on else [t])


def test_a_gated_proposer_reaches_the_selection_only_through_the_gate(tmp_path):
    eng = make(tmp_path, TAKER + GATE.format(inputs="ex:taker"), {"taker": lambda v: [take("b")]})
    assert [str(x) for x in eng._net.sinks] == ["https://loopingrules.org/ns#builtinProposer", EX + "gate"]
    hold(eng)
    r = eng.step()
    # the taker's proposal never reaches the selection: the gate proposed wait (a no-op, D21),
    # and the built-in's pick wins over it
    assert {x.operation for x in r.report.records} == {EX + "pick", EX + "wait"}
    assert r.application.operation.name == "pick"
    hold(eng, False)
    r = eng.step()
    assert r.application.operation.name == "take"  # passed through; ties go to ex:gate's IRI


def test_the_gate_holds_back_the_built_in_too(tmp_path):
    eng = make(tmp_path, GATE.format(inputs="lr:builtinProposer"))
    assert eng._net.builtin_consumed
    hold(eng)
    r = eng.step()
    assert r.status == "stopped" and r.application.operation.name == "wait"
    hold(eng, False)
    assert eng.step().application.operation.name == "pick"


def test_one_output_can_feed_several_proposers(tmp_path):
    seen = []
    ttl = TAKER + GATE.format(inputs="ex:taker") + '''ex:spy a lr:Proposer ; lr:input ex:taker .\n'''
    eng = make(tmp_path, ttl, {"taker": lambda v: [take("b")], "spy": lambda v, inputs: seen.append(inputs) or []})
    eng.step()
    assert [(p.operation, p.probability, p.by) for p in seen[0]] == [(URIRef(EX + "take"), 1.0, URIRef(EX + "taker"))]
    assert set(eng._net.sinks) == {URIRef("https://loopingrules.org/ns#builtinProposer"), URIRef(EX + "gate"),
                                   URIRef(EX + "spy")}


def test_a_proposer_not_consulted_passes_its_inputs_through(tmp_path):
    calls = []
    ttl = TAKER + '''ex:gate2 a lr:Proposer ; lr:input ex:taker ; lr:trigger [ lr:predicate ex:never ] .\n'''
    eng = make(tmp_path, ttl, {"taker": lambda v: [take("c")], "gate2": lambda v, i: calls.append(1) or []})
    eng.step()  # first tick: every change trigger fires
    r = eng.step()
    assert len(calls) == 1 and r.application.operation.name == "take"


def test_levels_run_in_order_and_cycles_are_refused(tmp_path):
    eng = make(tmp_path, TAKER + GATE.format(inputs="ex:taker"), {"taker": lambda v: []})
    assert [[p.name for p in lv] for lv in eng._net.levels] == [["taker"], ["gate"]]
    other = tmp_path / "cycle"
    other.mkdir()
    with pytest.raises(ValueError, match="cycle"):
        make(other, 'ex:p a lr:Proposer ; lr:input ex:q .\nex:q a lr:Proposer ; lr:input ex:p .\n')


@pytest.mark.parametrize("ttl, problem", [
    ('ex:p a lr:Proposer ; lr:input ex:p .', "its own output"),
    ('ex:p a lr:Proposer ; lr:input lr:builtinProposer ; lr:query "SELECT * WHERE { ?s ?p ?o }" .', "CONSTRUCT"),
    ('lr:builtinProposer a lr:Proposer ; lr:trigger [ lr:predicate ex:q ] .', "engine's own"),
])
def test_bad_net_declarations_are_refused(tmp_path, ttl, problem):
    with pytest.raises(ValueError, match=problem):
        make(tmp_path, ttl)


def test_an_undeclared_input_is_empty_and_linted(tmp_path):
    eng = make(tmp_path, GATE.format(inputs="ex:nobody"))
    assert eng.lint == [f"proposer 'gate' takes input from {EX}nobody, which isn't declared: that input is empty"]
    assert eng.step().application.operation.name == "pick"


def test_preferences_apply_to_every_proposal(tmp_path):
    # D34's operation controllers rank at the selection, whoever proposed
    ttl = TAKER + '''ex:noTake a lr:OperationController ; lr:query """SELECT (-5 AS ?score) WHERE {
                       GRAPH lr:action { lr:this lr:operation ex:take } }""" .\n'''
    eng = make(tmp_path, ttl, {"taker": lambda v: [take("b")]})
    eng.builtin_weight = 0.1  # the taker is far likelier, but its operation is dispreferred
    assert eng.step().application.operation.name == "pick"


# --- the display pacer over the Rubik solver (examples/rubik-show + rubik-solver) -------

def test_the_pacer_interleaves_the_solver_s_moves_with_the_display(tmp_path):
    import sys
    sys.path.insert(0, str(ROOT / "rubik-solver"))
    from proposer import IRI, Solver
    from rdflib import Namespace
    viz = Namespace("https://example.org/rubik/viz#")
    proj = tmp_path / "rubik"
    shutil.copytree(ROOT / "rubik", proj, ignore=shutil.ignore_patterns(".lr", "*.py", "__pycache__"))
    for pack in ("rubik-viewer", "rubik-show", "rubik-solver"):
        (proj / "layers" / pack).mkdir(parents=True)
        for f in (ROOT / pack).glob("*.ttl"):
            shutil.copy(f, proj / "layers" / pack / f.name)
    eng = Engine(Project.load(proj, persist=False), proposers={IRI: Solver()})
    assert eng.lint == []
    eng.post("[] a rk:Scramble ; rk:moves ( mv:R mv:U ) .")
    eng.post("[] a rs:Solve .")
    moves, said, rounds = [], set(), 0
    text = URIRef("https://loopingrules.org/ns#text")
    while rounds < 8:  # the scramble's 2 turns, the start, then solver moves (D35 tests the whole solve)
        r = eng.run(max_ticks=20)
        rounds += 1
        said |= {str(o) for o in eng.sheet.objects(None, text)}
        turns = [m for m in eng.messages("out") if viz.Turn in m.types]
        # every stop leaves exactly one turn waiting to be shown: one move at a time
        assert r.status == "stopped" and r.application.operation.name == "wait for the viewer"
        assert len(turns) == 1
        moves.append(str(eng.sheet.value(turns[0].iri, viz.move)).rsplit("#", 1)[1])
        eng.ack([m.iri for m in eng.messages("out")])
    assert moves[:2] == ["R", "U"]  # the scramble, paced by the controller
    assert len(moves) == 8          # then the solver's moves, one at a time, paced by show:pace
    assert "Solving, with the solver." in said
