# boolean — and / or / not over predicates

A small **library pack**: boolean algebra over boolean-valued *predicates*. A domain declares an
expression as data, and the engine compiles it into a judge that writes `?s <the expression> true`
when it holds ([`boolean.md`](../../doc/notes/boolean.md)).

```turtle
@prefix bool: <https://loopingrules.org/bool#> .

# "the game is live" = not over; "the game is open" = live and still has a playable cell
ttt:live a bool:Not ; bool:subject gm:Game ; bool:operand gm:over .
ttt:open a bool:And ; bool:operand ttt:live , gm:playable .
```

- **An operand is a predicate.** It is *true of* a subject when `?s <predicate> ?v` holds — so it
  works over any domain, and a unary flag's mere presence is its truth.
- **`bool:And` / `bool:Or`** range over whatever the operands bind; **`bool:Not`** needs
  `bool:subject` to bound the closed world (a `Not` over "every subject" is unbounded).
- **The expression node is the derived predicate** (`ttt:live`, `ttt:open`), so it reads like any
  other word.

The result is *absence is false*: only `true` is materialized, the engine's convention (a fact's
presence). This is the **lossless** operator layer of the pack ladder
([`subsumption.md`](../../doc/notes/subsumption.md) §6): roles and property subsumption supply the
operands, and a reified proposition is an operand supplier we can add later without changing the
algebra.
