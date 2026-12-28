"""The pyast tool (code manipulation, step 2): a function as Turtle, its body scoped."""

import subprocess
import sys
import textwrap

import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import RDF

from loopingrules.tools import pyast
from loopingrules.tools.shell import parse_output

PY = Namespace(pyast.PY)
MATH = Namespace(pyast.MATH)
TASK = URIRef("urn:lr:gen:task1")

SOURCE = textwrap.dedent('''
    class Loan:
        def __init__(self, principal, annual_rate):
            self.principal = principal
            self.annual_rate = annual_rate

        def _daily_rate(self):
            """The rate for one day."""
            return self.annual_rate / 365

        def accrued_interest(self, days):
            rate = self._daily_rate()
            interest = self.principal * rate * days
            return interest

        def with_branch(self, days):
            if days < 0:
                return 0
            x: float = -days
            x *= 2
            return x ** 2


    def accrual_360(principal, rate, days, *rest, scale=1, **kw):
        return principal * rate * days / 360.0
''')


@pytest.fixture
def loans(tmp_path):
    f = tmp_path / "loans.py"
    f.write_text(SOURCE, encoding="utf-8")
    return f


def load(loans, qualname, **kw):
    text = pyast.run(str(loans), qualname, str(TASK), **kw)
    g = Graph()
    g.parse(data=text, format="turtle")
    return g


def body(g):
    [b] = list(g.subjects(RDF.type, PY.Body))
    stmts = sorted(g.objects(b, PY.statement), key=lambda s: int(g.value(s, PY["index"])))
    return b, stmts


def test_the_function_is_an_unscoped_entity(loans):
    g = load(loans, "Loan.accrued_interest")
    fn = URIRef("urn:py:loans.Loan.accrued_interest")
    assert (fn, RDF.type, PY.Function) in g
    assert g.value(fn, PY.qualname) == Literal("Loan.accrued_interest")
    assert g.value(fn, PY.module) == Literal("loans")
    assert g.value(fn, PY.line) == Literal(11)
    assert g.value(fn, PY.inClass) == URIRef("urn:py:loans.Loan")
    params = {str(g.value(p, PY.name)): int(g.value(p, PY["index"])) for p in g.objects(fn, PY.param)}
    assert params == {"self": 0, "days": 1}
    # entities carry no scope: they stay after the cleanup
    for s in (fn, URIRef("urn:py:loans.Loan"), *g.objects(fn, PY.param)):
        assert g.value(s, PY.scope) is None


def test_every_body_node_is_scoped(loans):
    g = load(loans, "Loan.accrued_interest")
    entities = {s for s in g.subjects() if isinstance(s, URIRef)}
    for s in set(g.subjects()) - entities:
        assert g.value(s, PY.scope) == TASK, s
    # every triple's subject is an entity or a scoped node: deleting the scope leaves nothing dangling
    scoped = set(g.subjects(PY.scope, TASK))
    for s, p, o in g:
        assert s in entities or s in scoped


def test_straight_line_body(loans):
    g = load(loans, "Loan.accrued_interest")
    _, (s0, s1, s2) = body(g)
    assert (s0, RDF.type, PY.Assign) in g and g.value(s0, PY.target) == Literal("rate")
    call = g.value(s0, PY.value)
    assert (call, RDF.type, PY.Call) in g and g.value(call, PY.func) == Literal("self._daily_rate")
    # interest = self.principal * rate * days  ->  mul(mul(self.principal, rate), days)
    e = g.value(s1, PY.value)
    assert g.value(e, MATH.op) == MATH.mul
    left, right = g.value(e, MATH.left), g.value(e, MATH.right)
    assert g.value(right, PY.id) == Literal("days")
    assert g.value(left, MATH.op) == MATH.mul
    attr = g.value(left, MATH.left)
    assert (attr, RDF.type, PY.Attribute) in g and g.value(attr, PY.attr) == Literal("principal")
    assert g.value(g.value(attr, PY.value), PY.id) == Literal("self")
    assert (s2, RDF.type, PY.Return) in g and g.value(g.value(s2, PY.value), PY.id) == Literal("interest")


