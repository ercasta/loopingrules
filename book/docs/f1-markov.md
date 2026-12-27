# F1 · Reasoning with no hidden state

> Force 1 of [the matrix](forces.md). The house rule applies: every block below is a real run.

## The force

A reasoner that conditions on anything **not in the state** — a field on a controller object, a
counter in code, "where we were" kept somewhere private — is **non-Markov**. The same visible state
can then yield different decisions, and nobody can reproduce or explain the choice. For a blackboard
whose whole promise is *show your work*, that is fatal; it is also how a system starts lying, because
the reason for a decision is no longer in the data.

## Why the obvious fix fails

The obvious engine keeps policy state in code: a `last_chosen`, a momentum, a phase flag on the
controller. It works — until you ask *"why did it choose that?"* or *"run it again and get the same
answer."* Now the answer depends on a hidden counter. The repo names the antipattern **hidden state**:
*"same sheet, different choices"* ([`patterns.md`](https://github.com/ercasta/loopingrules/blob/main/doc/notes/patterns.md) §2).

## What we do

**Everything you condition on is a triple.** The policy holds nothing; the engine may *serve*
deterministic read-only facts (the tick, the journal position, momentum), but they are computed from
the state, not stored in the policy
([`policy_engine.md`](https://github.com/ercasta/loopingrules/blob/main/doc/notes/policy_engine.md) §1.1).
Concretely:

- the **state is `seed + journal`** (D17) — the sheet is the seed plus a replay of every transaction;
- the **context is rebuildable from the log** (D52) — any past decision's inputs are reconstructible;
- so a decision is *Markov by construction*: the entire context **is** the state, and the state is
  data.

## Evidence — the state *is* a log of triples

Run a project to rest (here `two-jobs`, in a copy). The run writes `.lr/history.rdfp`, **one
transaction per tick**:

```
TX .
H time "2026-12-27T10:39:07+00:00" .
H kind "tick" .
H label "grant the machine" .
H bindings "?frame=job:aFrame" .
D <https://example.org/job#aFrame> <https://loopingrules.org/ns#status> <https://loopingrules.org/ns#Pending> .
A <https://example.org/job#aFrame> <https://loopingrules.org/request#answer> "true"^^<http://www.w3.org/2001/XMLSchema#boolean> .
A <https://example.org/job#aFrame> <https://loopingrules.org/ns#status> <https://loopingrules.org/ns#Done> .
A <https://example.org/job#A> <https://example.org/job#holds> <https://example.org/job#Machine> .
TC .
```

Each transaction is a `D`elete/`A`dd set of triples plus a header naming the tick. Nothing about
*"where we were"* lives anywhere else: delete `.lr/` and the project is back at its seed, because the
only durable state is the triples.

## Read the code

| stop | what to check |
|---|---|
| [`engine.py`](https://github.com/ercasta/loopingrules/blob/main/engine/loopingrules/engine.py) `_journaled()` (line ~1072) | Every state change is wrapped so it is **recorded** — there is no un-logged mutation. |
| `engine.py` `record_decision()` (line ~1035) | The decision *and its support* are written as data, so the choice can be re-derived. |
| [`project.py`](https://github.com/ercasta/loopingrules/blob/main/engine/loopingrules/project.py) `read_journal()` (~102), `_restore()` (~235), `sheet_at()` (~208) | The sheet is **seed + replay**; `sheet_at(tx)` rebuilds a past state (D52). |
| `project.py` `snapshot()` (~273), `SNAPSHOT_EVERY` (~34) | The one concession to cost: a snapshot every 100 transactions, replayed from. |

The question to hold: *is there any place the engine keeps a decision input that is not a triple?* The
design's answer is no — and `view` (sheet + knowledge + derived) is the only thing a decision reads.

## Audit

| question | finding |
|---|---|
| **hardcoded** | `SNAPSHOT_EVERY = 100` (a tuning constant); the journal is plain triples, no format conspirator. |
| **actually working** | `test_journal.py`, `test_activity.py`; D52's replay/reconstruct. See [state of the machine](state-of-the-machine.md). |
| **can scale** | Append-only writes; snapshot + replay bound the load cost. The log grows linearly with ticks. |
| **cannot currently** | The log is **verbose** — every tick is a full transaction, so a long run is a large file. It is a known cost of the guarantee, not a bug. |

## References

- **The Markov property** — a state is *sufficient*: the future depends on it, not on the path.
- **Event sourcing** — store the log of changes, rebuild state by replay; the same idea, in
  databases.
- D17 (seed + journal + snapshot), D33 (record changes instead of diffing), D52 (the context is
  rebuildable from the log).

## Next

That is *where* decisions come from. [**F2 · Decisions are scored, not allowed →**](f2-scored-decisions.md)
