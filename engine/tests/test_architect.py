"""examples/architect: a catalog, requirements, and a repair trajectory.

A project picks components from a catalog. Hosting is a hard constraint (a filter in the
operations), cheap is a preference (a controller). Drift is *derived* (no truth maintenance):
a sanity check reports it as findings on the sheet, and repairs are operations triggered by
those findings.
"""

import shutil
from pathlib import Path

from rdflib import RDF, Namespace

from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.readsets import ALL
from loopingrules.vocab import LR

AR = Namespace("https://example.org/architect#")
HUB = Namespace("https://loopingrules.org/hub#")
EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "architect"


def copy(tmp_path) -> Path:
    proj = tmp_path / "architect"
    shutil.copytree(EXAMPLE, proj, ignore=shutil.ignore_patterns(".lr"))
    return proj


def run(proj: Path, limit: int = 50) -> Engine:
    eng = Engine(Project.load(proj, persist=False))
    for _ in range(limit):
        if eng.step().status != "applied":
            break
    return eng


def local(node) -> str:
    return str(node).split("#")[-1]


def chosen(eng: Engine, design) -> dict:
    """capability -> component, for one design (through the view: the catalog is knowledge)."""
    g = eng.view
    return {local(g.value(c, AR.provides)): local(c) for c in g.objects(design, AR.selected)}


def findings(eng: Engine):
    return list(eng.sheet.subjects(RDF.type, LR.Finding))


def waivers(eng: Engine, design) -> set:
    """The (capability, dimension) pairs a design has waived."""
    return {(eng.sheet.value(w, AR.waives), eng.sheet.value(w, AR.dimension))
            for w in eng.sheet.objects(design, AR.waived)}


def test_it_selects_the_cheapest_compatible_components(tmp_path):
    eng = run(copy(tmp_path))
    assert chosen(eng, AR.proj) == {
        "Auth": "Keycloak", "Storage": "Postgres", "Messaging": "Kafka",
        "CDN": "Cloudflare", "Gateway": "ApiGateway", "Observability": "Prometheus",
    }  # all on-prem except CDN, which is cloud-only; Observability is a *dependency* repair
    assert int(eng.view.value(AR.proj, AR.totalCost)) == 5  # derived (D38): read the view


def test_a_cloud_only_capability_is_waived_off_track_and_back_on(tmp_path):
    eng = run(copy(tmp_path))
    g = eng.sheet
    assert (AR.CDN, AR.hosting) in waivers(eng, AR.proj)  # the constraint was relaxed ...
    assert (AR.proj, AR.selected, AR.Cloudflare) in g     # ... and the cloud component chosen
    says = [str(t) for s, p, t in g.triples((None, LR.text, None))]
    assert any("waiving the hosting constraint" in s for s in says)


def test_a_second_dimension_is_data_not_code(tmp_path):
    """The claim widened: a *second* hard constraint (`ar:license`) is knowledge — one
    dimension line, its values, each component's value. The selection operations name no
    dimension, so they select by it unchanged (knowledge-only, like the first)."""
    proj = copy(tmp_path)
    with (proj / "sheet.ttl").open("a", encoding="utf-8") as f:
        f.write('\nar:ossOnly a ar:Design ; ar:capability ar:Messaging , ar:Storage ;'
                ' ar:license ar:OpenSource ; ar:budget 100 .\n')
    eng = run(proj)
    # the same operations pick the open-source providers, with no rule that names licensing
    assert chosen(eng, AR.ossOnly) == {"Messaging": "Kafka", "Storage": "Postgres"}
    assert {d for d in eng.knowledge.subjects(RDF.type, AR.Dimension)} == {AR.hosting, AR.license}
    for op in eng.operations:
        assert "ar:hosting" not in op.where and "ar:license" not in op.where, op.name


