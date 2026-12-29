# Ask: question answering as a waist

> **Design note** — discussion, written 2026-12-29 out of the m,n,k exercise
> ([`mnk.md`](mnk.md)). Partly built: the `requests` pack and the resolvers in
> [`examples/requests`](../../examples/requests), [`turn`](../../examples/turn) and
> [`game`](../../examples/game). Read it with [`orchestration.md`](orchestration.md) (the
> request/answer protocol), [`domino.md`](domino.md) (judges pull, moves commit),
> [`judges.md`](judges.md) (D38/D54, view vs acquisition), [`patterns.md`](patterns.md) §4 (the ask,
> the ladder), [`grounding.md`](grounding.md) §2 (elicit the why) and [`pack_authoring.md`](pack_authoring.md)
> (the two grammars, and the router fact|definition|ask).

## 1. The claim

**Question answering is a waist.** Like the waists of [`waists.md`](waists.md) §14 it has a small set
of **ports** (what is asked; about what; the answer; closed), an **algebra** (request → response),
**generic stages** shared by every domain (declare, notice open, close, announce) and a **thin join**
that only the domain writes (this kind of question → this domain's content). A sentence is *lowered*
onto the ports; a domain answers; the waist closes and announces.

Its algebra is two pieces, and holding them apart is the whole design:

- **request → response** — the protocol of [`orchestration.md`](orchestration.md). A question is a
  `req:Request` (`req:wants` = a role, `req:over` = its scope); an answer is `req:answer`; open is
  `lr:status lr:Pending`, closed is `lr:Done`.
- **judges that react to unanswered questions** — a judge's read set *is* the open request, so it
  fires exactly on an unanswered one ([`domino.md`](domino.md), read sets).

## 2. The correction: judges pull, a winning action proposer commits

The first pass answered questions with **judges** (a derived `gm:answer`). That is wrong, and the
reason is [`judges.md`](judges.md):

- a judge is **transient** — recomputed, never journaled; its triples are removed when what they
  read changes. Closing a question by consuming it removes the question, and the derived answer goes
  with it.
- a judge is for a **view** — a cheap, always-current consequence. An **answer** is not a view: it is
  something *acquired*, and it must **survive** (D54, D38).

So an answer is committed by a **winning action proposer** — a real change, durable, journaled. Split
cleanly:

| role | kind | durable? | in this repo |
|---|---|---|---|
| notice the request is open | **judge** | no (the pull) | `req:judgePending` |
| the live measure | **judge** | no (the pull) | `tn:turns`, `gm:wins` |
| **write the answer** | **action proposer** (a resolver) | **yes — the sheet** | `tn:answerTurns`, `gm:answerMostWins` |
| close / announce | **action proposer** | yes | `req:close`, `req:announce` |

And a corollary worth keeping: **an answer is a snapshot, a view is always-current.** "How many turns
have been played" *as an answer* is frozen when it is written; `tn:turns` *as a view* keeps moving.
They are different objects, and only the second is a judge. The two may sit on the same predicate —
D38's "no ownership" (an operation may state a triple a judge also makes).

The one escape: if a question is a **pure view** (always-current, nobody consumes it, no
deliverable), the plain judge is cheaper and no resolver is needed. Materialisation is required
exactly when the answer must **survive** or be a **snapshot**.

## 3. The shape of the pack

`requests` (domain-free):

- the frame `req:Request` / `req:wants` / `req:over` / `req:answer` / `lr:status`, and its shape;
- the judge `req:judgePending` (the pull);
- the action proposers `req:close` (an answered request is done) and `req:announce` (the answer is
  said on `lr:out`, once).

A **domain resolver** is an action proposer that reacts to an open request whose want is its role and
writes `req:answer` — the thin join. In this repo `turn` answers `tn:turnsPlayed`, `game` answers
`gm:mostWins`.

A **reader** carries on, and it is the reader's choice, not the pack's: the game's moves read
`req:pending` and hold back until no request is open. Another flow might not wait at all. (In the
first pass this wait was baked into the game's moves as a `gm:Question` gate — the smell this note
fixes.)

## 4. What a sentence must undergo to awaken the protocol

The load-bearing claim: **the protocol is awakened by structure, never by the sentence.** So the
transformations are a *lowering* — the sentence is taken down to the ports — and afterwards the
protocol never sees a word again. For *"who's winning"*:

| port | what fills it | "who's winning" |
|---|---|---|
| route | interrogative → the ask protocol, not an assertion | "who …?" |
| what is asked (**a role**) | a domain-free role, not a domain word | "winning" → `hub:leads` (say) |
| about what (**scope**) | a **bounded** universe (D57) | "who" → the players |
| shape of the answer | a small, authored **kind menu** | "who" → an *argmax* (a leader) |
| frame | a `req:Request` with `req:wants <role>` | the concrete triple |

The steps, in order: **route** (is it an ask? — the router of `pack_authoring.md` §4); **resolve the
kind to a role** (a word becomes a role a domain binds — the hub move, `hubs.md`); **bind the
scope** (a declared universe, so the resolver does not read `ALL` — D57); **pick the answer shape**
from the small menu (*how many* → a count; *who* → a leader; *which* → a list; *is* → a boolean);
**emit the frame** (now data); **awaken** (the open-question judge's read set holds the frame, so it
fires).

Three things fall out:

- **The protocol can be awakened with no sentence at all.** A person (a paste, another program) can
  write the frame directly. NL is an **optional front end**; the sentence→frame step is the *same two
  grammars* of [`pack_authoring.md`](pack_authoring.md) — *sentence → shape*, then *shape → triples*.
  The waist needs only the second.
- **The frame's shape is the contract.** Awakening is producing a frame that fills the port the
  open-question judge reads (`req:wants`). Nothing else about the sentence matters to the protocol.
- **The role is the reuse seam** — resolving "winning" to a role (not a predicate) is what makes the
  question portable and keeps the values out of the shared pack (`grounding.md` §5).

## 5. Where it earns its rent

A question waist pays for itself (`patterns.md` §6) only when **two or more domains answer**
(the thin join is shared), there is a real **open/closed lifecycle**, and a **person is in the loop**
(announce). Below that, a plain judge is the cheaper thing. This example is on the paying side: `turn`
and `game` are two domains, the lifecycle is real (PENDING→DONE), and the answers are said on
`lr:out`.

## 6. Open

- **The kind menu** (§4): the small set of answer shapes (count, leader, list, boolean, value), where
  it is authored, and how it grows. This is the load-bearing authorship.
- **The route and the role resolution** — the hard half (`nl.py`, the lexicon, ambiguity → ask); keep
  it out of the protocol, which only needs the frame.
- **A lint: a consideration reads a variable that is not a param.** The mnk first pass was
  nondeterministic for exactly this ([`mnk.md`](mnk.md)); the check is mechanical.
- **Announce by a judge or a proposer?** Here it is an action proposer (a message is an effect); a
  flow that only needs the answer as a fact does not announce at all.
- **Reconcile with `call-protocol`**, whose `layers/requests` is a thinner copy of the protocol.
