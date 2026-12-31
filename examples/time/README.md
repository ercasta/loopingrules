# time — a period, and the union it needs

A core **library pack**: the vocabulary of **time** as a *period* — a span from one instant to another —
plus the two halves the machine needs. It is the fifth and last core machine of the tower
([`waists.md`](../../doc/notes/waists.md)), and it builds the facet an earlier pass **refused** (§13: a
duration is representable, a period was not). Where [`state`](../state)'s aggregate was a `COUNT`,
[`stock-flow`](../stock-flow)'s a `SUM`, [`list`](../list) reused the count and [`plan`](../plan)'s a
longest path, time's aggregate is a **union of periods** — how much time is really covered, overlaps counted
once — a **new kind**, so a genuine **tool** of its own.

## What it provides

- the words of time — **`tm:Period`** (a span), **`tm:Instant`** (a point), **`tm:Timeline`** (a set of
  periods), and **`tm:from`** / **`tm:to`** / **`tm:at`** / **`tm:period`**;
- the **rules** (`when / then`):
  - **`tm:overlaps`** — two periods share time (each starts before the other ends);
  - **`tm:covers`** — a period contains an instant (the instant sits between the period's ends);
- the **tool** **`tm:span`** — `time_span.py` declared as a `lr:Tool` (`lr:pure true`): the periods and
  timelines in; each period's **`tm:length`** and each timeline's **`tm:covered`** out.

## A period, as data

```turtle
ex:t a tm:Timeline ; tm:period ex:a , ex:b , ex:c .
ex:a tm:from 1  ; tm:to 4  .
ex:b tm:from 3  ; tm:to 6  .       # overlaps ex:a
ex:c tm:from 10 ; tm:to 12 .
ex:now tm:at 5 .                    # an instant
```

The rules derive the reasoning; the tool computes the aggregate:

```turtle
ex:a tm:overlaps ex:b .             # and ex:b tm:overlaps ex:a (the rule is symmetric)
ex:a tm:length 3 .
ex:b tm:length 3 .
ex:c tm:length 2 .
ex:t tm:covered 7 .                 # [1,6] is 5, [10,12] is 2 -- the overlap between ex:a and ex:b
                                    #   counts once, so 7, not the naive sum 8
```

## The boundary: a tool for the union, rules for the reasoning

A **union of periods** — the arithmetic and the merge that count a doubly-covered minute once — is exactly
what a composable rule cannot express ([`rule_triples.md`](../../doc/notes/rule_triples.md) §5), so it is a
**tool**, and a **pure** one (`lr:pure`), so a search may run it and roll it back
([`algorithm_tools.md`](../../doc/notes/algorithm_tools.md) §10). *Which* periods collide, and which cover
an instant, is the **rules'** — and here the reasoning is **positive** (two comparisons in the condition,
no absence to express), so it stays a plain `when / then`. A period with a non-numeric or **reversed** bound
(`to < from`) is skipped: the honest partial answer, never a wrong number.

## Why the places, not the mechanism

The pack **provides the places** — time's words and the coverage places (`tm:overlaps`, `tm:covers`,
`tm:length`, `tm:covered`) — and requires nothing; a domain supplies its periods and its timeline as data.
It declares its command (`lr:mayRun`), so a composite may run the tool. So it composes by **place-sharing**,
and the implementation is a thing behind the declaration, swappable — as with every core machine.

## The duration it contains

A plain **duration** (a number) is time's degenerate case: a set of periods that do not overlap. There the
union is just their sum, so `tm:covered` agrees with the duration the older vocabulary could already
express — time **extends** the representable case to the refused one, rather than replacing it
([`waists.md`](../../doc/notes/waists.md) §13, [`time.md`](../../doc/notes/time.md)).
