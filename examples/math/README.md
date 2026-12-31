# math — arithmetic as data, and the machine that evaluates it

A core **library pack**: the vocabulary for arithmetic **expressions** and the pure **tool** that
computes their value. It is the first pack a domain **stacks on** — and it is the model for how a tool
belongs to a pack.

## What it provides

- the words **`math:Expression`**, the operators (`math:add` / `sub` / `mul` / `div` / `pow` / `neg`)
  and the structure (`math:op`, `math:left`, `math:right`, `math:arg`, `math:const`), and
  **`math:value`** — the number an expression evaluates to;
- the **tool** **`math:evaluator`** — `math_eval.py` declared as a `lr:Tool` (`lr:pure true`): a
  `math:` expression in, its `math:value` out, nothing else touched, so a **search may run it** and
  roll it back.

## A formula, as data

```turtle
ex:interest math:op math:mul ;
  math:left  ex:rate ;        # rate * days
  math:right ex:days .
ex:rate math:value 0.05 .     # a leaf carries its value (or a math:const)
ex:days math:value 360 .
```

Running the machine — speculatively, so nothing is committed — turns it into facts:

```python
tool = next(t for t in engine.tools if t.iri == math.evaluator)
engine.run_tool(tool, [turtle_of(ex_interest)])   # -> {(ex:interest, math:value, 18.0)}
```

## A value is arithmetic, a branch, or a fold

The vocabulary is not only arithmetic: a value can also be a **branch** (`math:Cond` — `math:cond` /
`math:then` / `math:otherwise`) or a **fold** (`math:Fold` — combine `math:term` over `math:index` from
`math:from` to `math:to` with the associative `math:op`). One fold idiom, several **algebras** —
`math:add` (a sum), `math:mul` (a product), `math:max` / `math:min` (a largest, a smallest) — so a
**loop** the code lowering can express is one node here, and the same machine evaluates it:

```turtle
ex:total a math:Fold ; math:op math:add ; math:index "i" ;
  math:from 0 ; math:to 4 ;
  math:term [ math:op math:mul ; math:left [ a math:Var ; math:name "i" ] ; math:right 30 ] .
# -> ex:total math:value 180
```

A comparison (`math:lt`, `…`) is a value too, so a branch's condition is just another operator. This is
what lets the `py` pack lower a Python loop to a value the evaluator computes, and what lets a fold be
compared symbolically (`sympy_eq` reads `Sum` / `Product`).

## Why it is a *pure* tool

The arithmetic is a **computation** — the rule language has no arithmetic (`doc/notes/rule_triples.md`
§5), so it is a **tool**, and the tool is **pure**: its only effect is its triples, so a search may run
it and **roll it back** (`doc/notes/algorithm_tools.md` §10). `engine/loopingrules/tools/math_eval.py`
is the bundled evaluator; the pack ships only the *declaration*, so the pack stays data (D9).

This is the **first stacking test**: the rule language's consideration values already use the `math:`
vocabulary, and now a pack can **assemble** a math machine — a formula plus the tool that computes it —
and read the result.
