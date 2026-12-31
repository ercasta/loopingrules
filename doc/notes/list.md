# list — a composition on the count, and the second consumer

> **Design note** — **built (2026-12-31).** The `list` pack: `examples/list` (vocabulary, signature, the
> rule `ls:marksOpen` — and **no tool**), `engine/benchmarks/bench_list.py --check`, and
> `engine/tests/test_list.py` (4).

*The third of the tower's **core machines** ([`waists.md`](waists.md)), after [`state.md`](state.md) and
[`stock_flow.md`](stock_flow.md). Read it with [`state.md`](state.md) (the count it reuses) and
[`patterns.md`](patterns.md) (M+N, place-sharing).*

## 1. The finding: a list is a composition, not a machine of its own

A **list** is a collection whose items have a *status* (open / done). Its aggregate is *how many are
still open* — a `COUNT`, which is exactly the `state` pack's aggregate. So the `list` pack ships **no
tool**: it owns the collection vocabulary and **one `when / then` rule** (an open item is **landed** as an
event of its list, `st:event` — the place the count reads), and **requires** the state's places
(`st:event`, `st:count`) from `state`.

So the tower's family is **not orthogonal** — some so-called core machines are really *domains on* a
smaller one. That is the point: `list` is the **second consumer of the count** that the [`state`](state.md)
note deferred ("extract 'how many' when a second consumer appears"). It has appeared. The count is shared
by place — one counter in the system — and the *selection* (which items are open) is the list's rule.

## 2. What it means for the count

Because the count is a **place** (`st:count`), `list` reads it and the extraction of "how many" into a
pack of its own is now a pure *move*: the two consumers (`state` and `list`) already agree on the place,
and nothing either of them depends on is a mechanism. The move is deferred only because it buys nothing
yet — see [`state.md`](state.md) §3, *places, not mechanism*.

One small fix this forced, and it is the right one: `state`'s aggregate emits `st:count` for a state with
**no cycle** (only `st:index` needs a cycle). The count is a generic place; the cycle is only the *value*
selection's business. So a list — a `state` with a count and no cycle — counts cleanly, and the count is
decoupled from the selection.

## 3. Falsifiers

- **A second counter.** The pack ships a tool of its own, or does not require the state's places (`st:event`,
  `st:count`) — the count is re-implemented, M×N, and the place is a fiction.
- **The count does not follow the rule.** A finished item stays counted (the rule did not drop it), or an
  open item is not counted.
- **The membership is wrong.** An item of another list, or a done item, is pending on this one.

## 4. Next

**`plan`** (a dependency DAG; the *critical path* the aggregate — a `max`/closure) and **`time`** (the
facet [`waists.md`](waists.md) §13 refused). `plan` will test the same question: is its aggregate a new
machine (a closure — a tool), or is it composed on one already here? And the `list` note's `next`/`blocked`
reasoning (an item is next when its prerequisites are done) needs **negation** — the `boolean` pack, or a
SPARQL judge — which is a domain's, not the count's, business.