def test_a_waiver_relaxes_only_its_own_dimension(tmp_path):
    """The interaction: relaxing hosting for a capability must not silently relax its licence.
    A cloud-only, commercial component breaks *two* dimensions, so it takes two waivers — the
    one thing a single `ar:waived ?cap` flag could not express."""
    proj = copy(tmp_path)
    with (proj / "sheet.ttl").open("a", encoding="utf-8") as f:
        f.write('\nar:strictCdn a ar:Design ; ar:capability ar:CDN ;'
                ' ar:hosting ar:OnPrem ; ar:license ar:OpenSource ; ar:budget 100 .\n')
    eng = run(proj)
    assert waivers(eng, AR.strictCdn) == {(AR.CDN, AR.hosting), (AR.CDN, AR.license)}
    assert (AR.strictCdn, AR.selected, AR.Cloudflare) in eng.sheet


def test_a_licence_only_mismatch_waives_only_the_licence(tmp_path):
    """A waiver is scoped: a design compatible on hosting but not on licence waives the licence
    alone, and the component is then chosen off track and back on like any repair."""
    proj = copy(tmp_path)
    with (proj / "sheet.ttl").open("a", encoding="utf-8") as f:
        f.write('\nar:ossCdn a ar:Design ; ar:capability ar:CDN ;'
                ' ar:hosting ar:Any ; ar:license ar:OpenSource ; ar:budget 100 .\n')
    eng = run(proj)
    assert waivers(eng, AR.ossCdn) == {(AR.CDN, AR.license)}
    assert (AR.ossCdn, AR.selected, AR.Cloudflare) in eng.sheet


def test_the_generic_dimension_filter_reads_a_finite_universe(tmp_path):
    """D57: naming the dimension only as a variable (`?dim a ar:Dimension`) reads the *declared
    universe* — the dimension predicates in knowledge — not `ALL`. So the generic selection stays
    generic *and* pruned (re-matched only when a relevant key changes), with no per-dimension
    clause: adding a dimension is knowledge-only. `check` names its predicates, and stays narrow."""
    from rdflib import RDF
    eng = Engine(Project.load(copy(tmp_path), persist=False))
    universe = {(RDF.type, AR.Dimension), AR.hosting, AR.license}
    for op in (AR.select, AR.resolve, AR.waive, AR.defaultDimension):
        assert ALL not in eng._op_reads[op], op
        assert universe <= eng._op_reads[op], op
    assert ALL not in eng._op_reads[AR.check]


def test_an_unstated_hosting_is_defaulted_and_told(tmp_path):
    eng = run(copy(tmp_path))
    g = eng.sheet
    assert g.value(AR.proj2, AR.hosting) == AR.Any
    assert chosen(eng, AR.proj2) == {"Auth": "Keycloak", "Storage": "Postgres"}


def test_a_dependency_gap_is_reported_on_the_sheet_then_repaired(tmp_path):
    eng = run(copy(tmp_path))
    g = eng.sheet
    # the gateway depends on observability: a repair (triggered by the finding) chose Prometheus
    assert (AR.proj, AR.selected, AR.Prometheus) in g
    # and the finding was cleared *explicitly* (no truth maintenance): it is gone
    assert not any((f, AR.unmet, AR.Observability) in g for f in findings(eng))


def test_unresolvable_needs_stay_as_findings(tmp_path):
    eng = run(copy(tmp_path))
    g = eng.sheet
    fs = findings(eng)
    assert any((f, AR.unmet, AR.Secrets) in g for f in fs)      # nothing provides secrets
    assert any((f, HUB.overBudgetOf, AR.proj) in g for f in fs)  # 5 > 3, by the hub rule (doc/notes/hubs.md)


def test_adding_a_requirement_is_a_line(tmp_path):
    """The claim: a new project is data, not code. Nothing in the model changes."""
    proj = copy(tmp_path)
    with (proj / "sheet.ttl").open("a", encoding="utf-8") as f:
        f.write('\nar:cloudAuth a ar:Design ; ar:capability ar:Auth ;'
                ' ar:hosting ar:Cloud ; ar:budget 100 .\n')
    eng = run(proj)
    # a new hosting is handled by the existing filter: this one picks the cloud component
    assert chosen(eng, AR.cloudAuth) == {"Auth": "Auth0"}
