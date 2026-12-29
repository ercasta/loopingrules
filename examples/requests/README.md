# requests — the request/answer waist

A library pack: the **request/answer protocol** (`orchestration.md`), now carrying the *lifecycle* of a
question. A model posts a `req:Request`; a domain answers it; this pack closes the request and says
the answer. Domain-free — it names no domain word.

## The split that matters

A question is answered by **two different roles**, and it is worth keeping them apart
([`ask.md`](../../doc/notes/ask.md)):

- a **judge** is the *pull*: it notices the requests still open (`req:judgePending`), and a domain
  resolver listens to it. A judge is **transient** — it never holds the answer.
- a **winning action proposer** commits the durable writes: the domain's resolver writes
  `req:answer`; this pack's `req:close` sets `lr:status lr:Done`; `req:announce` writes an `lr:Say`
  on `lr:out`. These are real changes, so they survive and can be journaled.

## What it provides

- the words `req:Request`, `req:Want`, and the frame shape (`req:wants`, `req:over`, `req:answer`,
  `lr:status`);
- the judge **`req:judgePending`** — a request that is `lr:Pending`;
- the action proposer **`req:close`** — an answered request becomes `lr:Done`;
- the action proposer **`req:announce`** — the answer is said once on `lr:out`.

## What it requires

Nothing. A **domain** supplies the thin join: an action proposer (a **resolver**) that reacts to an
open request whose `req:wants` is a role the domain answers, and writes `req:answer`. In this repo,
`turn` answers `tn:turnsPlayed` and `game` answers `gm:mostWins`.

## The reader is separate

Whether anything *waits* for the answer is the reader's choice, not this pack's: the game's moves
read `req:pending` and hold back while a request is open (a reader). Another flow might not wait at
all. See [`ask.md`](../../doc/notes/ask.md).

## Posting a question

```turtle
ex:q a req:Request ; req:wants gm:mostWins ; lr:status lr:Pending .
```

Post it at any moment: the domains answer it as it is *then* (an answer is a **snapshot**), this pack
closes it, and the answer is said. Ask again later for a later answer.

## Note

`examples/call-protocol` carries its own, thinner copy of this protocol (the frame shape only); the
two should be reconciled once the answering there moves onto resolvers.
