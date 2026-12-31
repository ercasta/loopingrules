# py — a Python function as a value pipeline, and the tools that lower it

A core **library pack**: the vocabulary for a Python function lowered to a **value-producing machine**,
and the pure **tools** that lower it and compare it. It is the code half of the tower, and it **stacks
on the `math` pack** — the two meet on the shared `math:` vocabulary.

## What it provides

- the words for the code machine — **`py:Function`**, its `py:Body`, the statements (`py:Assign` /
  `py:Return`, ordered by `py:index`), expressions (`py:Name` / `py:Attribute` until they are resolved),
  and calls (`py:Call`);
- the **tool** **`py:parse`** — `pyast.py` declared as a `lr:Tool` (`lr:pure true`): a function in, the
  `py:` + `math:` machine out;
- the **tool** **`py:compare`** — `sympy_eq.py` declared as a `lr:Tool` (`lr:pure true`): two formulas
  in, `math:equivalent` out.
- the **tool** **`py:print`** — the **printer** (`pycode.py`): a `py:` + `math:` machine back to a Python
  function. It is a **normal form**, not the original bytes, so the round-trip is checked by meaning
  (`sympy_eq` / the examples) — `bench_printer.py` (doc/notes/code_machine.md §3);
- the **landing** **`py:namesLeaves`** (`landings.ttl`) — the pack's **assembling support**: it gives
  each lowered `py:Name` its `math:` name, so the expression the code already is becomes one the
  `math` machine reads. So a code domain is a **thin landing**, not a machine of its own
  (doc/notes/code_machine.md §5; `bench_code_mn.py`).

## A function, lowered

```python
def accrued_interest(principal, annual_rate, days):
    daily = annual_rate / 360
    return principal * daily * days
```

Lowered, it is a **value pipeline**: the assignment produces a value, the return consumes it. The name
`daily` is a `py:Name` that points at the assignment's value (the def-use DAG); each expression is a
`math:` tree over the shared arithmetic vocabulary:

```turtle
<urn:py:loans.accrued_interest> a py:Function ; py:qualname "accrued_interest" ; py:param … .
_:body a py:Body ; py:function <…> ; py:statement _:s0 , _:s1 .
_:s0 a py:Assign ; py:index 0 ; py:target "daily" ; py:value [ math:op math:div ; … ] .
_:s1 a py:Return ; py:index 1 ; py:value [ math:op math:mul ; … ] .
```

## A loop is a fold, not a refusal

A loop the tool can lower becomes **one** `math:Fold` — one idiom, several **algebras** (`math:op` is
`add`, `mul`, `max` or `min`): a sum, a product, a largest, a smallest. The loop variable is a named
leaf (`math:Var`), so the `math` machine evaluates it on concrete values:

```python
def sum_squares(n):
    total = 0
    for i in range(n):
        total += i * i
    return total
```
```turtle
_:s0 a py:Assign ; py:target "total" ;
     py:value [ a math:Fold ; math:op math:add ; math:index "i" ;
                math:from 0 ; math:to _:n ; math:term [ math:op math:mul ; … ] ] .
```

`sum_squares(4)` = `14`; `max(i * 2 for i in range(4))` = `6`. A loop the tool **cannot** lower — a
mutation, a loop past a fold — is a `py:Unsupported` node with its kind: the honest "can't check this
yet", never a wrong answer.

## Why it is a *pure* tool

Parsing a file changes nothing outside the triples it prints, so `pyast` is declared `lr:pure`: a **search may
run it** and roll it back (doc/notes/algorithm_tools.md §10). The pack ships only the *declarations*,
so it stays data (D9).

This is the **stacking test, two levels up** (doc/notes/code_machine.md): the code machine and the
business definitions lower onto the **same** `math:` coordinate, so an accrual is one `math:` machine
and each domain contributes a thin landing, not a machine.
