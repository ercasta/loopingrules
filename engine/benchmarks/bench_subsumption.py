"""bench_subsumption -- subsumption, the safe translation (doc/notes/subsumption.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_subsumption.py --check

`rdfs:subClassOf` / `rdfs:subPropertyOf` are the **lossless** translation: an instance of a subclass
*is* the superclass. They are materialized as **derived triples** by compiled judges, so a rule over a
general type or predicate fires on a specific one, with no change to matching -- and a model with no
hierarchy is unchanged.

Falsifiers, in `--check`:
  1. a rule over a superclass does **not** fire on a subclass instance (class subsumption broken);
  2. the same rule fires with **no** `subClassOf` (a false positive -- the parse ignores the meaning);
  3. a rule over a superproperty does **not** fire on a subproperty triple (property subsumption broken);
  4. a model with no hierarchy compiles a subsumption judge (it must be inert).
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from rdflib import Literal, Namespace

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402

EX = Namespace("https://example.org/")
PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

# A judge wakes a proposer from a plain flag; the proposer's `lr:where` reads the *general* type,
# which subsumption makes true.
READY = '''
ex:ready a lr:Judge ; rdfs:label "ready things" ;
  lr:query """CONSTRUCT { ex:goal ex:open ?x } WHERE { ?x ex:ready true }""" .
'''
TAG_ANIMAL = '''
ex:tagAnimal a lr:ActionProposer ; rdfs:label "tag an animal" ;
  lr:listensTo ex:ready ;
  lr:consideration [ lr:pattern """ex:goal ex:open ?x""" ; lr:weight 1 ; lr:hard true ] ;
  lr:combine lr:Sum ; lr:params "x" ;
  lr:where """ex:goal ex:open ?x . ?x a ex:Animal .
FILTER NOT EXISTS { ?x ex:tagged true }""" ;
  lr:insert """?x ex:tagged true""" .
'''
NOTE_RELATES = '''
ex:noteRel a lr:ActionProposer ; rdfs:label "note a relation" ;
  lr:listensTo ex:ready ;
  lr:consideration [ lr:pattern """ex:goal ex:open ?s""" ; lr:weight 1 ; lr:hard true ] ;
  lr:combine lr:Sum ; lr:params "s" ;
  lr:where """ex:goal ex:open ?s . ?s ex:relatesTo ?o .
FILTER NOT EXISTS { ?s ex:noted ?o }""" ;
  lr:insert """?s ex:noted ?o""" .
'''
DOG_SHEET = PFX + "ex:rex a ex:Dog ; ex:ready true ."
LIKES_SHEET = PFX + "ex:a a ex:Thing ; ex:ready true ; ex:likes ex:b ."

SUBCLASS = "ex:Dog rdfs:subClassOf ex:Animal .\n"
SUBPROP = "ex:likes rdfs:subPropertyOf ex:relatesTo .\n"


def make(root: Path, model: str, sheet: str) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    (root / "model.ttl").write_text(PFX + model)
    (root / "sheet.ttl").write_text(sheet)
    return Engine(Project.load(root, persist=False))


def n_subsumption(eng: Engine) -> int:
    return len([d for d in eng.judges if str(d.iri).startswith("urn:lr:subsumption")])


def run() -> bool:
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)

        # 1. a rule over a superclass fires on a subclass instance
        eng = make(root / "cls", READY + TAG_ANIMAL + SUBCLASS, DOG_SHEET)
        applied = eng.step().status == "applied"
        tagged = eng.sheet.value(EX.rex, EX.tagged) == Literal(True)
        print(f"  class:   Dog <= Animal -> rule over Animal on a Dog: "
              f"{'applied' if applied else 'no'} / tagged {tagged}  "
              f"[{n_subsumption(eng)} judge(s)]")

        # 2. the control: no hierarchy, the same rule does not fire
        ctl = make(root / "ctl", READY + TAG_ANIMAL, DOG_SHEET)
        ctl_ok = (ctl.step().status == "done" and ctl.sheet.value(EX.rex, EX.tagged) is None
                  and n_subsumption(ctl) == 0)
        print(f"  control: no subClassOf -> {'nothing (correct)' if ctl_ok else 'FIRED (wrong)'}")

        # 3. a rule over a superproperty fires on a subproperty triple
        engp = make(root / "prop", READY + NOTE_RELATES + SUBPROP, LIKES_SHEET)
        p_applied = engp.step().status == "applied"
        noted = engp.sheet.value(EX.a, EX.noted) == EX.b
        print(f"  property: likes <= relatesTo -> rule over relatesTo on a likes: "
              f"{'applied' if p_applied else 'no'} / noted {noted}  "
              f"[{n_subsumption(engp)} judge(s)]")

        class_ok = applied and tagged
        prop_ok = p_applied and noted
        ok = class_ok and ctl_ok and prop_ok
        print()
        if ok:
            print("PASS: subsumption is the safe translation -- a rule over a general type or predicate\n"
                  "  fires on a specific one through the derived triples, the control does not fire, and\n"
                  "  a model with no hierarchy compiles no subsumption judge.")
        else:
            print("FAIL: subsumption did not hold.")
        return ok


def check() -> int:
    print("bench_subsumption -- the safe translation (subsumption.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
