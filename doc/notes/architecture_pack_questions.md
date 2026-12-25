# The review pack's question sample

> **Data** — the questions the review pack answers; not a design note.

this architecture is too complex. How can we simplify it?
How can we make this architecture more enterprise grade?
Can you make a simple version for a prototype?
what parts could more easily fail under heavy load?
How can I harden it from a security point of view?

---

# The sample, and what each question costs

The lines above are the five questions the `review` pack started from. This document grows
the sample to test the scaling claim in
[`examples/architect/layers/review/README.md`](../../examples/architect/layers/review/README.md):
**a new question is a line of knowledge, not a new rule.**

A question is a `rev:Review` in the sheet naming a `rev:Lens`. The **lens is the content** —
what the review requires, the risks it cares about, what it would drop. A derivation emits a
`rev:Premise` **observation** (`?p a rev:Premise ; rev:form … ; rev:target … ; rev:text …`),
matched by *shape* rather than by predicate, and one operation per **reaction** (report / judge
/ act) consumes it. So a question is answered by choosing a lens, and a *form* is a derivation
plus a `rev:reaction` line — not an operation. The measured counts live in
`engine/tests/test_arch_review.py::test_twelve_questions_share_one_backbone`.

## The original five — all reuse

| # | question | lens | premise (form of answer) |
|---|---|---|---|
| Q1 | this architecture is too complex. How can we simplify it? | `rev:Simpler` | `rev:excess` → report |
| Q2 | How can we make this architecture more enterprise grade? | `rev:Enterprise` | `rev:missing` → report |
| Q3 | Can you make a simple version for a prototype? | `rev:Prototype` | `rev:excess` → trim (a command) |
| Q4 | what parts could more easily fail under heavy load? | `rev:Resilience` | `rev:atRisk` → ask, then report |
| Q5 | How can I harden it from a security point of view? | `rev:Security` | `rev:missing` → report |

All five fit the three forms that existed from the start. That proved **reuse**. It did not
prove the **ladder** — that the next rungs cost what the design says they cost. So we climb it.

## The ladder

| rung | what is added | new code |
|---|---|---|
| **reuse a form** (Q6–Q9) | one `rev:Lens` line | none |
| **a new kind of a known shape** (Q10) | one `rev:RiskKind` line + one lens line | none |
| **a new shape of a known form** (Q12) | one `lr:Derivation` | one derivation |
| **a new form of answer** (Q11) | one derivation + one `rev:reaction` line | one derivation |

### Q6–Q9 — reuse a form (a line of knowledge each)

| # | question | lens | premise |
|---|---|---|---|
| Q6 | Is it PCI-DSS compliant? | `rev:PciDss` (`rev:requires`) | `rev:missing` |
| Q7 | Is it GDPR-ready? | `rev:Gdpr` (`rev:requires`) | `rev:missing` |
| Q8 | What is the minimum viable stack? | `rev:Mvp` (`rev:drops`) | `rev:excess` |
| Q9 | Is it operationally observable enough? | `rev:Operable` (`rev:requires`) | `rev:missing` |

Each is one line in `layers/review/knowledge.ttl`. No operation, derivation or shape changes.

### Q10 — a new kind of a known shape (a line of knowledge)

*Can it survive a zone outage?* → `rev:Durable rev:concerns rev:ZonalOutage`.

A `rev:RiskKind` says two things: how severe it is (`rev:severity`, against the appetites)
and which structural **shape** finds it (`rev:shape`). `rev:ZonalOutage` has the *same shape*
as `rev:SinglePoint` (`rev:noRedundancy`), so the derivation already finds it and
`reportRisk` + the elicited appetite reuse unchanged. One kind line, one lens line.

### Q11 — a new form of answer (a derivation and a knowledge line)

*Are we over budget?* → `rev:FiscallyFit rev:premise rev:overBudget`.

Being over budget is a **comparison**, not a gap, so no existing form expresses it. The lens
names the form it wants (`rev:premise`); the derivation `rev:deriveOverBudget` emits the
observation from the base's derived `ar:totalCost` (a derivation over a derivation — D38 orders
them); and `rev:overBudget rev:reaction rev:report` in knowledge hands it to the *same* generic
`rev:report` as every other form. This is the rung that grows code — one derivation — and the
honest cost of a genuinely new form. It adds **no operation**: that is what the observation
shape bought — the earlier per-form report operations collapsed into one `rev:report`.

### Q12 — a new shape of a known form (a derivation)

*Will it be hard to evolve?* → `rev:Evolvable rev:concerns rev:HighCoupling`.

A large fan-out is a different **shape** from no-redundancy, so it needs its own derivation
(`rev:highFanOut`). But it is still a `rev:RiskKind`, so `rev:reportRisk` and the appetite ask
are reused unchanged: a new shape of risk is one derivation, not a new mechanism.

## What the sample shows

- **Four of the seven new questions cost no code** (Q6–Q9), and a fifth (Q10) costs one
  knowledge line — a new *name* for a risk the machinery already understands.
- The two that cost code are the two honest boundaries: a new **form** (Q11) and a new
  **shape** of a known form (Q12). Both are one derivation — and Q11 adds one knowledge line,
  **no operation**, because the observation shape made the report generic.
- Nothing in the sample touched the **ask** mechanism, the shapes, or the occasion gating —
  and the five original questions are answered exactly as before.

Candidates for the next rungs (not built): a **parameterized** form (`rev:obsolete`, a
component below a maturity the lens names — "is anything legacy?"), an **overlap** form (two
selected components covering one capability — "is anything redundant?"), and — as an
*acquisition*, not a view — a **measured** premise (a tool's load figure, D42), which would be
a pull writing the same `rev:Premise` shape (D54).
