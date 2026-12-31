"""The shape split, and the router's own annotation: `lr:input` does not make a shape complex.

`validation.split_shapes` sends a "local" shape (constraints on the focus node and its direct values)
to incremental validation -- only the nodes a change touches -- and everything else to a full
validation on every tick. `lr:input` (which value a person may state, doc/notes/router.md) is an
**annotation the validator ignores**, so a shape carrying it is still local; without that, every
shape the router marked was re-validated in full on every tick.
"""

from rdflib import RDF, Graph, Namespace, URIRef

from loopingrules.validation import split_shapes, validate, validate_change

EX = Namespace("https://example.org/")

# A thing may carry at most one tag, and a person may state it (the router's mark).
SHAPES = """
@prefix ex: <https://example.org/> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix lr: <https://loopingrules.org/ns#> .
ex:ThingShape a sh:NodeShape ; sh:targetClass ex:Thing ;
  sh:property [ sh:path ex:tag ; sh:maxCount 1 ; lr:input true ] .
"""


def shapes() -> Graph:
    g = Graph()
    g.parse(data=SHAPES, format="turtle")
    return g


def focus(v: dict) -> URIRef:
    """The violation's focus node (`validate` renders it with `n3`, so the angle brackets go)."""
    return URIRef(v["focus"].strip("<>"))


def test_a_marked_shape_is_still_local():
    split = split_shapes(shapes())
    assert len(split.local) and not len(split.other)  # lr:input is an annotation, not a constraint


def test_the_violation_is_found_in_full():
    data = Graph()
    data.add((EX.a, RDF.type, EX.Thing))
    data.add((EX.a, EX.tag, EX.t1))
    data.add((EX.a, EX.tag, EX.t2))
    found = validate(data, shapes())
    assert [focus(v) for v in found] == [EX.a]
    assert found[0]["component"].endswith("MaxCountConstraintComponent")


def test_a_change_that_breaks_the_shape_is_still_caught():
    """The incremental path: the changed node is validated, though the shape is local now.

    `state` is the state **after** the change (what the tick validates: `resulting_state`), and
    `change` is what the change was."""
    state = Graph()
    state.add((EX.a, RDF.type, EX.Thing))
    state.add((EX.a, EX.tag, EX.t1))
    state.add((EX.a, EX.tag, EX.t2))  # the change
    state.add((EX.b, RDF.type, EX.Thing))
    state.add((EX.b, EX.tag, EX.t1))
    state.add((EX.b, EX.tag, EX.t2))  # already broken: not the change's doing
    change = {(EX.a, EX.tag, EX.t2)}
    found = validate_change(state, change, shapes(), split_shapes(shapes()))
    assert [focus(v) for v in found] == [EX.a]  # ex:b's pre-existing violation is not reported
    assert found[0]["component"].endswith("MaxCountConstraintComponent")


def test_an_irrelevant_change_reports_nothing():
    state = Graph()
    state.add((EX.a, RDF.type, EX.Thing))
    state.add((EX.a, EX.tag, EX.t1))
    change = {(EX.colour, EX.is_, EX.red)}
    assert validate_change(state, change, shapes(), split_shapes(shapes())) == []
