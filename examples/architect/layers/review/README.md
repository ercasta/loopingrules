# review — architecture-review questions over the `architect` model

A **question** is a `rev:Review`: a goal in the sheet naming a design and a **lens**.

```turtle
rev:q a rev:Review ; rev:about ar:proj ; rev:lens rev:Enterprise .
# a command: rev:q a rev:Review ; rev:about ar:proj ; rev:lens rev:Prototype ; rev:applies true .
```

A **lens is knowledge — the content of the question.** The review says *"review this design"*;
the lens says *what to care about while doing it*. So `rev:Enterprise` is not code, it is a
small bundle of facts, and "enterprise grade" *means* exactly that bundle:

```turtle
rev:Enterprise a rev:Lens ; rev:requires ar:Auth , ar:Observability , ar:Secrets , ar:Audit .
```

A **form** is knowledge too: what *shape* of answer a lens looks for. One line each:

| lens predicate | the answer it looks for | form |
|---|---|---|
| `rev:requires ?cap` | a required capability the design is **missing** | `rev:missing` |
| `rev:drops ?cap` | a carried component a simpler design would **drop** | `rev:excess` |
| `rev:concerns ?kind` | a structural **risk** of that kind | `rev:atRisk` |
| `rev:premise ?form` | the form itself, for a kind with no trigger predicate | `rev:overBudget` |

## Observe, then react: a typed observation

A derivation emits **an observation**, not a finding — a typed node the readers match by
*shape*, never by predicate:

```turtle
?p a rev:Premise ; rev:ofReview ?r ; rev:form ?form ; rev:target ?x ; rev:text ?text .
```

The form says how the observation is **reacted to** (`rev:reaction`), so the readers name no
form and no question; the reaction set is fixed while the forms grow:

| reaction | operation | what it does |
|---|---|---|
| `rev:report` | `rev:report` | files the observation as a `lr:Finding` (a problem) |
| `rev:say` | `rev:say` | states it as a message (`lr:Say`) — a positive answer, not a problem |
| `rev:judge` | `rev:reportRisk` | files it only beyond the review's elicited appetite |
| `rev:act` | `rev:trim` | applies it (a command, `rev:applies true`) |
| — | `rev:askAppetite` / `rev:closeClarify` | the ask for a judged form |

A **yes/no** question answers *either way*: the outcome picks the form, so "is it within
budget?" files a finding when over budget (`rev:overBudget`) and **says so** when within
(`rev:withinBudget` → `rev:say`), instead of going silent.

Because the anchor is `a rev:Premise` (a *constant* read key), no reader ever writes `?p ?o`,
so **no read set is `ALL`** — the pack is incrementally cheap (D33) even as forms are added
([`derivations.md`../../../../doc/notes/derivations.md), D54). And because the reader sees only
the shape, an observation can move from a *view* to a *pull* (a tool, a person) with no reader
change — the "declared → sensed" swap.

## A risk is a *kind* over a *shape*

A `rev:RiskKind` says how bad it is (`rev:severity`, against the appetites) and which structural
**shape** finds it (`rev:shape`). The shape is a derivation (`rev:noRedundancy`, `rev:highFanOut`);
the kind is knowledge, and `rev:reportRisk` reports whichever kind the lens named. That split is
why "can it survive a zone outage?" is one knowledge line: `rev:ZonalOutage` is a *new name* for
a risk the `rev:noRedundancy` shape already finds.

## The ask rung: a judgement is elicited, not guessed

A risk verdict is not a fact about the design — it is a **judgement** (`grounding.md` §3). So a
risk question whose answer depends on how much risk you accept **asks** instead of guessing:
`rev:askAppetite` posts a `rev:Clarify`; the user states `rev:tolerates`
(`rev:Low | rev:Medium | rev:High`) on the review; then `rev:reportRisk` files the verdict and
`rev:closeClarify` removes the question. This is the ladder's `specified → ask`, and the same
slot is where a declared load or a tool's measurement (D42) would later be answered.

## Why this scales

The operations name *reactions*, not questions. The sample grew from five questions to twelve to
measure what each next question costs; the classification is in
[`architecture_pack_questions.md`../../../../doc/notes/architecture_pack_questions.md).

| rung | questions | what is added | new code |
|---|---|---|---|
| **reuse a form** | Q6 PCI-DSS, Q7 GDPR, Q8 MVP, Q9 operability | one `rev:Lens` line | none |
| **a new kind of a known shape** | Q10 zone outage | one `rev:RiskKind` line + one lens line | none |
| **a new shape of a known form** | Q12 evolution / fan-out | one derivation | one derivation |
| **a new form of answer** | Q11 over budget | one derivation + one `rev:reaction` line | one derivation |

| question | lens (knowledge) | form | reaction |
|---|---|---|---|
| Q1 simplify | `rev:Simpler` | `rev:excess` | report |
| Q2 enterprise grade | `rev:Enterprise` | `rev:missing` | report |
| Q3 prototype | `rev:Prototype` | `rev:excess` | report + act (a command) |
| Q4 fail under load | `rev:Resilience` | `rev:atRisk` (a single point) | judge (the ask) |
| Q5 harden security | `rev:Security` | `rev:missing` | report |
| Q6 PCI-DSS | `rev:PciDss` | `rev:missing` | report |
| Q7 GDPR | `rev:Gdpr` | `rev:missing` | report |
| Q8 minimum viable | `rev:Mvp` | `rev:excess` | report |
| Q9 operability | `rev:Operable` | `rev:missing` | report |
| Q10 zone outage | `rev:Durable` | `rev:atRisk` (a single point) | judge (the ask) |
| Q11 over budget | `rev:FiscallyFit` | `rev:overBudget` | report |
| Q12 hard to evolve | `rev:Evolvable` | `rev:atRisk` (a fan-out) | judge (the ask) |

Four of the seven new questions cost **no code**, a fifth costs one knowledge line, and the two
that cost code are the honest boundaries (a new *shape*; a new *form*) — each one derivation, and
**not one operation**. What the observation shape changed: the four "report" forms share a
*single* `rev:report`, so a new report form is a derivation plus a `rev:reaction` line.

Each observation is keyed on the **review**, not the design: a review is an *occasion* (D45), so
it sees only what its own lens names. (Key it on the design and two questions about one design
leak into each other — the N-question 2^N leak.) With no `rev:Review` in the sheet the pack does
nothing, and every finding is written once and never repaired unless an operation says so (no
truth maintenance).

Run the demo: `engine/tests/test_arch_review.py`. To drive it by hand, add a review line to the
project's `sheet.ttl` and run.
