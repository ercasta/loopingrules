# stock-flow — a quantity that accumulates, and the machine that sums it

A core **library pack**: the vocabulary of **stock and flow** — a quantity that rises and falls as flows
pour in and out — plus the two halves the machine needs. It is the second core machine of the tower
([`waists.md`](../../doc/notes/waists.md)), and the **sibling of `state`**: a state holds *one value* and
**counts** its events; a stock holds a *quantity* and **sums** its flows. A `COUNT` and a `SUM` of the
same shape.

## What it provides

- the words of a stock — **`sf:Stock`** (a quantity that accumulates), **`sf:initial`** (what it starts
  at) and **`sf:level`** (its current amount);
- the words of a flow — **`sf:Flow`**, **`sf:into`** (the stock it fills), **`sf:from`** (the stock it
  drains, where it conserves), **`sf:rate`** (a signed amount) and **`sf:gate`** (a condition it needs);
- the **rule** **`sf:opens`** (`when / then`) — a gated flow whose gate (`sf:on true`) holds is
  **`sf:open`**;
- the **tool** **`sf:settle`** — `stock_settle.py` declared as a `lr:Tool` (`lr:pure true`): a stock and
  its flows in, its **`sf:level`** out.

## A stock, as data

```turtle
ex:tank a sf:Stock ; sf:initial 100 ; sf:flow ex:in , ex:out .
ex:in   a sf:Flow ; sf:into ex:tank ; sf:rate 30 ; sf:gate ex:valve .
ex:out  a sf:Flow ; sf:into ex:tank ; sf:rate -10 .
ex:valve sf:on true .
```

Running the machine — the rule opens `ex:in`, the tool sums — turns it into a fact:

```turtle
ex:in sf:open true .
ex:tank sf:level 120 .     # 100 + 30 - 10
```

## The boundary: a tool for the sum, a rule for the gate

A `SUM` is what a composable rule cannot express ([`rule_triples.md`](../../doc/notes/rule_triples.md)
§5), so it is a **tool** — and a **pure** one (`lr:pure`): its only effect is its triples, so a search may
run it and roll it back ([`algorithm_tools.md`](../../doc/notes/algorithm_tools.md) §10). But the tool
stops at the **arithmetic**. *Which* flows are on is the **rule's** — a gate is a condition — so the
reasoning stays visible in the sheet, and a tool never hides it. The same **rule/tool boundary** as
`state`.

## Conservation

A flow with both `sf:from` and `sf:into` **moves** its rate: it leaves one stock and enters another.
So a stock-flow machine is a *conserved* one — what leaves the tank fills the bucket — and the arithmetic
(a sum in, a sum out) is the tool's.

## Why the places, not the mechanism

The pack **provides the places** — `sf:Stock`, `sf:Flow`, `sf:level`, `sf:open` — and requires nothing;
a domain supplies its stocks, flows and gates as data, and reads a place. So it composes by
**place-sharing**, and the implementation is a thing behind the declaration, swappable — as with `state`.

## Subsumption: the same sum as a `math:Fold`

A `math:Fold` with `math:add` over `0, 3, 6, 9` and a stock with those four rates give the **same** total
— 18 — with the `math` machine **unchanged** (`bench_stock_flow.py --check`). So a stock-flow is the
`add` fold driven by a domain's flows, where the `math` fold is driven by a fixed range: the two machines
agree, and the `state`/`stock-flow` pair shows the family — `COUNT` is to `state` what `SUM` is to
`stock-flow`.

## Why it is a *pure* tool

The sum is a computation — the rule language has no arithmetic — so it is a **tool**, declared as data
(`lr:Tool`), and **pure**: it reads only its input and writes only its output. The pack ships only the
*declaration*; `engine/loopingrules/tools/stock_settle.py` is the bundled tool, so the pack stays data
(D9).
