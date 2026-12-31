# time — a period, and the union it needs

> **Design note** — **built (2026-12-31).** The `time` pack: `examples/time` (vocabulary, signature, the
> rules `tm:overlaps` / `tm:covers` and the tool `tm:span`), the bundled tool
> `engine/loopingrules/tools/time_span.py`, `engine/benchmarks/bench_time.py --check`, and
> `engine/tests/test_time.py` (13).

*The fifth and last of the tower's **core machines** ([`waists.md`](waists.md)), after [`state.md`](state.md),
[`stock_flow.md`](stock_flow.md), [`list.md`](list.md) and [`plan.md`](plan.md). Read it with
[`waists.md`](waists.md) §13 (the facet it closes) and [`rule_triples.md`](rule_triples.md) §5 (a
computation is a tool, the reasoning a rule).*

## 1. The claim: closing a refusal

An earlier pass **refused** the time facet (§13): a *duration* (a number of days) is representable, but a
*period* — an interval, "from 3 to 6" — was not, so a definition that read a period was left **unchecked**
(`chk:Unchecked`): the honest outcome when the vocabulary has no word for the thing. The refusal was right
at the time — *extract, don't invent*; with one consumer, invent the facet and you guess (rent,
[`grounding.md`](grounding.md) §5). A **machine** is the second consumer, so the facet is **built**, and the
refusal closes.

Where `state`'s aggregate was a **`COUNT`**, `stock-flow`'s a **`SUM`**, `list` **reused** the count and
`plan`'s a **longest path**, time's is a **union of periods** — *how much time is really covered*, overlaps
counted once. A union is arithmetic and a merge, a **new kind**, so, like `plan`, time **ships its own
tool**.

## 2. The machine

A **period** is a span on the line (`tm:from` / `tm:to`); an **instant** is a point (`tm:at`); a
**timeline** is a set of periods whose coverage is asked (`tm:period`). Two halves:

- **the rules** (`when / then`): *two periods **overlap*** — each starts before the other ends (two
  comparisons, and a **strict** overlap, so a period that merely touches another at an instant does not
  *share time* with it); *a period **covers** an instant* — the instant sits between the ends (two
  comparisons, a **closed** span). The reasoning is **positive** (comparisons in the condition, no absence
  to express), so it stays a rule, and *which* periods collide is visible in the sheet.
- **the tool `tm:span`** (`lr:Tool ; lr:pure true`) — the periods and timelines in; each period's
  **`tm:length`** and each timeline's **`tm:covered`** out. The arithmetic and the merge are exactly what a
  composable rule cannot express (§5), so it is a tool; it is **pure**, so a search may run it and roll it
  back.

The same rule/tool boundary and the same *places, not mechanism* decision as every core machine: the pack
provides the places and declares its command (`lr:mayRun`).

## 3. The bar: the union is right, and the refusal closes

The bench checks `tm:covered` against an **independent sweep** over the same periods (a second union
function) — the tool could be wrong, so the bar is *the number*, not "it ran" (as `plan`'s makespan is
checked). And it checks the **closure**: for periods that do **not** overlap, `tm:covered` is exactly their
**summed lengths** — the *duration* the older vocabulary could already express. So time **extends** the
representable case to the refused one: a duration is time's *disjoint* case, and the union is what the
duration could not say. A **reversed** period (`to < from`) is left out — the honest partial answer, never
a negative length.

## 4. Falsifiers

- **The boundary breaks.** The tool names the collisions, or a rule computes the coverage — the reasoning
  hidden in code, or the arithmetic in the match.
- **The union is wrong.** An independent sweep disagrees (an overlap counted twice, or a gap covered).
- **The closure fails.** Disjoint periods do not sum — the duration case is not contained.
- **The places are not the contract.** A consumer reads the mechanism (the command, the file) rather than
  the place — then the swap is impossible and the M+N claim is a lie.

## 5. Next

With `time`, the tower's **core machine set is complete**: [`state`](state.md) (a `COUNT`),
[`stock_flow`](stock_flow.md) (a `SUM`), [`list`](list.md) (a composition), [`plan`](plan.md) (a longest
path) and [`time`](time.md) (a union) — one shape (a vocabulary, `when / then` rules, one pure tool for the
aggregate) over five algebras, composing by place-sharing with a declared signature. What remains is the
wider direction the handoff names: composing them into a **domain** (the `list` note's `next`/`ready` still
wants negation, [`list.md`](list.md) §4), the assembler's **glue / configure**, and the **performance pass**
([`handoff.md`](../handoff.md), PERF FIRST).
