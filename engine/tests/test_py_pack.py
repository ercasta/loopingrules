"""The `py` pack: a Python function as a value machine, and the loop idiom.

`pyast` lowers a function to a `py:` + `math:` machine: statements as steps, a name as a leaf, a loop
as a `math:Fold` (one idiom, several algebras). The pack ships the vocabulary and two pure tools
(`py:parse`, `py:compare`), so a search may run them (doc/notes/code_machine.md).
"""

from __future__ import annotations

import shutil
from pathlib import Path

from rdflib import Graph, Namespace, RDF, URIRef

from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.tools import pyast
from loopingrules.vocab import LR
from loopingrules import rules as R

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
P = Namespace("https://loopingrules.org/py#")
M = Namespace("https://loopingrules.org/math#")
M_INDEX = URIRef(str(M) + "index")

SRC = '''
def accrued_interest(principal, annual_rate, days):
    daily = annual_rate / 360
    return principal * daily * days

def sum_squares(n):
    total = 0
    for i in range(n):
        total += i * i
    return total

def biggest(n):
    return max(i * 2 for i in range(n))

def collect(values):
    out = []
    for v in values:
        out.append(v)
    return out
'''


def _lower(tmp_path, qualname: str) -> Graph:
    file = tmp_path / "code.py"
    file.write_text(SRC, encoding="utf-8")
    graph = Graph()
    graph.parse(data=pyast.run(file.as_posix(), qualname, "urn:t:task"), format="turtle")
    return graph


# --- the pack: the vocabulary and two pure tools ---------------------------------------------------

def _engine(root: Path) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    shutil.copytree(EXAMPLES / "math", root / "layers" / "math")
    shutil.copytree(EXAMPLES / "py", root / "layers" / "py")
    (root / "model.ttl").write_text("@prefix lr: <https://loopingrules.org/ns#> .\n", encoding="utf-8")
    (root / "sheet.ttl").write_text("@prefix lr: <https://loopingrules.org/ns#> .\n", encoding="utf-8")
    return Engine(Project.load(root, persist=False))


def test_the_pack_declares_its_pure_tools(tmp_path):
    tools = {str(t.iri).rsplit("#", 1)[-1]: t for t in _engine(tmp_path).tools}
    assert tools["parse"].pure and "pyast" in tools["parse"].command
    assert tools["compare"].pure and "sympy_eq" in tools["compare"].command
    assert tools["print"].pure and "pycode" in tools["print"].command


def test_the_pack_requires_the_math_coordinate(tmp_path):
    engine = _engine(tmp_path)
    requires = set(engine.model.objects(URIRef("urn:lr:package:py"), LR.requires))
    assert M.Expression in requires and M.value in requires
    assert (URIRef("urn:lr:package:py"), LR.provides, P.Function) in engine.model


# --- pyast: a function lowers to a machine ---------------------------------------------------------

def test_a_function_lowers_to_statements_and_expressions(tmp_path):
    g = _lower(tmp_path, "accrued_interest")
    fn = URIRef("urn:py:code.accrued_interest")
    assert (fn, RDF.type, P.Function) in g
    body = next(g.subjects(RDF.type, P.Body))
    statements = list(g.objects(body, P.statement))
    assert {g.value(s, RDF.type) for s in statements} == {P.Assign, P.Return}
    assert (fn, P.inFile, None) in g
    # the value of the return is a math: tree over the shared vocabulary
    ret = next(s for s in statements if (s, RDF.type, P.Return) in g)
    assert (g.value(ret, P.value), M.op, M.mul) in g
    assert not list(g.subjects(RDF.type, P.Unsupported))


def test_a_sum_loop_is_a_fold_with_add(tmp_path):
    g = _lower(tmp_path, "sum_squares")
    fold = next(g.subjects(RDF.type, M.Fold))
    assert (fold, M.op, M.add) in g
    assert (fold, M_INDEX, None) in g
    # the loop's own index is a named leaf the evaluator can bind
    term = g.value(fold, URIRef(str(M) + "term"))
    assert list(g.subjects(M.name, None))


def test_a_max_generator_is_a_fold_with_max(tmp_path):
    g = _lower(tmp_path, "biggest")
    fold = next(g.subjects(RDF.type, M.Fold))
    assert (fold, M.op, M.max) in g


def test_a_loop_past_a_fold_is_unsupported(tmp_path):
    g = _lower(tmp_path, "collect")
    kinds = sorted(str(k) for k in g.objects(None, P.kind))
    assert "For" in kinds and "List" in kinds
    assert list(g.subjects(RDF.type, P.Unsupported))


# --- the printer: a machine back to code, checked by meaning ---------------------------------------

def test_the_printer_renders_a_machine_back_to_python(tmp_path):
    """Rung 3 (code_machine.md §3): a lowered function prints back to Python that *runs* the same, and
    printing the machine of the printed code is a fixed point (it is a normal form)."""
    from loopingrules.tools import pycode
    machine = _lower(tmp_path, "sum_squares")
    source = pycode.render(machine, pycode.find_function(machine))
    assert source.startswith("def sum_squares(n):")
    ns: dict = {}
    exec(source, ns)                                    # the printed code, run
    assert ns["sum_squares"](4) == 14                   # 0 + 1 + 4 + 9
    printed = tmp_path / "printed.py"
    printed.write_text(source, encoding="utf-8")
    back = Graph()
    back.parse(data=pyast.run(printed.as_posix(), "sum_squares", "urn:t:task"), format="turtle")
    assert pycode.render(back, pycode.find_function(back)) == source


# --- the pack's landing: the code machine meets the shared math: coordinate ------------------------

def test_the_pack_ships_one_landing_that_names_the_code_leaves(tmp_path):
    """The `py` pack's assembling support (doc/notes/code_machine.md §5): one landing gives each lowered
    `py:Name` its `math:` name, so the expression the code already is becomes one the `math` machine
    reads -- a thin landing, never a result baked."""
    lowered = _lower(tmp_path, "accrued_interest")
    landing = R.load_rules(Graph().parse(EXAMPLES / "py" / "landings.ttl", format="turtle"))
    assert len(landing) == 1
    machine = Graph()
    for t in set(lowered) | R.run(landing, set(lowered)):
        machine.add(t)
    leaves = set(machine.subjects(RDF.type, P.Name))
    named = {s for s, _o in machine.subject_objects(M.name)}
    assert leaves and leaves <= named              # every code leaf got a math: name
