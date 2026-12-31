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

## Why it is a *pure* tool

The arithmetic is a **computation** — the rule language has no arithmetic (`doc/notes/rule_triples.md`
§5), so it is a **tool**, and the tool is **pure**: its only effect is its triples, so a search may run
it and **roll it back** (`doc/notes/algorithm_tools.md` §10). `engine/loopingrules/tools/math_eval.py`
is the bundled evaluator; the pack ships only the *declaration*, so the pack stays data (D9).

This is the **first stacking test**: the rule language's consideration values already use the `math:`
vocabulary, and now a pack can **assemble** a math machine — a formula plus the tool that computes it —
and read the result.
