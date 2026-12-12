this architecture is too complex. How can we simplify it?
How can we make this architecture more enterprise grade?
Can you make a simple version for a prototype?
what parts could more easily fail under heavy load?
How can I harden it from a security point of view?

---

# The sample, and what each question costs

The lines above are the five questions the `review` pack started from. This document grows
the sample to test the scaling claim in
[`examples/architect/layers/review/README.md`](../examples/architect/layers/review/README.md):
**a new question is a line of knowledge, not a new rule.**

A question is a `rev:Review` in the sheet naming a `rev:Lens`. The **lens is the content** —
what the review requires, the risks it cares about, what it would drop. The pack's operations
name *forms of answer*, so a question is answered by choosing a lens, not by writing code.
The measured counts live in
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
| **a new kind of a known premise** (Q10) | one `rev:RiskKind` line + one lens line | none |
| **a new shape of a known premise** (Q12) | one `lr:Derivation` | one derivation |
| **a new form of answer** (Q11) | one `lr:Derivation` + one report operation | a derivation and a small op |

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

### Q11 — a new form of answer (a derivation and a small report)

*Are we over budget?* → `rev:FiscallyFit rev:premise rev:overBudget`.

Being over budget is a **comparison**, not a gap, so no existing premise expresses it. The
lens names the form it wants (`rev:premise`); the derivation `rev:overBudget` computes it
from the base's derived `ar:totalCost` (a derivation over a derivation — D38 orders them);
`rev:reportOverBudget` reports it. This is the rung that grows code, and the honest cost of a
genuinely new form.

### Q12 — a new shape of a known premise (a derivation)

*Will it be hard to evolve?* → `rev:Evolvable rev:concerns rev:HighCoupling`.

A large fan-out is a different **shape** from no-redundancy, so it needs its own derivation
(`rev:highFanOut`). But it is still a `rev:RiskKind`, so `reportRisk` and the appetite ask are
reused unchanged: a new shape of risk is one derivation, not a new mechanism.

## What the sample shows

- **Four of the seven new questions cost no code** (Q6–Q9), and a fifth (Q10) costs one
  knowledge line — a new *name* for a risk the machinery already understands.
- The two that cost code are the two honest boundaries: a new **form** of answer (Q11) and a
  new **shape** of a known form (Q12). Both are one derivation; Q11 also adds one small report.
- Nothing in the sample touched the **ask** mechanism, the shapes, or the occasion gating —
  and the five original questions are answered exactly as before.

Candidates for the next rungs (not built): a **parameterized** premise (`rev:obsolete`, a
component below a maturity the lens names — "is anything legacy?"), an **overlap** premise
(two selected components covering one capability — "is anything redundant?"), and a generic
report that reads the form off the lens, collapsing Q11's report into the backbone.
