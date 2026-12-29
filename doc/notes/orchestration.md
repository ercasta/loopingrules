# Orchestration: requests and answers

> **Design note** — partly implemented (the protocol and the recipe program ship; see D53).

*Design, not a decision (2026-12-08). The minimal proof is built —
[`examples/call-protocol`](../../examples/call-protocol) with `tests/test_call_protocol.py`, and a first
recipe *program* is built on it —
[`examples/train-recipes/layers/core/program.ttl`](../../examples/train-recipes/layers/core/program.ttl)
([`patterns.md`](patterns.md) §4). The protocol is not yet a decision. It generalizes a shape the repo already
uses in several places — D31's planning pack (a plan in the sheet, requests and answers between
modules), [`patterns.md`](patterns.md) §4 (`lr:Clarify` and `lr:resolveFirst`), `core`'s question and
lookup (`cr:ask`/`cr:close`, `cr:request`/`cr:stale`), and [`agent_net.md`](agent_net.md) §6's ask —
into one protocol. It reuses D45 (occasions), D21 (stop), D4 (SHACL guard), D25 (channels) and D35
(the single selection). Names are descriptive, not a committed vocabulary.*

An **orchestration** is a computation whose next step is *chosen by the controllers*, not entailed by
a program. The engine performs the step the net selects (D35); nothing calls anything. So an
orchestration advances by **leaving requests in the sheet and answering them**, one operation per
tick.

## 1. The split: plumbing, then intelligence

- **Phase 1 — the protocol (this note).** Given *some* competent driver, can a computation run *and*
  be interrupted? The requirements are that **models can talk to each other** and that **state in the
  sheet drives the next step**.
- **Phase 2 — the intelligence.** Which pending thing to serve, and how conflicting intentions are
  weighed — negotiation, calibration ([`agent_net.md`](agent_net.md) §11.3). Not here.

The split is clean because the *only* lever a runtime model has is the **state** it writes: it cannot
rewrite a controller (*wrap, don't amend*, [`patterns.md`](patterns.md) §5). So a model steers by
externalizing its intent as triples, and the controllers read the triples and score. Phase 1 is
everything up to "the state is there and the controllers *can* see it"; Phase 2 is how well they see
it.

The shape is deliberately **soft**. In code and workflows the next step is entailed; here it is always
the controllers' choice — the one place "intelligence" lives, and it is data (scorers are
explainable). Soft is what lets uncoded behaviour emerge; the price is that progress is not
guaranteed.

## 2. What a computation is

A chain of **frames**. A frame is an **occasion** (D45) that *expects an answer and remembers its
caller*:

> a caller posts a request → a handler answers it → the caller resumes → …

Every link is plain triples plus an ordinary operation. There is no stack, no lock, nothing "in the
middle of a call"; the frame is durable sheet state, so the chain *is* the state and interruption
falls out for free.

## 3. The protocol

| Piece | Shape | Role |
|---|---|---|
| frame | `lr:Request` | one pending call |
| interface | `lr:wants ?interface` | *what* is asked — the contract |
| subject | `lr:over ?thing` | *of what* |
| return path | `lr:caller ?site` | where to resume |
| lifecycle | `lr:status` (below) | the control surface |
| answer | `lr:answer ?x` — any term | the result |
| handler | `?op lr:answers ?interface` | "I can answer this kind" |

Status: `lr:Pending` · `lr:Answered` · `lr:Declined` · `lr:Stopped` · `lr:Stale`.

A **root** request has no `lr:caller`; a **sub-call** has one. The user's ask (`TripWanted`) and a
model's internal call are the *same* frame — "models talk to each other" and "the user asks" are one
mechanism.

**Occasion *and* record.** D45 uses an occasion up by *deleting* it, but [`agent_net.md`](agent_net.md)
§6 wants the ask/answer *recorded*. So a frame is **never deleted** — its `lr:status` changes. A
handler's `lr:where` requires `lr:status lr:Pending`, so a status change uses it up *and* keeps the
evidence; `lr:status` is the occasion mechanism. *(A **finished** run may later be swept by a pack —
the durable record is the activity log, D49/D52; the sheet frame is a driver, not the archive.)*

