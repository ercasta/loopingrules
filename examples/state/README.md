# state — a place that holds one value, and the machine that keeps it

A core **library pack**: the vocabulary of a **state** — a place that holds one value over a run,
about some subject — plus the two halves the machine needs. It is the first core machine of the tower
([`waists.md`](../../doc/notes/waists.md)), and `turn` is an instance of it.

## What it provides

- the words of a state — **`st:State`** (a place that holds one value), **`st:of`** (the subject it is
  a state *of* — a round, a game), **`st:counts`** (the predicate whose triples about that subject are
  the **events** that advance it), and the **cycle** it runs through (`st:cycle` → a step with
  `st:at` a position and `st:holds` a value);
- the **tool** **`st:tally`** — `state_tally.py` declared as a `lr:Tool` (`lr:pure true`): a state and
  its events in, **how many applied** and **where that count sits in the cycle** out, nothing else
  touched;
- the **rule** **`st:current`** (`when / then`) — read the position, take the cycle step there, derive
  **`st:value`**.

## A state, as data

```turtle
ex:phase a st:State ; st:of ex:job ; st:counts ex:step ;
  st:cycle [ st:at 0 ; st:holds ex:solid ] ,
            [ st:at 1 ; st:holds ex:liquid ] ,
            [ st:at 2 ; st:holds ex:gas ] .
ex:s1 ex:step ex:job . ex:s2 ex:step ex:job .
```

Running the machine — the tool speculatively, then the rule — turns it into facts:

```turtle
ex:phase st:count 2 ; st:index 2 ; st:value ex:gas .   # two events on a three-step cycle
```

## The boundary: a tool for the aggregate, a rule for the reasoning

A `COUNT` is exactly what a composable rule cannot express ([`rule_triples.md`](../../doc/notes/rule_triples.md)
§5), so it is a **tool** — and a **pure** one (`lr:pure`): its only effect is its triples, so a search
may run it and roll it back ([`algorithm_tools.md`](../../doc/notes/algorithm_tools.md) §10). But the
tool stops at the **arithmetic**: the count and the position. *Which* value, from *which* cycle, is the
**rule's** — so the reasoning stays visible in the sheet, and a tool never hides it. That is the
**rule/tool boundary** this pack is built to respect.

## Why the places, not the mechanism

The pack **provides the places** — `st:State`, `st:count`, `st:index`, `st:value` — and requires
nothing; a domain supplies its subject, its events and its cycle as data, and reads a place. So it
composes by **place-sharing**, and the arithmetic could be **swapped** — the tool now, an in-sheet
counter later — with no consumer seeing a difference. The declaration is the contract; the
implementation is a thing behind it.

## Subsumption: `turn`, re-expressed

`turn` ([`examples/turn`](../turn)) keeps the same two places — `tn:turns` (how many) and `tn:turnOf`
(whose turn) — but produces them on the state machine: one state per round whose cycle is the players
in play order, the moves as its events, and the two places derived from `st:count` / `st:value`. The
shipping games, `tic-tac-toe` and `four-in-a-row`, play **identically** — the same moves and the same
turn at every tick (`bench_state.py --check`). State subsumes turn; it does not fork it.

## Why it is a *pure* tool

The tally is a computation — the rule language has no arithmetic — so it is a **tool**, declared as
data (`lr:Tool`), and **pure**: it reads only its input and writes only its output. The pack ships only
the *declaration*; `engine/loopingrules/tools/state_tally.py` is the bundled tool, so the pack stays
data (D9).
