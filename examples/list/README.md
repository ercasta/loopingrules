# list — a collection, composed on `state`'s count

A core pack: the vocabulary of a **list** — a collection whose items have a *status* — and **one
`when / then` rule**. It ships **no tool**: its aggregate, *how many are still open*, is the
[`state`](../state) pack's **count**, read by place-sharing. So a list is the **second consumer of the
count** (the [`state`](../../doc/notes/state.md) note deferred a shared "how many"; here it arrives), and
a **composition** — not a second counter.

## What it provides

- the words of a list — **`ls:List`**, **`ls:Item`**, **`ls:item`** (membership), **`ls:status`**
  (`ls:open` / `ls:done`);
- the **rule** **`ls:marksOpen`** (`when / then`) — an open item is **landed** as an event of its list
  (`st:event`), the place the state's tally counts.

## What it requires

- **`st:State`**, **`st:event`** and **`st:count`**, from [`state`](../state) — the list lands its open
  items on the state's event place, and reads the state's count.

## A list, as data

A list *is* a `state`: it holds one value — how many of its items are still open.

```turtle
ex:todo a st:State , ls:List ; ls:item ex:a , ex:b , ex:c .
ex:a ls:status ls:open . ex:b ls:status ls:done . ex:c ls:status ls:open .
```

The rule lands `ex:a` and `ex:c` as events of `ex:todo`; the `state` judge counts them:

```turtle
ex:todo st:count 2 .     # two of three items are still open
```

Finish `ex:a` and the count follows:

```turtle
ex:todo st:count 1 .
```

## Why it is a *composition*

The aggregate a list needs — a count — is exactly what the `state` pack already computes. So the list
does **not** ship a counter of its own: it **lands** its material on the state's event place (`st:event`)
and **requires** the count place (`st:count`). The two packs' signatures fit and earn their rent, and
there is **one counter in the system**: the count is shared by place, and the *selection* (which items
are open) is the list's rule — the same **rule/tool boundary** as everywhere else
([`rule_triples.md`](../../doc/notes/rule_triples.md) §5, [`state.md`](../../doc/notes/state.md)).

This is the M+N shape ([`patterns.md`](../../doc/notes/patterns.md)): a new kind of collection adds a
vocabulary and a rule, and reuses the count machine **unchanged**.
