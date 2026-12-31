"""The `math` pack: the `math:` vocabulary, the pure tool that evaluates it, and stacking on it.

The arithmetic is a **computation** (the rule language has no arithmetic), so it is a **tool** -- and a
**pure** one (`lr:pure`): a `math:` expression in, its `math:value` out, nothing else touched, so a
search may run it and roll it back. A domain writes a formula as data and reads the value: the first
pack a pack **stacks on** (doc/notes/algorithm_tools.md §10).
"""

from __future__ import annotations

import shutil
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF

from loopingrules.engine import Engine
from loopingrules.project import Project, mint
from loopingrules.tools import math_eval
from loopingrules.vocab import LR

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
EX = Namespace("urn:ex:")
M = Namespace("https://loopingrules.org/math#")

PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix rl: <https://loopingrules.org/rl#> . '
       '@prefix math: <https://loopingrules.org/math#> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . '
       '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix ex: <urn:ex:> .\n')

TREE = PFX + """
ex:formula math:op math:mul ; math:left ex:sum ; math:right 4 .
ex:sum math:op math:add ; math:left 2 ; math:right 3 .
ex:given math:op math:sub ; math:left ex:x ; math:right 1 .
ex:x math:value 10 .
ex:open math:op math:add ; math:left ex:missing ; math:right 1 .
"""

FORMULA = "<urn:ex:e> math:op math:mul ; math:left 0.05 ; math:right 360 ."


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


# --- the tool: a small evaluator over the math: vocabulary -----------------------------------------

def test_the_evaluator_computes_a_nested_expression():
    values = math_eval.evaluate(_graph(TREE))
    assert values[EX.formula] == 20.0            # (2 + 3) * 4
    assert values[EX.sum] == 5.0


def test_a_leaf_can_carry_its_value():
    assert math_eval.evaluate(_graph(TREE))[EX.given] == 9.0     # 10 - 1


def test_an_unvalued_operand_is_skipped():
    assert EX.open not in math_eval.evaluate(_graph(TREE))       # a missing operand -> no value


def test_the_values_print_as_turtle():
    out = math_eval.as_turtle(math_eval.evaluate(_graph(TREE)))
    assert "math:value" in out and '"20"' in out


# --- the pack: a pure tool, and a machine stacking on it -------------------------------------------

def _engine(root: Path) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    shutil.copytree(EXAMPLES / "math", root / "layers" / "math")
    (root / "model.ttl").write_text(PFX + """
ex:over a lr:Judge ;
  rl:when ( [ rl:s rl:v:e ; rl:p math:value ; rl:o rl:v:v ]
            [ rl:s rl:v:e ; rl:p ex:budget ; rl:o rl:v:b ]
            [ rl:s rl:v:v ; rl:op rl:gt ; rl:o rl:v:b ] ) ;
  rl:then ( [ rl:add [ rl:s rl:v:e ; rl:p ex:over ; rl:o true ] ] ) .
""", encoding="utf-8")
    (root / "sheet.ttl").write_text(PFX + """
ex:e math:op math:mul ; math:left ex:rate ; math:right ex:days ; ex:budget 10 .
ex:rate math:value 0.05 . ex:days math:value 360 .
""", encoding="utf-8")
    return Engine(Project.load(root, persist=False), approver=lambda _c: True)


def _tool(eng: Engine):
    return next(t for t in eng.tools if str(t.iri).endswith("evaluator"))


def test_the_pack_declares_a_pure_tool(tmp_path):
    tool = _tool(_engine(tmp_path))
    assert tool.pure and tool.format == LR.Turtle and "math_eval" in tool.command


def test_the_tool_computes_speculatively(tmp_path):
    eng = _engine(tmp_path)
    before = set(eng.sheet)
    got = eng.run_tool(_tool(eng), [FORMULA])
    assert any(p == M.value and float(o) == 18.0 for _s, p, o in got)
    assert set(eng.sheet) == before                          # nothing committed


def test_a_domain_stacks_on_math_value(tmp_path):
    eng = _engine(tmp_path)
    call = mint()
    eng.edit(add=[(call, RDF.type, LR.ShellCall),
                  (call, LR.command, Literal(_tool(eng).render([FORMULA]))),
                  (call, LR.status, LR.Pending), (call, LR.stdoutFormat, LR.Turtle)])
    eng.tool_phase()
    eng.refresh()
    assert (EX.e, EX.over, Literal(True)) in eng.view       # 18 > 10, read from the math machine


# --- a value is arithmetic, a branch, or a fold (the loop idiom) -----------------------------------

FOLD = PFX + """
ex:sum a math:Fold ; math:op math:add ; math:index "i" ; math:from 0 ; math:to 4 ;
  math:term [ math:op math:mul ; math:left [ a math:Var ; math:name "i" ] ; math:right 3 ] .
ex:prod a math:Fold ; math:op math:mul ; math:index "j" ; math:from 1 ; math:to 5 ;
  math:term [ a math:Var ; math:name "j" ] .
ex:most a math:Fold ; math:op math:max ; math:index "k" ; math:from 0 ; math:to 4 ;
  math:term [ math:op math:add ; math:left [ a math:Var ; math:name "k" ] ; math:right 1 ] .
ex:pick a math:Cond ; math:cond [ math:op math:lt ; math:left 2 ; math:right 3 ] ;
  math:then 5 ; math:otherwise 9 .
"""


def test_a_fold_sums_its_term_over_the_range():
    assert math_eval.evaluate(_graph(FOLD))[EX.sum] == 18.0        # 0 + 3 + 6 + 9


def test_a_fold_multiplies():
    assert math_eval.evaluate(_graph(FOLD))[EX.prod] == 24.0       # 1 * 2 * 3 * 4


def test_a_fold_takes_the_largest():
    assert math_eval.evaluate(_graph(FOLD))[EX.most] == 4.0         # max(1, 2, 3, 4)


def test_a_branch_picks_a_value_and_a_comparison_is_a_value():
    assert math_eval.evaluate(_graph(FOLD))[EX.pick] == 5.0         # 2 < 3, so then


def test_a_named_leaf_is_bound_by_the_environment():
    g = _graph(PFX + 'ex:x math:op math:add ; math:left [ a math:Var ; math:name "p" ] ; math:right 1 .')
    assert math_eval.evaluate(g, {"p": 7})[EX.x] == 8.0


def test_a_fold_beyond_the_bound_is_skipped():
    g = _graph(PFX + 'ex:huge a math:Fold ; math:op math:add ; math:index "i" '
                     '; math:from 0 ; math:to 100000000 ; math:term 1 .')
    assert EX.huge not in math_eval.evaluate(g)                     # the honest skip, not a wrong value


# --- the comparer reads the same folds -------------------------------------------------------------

def test_a_fold_compares_symbolically():
    import pytest

    pytest.importorskip("sympy")
    from loopingrules.tools import sympy_eq

    assert "true" in sympy_eq.compare("urn:ex:t", "Sum(i, (i, 1, 5))", "Sum(i, (i, 1, 5))")
    assert "true" in sympy_eq.compare("urn:ex:t", "Product(i, (i, 1, 4))", "Product(i, (i, 1, 4))")
