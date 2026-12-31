"""Algorithm judges: a judge whose query is code (design D59).

A judge may name a function instead of a CONSTRUCT: `lr:algorithm "file.py#name"`, plus the slice
it may read (`lr:reads`) and the predicates it writes (`lr:derives`). The engine gives it the
declared slice as a set of triples and takes back a set of triples. The file runs only once the
user approves its bytes (per project, hash-pinned), and its output is **not shape-checked**: an
algorithm may build through facts a shape would refuse.
"""

from rdflib import RDF, Literal, URIRef

from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.trust import TrustStore
from loopingrules.vocab import LR

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
       "@prefix sh: <http://www.w3.org/ns/shacl#> .\n")
EX = "https://example.org/"
A, B, C, D = (URIRef(EX + n) for n in ("a", "b", "c", "d"))
LINK, REACH, PRED = URIRef(EX + "link"), URIRef(EX + "reachable"), URIRef(EX + "pred")
GOAL, HAS = URIRef(EX + "goal"), URIRef(EX + "hasReach")

ALGOS = '''
from rdflib import URIRef
EX = "https://example.org/"
REACH = URIRef(EX + "reachable")
PRED = URIRef(EX + "pred")
SEEN = URIRef(EX + "seen")


def reachable(triples):
    """Transitive closure of ex:link -- awkward in SPARQL without a fixpoint."""
    edges = {}
    for s, p, o in triples:
        edges.setdefault(s, set()).add(o)
    out = set()
    for start in edges:
        seen, stack = set(), [start]
        while stack:
            for m in edges.get(stack.pop(), ()):
                if m not in seen and m != start:
                    seen.add(m)
                    stack.append(m)
        out |= {(start, REACH, m) for m in seen}
    return out


def predicates(triples):
    """Every predicate the slice carried -- to show the slice is exactly lr:reads."""
    return {(SEEN, PRED, p) for _s, p, _o in triples}
'''

BAD = '''
from rdflib import BNode, URIRef
EX = "https://example.org/"


def undeclared(triples):
    return {(URIRef(EX + "x"), URIRef(EX + "notDeclared"), URIRef(EX + "y"))}


def blank(triples):
    return {(BNode(), URIRef(EX + "reachable"), URIRef(EX + "y"))}
'''

REACH_JUDGE = '''
ex:reach a lr:Judge ; rdfs:label "reachable" ;
  lr:algorithm "algos.py#reachable" ;
  lr:reads [ lr:predicate ex:link ] ;
  lr:derives ex:reachable .
'''
LINKS = "ex:a ex:link ex:b . ex:b ex:link ex:c ."


def make(tmp_path, model: str, sheet: str, files: dict | None = None) -> Engine:
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "model.ttl").write_text(PFX + model)
    (tmp_path / "sheet.ttl").write_text(PFX + sheet)
    for name, text in (files or {"algos.py": ALGOS}).items():
        (tmp_path / name).write_text(text)
    return Engine(Project.load(tmp_path, persist=False),
                  trust=TrustStore(tmp_path, tmp_path / "trust.ttl"))


def test_an_algorithm_judge_is_inert_until_approved(tmp_path):
    eng = make(tmp_path, REACH_JUDGE, LINKS)
    assert not eng.derived.outputs.get(URIRef(EX + "reach"))  # nothing derived
    assert any("needs approval" in n for n in eng.algorithm_notes().values())
    assert any("algorithm judge" in w for w in eng.lint)


def test_once_approved_it_derives_facts(tmp_path):
    eng = make(tmp_path, REACH_JUDGE, LINKS)
    approved = eng.trust_algorithms()
    assert approved and approved[0].endswith("algos.py")
    assert (A, REACH, B) in eng.derived.graph
    assert (A, REACH, C) in eng.derived.graph
    assert (B, REACH, C) in eng.derived.graph
    assert (C, REACH, A) not in eng.derived.graph  # not a cycle
    assert eng.lint == [] or not any("algorithm judge" in w for w in eng.lint)


def test_the_slice_is_exactly_the_declared_reads(tmp_path):
    model = '''
    ex:seen a lr:Judge ; rdfs:label "seen predicates" ;
      lr:algorithm "algos.py#predicates" ;
      lr:reads [ lr:predicate ex:link ] ;
      lr:derives ex:pred .
    '''
    eng = make(tmp_path, model, LINKS + "ex:a ex:secret ex:z .")
    eng.trust_algorithms()
    preds = {o for _s, _p, o in eng.derived.graph.triples((URIRef(EX + "seen"), PRED, None))}
    assert preds == {LINK}  # ex:secret was not in the slice


