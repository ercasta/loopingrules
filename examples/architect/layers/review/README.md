# review — architecture-review questions over the `architect` model

A **question** is a `rev:Review`: a goal in the sheet naming a design and a **lens**.

```turtle
rev:q a rev:Review ; rev:about ar:proj ; rev:lens rev:Enterprise .
# a command: rev:q a rev:Review ; rev:about ar:proj ; rev:lens rev:Prototype ; rev:applies true .
```

A **lens is knowledge — the content of the question.** The review says *"review this design"*;
the lens says *what to care about while doing it*, and the pack's generic operations look
through it. So `rev:Enterprise` is not code, it is a small bundle of facts, and "enterprise
grade" *means* exactly that bundle:

```turtle
rev:Enterprise a rev:Lens ; rev:requires ar:Auth , ar:Observability , ar:Secrets , ar:Audit .
```

| lens predicate | the answer it looks for | premise (a derivation) |
|---|---|---|
| `rev:requires ?cap` | a required capability the design is **missing** | `rev:missing` |
| `rev:drops ?cap` | a carried component a simpler design would **drop** | `rev:excess` |
| `rev:concerns ?kind` | a structural **risk** of that kind | `rev:atRisk` |
| `rev:premise ?form` | the answer form itself, for a kind with no trigger predicate | `rev:overBudget` |

Generic **operations** report or repair whatever a premise finds (`rev:reportMissing`,
`rev:reportExcess`, `rev:reportOverBudget`, `rev:reportRisk`, `rev:trim`). A review only
*reports*; with `rev:applies true` it also acts (the one command, `rev:trim`).

## A risk is a *kind* over a *shape*

A `rev:RiskKind` says two things: how bad it is (`rev:severity`, against the appetites) and
which structural **shape** finds it (`rev:shape`). The shape is a derivation (`rev:noRedundancy`,
`rev:highFanOut`); the kind is knowledge, and `rev:reportRisk` reports whichever kind the lens
named. That split is why "can it survive a zone outage?" is one knowledge line: `rev:ZonalOutage`
is a *new name* for a risk the `rev:noRedundancy` shape already finds.

## The ask rung: a judgement is elicited, not guessed

A risk verdict is not a fact about the design — it is a **judgement** (`grounding.md` §3).
So a risk question whose answer depends on how much risk you accept **asks** instead of
guessing: `rev:askAppetite` posts a `rev:Clarify`; the user states `rev:tolerates`
(`rev:Low | rev:Medium | rev:High`) on the review; then `rev:reportRisk` computes the
verdict and `rev:closeClarify` removes the question. This is the ladder's `specified → ask`,
and the same slot is where a declared load or a tool's measurement (D42) would later be
answered.

## Why this scales

The operations name *forms of answer*, not questions. The sample grew from five questions to
twelve to measure what each next question costs; the full classification is in
[`doc/architecture_pack_questions.md`](../../../doc/architecture_pack_questions.md).

| rung | questions | what is added | new code |
|---|---|---|---|
| **reuse a form** | Q6 PCI-DSS, Q7 GDPR, Q8 MVP, Q9 operability | one `rev:Lens` line | none |
| **a new kind of a known shape** | Q10 zone outage | one `rev:RiskKind` line + one lens line | none |
| **a new shape of a known premise** | Q12 evolution / fan-out | one `lr:Derivation` | one derivation |
| **a new form of answer** | Q11 over budget | one `lr:Derivation` + one report | a derivation and a small op |

| question | lens (knowledge) | premise | operations |
|---|---|---|---|
| Q1 simplify | `rev:Simpler` | `rev:excess` | `reportExcess` |
| Q2 enterprise grade | `rev:Enterprise` | `rev:missing` | `reportMissing` |
| Q3 prototype | `rev:Prototype` | `rev:excess` | `trim` (a command) |
| Q4 fail under load | `rev:Resilience` | `rev:atRisk` (a single point) | `askAppetite` → `reportRisk` |
| Q5 harden security | `rev:Security` | `rev:missing` | `reportMissing` |
| Q6 PCI-DSS | `rev:PciDss` | `rev:missing` | `reportMissing` |
| Q7 GDPR | `rev:Gdpr` | `rev:missing` | `reportMissing` |
| Q8 minimum viable | `rev:Mvp` | `rev:excess` | `reportExcess` |
| Q9 operability | `rev:Operable` | `rev:missing` | `reportMissing` |
| Q10 zone outage | `rev:Durable` | `rev:atRisk` (a single point) | `askAppetite` → `reportRisk` |
| Q11 over budget | `rev:FiscallyFit` | `rev:overBudget` | `reportOverBudget` |
| Q12 hard to evolve | `rev:Evolvable` | `rev:atRisk` (a fan-out) | `askAppetite` → `reportRisk` |

Four of the seven new questions cost **no code** and a fifth costs one knowledge line; the two
that cost code are the two honest boundaries (a new *shape* of a known form; a new *form*).
Nothing in the sample touched the ask, the shapes, or the occasion gating.

Each premise is keyed on the **review**, not the design: a review is an *occasion* (D45),
so it reports only what its own lens names. (Key it on the design and two questions about
one design leak into each other — the N-question 2^N leak; each finding carries
`rev:ofReview` for the same reason.) With no `rev:Review` in the sheet the pack does
nothing, and every finding is written once and never repaired unless an operation says so
(no truth maintenance).

Run the demo: `engine/tests/test_arch_review.py`. To drive it by hand, add a review line
to the project's `sheet.ttl` and run.