**Interruption implies invalidation.** If a human interrupts and edits the sheet — or another agent
changes the inputs — an answer computed from stale inputs must be **voided**, not honoured. A frame
therefore records the inputs it was answered from (the lookup's *results-record-their-inputs*,
[`train_planner.md`](train_planner.md) §5; `core`'s `cr:stale`), and a stale frame goes to
`lr:Stale`. Interruption safety and the ladder share one mechanism.

## 4. The three decisions

1. **The continuation — "where was I?"** The caller must remember what it was doing. First shape: a
   link on the caller's own node, `?job lr:awaiting ?req` — the continuation is the caller's state.
   Later, if sequences demand it, an explicit **call site** (`?site lr:request ?req ; lr:next
   ?site2`). A recipe's instruction list is then just a *compression of a chain of call sites* — the
   reason the recipe grammar ([`patterns.md`](patterns.md) §4) is a later optimization, not a
   foundation. *Recommend `awaiting` first.*
2. **The status set.** As above — the occasion-as-status discipline plus invalidation. The caller's
   resume operation branches on status, so **the ladder is preconditions on the resume op**
   (`specified → default → ask → stop`, D21).
3. **The driver contract (the Phase 1/2 seam).** "Competent" is sharpened to: a driver that is
   **sound** (only applies valid candidates — the engine's job, D4) and **fair** (it does not *starve*
   pending frames). It need not be optimal. So Phase 1's guarantee is *given a fair driver, the
   computation progresses*, and Phase 1 is testable with a **naive fair driver** ("answer any pending
   frame").

## 5. Termination, liveness, and the memory

A computation must end — and must not end *silently*. Two negations to keep distinct, because only
one is free.

**Global — "nothing at all applies."** The engine already knows this (the support is empty: D8's
halt). Make it **loud** — an `lr:Finding`/message (D29, D25) rather than a quiet stop. That is the
real fix for *silent death*, and it is genuinely automatic.

**Per-request — "no answerer for *this* request."** Not free: a model's SPARQL sees only its own
patterns and cannot ask whether *another* operation would match. Answerability is a fact about the
**candidate set** (the engine's support), not the sheet. So the sheet alone cannot know it — and the
"we did lots of other things" heuristic is worse than merely imprecise: it conflates *unanswerable*
with *deprioritized*, which soft steering deliberately permits (a request may sit `Pending` because
other work is rightly more important).

Three honest sources for the per-request case:

| Source | Exact? | Cost |
|---|---|---|
| **Static capability** — `lr:answers` + the coverage lint ([`agent_net.md`](agent_net.md) §2) | "no one *can*", load-time | free |
| **Readiness claim** — a module posts, as a **positive triple**, that it can handle the request (the `cr:ready` idiom generalized), by an operation keyed on its own preconditions | exact, sheet-only, no timeout | one op per module (chatter) |
| **Engine-surfaced support** — the engine reports "no proposing candidate answers this request" | exact, dynamic | a small engine feature (watch D16) |

The readiness claim is **not a second selection**: it makes "anyone available?" observable; the net
still chooses among the available (Phase 2). It is a *fact*, not a bid round. The symmetric, exact
signal is a **decline with a reason** from a handler that considered and refused — different from
"nobody home".

**Prefer the requester's declared budget.** The request is the requester's own subgoal; *whether to
keep waiting is its judgement*, not a system fact. So a request carries a ladder with a bound —
`Pending` beyond N → `specified → default → ask → stop` (D21) — and the count comes from the **memory**
(below): the request records its birth position in the journal, and the current position is already
available (D52's `journal_tx`). The counter must come from the journal/engine sequence, **not** a
self-running ticker operation — an always-applicable tick op would violate the occasion rule (D45: no
operation without a prerequisite).

**The memory (loops, and the ledger).** The same record serves the loop-breaker. Record the operations
taken (the journal and activity log already do; autopilot is the gap [`agent_net.md`](agent_net.md) §7
names); when repetition appears, escalate to recording parameters and graph states. A loop is a
**recurrence of state**, not of operation: op-repetition is the cheap *trigger*; the *verdict* is
"this operation leads back to a seen state" (canonicalize minted `gen:` names, or two equal states
never hash equal). Break it by **damping the closing edge — decaying and scoped**, tabu-like — and
**never a hard stop**: D8 refuses a local-optimum stop, and D21 keeps *stop* the model's own no-op. It
must be legible (the net's report) and deterministic/replayable (D52). It is the natural first
occupant of [`agent_net.md`](agent_net.md) §7's durable memory — the first learned rescorer — and the
same ledger the request budget counts against.

## 6. Shapes: carry vs check

The substrate *carries* any SPO for free; shapes only *check*. "Generic enough to carry anything" is
therefore the default, and there is no conflict with SHACL as long as three limits are respected:

- **No wildcard path.** `sh:path` cannot be a variable — SHACL can't say "any predicate." Constrain
  the *value node* (`sh:node`), target by predicate (`sh:targetObjectsOf`/`sh:targetSubjectsOf`), or
  drop to a SPARQL constraint/target (the escape hatch — where the repo's `SERVICE`/`FROM` refusal,
  D9, still applies).
- **Don't use `sh:closed`.** It forbids extra properties; open payloads are exactly what it breaks.
- **Don't fix term types on open fields.** Leave `sh:nodeKind`/`sh:datatype`/`sh:class` off
  `lr:answer` and `lr:over`. Type only the fixed frame fields.

The clean pattern — **the interface owns its return type**, and the answer node is typed by the
interface (no `sh:if`/`sh:then` conditionals):

```turtle
lr:RequestShape a sh:NodeShape ; sh:targetClass lr:Request ;
  sh:property [ sh:path lr:wants  ; sh:maxCount 1 ; sh:nodeKind sh:IRI ] ;
  sh:property [ sh:path lr:status ; sh:in ( lr:Pending lr:Answered lr:Declined lr:Stopped lr:Stale ) ] ;
  sh:property [ sh:path lr:over   ; sh:maxCount 1 ] ;   # any term
  sh:property [ sh:path lr:answer ] .                    # any term(s), unconstrained

train:SearchResult a lr:Interface ; lr:answersWith train:TrainResultsShape .
train:TrainResultsShape a sh:NodeShape ; sh:targetClass train:SearchResult ;
  sh:property [ sh:path train:result ; sh:node train:TrainShape ] .
```

The answer root may hang arbitrary structure; SHACL checks only what the interface's shape targets,
and everything else is simply unchecked (open world). Where a wildcard is *genuinely* needed, SPARQL
is the tool — the repo already draws this line (SHACL = validity of a node, D4; SPARQL = arbitrary
patterns, D23).

## 7. Lints (patterns are lints, [`patterns.md`](patterns.md) §7)

- **Unanswerable request** — an interface with no `lr:answers` handler and no ladder (the coverage
  lint, [`agent_net.md`](agent_net.md) §2).
- **Answer shape** — an `lr:answer` violating its interface's `lr:answersWith`.
- **Leaked frame** — answered but never resumed/consumed.
- **Orphan** — a request with no `lr:caller` (fine for roots, flagged otherwise).

## 8. Minimal two-model proof

*Built: [`examples/call-protocol`](../../examples/call-protocol), `tests/test_call_protocol.py` (it joins
the D23 and D34 sweeps).*

> **2026-12-29 — the moves are action proposers now.** The example migrated to the action-proposer
> model ([`domino.md`](domino.md)): `A1`/`B1`/`A2` are `lr:ActionProposer`s and the naive fair driver
> (`pendingFirst`) was **dropped** — in this example each step has exactly one applicable action, so
> applicability alone decides. The driver returns for Phase 2, where requests compete. `lr:answers`
> (here `req:servedBy`) stays as the *capability declaration*.

- **Caller model** (`train`): op `A1` posts `[] lr:Request lr:wants train:SearchResult ; lr:over
  ?trip ; lr:caller ?job ; lr:status lr:Pending`.
- **Callee model** (a `trains-tool` pack): op `B1`, `lr:answers train:SearchResult`, matching the
  frame and the domain's own applicability; writes `lr:answer ?results`, then `lr:status
  lr:Answered`.
- **Resume** (caller): op `A2` matches the `Answered` frame, reads `?results`, posts the next request
  or finishes.
- **Driver:** the naive fair `pendingFirst`.
- **Interrupt test:** run until the frame is `Pending`, *stop autopilot*, edit a station, resume —
  the frame persists; a stale answer is voided; the run continues.

**The subgoal, built (2026-12-09).** The recipe program on `train-recipes`
([`layers/core/program.ttl`](../../examples/train-recipes/layers/core/program.ttl)) now *calls* a
sub-recipe: a `cr:Call` instruction parks the parent at the Call and starts a **child run**
(`cr:caller` = the parent, `cr:at` = the sub-recipe's first instruction). A child run is an
ordinary run, so the same step operations serve it unchanged; `cr:finishCall` resumes the caller
and leaves the finished child to be swept (so there is no window in which the sweep collects it
before the parent resumes). The continuation is exactly §4's recommended first shape — a link on
the caller's own node, `?parent cr:at ?call` — and it makes the chain **reentrant**: a grandchild
resumes *its* parent, depth-first under the fair driver. The recipe is also **domain-free**: it
names roles and a `cr:RecipeUse` binds them ([`patterns.md`](patterns.md) §4), so the same program
runs a second domain unchanged, and control is complete but for `repeat`/`until` — a `cr:Branch`
takes a role-bound condition (then/else). Its readiness gate is now general (a first `cr:Select`
waits for an option; any other first instruction starts at once), so the remaining rough edge is
*deep* readiness: a `cr:Call`'s sub-recipe isn't checked, so a run may park at a step that isn't
ready yet.

That is all of Phase 1: two models, talking through one frame, interruptible, with gaps made loud
instead of silent.

## 9. Open questions

1. **Negotiation (Phase 2).** Which pending frame is served, and how independent intentions are
   weighed — [`agent_net.md`](agent_net.md) §11.3. The load-bearing one.
2. **Reentrancy / ordering.** *Depth-first is now exercised* (the `cr:Call` subgoal above); the
   `lr:caller` chain permits it, and the ordering among independent frames is Phase 2.
3. **Frame sharing.** Two jobs wanting the same interface over the same subject: one shared frame
   (dedup/caching) or one each? Idempotence.
4. **Answer as node or subgraph.** A value node with a shape vs a fragment of triples (provenance to
   the frame). Avoid RDF lists (awkward to match).
5. **Where the protocol lives.** An engine convention (like D25's channels) or a tiny shared pack
   every language depends on. A convention keeps the languages plural and composable.
