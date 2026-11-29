"""Design D37: proposer code declared by the project, given only what it reads, run once
the user approves it (per project, pinned to the file's hash)."""

import shutil

import pytest
from fastapi.testclient import TestClient
from rdflib import Literal, URIRef

from loopingrules.api import create_app
from loopingrules.check import check
from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.trust import TrustStore

from test_d36 import MODEL, PFX, SHEET
from test_lazy_pick import ROOT

EX = "https://example.org/"

# The proposer records what it's given, and proposes take(b).
CODE = '''
from rdflib import URIRef
from loopingrules.proposers import Proposal
seen = []
class Taker:
    def __call__(self, reads):
        seen.append(set(reads))
        return [Proposal(URIRef("https://example.org/take"), {"x": URIRef("https://example.org/b")}, 1.0)]
'''
TAKER = ('ex:taker a lr:Proposer ; rdfs:label "taker" ; lr:proposes ex:take ; '
         'lr:trigger [ lr:predicate rdf:type ; lr:on lr:state ] ; lr:implementation "taker.py#Taker" ;'
         ' lr:reads [ lr:subject ex:a ] .\n')


def make(tmp_path, ttl=TAKER, code=CODE):
    (tmp_path / "model.ttl").write_text(MODEL + PFX + ttl)
    (tmp_path / "sheet.ttl").write_text(SHEET + " ex:a ex:note 1 . ex:b ex:note 2 .")
    (tmp_path / "taker.py").write_text(code)
    return tmp_path


def test_declared_code_runs_only_once_approved(tmp_path):
    proj = make(tmp_path)
    eng = Engine(Project.load(proj, persist=False))
    [pr] = eng.proposers
    assert pr.status == "needs approval" and not pr.runnable
    assert any("isn't approved" in w and "taker.py#Taker" in w for w in eng.lint)
    assert eng.step().application.operation.name == "pick"  # the built-in alone

    trust = TrustStore(proj, tmp_path / "trust.ttl")
    eng = Engine(Project.load(proj, persist=False), code_trust=trust.code_trusted)
    assert eng.proposers[0].status == "needs approval"
    [ref] = eng.code_refs()
    trust.trust_code(ref)
    eng.reload_model()
    assert eng.proposers[0].status == "ready" and eng.lint == []
    assert eng.step().application.operation.name == "take"
    assert trust.rules() == []  # code approvals aren't trusted templates


def test_the_code_is_given_only_what_it_reads(tmp_path):
    proj = make(tmp_path)
    eng = Engine(Project.load(proj, persist=False), code_trust=lambda ref: True)
    eng.step()
    module = eng.proposers[0].impl.__class__.__module__
    import sys
    [reads] = sys.modules[module].seen
    a = URIRef(EX + "a")
    assert reads == {(a, URIRef("http://www.w3.org/1999/02/22-rdf-syntax-ns#type"), URIRef(EX + "Item")),
                     (a, URIRef(EX + "note"), Literal(1))}


def test_a_changed_file_needs_a_new_approval(tmp_path):
    proj = make(tmp_path)
    trust = TrustStore(proj, tmp_path / "trust.ttl")
    eng = Engine(Project.load(proj, persist=False), code_trust=trust.code_trusted)
    trust.trust_code(eng.code_refs()[0])
    (proj / "taker.py").write_text(CODE + "\n# changed\n")
    eng = Engine(Project.load(proj, persist=False), code_trust=trust.code_trusted)
    assert eng.proposers[0].status == "needs approval"
    # and another project's approval doesn't count
    other = tmp_path / "other"
    other.mkdir()
    make(other)
    assert Engine(Project.load(other, persist=False), code_trust=TrustStore(other, tmp_path / "trust.ttl")
                  .code_trusted).proposers[0].status == "needs approval"


def test_the_host_s_code_wins_and_needs_no_approval(tmp_path):
    from test_d36 import take
    proj = make(tmp_path)
    eng = Engine(Project.load(proj, persist=False), proposers={EX + "taker": lambda reads: [take("c")]})
    assert eng.proposers[0].status == "ready" and eng.code_refs() == []
    assert eng.step().application.bindings["x"] == URIRef(EX + "c")


