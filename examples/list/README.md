# list — a collection, composed on `state`'s count

A core pack: the vocabulary of a **list** — a collection whose items have a *status* — and **one
`when / then` rule**. It ships **no tool**: its aggregate, *how many are still open*, is the
[`state`](../state) pack's **count**, read by place-sharing. So a list is the **second consumer of the
count** (the [`state`](../../doc/notes/state.md) note deferred a shared "how many"; here it arrives), and
a **composition** — not a second counter.

## What it provides

- the words of a list — **`ls:List`**, **`ls:Item`**, **`ls:item`** (membership), **`ls:status`**
  (`ls:open` / `ls:done`), and **`ls:pending`** (an open item, pointing at its list — the place the count
  reads);
- the **rule** **`ls:marksPending`** (`when / then`) — an open item of a list is **pending on** it.

## What it requires

- **`st:count`** and **`st:State`**, from [`state`](../state) — the count of the pending items is the
  list's "how many open".

## A list, as data

A list *is* a `state`: it holds one value — how many of its items are still open.

```turtle
ex:todo a st:State , ls:List ; st:of ex:todo ; st:counts ls:pending ;
  ls:item ex:a , ex:b , ex:c .
ex:a ls:status ls:open . ex:b ls:status ls:done . ex:c ls:status ls:open .
```

The rule marks `ex:a` and `ex:c` pending on `ex:todo`; the `state` tool counts them:

```turtle
ex:todo st:count 2 .     # two of three items are still open
```

Finish `ex:a` and the count follows:

```turtle
ex:todo st:count 1 .
```

## Why it is a *composition*

The aggregate a list needs — a count — is exactly what the `state` pack already computes. So the list
does **not** ship a counter of its own: it provides the place its count reads (`ls:pending`) and
**requires** the count place (`st:count`). The two packs' signatures fit and earn their rent, and there is
**one counter in the system**: the count is shared by place, and the *selection* (which items are open)
is the list's rule — the same **rule/tool boundary** as everywhere else
([`rule_triples.md`](../../doc/notes/rule_triples.md) §5, [`state.md`](../../doc/notes/state.md)).

This is the M+N shape ([`patterns.md`](../../doc/notes/patterns.md)): a new kind of collection adds a
vocabulary and a rule, and reuses the count machine **unchanged**.