def test_a_construct_judge_that_reads_it_runs_after(tmp_path):
    model = REACH_JUDGE + '''
    ex:mark a lr:Judge ; rdfs:label "mark reachable" ;
      lr:query """CONSTRUCT { ?s ex:hasReach true } WHERE { ?s ex:reachable ?o }""" .
    '''
    eng = make(tmp_path, model, LINKS)
    eng.trust_algorithms()
    assert (A, HAS, Literal(True)) in eng.derived.graph


def test_it_is_woken_by_a_change_to_its_reads(tmp_path):
    eng = make(tmp_path, REACH_JUDGE, LINKS)
    eng.trust_algorithms()
    assert (A, REACH, D) not in eng.derived.graph
    eng.edit(add=[(C, LINK, D)])  # a change to ex:link
    eng.refresh()
    assert (A, REACH, D) in eng.derived.graph


def test_an_algorithm_is_not_shape_checked(tmp_path):
    # a shape that forbids ex:reachable: a CONSTRUCT judge's triple would be dropped (D38),
    # but an algorithm's is kept (D59) -- it may build through facts a shape would refuse.
    shape = ('ex:NoReach a sh:NodeShape ; sh:targetSubjectsOf ex:reachable ;\n'
             '  sh:property [ sh:path ex:reachable ; sh:maxCount 0 ] .\n')
    construct = ('ex:r2 a lr:Judge ; rdfs:label "closure" ;\n'
                 '  lr:query """CONSTRUCT { ?b ex:reachable ?c } WHERE { ?a ex:link ?b . ?b ex:link ?c }""" .\n')
    eng_a = make(tmp_path / "algo", REACH_JUDGE + shape, LINKS)
    eng_a.trust_algorithms()
    assert (B, REACH, C) in eng_a.derived.graph  # kept, though it breaks the shape
    assert not eng_a.dropped_judges()

    eng_c = make(tmp_path / "construct", construct + shape, LINKS)
    assert (B, REACH, C) not in eng_c.derived.graph  # a CONSTRUCT judge's is dropped
    assert eng_c.dropped_judges()


def test_a_bad_output_is_refused(tmp_path):
    model = '''
    ex:bad a lr:Judge ; rdfs:label "undeclared" ;
      lr:algorithm "bad.py#undeclared" ;
      lr:reads [ lr:predicate ex:link ] ;
      lr:derives ex:reachable .
    '''
    eng = make(tmp_path, model, LINKS, {"bad.py": BAD})
    eng.trust_algorithms()
    assert (URIRef(EX + "x"), URIRef(EX + "notDeclared"), URIRef(EX + "y")) not in eng.derived.graph
    assert any("declared predicates" in n for n in eng.algorithm_notes().values())


def test_a_blank_node_output_is_refused(tmp_path):
    model = '''
    ex:bad a lr:Judge ; rdfs:label "blank" ;
      lr:algorithm "bad.py#blank" ;
      lr:reads [ lr:predicate ex:link ] ;
      lr:derives ex:reachable .
    '''
    eng = make(tmp_path, model, LINKS, {"bad.py": BAD})
    eng.trust_algorithms()
    assert not eng.derived.outputs.get(URIRef(EX + "bad"))
    assert any("blank nodes" in n for n in eng.algorithm_notes().values())


def test_the_loader_refuses_a_judge_with_both_query_and_algorithm(tmp_path):
    model = '''
    ex:both a lr:Judge ; rdfs:label "both" ;
      lr:query """CONSTRUCT { ex:x ex:y ex:z } WHERE { }""" ;
      lr:algorithm "algos.py#reachable" .
    '''
    import pytest
    with pytest.raises(ValueError, match="more than one of lr:query, lr:algorithm"):
        make(tmp_path, model, LINKS)


def test_the_loader_requires_derives(tmp_path):
    model = '''
    ex:nod a lr:Judge ; rdfs:label "no derives" ;
      lr:algorithm "algos.py#reachable" ; lr:reads [ lr:predicate ex:link ] .
    '''
    import pytest
    with pytest.raises(ValueError, match="must declare lr:derives"):
        make(tmp_path, model, LINKS)
