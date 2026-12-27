"""Read sets (D33) and the closed universe (D57).

A variable predicate bound by a declared class or an immutable binding reads a *finite* set, not
`ALL`; a name resolved through a role (the recipe's `?use ?role ?value`) is bounded by chaining;
a finite property path reads its edges, while `*`/`+` still read `ALL`. An open name (a delete by
name) reads `ALL` -- correctly.
"""

from rdflib import Graph, Namespace, RDF

from loopingrules.readsets import ALL, pattern_reads, reads, unbounded_names
from loopingrules.store import prologue

EX = Namespace("https://example.org/ex#")
HUB = Namespace("https://loopingrules.org/hub#")

TTL = ("@prefix ex:  <https://example.org/ex#> .\n"
       "@prefix hub: <https://loopingrules.org/hub#> .\n")


def kg(body: str) -> Graph:
    g = Graph()
    g.parse(data=TTL + body, format="turtle")
    return g


def reads_of(pattern: str, knowledge: Graph) -> frozenset:
    return pattern_reads(pattern, prologue(knowledge), knowledge)


def test_a_class_membership_bounds_a_variable_predicate():
    """`?dim a ex:Dim` bounds `?dim` to the declared dimensions -- a finite set, not ALL."""
    k = kg("ex:hosting a ex:Dim . ex:license a ex:Dim .")
    r = reads_of("?d ?dim ?wanted . ?dim a ex:Dim .", k)
    assert ALL not in r
    assert {(RDF.type, EX.Dim), EX.hosting, EX.license} <= r


def test_a_binding_bounds_a_role():
    """`?role` the object of an immutable `hub:budget` is bounded to the domain's predicate."""
    k = kg("ex:Design hub:budget ex:budget ; hub:cost ex:total .")
    r = reads_of("?x a ?class . ?class hub:budget ?b ; hub:cost ?c . ?x ?b ?budget ; ?c ?cost .", k)
    assert ALL not in r
    assert {(RDF.type, EX.Design), HUB.budget, HUB.cost, EX.budget, EX.total} <= r


def test_a_name_resolved_through_a_role_is_bounded_by_chaining():
    """The recipe's move: `?role` from `ex:of` bounds `?value` to the role's objects, so it reads
    its predicates (`ex:v1`) -- no ALL."""
    k = kg("ex:sel ex:of ex:r1 . ex:u ex:r1 ex:v1 . ex:node ex:v1 ex:w .")
    r = reads_of("?pc ex:of ?role . ?use ?role ?value . ?node ?value ?w .", k)
    assert ALL not in r
    assert {EX.of, EX.r1, EX.v1} <= r


def test_a_finite_path_reads_its_edges_but_a_star_reads_all():
    k = kg("")
    assert ALL not in reads_of("?a ex:p/ex:q ?b .", k)
    assert {EX.p, EX.q} <= reads_of("?a ex:p/ex:q ?b .", k)
    assert ALL in reads_of("?a ex:p* ?b .", k)


def test_an_open_name_reads_all_and_is_the_lint():
    """A variable predicate with no declared bound -- a delete by name -- reads ALL, and the
    lint names it (D57)."""
    k = kg("ex:t ex:p ex:v .")
    assert ALL in reads_of("?s ?p ?o .", k)
    assert unbounded_names("?s ?p ?o .", prologue(k), k) == {"?p"}


def test_without_a_universe_a_variable_predicate_reads_all():
    """Backward compatible: no universe (a derivation, say) keeps D33's blunt answer."""
    assert ALL in reads("SELECT * WHERE { ?s ?p ?o }")