def test_docstring_skipped_and_constants(loans):
    g = load(loans, "Loan._daily_rate")
    _, [ret] = body(g)
    e = g.value(ret, PY.value)
    assert g.value(e, MATH.op) == MATH.div
    assert g.value(g.value(e, MATH.right), MATH.const) == Literal(365)
    assert g.value(g.value(e, MATH.right), PY.line) == Literal(9)


def test_unsupported_constructs_are_marked(loans):
    g = load(loans, "Loan.with_branch")
    _, (s0, s1, s2, s3) = body(g)
    assert (s0, RDF.type, PY.Unsupported) in g and g.value(s0, PY.kind) == Literal("If")
    # annotated and augmented assignments are plain assignments
    assert g.value(s1, PY.target) == Literal("x") and g.value(g.value(s1, PY.value), MATH.op) == MATH.neg
    aug = g.value(s2, PY.value)
    assert g.value(aug, MATH.op) == MATH.mul and g.value(g.value(aug, MATH.left), PY.id) == Literal("x")
    assert g.value(g.value(s3, PY.value), MATH.op) == MATH.pow


def test_module_function_and_its_parameters(loans):
    g = load(loans, "accrual_360", module="bank.loans")
    fn = URIRef("urn:py:bank.loans.accrual_360")
    assert g.value(fn, PY.inClass) is None
    kinds = {str(g.value(p, PY.name)): (int(g.value(p, PY["index"])), g.value(p, PY.kind))
             for p in g.objects(fn, PY.param)}
    assert kinds["days"] == (2, None)
    assert kinds["rest"][1] == Literal("vararg") and kinds["scale"][1] == Literal("keywordOnly")
    assert kinds["kw"][1] == Literal("kwarg")
    _, [ret] = body(g)
    const = g.value(g.value(ret, PY.value), MATH.right)
    assert float(g.value(const, MATH.const)) == 360.0


def test_reloading_lands_on_the_same_entity(loans):
    a = load(loans, "Loan.accrued_interest")
    b = load(loans, "Loan.accrued_interest")
    ents = lambda g: {t for t in g if isinstance(t[0], URIRef)}  # noqa: E731
    assert ents(a) == ents(b)


def test_output_is_accepted_by_the_engine_s_parser(loans):
    """D42: refers to the task's existing minted name, mints nothing of its own."""
    existing = Graph()
    existing.add((TASK, RDF.type, URIRef("https://example.org/Task")))
    triples = parse_output(pyast.run(str(loans), "Loan.accrued_interest", str(TASK)), 100_000,
                           existing=existing)
    assert any(o == TASK for _, _, o in triples)


def test_cli(loans):
    p = subprocess.run([sys.executable, "-m", "loopingrules.tools.pyast", str(loans), "Loan._daily_rate",
                        "--scope", str(TASK)], capture_output=True, text=True, encoding="utf-8")
    assert p.returncode == 0, p.stderr
    assert "py:Return" in p.stdout
    bad = subprocess.run([sys.executable, "-m", "loopingrules.tools.pyast", str(loans), "Loan.nope",
                          "--scope", str(TASK)], capture_output=True, text=True)
    assert bad.returncode == 1 and "no function Loan.nope" in bad.stderr
    bad = subprocess.run([sys.executable, "-m", "loopingrules.tools.pyast", str(loans), "Loan._daily_rate",
                          "--scope", "not an iri"], capture_output=True, text=True)
    assert bad.returncode == 1 and "absolute IRI" in bad.stderr


MODEL = '''@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:load a lr:Operation ; rdfs:label "load" ;
  lr:where """?task a ex:Task ; ex:file ?f ; ex:function ?q . FILTER NOT EXISTS { ?task ex:asked true }
              BIND(CONCAT(ex:python, " -m loopingrules.tools.pyast '", ?f, "' ", ?q, " --scope ", STR(?task)) AS ?cmd)""" ;
  lr:insert """?task ex:asked true . [] a lr:ShellCall ; lr:command ?cmd ; lr:status lr:Pending ;
                                        lr:stdoutFormat lr:Turtle .""" .
'''


