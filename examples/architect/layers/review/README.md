# review — architecture-review questions over the `architect` model

A **question** is a `rev:Review`: a goal in the sheet naming a design and a **lens**.

```turtle
rev:q a rev:Review ; rev:about ar:proj ; rev:lens rev:Enterprise .
# a command: rev:q a rev:Review ; rev:about ar:proj ; rev:lens rev:Prototype ; rev:applies true .
```

A **lens** is knowledge — what the review cares about:

| predicate | meaning | example |
|---|---|---|
| `rev:requires` | a capability the design must provide | `rev:Enterprise rev:requires ar:Secrets` |
| `rev:concerns` | a structural risk kind to check | `rev:Resilience rev:concerns rev:SinglePoint` |
| `rev:drops` | what a simpler design would not carry | `rev:Prototype rev:drops ar:Messaging` |

Three **derivations** turn the review and its lens into premises (`rev:missing`,
`rev:excess`, `rev:atRisk`); generic **operations** report or repair them
(`rev:reportMissing`, `rev:reportRisk`, `rev:reportExcess`, `rev:trim`). A review only
*reports*; with `rev:applies true` it also acts (the one command).

## The ask rung: a judgement is elicited, not guessed

A risk verdict is not a fact about the design — it is a **judgement** (`grounding.md` §3).
So a risk question whose answer depends on how much risk you accept **asks** instead of
guessing: `rev:askAppetite` posts a `rev:Clarify`; the user states `rev:tolerates`
(`rev:Low | rev:Medium | rev:High`) on the review; then `rev:reportRisk` computes the
verdict and `rev:closeClarify` removes the question. This is the ladder's
`specified → ask`, and the same slot is where a declared load or a tool's measurement
(D42) would later be answered.

## Why this scales

The operations name *forms of answer*, not questions. A new question that reuses a form
is **one line** of knowledge (a lens). A genuinely new *kind* of premise costs **one
derivation**; the reporting, repair and ask backbone does not grow.

| question | lens (knowledge) | premise | operations |
|---|---|---|---|
| Q2 enterprise grade | `rev:Enterprise` | `rev:missing` | `reportMissing` |
| Q5 harden security | `rev:Security` | `rev:missing` | `reportMissing` |
| Q4 fail under load | `rev:Resilience` | `rev:atRisk` | `askAppetite` → `reportRisk` (elicited verdict) |
| Q1 simplify | `rev:Simpler` | `rev:excess` | `reportExcess` |
| Q3 prototype | `rev:Prototype` | `rev:excess` | `trim` (a command) |

Each premise is keyed on the **review**, not the design: a review is an *occasion* (D45),
so it reports only what its own lens names. (Key it on the design and two questions about
one design leak into each other — the N-question 2^N leak; each finding carries
`rev:ofReview` for the same reason.) With no `rev:Review` in the sheet the pack does
nothing, and every finding is written once and never repaired unless an operation says so
(no truth maintenance).

Run the demo: `engine/tests/test_arch_review.py`. To drive it by hand, add a review line
to the project's `sheet.ttl` and run.
