"""examples/hub: a domain-free vocabulary other packs bind to (doc/notes/hubs.md).

A hub is a library pack of *roles*; a rule names a role, a domain supplies the words with a
binding (`?class hub:budget <its predicate>`). So one rule — named only after the hub's roles —
serves every domain that binds them: the M+N bet on the vocabulary, and the same "resolve a name
against the available vocabulary" move the NL converter makes (`loopingrules/nl.py`), as data.
"""

import shutil
from pathlib import Path

from rdflib import Namespace

from loopingrules.engine import Engine
from loopingrules.project import Project

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
HUB = EXAMPLES / "hub"
AR = Namespace("https://example.org/architect#")
HUB_NS = Namespace("https://loopingrules.org/hub#")
PICK = Namespace("https://example.org/pick#")

# A second domain: a different vocabulary, the *same* hub rule, one binding line. The shape is
# named `pick:OrderShape` (not `pick:Order`) so the class is not itself a definition, or the
# binding (`pick:Order hub:budget …`) would be a definition, invisible to the rule (D28).
MODEL = """\
@prefix lr:   <https://loopingrules.org/ns#> .
@prefix pick: <https://example.org/pick#> .
@prefix hub:  <https://loopingrules.org/hub#> .
@prefix sh:   <http://www.w3.org/ns/shacl#> .
@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .

pick:OrderShape a sh:NodeShape ; sh:targetClass pick:Order ;
  sh:property [ sh:path pick:budget ; sh:maxCount 1 ; sh:datatype xsd:integer ] ;
  sh:property [ sh:path pick:cost ; sh:maxCount 1 ; sh:datatype xsd:integer ] .

pick:Order hub:budget pick:budget ; hub:cost pick:cost .
"""

SHEET = """\
@prefix pick: <https://example.org/pick#> .
pick:widget a pick:Order ; pick:budget 5 ; pick:cost 9 .
"""


def run_on(eng: Engine) -> None:
    for _ in range(80):
        if eng.step().status != "applied":
            break


def over_budget(eng: Engine) -> set:
    """What the hub rule reported: the things it found over budget (the object of the finding)."""
    return set(eng.sheet.objects(None, HUB_NS.overBudgetOf))


def test_the_hub_rule_fires_in_architect_over_its_binding(tmp_path):
    """architect names the rule nowhere; one knowledge line binds the roles to its own words."""
    proj = tmp_path / "architect"
    shutil.copytree(EXAMPLES / "architect", proj, ignore=shutil.ignore_patterns(".lr"))
    eng = Engine(Project.load(proj, persist=False))
    run_on(eng)
    assert AR.proj in over_budget(eng)          # 5 > 3, reported by the hub's generic rule


def test_the_rule_names_no_domain_word(tmp_path):
    """The characteristic: the rule's own text carries only roles, never a domain predicate."""
    proj = tmp_path / "architect"
    shutil.copytree(EXAMPLES / "architect", proj, ignore=shutil.ignore_patterns(".lr"))
    eng = Engine(Project.load(proj, persist=False))
    op = next(o for o in eng.operations if o.iri == HUB_NS.overBudget)
    for word in ("ar:budget", "ar:totalCost", "ar:Design"):
        assert word not in op.where


def test_one_rule_serves_a_second_domain(tmp_path):
    """The same hub pack, byte-identical, over a different vocabulary — only a binding line."""
    proj = tmp_path / "second"
    (proj / "layers").mkdir(parents=True)
    shutil.copytree(HUB, proj / "layers" / "hub", ignore=shutil.ignore_patterns(".lr"))
    (proj / "model.ttl").write_text(MODEL, encoding="utf-8")
    (proj / "sheet.ttl").write_text(SHEET, encoding="utf-8")
    eng = Engine(Project.load(proj, persist=False))
    run_on(eng)
    assert PICK.widget in over_budget(eng)      # 9 > 5, the same rule


def test_the_hub_rule_reads_a_finite_universe(tmp_path):
    """D57: the hub's role join (`?x ?role ?value`) reads the *declared* role universe — the
    binding's predicates in knowledge — not `ALL`. So the generic rule is pruned as well as
    generic: it is re-matched only when a role value or a binding changes."""
    from rdflib import RDF
    from loopingrules.readsets import ALL
    proj = tmp_path / "architect"
    shutil.copytree(EXAMPLES / "architect", proj, ignore=shutil.ignore_patterns(".lr"))
    eng = Engine(Project.load(proj, persist=False))
    reads = eng._op_reads[HUB_NS.overBudget]
    assert ALL not in reads
    assert {(RDF.type, AR.Design), HUB_NS.budget, HUB_NS.cost, AR.budget, AR.totalCost} <= reads


def test_the_installed_hub_is_the_canonical_pack():
    """What architect installed is the one pack every domain installs (the second-app rule)."""
    for name in ("package.ttl", "model.ttl", "knowledge.ttl"):
        installed = (EXAMPLES / "architect" / "layers" / "hub" / name).read_bytes()
        assert installed == (HUB / name).read_bytes(), name