def test_missing_or_broken_code_is_reported_not_fatal(tmp_path):
    proj = make(tmp_path, code="raise RuntimeError('boom')")
    eng = Engine(Project.load(proj, persist=False), code_trust=lambda ref: True)
    assert eng.proposers[0].status.startswith("failed to load: RuntimeError('boom')")
    (proj / "taker.py").unlink()
    eng = Engine(Project.load(proj, persist=False), code_trust=lambda ref: True)
    assert eng.proposers[0].status == "missing file: taker.py"


@pytest.mark.parametrize("ttl, problem", [
    ('ex:p a lr:Proposer ; lr:trigger [ lr:predicate ex:q ] ; lr:implementation "../x.py#X" .', "file.py#Name"),
    ('ex:p a lr:Proposer ; lr:trigger [ lr:predicate ex:q ] ; lr:implementation "x.py" .', "file.py#Name"),
    ('ex:p a lr:Proposer ; lr:input lr:builtinProposer ; lr:implementation "x.py#X" ; '
     'lr:query "CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }" .', "both"),
    ('ex:p a lr:Proposer ; lr:trigger [ lr:predicate ex:q ] ; lr:reads [ lr:var "x" ] .', "lr:reads needs"),
])
def test_bad_declarations_are_refused(tmp_path, ttl, problem):
    with pytest.raises(ValueError, match=problem):
        Engine(Project.load(make(tmp_path, ttl), persist=False))


def test_code_without_reads_is_linted(tmp_path):
    ttl = TAKER.replace(" lr:reads [ lr:subject ex:a ] .", " .").replace(" ;  .", " .")
    eng = Engine(Project.load(make(tmp_path, ttl), persist=False), code_trust=lambda ref: True)
    assert eng.lint == ["proposer 'taker' declares no lr:reads, so its code is given an empty sheet (D37)"]


def test_check_is_incomplete_until_the_code_is_approved(tmp_path):
    proj = make(tmp_path)
    r = check(proj, trust_path=tmp_path / "trust.ttl")
    assert r.exit_code == 2 and r.unapproved == ["taker (taker.py#Taker)"]
    r = check(proj, trust_path=tmp_path / "trust.ttl", trust_code=True)
    assert r.unapproved == [] and r.exit_code == 0


def test_the_api_lists_proposers_approves_and_reports(tmp_path):
    proj = make(tmp_path)
    client = TestClient(create_app(proj, tmp_path / "trust.ttl"))
    [p] = client.get("/api/state").json()["proposers"]
    assert (p["name"], p["kind"], p["status"], p["approved"]) == ("taker", "code", "needs approval", False)
    assert client.post("/api/proposers/nobody/approve").status_code == 404
    [p] = client.post("/api/proposers/taker/approve").json()["proposers"]
    assert p["status"] == "ready" and p["approved"]
    client.post("/api/autopilot/step")
    report = client.get("/api/state").json()["report"]
    assert "taker" in report["consulted"]
    assert {(r["proposer"], r["operation"], r["status"]) for r in report["records"]} >= {("taker", "ex:take", "chosen")}
    [p] = client.delete("/api/proposers/taker/approve").json()["proposers"]
    assert p["status"] == "needs approval"


@pytest.mark.slow
def test_the_rubik_solver_pack_solves_with_its_declared_code(tmp_path):
    """examples/rubik with the solver pack in layers/, as a user would set it up: the
    pack's proposer.py finds simulate.py in the project folder."""
    proj = tmp_path / "rubik"
    shutil.copytree(ROOT / "rubik", proj, ignore=shutil.ignore_patterns(".lr", "__pycache__"))
    shutil.copytree(ROOT / "rubik-solver", proj / "layers" / "rubik-solver",
                    ignore=shutil.ignore_patterns("__pycache__"))
    eng = Engine(Project.load(proj, persist=False), code_trust=lambda ref: True)
    assert eng.lint == [] and eng.proposers[0].status == "ready"
    eng.post("[] a rk:Scramble ; rk:moves ( mv:R mv:U2 mv:Fi mv:L ) .")
    eng.run(max_ticks=50)
    eng.post("[] a rs:Solve .")
    eng.run(max_ticks=400)
    assert "Solved." in {str(o) for o in eng.sheet.objects(None, URIRef("https://loopingrules.org/ns#text"))}
