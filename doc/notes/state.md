# state — the core machine, and the turn it subsumes

> **Design note** — **built (2026-12-31).** The `state` pack: `examples/state` (vocabulary, signature,
> the **algorithm judge** `st:tallies` and its code `state_tally.py`, and the rule `st:current`),
> `engine/benchmarks/bench_state.py --check`, and `engine/tests/test_state.py` (10). Turn is re-expressed
> on it, and the shipping games play identically.

*The first of the tower's **core machines** ([`waists.md`](waists.md), the handoff's *NEXT — the
tower*). Read it with [`rule_triples.md`](rule_triples.md) §5 (a computation is a tool, the reasoning
is a rule), [`algorithm_tools.md`](algorithm_tools.md) §10 (a declared, pure tool), [`assembly.md`](assembly.md)
§5/§7 (the machine spectrum; composition is place-sharing) and [`waists.md`](waists.md) §6/§14 (rent;
a pack's signature).*

## 1. The claim

A **state** is a place that holds **one value** over a run, about some subject — "whose turn", "the
phase", "the score". The **core machine** is the smallest form of that: a vocabulary, a `when / then`
rule for what the value *is*, and **code** (a pure tool, or an in-process judge) for the one thing the rule cannot express: a `COUNT`. `turn` (alternation) is an instance of it, not a thing beside it.

A core machine is a **library pack**: it **provides places** and requires nothing; a domain supplies
its *subject*, its *events* and its *cycle* as data, and reads a place. It composes by
**place-sharing**, with a declared **signature**.

## 2. The machine

A state declares:

- `st:of` — the subject it is a state of (a round, a game);
- `st:event` — the **events** that advance it: `?state st:event ?event`. A **fixed** predicate, so the
  aggregate's read slice is **exact** (a *named* event predicate would read everything — the `ALL`
  smell, D57);
- `st:cycle` — the values it runs through, each a step with `st:at` a position and `st:holds` a value.

Two halves keep it current:

- **the aggregate `st:tallies`** — an **algorithm judge** (`lr:algorithm "state_tally.py#tally"`, D59):
  given its declared slice (`st:event` + `st:cycle`), it returns **`st:count`** (how many events) and
  **`st:index`** (the count within the cycle). It runs **in process, during derive** — no subprocess, no
  sheet write (the *substrate*, [`algorithm_tools.md`](algorithm_tools.md) §4).
- **the rule `st:current`** (`when / then`) — read `st:index`, take the cycle step at that position,
  derive **`st:value`**. This is the **reasoning**, and it stays a rule.

**The rule/code boundary, again:** the aggregate does the arithmetic, the rule the selection. A `COUNT` is
exactly what a composable rule cannot express ([`rule_triples.md`](rule_triples.md) §5), so it is code —
and the *substrate* (an external `lr:Tool`, an in-process algorithm judge) is a choice behind the places.

## 3. Places, not mechanism (the design decision)

The load-bearing part is a decision recorded here because it shapes the other core machines too:

> **There are only places.** A rule, a table and a tool are three ways to *fill* a place (the machine
> spectrum, [`assembly.md`](assembly.md) §5). What a consumer sees is the **declaration** — the
> signature, the vocabulary, the label the router reads — never the mechanism. So the one design
> decision with consequences for *other packs*, the **assembler** and the **router** is **which places
> you declare**; the rule/tool choice behind a declared place is a *practical* one.

That makes the rule/tool line **rent**, the same discipline as not modelling the atoms of a board
marker: declare the places a **named use** reads, and no more ([`waists.md`](waists.md) §6; a term must
pay rent). The count pays rent today — *how many* is a question a run can ask — so `st:count` is a
place; a state's *internals* beyond that are not.

And it makes the implementation **swappable** — and the swap was **done**: the aggregate moved from an
external `lr:Tool` (a subprocess, ~0.9 s a call) to an **in-process algorithm judge**, and **no consumer
changed** — turn, re-expressed on it, still plays the shipping games identically (`bench_state.py`). So
*places, not mechanism* is now *demonstrated*, not just claimed; the cost is the other side of the same
coin — the in-process code the user must approve (D59).

The **measurement** that went with it (`bench_profile.py`): the cost of a run is the **work the machine
does**, not the store — `pyoxigraph` as a *store* is ~0%, and a *custom engine* is not the answer. The
reading was revised by the 2027-01-01 performance pass: measured **by phase**, a shipping app's run is
dominated by its **judge queries** (72% of four-in-a-row: four judges' native CONSTRUCTs), then the
scoring and the SHACL validation; `rdflib`'s term/namespace layer is down to ~14% (it had looked like
~46% only because `cProfile` charges a native query's evaluation to the engine's own frame). So the next
win is **fewer / cheaper native judge queries per tick** — an incremental match over the derived layer,
or a model whose negation operand stays small — and the `rdflib` term/store layer comes second
([`handoff.md`](../handoff.md), PERF FIRST).

Two things stay non-arbitrary, and they are the two lessons this session taught:

1. **Declare the rule/tool boundary.** The tool writes the *arithmetic* (`st:count`, `st:index`); the
   rule writes the *value* (`st:value`). A tool that returned the value would hide the reasoning — the
   fold-debt — and the bench forbids it (`bench_state.py` F5).
2. **One machine per place.** At any moment exactly one thing fills each place; the swap replaces the
   filler, never adds a second.

## 4. Subsumption: turn, re-expressed

`turn` keeps the **same two places** — `tn:turns` (how many moves) and `tn:turnOf` (whose turn) — but
produces them on the state machine: one state per round whose cycle is the players in play order, the
moves as its events, and the two places derived from `st:count` / `st:value`. Nothing else in the pack
changes.

The bar is the falsifier: the shipping games — `tic-tac-toe` (22 steps) and `four-in-a-row` (51) —
play **identically**, the *same move* and the *same `tn:turnOf`* at every tick. So state **subsumes**
turn; it does not fork it. It is a real test, not "a pack that loads".

## 5. Falsifiers

- **The boundary breaks.** The aggregate code writing `st:value` itself — the reasoning hidden in code.
- **Subsumption forks.** A game plays differently with turn on the state machine (a different move, or
  a different `tn:turnOf` at any tick).
- **The places are not the contract.** A consumer that reads the *mechanism* (the command, the file)
  rather than the place — then the swap is not possible and the M+N claim is a lie.

## 6. Next

The rest of the core machines, in the handoff's order: **`stock-flow`** (a state with a rate — an
inflow and an outflow) — **built**, [`stock_flow.md`](stock_flow.md) — then **`list`** (a collection;
*how many open* is `state`'s count) — **built**, [`list.md`](list.md) — then **`plan`** (a dependency DAG;
the *critical path* is the aggregate — a longest path, a **new kind**, so it ships its own tool) —
**built**, [`plan.md`](plan.md) — and **`time`** (the facet [`waists.md`](waists.md) §13 refused, now as
a machine). Each follows this shape: vocabulary + `when / then` rules + one **pure tool** for the
aggregate (or, where the aggregate is already a place, none — a composition), composing by place-sharing
with a declared signature.
