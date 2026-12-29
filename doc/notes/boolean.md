# Boolean algebra: and / or / not over predicates

> **Design note** — the first slice is built (`boolean.py`, the `boolean` pack, a probe on
> tic-tac-toe). Discussion, not a decision.

*Written 2026-12-29, out of the pack-bootstrap ([`subsumption.md`](subsumption.md) §6–§7,
[`hubs.md`](hubs.md), [`matching.md`](matching.md)). The first pack of the bootstrap.*

## 1. What it is

A small **library pack** for boolean algebra: `and`, `or`, `not` over **boolean-valued predicates**. A
domain declares an expression as data; the engine derives it. It is the worked case for the operand
ladder of [`subsumption.md`](subsumption.md) §6, and the reason subsumption went in first.

## 2. The operand is a predicate — "works with everything"

An **operand is a predicate**, and it is *true of* a subject when `?s <predicate> ?v` holds — a unary
flag's mere presence is its truth. So the algebra ranges over *any* domain's words, which is the
"works with everything" claim: `gm:over`, `ex:isActive`, `bool:flag` are all just predicates. The
expression node itself is the derived predicate, so the result reads like any other word.

## 3. The declarations

```turtle
@prefix bool: <https://loopingrules.org/bool#> .

?expr a bool:And ; bool:operand ?p1 , ?p2 , … .        # true when every operand holds
?expr a bool:Or  ; bool:operand ?p1 , ?p2 , … .        # true when any holds
?expr a bool:Not ; bool:subject ?Class ; bool:operand ?p .   # true when the operand holds nowhere
```

**Absence is false.** Only `true` is materialized — the engine's convention, a fact's presence. A
`Not` is **negation as failure**, so it needs `bool:subject` to bound the closed world; a `Not` over
"every subject" is unbounded and is **not compiled**.

## 4. The mechanism: compiled, like subsumption

One ordinary `lr:Judge` per expression (`boolean.py`), writing `?s <expr> true` when it holds:

```sparql
CONSTRUCT { ?s <ttt:live> true } WHERE { ?s a gm:Game . FILTER NOT EXISTS { ?s gm:over ?v } }
```

The operand predicates are **constants**, so every read set stays **bounded** (D57), and the result
joins the derived layer everything reads — **no change to matching**, exactly like subsumption. A model
with no expression **compiles nothing**, so every existing model is unchanged. It is *data, not code*
in the same sense ([`subsumption.md`](subsumption.md) §8.5): the expressions are knowledge; the
compiler is one small, built-in step (`Engine._compile_boolean`).

## 5. The operand ladder, and how it composes

The suppliers of [`subsumption.md`](subsumption.md) §6, in order:

1. **predicates directly** — the expression names the domain's predicates (this slice);
2. **property subsumption** — the expression names a *general* predicate and a domain reaches it with
   `ex:isActive rdfs:subPropertyOf bool:flag`; **subsumption materializes** the general predicate, so
   the operand holds with no per-domain line. The two packs **compose for free**;
3. **roles** — the hub move, when the domain wants an explicit binding;
4. **reified propositions** — an operand that *is* a statement; added later without changing the
   algebra.

## 6. The worked case: tic-tac-toe **and** four-in-a-row

`examples/boolean` is the pack; **both** games install it byte for byte
(`examples/tic-tac-toe/layers/boolean`, `examples/four-in-a-row/layers/boolean` — the same file-set
and bytes, enforced by `test_mnk.py`), and each app declares its own two words:

```turtle
ttt:live a bool:Not ; bool:subject gm:Game ; bool:operand gm:over .
ttt:open a bool:And ; bool:operand ttt:live , gm:playable .
```

It is **load-bearing**: each app's playable rule now reads its `live` — *"an empty cell in a live
game"* — so the pack is not decoration. `bench_boolean.py --check` runs both: every game is `live` and
`open` at the start, and after `lr check` plays them out a finished game is **no longer live** — plus
an inline truth table for the three operators, a control (no expression ⇒ nothing compiled), and the
**ladder** case (an operand reached by `rdfs:subPropertyOf`).

## 7. Open

1. **`false` is not materialized** — only `true` (absence = false). A term with `bool:value false`
   could be added if a consumer needs the explicit negative.
2. **Negation as failure needs a bound** — `bool:subject` is required on a `Not`; a domain with no
   natural class cannot use one.
3. **Precedence / nesting** — an operand may itself be an expression node (the result of one is the
   operand of another), and `order` sequences them; a general **expression tree** with parentheses is
   not this slice.
4. **The compile is engine code** — the same tension as subsumption §8.5 (a data route would
   pre-compile the judges at authoring time).
5. **Reified propositions** (§5.4) — the general operand, deferred.

## 8. Where it stands

Built: `engine/loopingrules/boolean.py`; the pack `examples/boolean` (vocabulary + README + manifest);
installed **byte for byte** as the layer in both `examples/tic-tac-toe` and `examples/four-in-a-row`;
each app declares `live` / `open` and its playable rule **uses** `live`. `bench_boolean.py --check`
and `test_boolean.py` (5). Green: suite **139 passed**; the six `--check` benches; `lr check` both
apps.
