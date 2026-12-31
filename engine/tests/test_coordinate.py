"""The shared `math:` coordinate is a *shape*, not a meaning (doc/notes/code_machine.md §4-§5).

The two machines we ship read one element two ways: `math_eval` (the machine that *runs*) computes
`math:add` / `math:eq` as **float**; `sympy_eq` (the machine that *proves*) computes them as **exact**
rationals. So `0.1 + 0.2 == 0.3` is **false** to one and **true** to the other -- the coordinate is
ambiguous, and for money (`Decimal`, round once) wrong. The note's fix is **declare or refuse**
(`bench_coordinate.py`); this test pins the crack.
"""

from __future__ import annotations

from rdflib import Graph, Namespace, URIRef

import pytest

from loopingrules.tools import math_eval, sympy_eq

M = Namespace("https://loopingrules.org/math#")
MN = Namespace("urn:mn:")

TTL = ('@prefix math: <https://loopingrules.org/math#> . @prefix mn: <urn:mn:> . '
       'mn:sum math:op math:add ; math:left 0.1 ; math:right 0.2 . '
       'mn:cmp math:op math:eq ; math:left mn:sum ; math:right 0.3 .')


def test_the_evaluator_floats_and_the_comparer_is_exact():
    pytest.importorskip("sympy")
    graph = Graph()
    graph.parse(data=TTL, format="turtle")
    assert math_eval.evaluate(graph)[URIRef("urn:mn:cmp")] is False        # float: 0.1+0.2 != 0.3
    assert "true" in sympy_eq.compare("urn:mn:q", "0.1 + 0.2", "0.3")      # exact: 1/10 + 1/5 = 3/10