def test_the_engine_loads_a_function_through_the_shell(loans, tmp_path):
    from loopingrules.engine import Engine
    from loopingrules.project import Project
    from loopingrules.tools.shell import ShellTool, subprocess_executor
    from loopingrules.vocab import DONE, LR

    proj = tmp_path / "proj"
    proj.mkdir()
    python = sys.executable.replace("\\", "/")
    (proj / "model.ttl").write_text(MODEL.replace("ex:python", f'"\'{python}\'"'), encoding="utf-8")
    (proj / "sheet.ttl").write_text(
        f'@prefix ex: <https://example.org/> . ex:t1 a ex:Task ; ex:file "{loans.as_posix()}" ; '
        'ex:function "Loan._daily_rate" .', encoding="utf-8")
    eng = Engine(Project.load(proj, persist=False), shell=ShellTool(subprocess_executor(timeout=60)),
                 approver=lambda c: True)
    eng.run(max_ticks=5)
    [call] = list(eng.sheet.subjects(RDF.type, LR.ShellCall))
    assert eng.sheet.value(call, LR.status) == DONE, list(eng.sheet.objects(call, LR.stderrLine))
    assert (URIRef("urn:py:loans.Loan._daily_rate"), RDF.type, PY.Function) in eng.sheet
    task = URIRef("https://example.org/t1")
    scoped = set(eng.sheet.subjects(PY.scope, task))
    code = [t for t in eng.sheet if t[0] in scoped or str(t[0]).startswith("urn:py:")]
    assert int(eng.sheet.value(call, LR.produced)) == len(code)  # everything the tool said
    assert {eng.sheet.value(n, RDF.type) for n in scoped} >= {PY.Body, PY.Return, PY.Attribute, PY.Name}


def test_expressions_point_at_their_statement(loans):
    g = load(loans, "Loan.accrued_interest")
    _, (s0, s1, s2) = body(g)
    names = {str(g.value(n, PY.id)): g.value(n, PY.stmt) for n in g.subjects(RDF.type, PY.Name)}
    assert names["days"] == s1 and names["interest"] == s2
    assert g.value(s1, PY.stmt) is None  # statements don't point at themselves


def test_calls_and_fields_resolve_within_the_module(loans):
    g = load(loans, "Loan.accrued_interest")
    fn = URIRef("urn:py:loans.Loan.accrued_interest")
    helper = URIRef("urn:py:loans.Loan._daily_rate")
    [call] = list(g.subjects(RDF.type, PY.Call))
    assert g.value(call, PY.calls) == helper
    assert (fn, PY.calls, helper) in g and g.value(fn, PY.scope) is None
    field = URIRef("urn:py:loans.Loan.principal")
    [attr] = list(g.subjects(PY.attr, Literal("principal")))
    assert g.value(attr, PY.field) == field
    assert (field, RDF.type, PY.Field) in g and g.value(field, PY.inClass) == URIRef("urn:py:loans.Loan")
    assert g.value(field, PY.scope) is None


def test_unresolved_calls_and_module_functions(tmp_path):
    f = tmp_path / "m.py"
    f.write_text("def helper(x):\n    return x\n\ndef main(y):\n    return helper(y) + math.sqrt(y)\n")
    g = Graph().parse(data=pyast.run(str(f), "main", str(TASK)), format="turtle")
    calls = {str(g.value(c, PY.func)): g.value(c, PY.calls) for c in g.subjects(RDF.type, PY.Call)}
    assert calls == {"helper": URIRef("urn:py:m.helper"), "math.sqrt": None}


def test_a_helper_loaded_for_a_call_site(loans):
    site = "urn:lr:gen:call1"
    g = Graph().parse(data=pyast.run(str(loans), "Loan._daily_rate", str(TASK), site=site), format="turtle")
    b, _ = body(g)
    assert g.value(b, PY.site) == URIRef(site)


FOLD = textwrap.dedent('''
    def summed(rate, amount, periods):
        total = 0
        for i in range(periods):
            total += rate * amount
        return total

    def summed2(rate, amount, start, stop):
        return sum(rate * amount for i in range(start, stop))

    def summed_over(rate, amount, periods):
        total = 0
        for i in range(periods):
            total += rate * amount
        return total / 360
''')


@pytest.fixture
def fold(tmp_path):
    f = tmp_path / "m.py"
    f.write_text(FOLD, encoding="utf-8")
    return f


