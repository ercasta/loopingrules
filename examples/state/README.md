# state — a place that holds one value, and the machine that keeps it

A core **library pack**: the vocabulary of a **state** — a place that holds one value over a run,
about some subject — plus the two halves the machine needs. It is the first core machine of the tower
([`waists.md`](../../doc/notes/waists.md)), and `turn` is an instance of it.

## What it provides

- the words of a state — **`st:State`** (a place that holds one value), **`st:of`** (the subject it is a
  state *of* — a round, a game), **`st:event`** (the events that advance it — a **fixed** place, so the
  tally's read slice is exact), and the **cycle** it runs through (`st:cycle` → a step with `st:at` a
  position and `st:holds` a value);
- the **aggregate** **`st:tallies`** — an **algorithm judge** (`lr:algorithm`, D59) running
  [`state_tally.py`](state_tally.py): a state's events in, **how many applied** (`st:count`) and **where
  that count sits in the cycle** (`st:index`) out. It runs **in process, during derive** — no subprocess,
  no sheet write;
- the **rule** **`st:current`** (`when / then`) — read the position, take the cycle step there, derive
  **`st:value`**.

## A state, as data

```turtle
ex:phase a st:State ; st:of ex:job ;
  st:cycle [ st:at 0 ; st:holds ex:solid ] ,
            [ st:at 1 ; st:holds ex:liquid ] ,
            [ st:at 2 ; st:holds ex:gas ] .
ex:phase st:event ex:s1 , ex:s2 .
```

The judge derives the aggregate, and the rule the value:

```turtle
ex:phase st:count 2 ; st:index 2 ; st:value ex:gas .   # two events on a three-step cycle
```

## The boundary: code for the aggregate, a rule for the reasoning

A `COUNT` is exactly what a composable rule cannot express ([`rule_triples.md`](../../doc/notes/rule_triples.md)
§5), so it is **code**. But the code stops at the **arithmetic**: the count and the position. *Which*
value, from *which* cycle, is the **rule's** — so the reasoning stays visible in the sheet, and the code
never hides it. That is the **rule/tool boundary**.

## The substrate is the swap

The aggregate is an **algorithm judge** — code the engine runs **in process, per tick**, given a declared
slice and returning facts ([`algorithm_tools.md`](../../doc/notes/algorithm_tools.md) §4: the substrate).
An external `lr:Tool` (a subprocess, `~0.9 s` a call) is the *other* substrate for the same computation;
the **places are the same either way**, so swapping the substrate changes **no consumer** — which this
pack now demonstrates: with the aggregate in process, `turn` re-expressed on it still plays the shipping
games **exactly** (`bench_state.py --check`). The one cost of the in-process substrate: the user approves
the code's bytes, per project (D59).

## Why the places, not the mechanism

The pack **provides the places** — `st:State`, `st:count`, `st:index`, `st:value` — and requires
nothing; a domain supplies its subject, its events and its cycle as data, and reads a place. So it
composes by **place-sharing**, and the arithmetic behind a place is swappable.

## Subsumption: `turn`, re-expressed

`turn` ([`examples/turn`](../turn)) keeps the same two places — `tn:turns` (how many) and `tn:turnOf`
(whose turn) — but produces them on the state machine: one state per round whose cycle is the players
in play order, a **landing** that puts each move on the state's event place, and the two places derived
from `st:count` / `st:value`. The shipping games, `tic-tac-toe` and `four-in-a-row`, play
**identically** — the same moves and the same turn at every tick (`bench_state.py --check`). State
subsumes turn; it does not fork it.
