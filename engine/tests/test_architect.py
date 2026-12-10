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
from loopingrules.vocab import LR

AR = Namespace("https://example.org/architect#")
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
    assert (AR.proj, AR.waived, AR.CDN) in g            # the constraint was relaxed ...
    assert (AR.proj, AR.selected, AR.Cloudflare) in g   # ... and the cloud component chosen
    says = [str(t) for s, p, t in g.triples((None, LR.text, None))]
    assert any("waiving the OnPrem constraint" in s for s in says)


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
    assert any((f, AR.overBudgetOf, AR.proj) in g for f in fs)  # 5 > 3


def test_adding_a_requirement_is_a_line(tmp_path):
    """The claim: a new project is data, not code. Nothing in the model changes."""
    proj = copy(tmp_path)
    with (proj / "sheet.ttl").open("a", encoding="utf-8") as f:
        f.write('\nar:cloudAuth a ar:Design ; ar:capability ar:Auth ;'
                ' ar:hosting ar:Cloud ; ar:budget 100 .\n')
    eng = run(proj)
    # a new hosting is handled by the existing filter: this one picks the cloud component
    assert chosen(eng, AR.cloudAuth) == {"Auth": "Auth0"}