def test_a_fold_over_a_range_is_a_math_sum(fold):
    """Code manipulation, step 4: a simple loop for a sum over periods -> one math:Sum."""
    g = Graph().parse(data=pyast.run(str(fold), "summed", str(TASK)), format="turtle")
    assert not list(g.subjects(RDF.type, PY.Unsupported))
    [s] = list(g.subjects(RDF.type, MATH.Sum))
    assert g.value(s, MATH["index"]) == Literal("i")
    lo = g.value(s, MATH["from"])
    assert g.value(lo, MATH.const) == Literal(0) and g.value(lo, PY.stmt) == g.value(s, PY.stmt)
    assert g.value(g.value(s, MATH["to"]), PY.id) == Literal("periods")
    term = g.value(s, MATH["term"])
    assert g.value(term, MATH.op) == MATH.mul and g.value(term, PY.stmt) == g.value(s, PY.stmt)
    # the fold is one *statement* (`total = Σ …`); whatever uses `total` is a separate statement, so
    # it *composes* -- a return here, a division or a condition elsewhere
    _, [assign, ret] = body(g)
    assert (assign, RDF.type, PY.Assign) in g and g.value(assign, PY.value) == s
    assert g.value(assign, PY.target) == Literal("total")
    assert (ret, RDF.type, PY.Return) in g
    assert g.value(g.value(ret, PY.value), PY.id) == Literal("total")


def test_a_fold_composes_with_what_uses_it(fold):
    """The fold is a statement, so `return total / 360` composes -- no py:Unsupported."""
    g = Graph().parse(data=pyast.run(str(fold), "summed_over", str(TASK)), format="turtle")
    assert not list(g.subjects(RDF.type, PY.Unsupported))
    assert len(list(g.subjects(RDF.type, MATH.Sum))) == 1


def test_the_sum_builtin_is_the_same_sum(fold):
    g = Graph().parse(data=pyast.run(str(fold), "summed2", str(TASK)), format="turtle")
    assert not list(g.subjects(RDF.type, PY.Unsupported))
    [s] = list(g.subjects(RDF.type, MATH.Sum))
    assert g.value(g.value(s, MATH["from"]), PY.id) == Literal("start")
    assert g.value(g.value(s, MATH["to"]), PY.id) == Literal("stop")
    assert g.value(s, MATH["index"]) == Literal("i")


COND = textwrap.dedent('''
    def ternary(amount, threshold):
        return amount * 0.1 if amount < threshold else amount * 0.2

    def stmt_form(x, t):
        if x >= t:
            return x
        return t
''')


@pytest.fixture
def cond(tmp_path):
    f = tmp_path / "c.py"
    f.write_text(COND, encoding="utf-8")
    return f


def test_a_conditional_is_one_math_cond(cond):
    """Code manipulation, step 4: a branch -> one math:Cond, with a comparison math:op."""
    g = Graph().parse(data=pyast.run(str(cond), "ternary", str(TASK)), format="turtle")
    assert not list(g.subjects(RDF.type, PY.Unsupported))
    [c] = list(g.subjects(RDF.type, MATH.Cond))
    cmp = g.value(c, MATH.cond)
    assert g.value(cmp, MATH.op) == MATH.lt and g.value(cmp, PY.stmt) == g.value(c, PY.stmt)
    then, other = g.value(c, MATH.then), g.value(c, MATH.otherwise)
    assert float(g.value(g.value(then, MATH.right), MATH.const)) == 0.1
    assert float(g.value(g.value(other, MATH.right), MATH.const)) == 0.2
    _, [ret] = body(g)
    assert (ret, RDF.type, PY.Return) in g and g.value(ret, PY.value) == c


def test_an_if_else_that_returns_is_a_math_cond(cond):
    g = Graph().parse(data=pyast.run(str(cond), "stmt_form", str(TASK)), format="turtle")
    assert not list(g.subjects(RDF.type, PY.Unsupported))
    [c] = list(g.subjects(RDF.type, MATH.Cond))
    assert g.value(g.value(c, MATH.cond), MATH.op) == MATH.ge
    assert g.value(g.value(c, MATH.then), PY.id) == Literal("x")
    assert g.value(g.value(c, MATH.otherwise), PY.id) == Literal("t")


