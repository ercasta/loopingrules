# stock-flow — the sum machine, the sibling of state

> **Design note** — **built (2026-12-31).** The `stock-flow` pack: `examples/stock-flow` (vocabulary,
> signature, the tool `sf:settle` and the rule `sf:opens`), the bundled tool
> `engine/loopingrules/tools/stock_settle.py`, `engine/benchmarks/bench_stock_flow.py --check`, and
> `engine/tests/test_stock_flow.py` (12).

*The second of the tower's **core machines** ([`waists.md`](waists.md)), after [`state.md`](state.md).
Read it with [`state.md`](state.md) (the same shape: a vocabulary, a `when / then` rule, a pure tool),
[`rule_triples.md`](rule_triples.md) §5 (a computation is a tool, the reasoning is a rule) and
[`algorithm_tools.md`](algorithm_tools.md) §10 (a declared, pure tool).*

## 1. The claim

A **stock** is a quantity that accumulates over a run; a **flow** is a signed rate that changes it. The
machine is its sibling of `state`, one algebra over:

| | holds | aggregate | the rule |
|---|---|---|---|
| **state** | one *value* | a `COUNT` of events | which cycle value |
| **stock-flow** | a *quantity* | a `SUM` of open flows | which flows are open |

So the family is the fold's algebras, one machine each: `COUNT` (= a sum of ones) is `state`, `SUM` is
`stock-flow` — and `max` (a longest path) will be `plan`. A core machine is a **library pack**: it
provides places, requires nothing, and composes by place-sharing with a declared signature.

## 2. The machine

A stock declares its `sf:initial` and its **flows** (`sf:into`, `sf:from`, `sf:rate`, and an optional
`sf:gate`). Two halves keep the level current:

- **the tool `sf:settle`** (`lr:Tool ; lr:pure true`) — a stock and its flows in, **`sf:level`**
  (initial + every applying flow's rate into it, minus every flow out of it) out. A `SUM` is what a
  composable rule cannot express ([`rule_triples.md`](rule_triples.md) §5), so it is a tool; it is
  **pure** (`lr:pure`), so a search may run it and roll it back.
- **the rule `sf:opens`** (`when / then`) — a gated flow whose gate holds is **`sf:open`**. This is the
  **reasoning** (which flows are on), and it stays a rule; the tool's default (a flow with no gate
  applies) needs no rule.

The same **rule/tool boundary** as `state`: the tool does the arithmetic, the rule the selection. The
same **places, not mechanism** decision: the pack provides `sf:Stock`, `sf:Flow`, `sf:level`, `sf:open`,
and the implementation behind a place is swappable.

**Conservation** is what makes it *stock-flow* rather than a bare sum: a flow with both `sf:from` and
`sf:into` **moves** its rate — what leaves the tank fills the bucket — and the sum in / sum out is the
tool's.

## 3. The bar: the same sum as a `math:Fold`

A `math:Fold` with `math:add` over `0, 3, 6, 9` and a stock with those four rates give the **same** total
(18), with the `math` machine **unchanged** (`bench_stock_flow.py` Part 5). So a stock-flow is the `add`
fold driven by a domain's flows, where the `math` fold is driven by a fixed range. The gap that made a
*separate* machine worth it — and not just a `math:Fold` — is that the fold's **range is fixed**, while a
stock-flow's **flows are the domain's facts** (and a `sf:gate` can open or close one), so *which* terms
are summed is the domain's reasoning, not a bound.

## 4. Falsifiers

- **The boundary breaks.** A tool that decided which flows are open (hiding the reasoning), instead of
  summing the ones the rule opened.
- **The sum is wrong.** A non-numeric rate, a missing initial, or an outflow that does not drain.
- **Conservation breaks.** A flow out of a stock does not leave it.
- **The machines disagree.** The stock-flow and a `math:Fold` (add) over the same terms give different
  totals — the family's *one shape, several algebras* would be a lie.

## 5. Next

The rest of the core machines, in the handoff's order: **`list`** (a state over a collection; *how many
open* the aggregate — a `COUNT`), **`plan`** (a dependency DAG; the *critical path* the aggregate — a
`max`/closure), **`time`** (the facet [`waists.md`](waists.md) §13 refused, now as a machine). Each:
vocabulary + `when / then` rules + one **pure tool** for the aggregate, with its own subsumption bar.
