# Intent as data: wants, a base scorer, and a net over wants

> **Design note** — discussion, not a decision.

*Design, not a decision (2026-12-09). Written after the `two-jobs` probe
([`examples/two-jobs`](../../examples/two-jobs)) made concrete that the engine "has no notion of
intention". Read it with [`agent_net.md`](agent_net.md) (rescorers, the net, learning),
[`patterns.md`](patterns.md) §2/§5, [`orchestration.md`](orchestration.md) §5, and
[`grounding.md`](grounding.md) §5.*

## 1. The problem

The engine picks the highest-scored candidate, but **intent** — *why* one operation should run now
— is spread across many controllers, each a SPARQL query that computes a score. The score is the
only observable; the intent is implicit in the query body. Two consequences showed up in the probe:

- In `two-jobs`, the naive driver scores every operation that serves *any* pending frame the same,
  so which of two intentions wins is a tie-break, not a decision; and a "priority" is expressible
  only on the *served* operation, never on the *requester*.
- An operation's own triples are **definitions**, invisible to controllers (`engine.view` = sheet +
  knowledge; `?op lr:defaultScore ?s` returns nothing). So anything intent-related must be **state**.

## 2. The proposal: intent is data

Instead of a controller *encoding* intent, make **wanting** explicit in the sheet:

```turtle
?want a lp:Want ;
  lp:operation ?op ;      # what we want done
  lp:about     ?thing ;   # of what
  lp:weight    ?w ;       # how much
  lp:because   ?reason ;  # why — a resource from another domain (agent_net §6)
  lp:source    ?pack .    # which scorer/pack wants it (a leaf of the net, §6)
```

- **Rules** (ordinary operations, on occasions, D45) write and adjust wants.
- **One fixed scorer** composes them: `score(op) = floor + compose(wants)`.

Two strategies, to compare:

- **A — intent in controllers** (today): N bespoke queries, each emitting a score.
- **B — intent as data** (this note): wants + rules + one scorer.

## 3. Why B fits learning

The learner ([`learn_recovery`](../../engine/benchmarks/learn_recovery.py), [`agent_net.md`](agent_net.md)
§7) already assumes the good case — *named SPARQL features + a linear score* — and has to build the
feature vector by hand and emit controllers.

- Under **A**, the learnable object is a query; the features are implicit, and only the number is
  observable — the learner must reverse-engineer the features *and* the combination.
- Under **B**, the learnable object **is** named features with weights. The combination is fixed, so
  learning reduces to *predicting the weight of each named want* — a regression over legible
  features. `lp:because` is the **reason as a label** (§6's reason → preference → choice); wants are
  the *preference* intermediate, so the two learners (answerer, chooser) separate, each with its own
  data. And the emitted artifact is a **weight function over named wants** — small and pinnable.
- It matches [`slm.md`](slm.md) §3 (acquire, then consolidate): author rules + wants now, learn the
  *weights* next, learn the *rules* after.

## 4. Why B fits redistributable packages

A pack becomes a **vocabulary of want-kinds + rules**; the **weights** stay personal. That is exactly
[`grounding.md`](grounding.md) §5 — **share the language, not the values**:

- Two packs' wants sum *legibly*; the combination is shared, the intent is local.
- A **learned** artifact (a weight function over named wants) pins to the **want vocabulary** — a
  meaningful interface — where D49's weight-pinning attaches cleanly, instead of to arbitrary state a
  query happens to read.
- Wants are pure triples (D9), safe to share.

| | A — intent in controllers | B — intent as data |
|---|---|---|
| learnable object | a SPARQL score function (features implicit) | named wants + weights (features explicit) |
| learner's fit | reverse-engineer features + combination | fit weights over named features (the linear model) |
| the "why" | opaque (a number) | `lp:because` is a label/link |
| sharing | share query text; extend by adding controllers | share want-kinds + rules; weights stay personal |
| pinning a learned policy (D49) | fragile (arbitrary state reads) | meaningful (the want vocabulary is the interface) |
| language vs values (grounding §5) | mixed | separated |

## 5. The base — which cannot be eliminated

Want-writing rules are operations too, so *something* must run *them*; the regress terminates at a
**reflex layer**, and it must stay **domain-blind**:

1. **Eligibility** — occasion (D45) + guard (D4). The engine's, unchanged.
2. **A floor** — every *eligible* operation with no want scores a declared floor, so the policy
   rules **and** the vocabulary's steps still run. One controller, no domain terms.
3. **The scorer** — the fixed composition (§6).

`score(op) = floor + compose(wants)`.

Two things the base owns, named and not hidden:

- **Who may write a want.** If any pack may, that *is* the negotiation (Phase 2); otherwise it is a
  governance decision — a trust question (D37).
- **The floor's calibration.** High enough that policy rules are not starved, low enough that wants
  discriminate. That is a **norm** (`grounding.md` §5, defaults-as-priors), and it should be
  overridable.

**The test of "solved nothing":** keep the base free of domain terms. If re-expressing `pendingFirst`
forces a domain word into the base controller, the problem has been *relocated*, not factored.

## 6. A net over wants

A flat sum would be N intents in one pot, anything dominating anything. The want graph carries the
net instead (the engine keeps its one selection, D49; the net is upstream):

- **Sources** (`lp:source`): each pack's wants are its own; the scorer sums *per source*, then mixes
  by a per-source weight — D36's "mix by weight", generalized to a net of leaves.
- **Gates** (`lp:gate`): a gated want is ignored while its gate is closed; a gated source's raw
  output never reaches selection (D36's gates, as data).
- **Derived wants** (`lp:derivedFrom`): a rule reads wants and writes a want — a *second level* of
  scoring, run **before** selection. This is staged refinement over ticks, and it is where Phase 2's
  conflict resolution and the loop-breaker ([`orchestration.md`](orchestration.md) §5) live.

The combination must stay **small and principled** — per-source weighted sum + gating by presence;
everything expressive stays in *rules*. If the want graph can express any combination, we have
rebuilt A inside data — a scoring DSL, which [`patterns.md`](patterns.md) §2 warns against. And
[`agent_net.md`](agent_net.md) §4 still holds: prune by ordering; the net must be able to rank any
candidate first.

## 7. Open questions

1. The want vocabulary: names, `lp:` vs `lr:`, and the `about`/candidate-level form (D34's two levels).
2. The composition: per-source weighted sum + gate, or a small closed set (max? damping?).
3. Governance: who may write a want (trust), and the floor's default (a norm).
4. Wants vs **vetoes** ([`agent_net.md`](agent_net.md) §5): a filter *drops* a candidate (the base's
   veto tier); a want only *orders*.
5. Staging: which conflicts are resolved by **derived wants**, and which by the **memory**.
6. Does B need a *proposer* change, or only a scorer + rules? (Probably the latter.)

## 8. First slice

Define `lp:Want` + one structured scorer (per-source weighted sum + a floor) + the floor controller;
re-express **`req:pendingFirst`** as a rule that writes a want per pending frame; keep the *choices*
unchanged as the test, and assert **no domain term enters the base**. Then a derived-want rule (two
jobs, one machine) for the staging path.

## 9. Controllability by a prompt

Which strategy is steerable by a **user prompt** — SPOs that push the computation one way rather than
another (the runtime-input target of [`slm.md`](slm.md) §2)? **B — and for the same reason it fits
learning: a prompt's job is to set an *input*, and only B exposes inputs as named slots.**

A prompt becomes a **want**:

```turtle
_:w a lp:Want ; lp:operation ?op ; lp:about ?thing ; lp:weight ?w ; lp:because ?reason .
```

the fixed scorer reads it, the choice steers — nothing is edited, nothing is unlocked.

> **A is controllable by an *author*; B is controllable by a *prompt*.**

Under A the only lever is to edit a controller, and a controller is `lr:query` — a *string of SPARQL*,
not a slot; editing it is a **model edit** (the editor and a trusted change, D37), not a runtime post.
The one way A *can* take a prompt is a bespoke **state knob** a controller already reads —
`examples/big-folders`' `ex:settings ex:batchThreshold` is exactly that — but it is one knob per
controller, only where the author remembered to build it. Under B **every want is a knob**, by
construction.

What follows, and why it matters for a prompt: it is **runtime-safe** (data, not code —
[`patterns.md`](patterns.md) §4; settable by a paste or an `lr:in` message, D25, with no unlock, D9);
**additive** (prompts stack, because wants sum — *never amend*, [`patterns.md`](patterns.md) §5,
where two controller edits can overwrite each other); **legible and undoable** (a triple to read and
delete, and `lp:because` explains it); **captured as a label** (the prompt *is* the ask/answer record,
D49/D50 — a want weight is supervised data, where an A-controller edit leaves no learnable artifact);
and it **steers through the shared vocabulary** (`lp:because pur:Appointment` → a rule maps reason →
weight, the M+N bridge, [`agent_net.md`](agent_net.md) §6), so the user's words enter through a shared
taxonomy, not free text.

The condition is the same line as §6: the want vocabulary must stay **small and slot-like** and the
combination **fixed**, or the prompt's target is not a constrained, checkable slot —
[`slm.md`](slm.md) §2's "constrained slot-filling". So this note also answers a question `slm.md` §2
leaves open: **the runtime-input (NL → SPO) target should be `lp:Want`.**

*(A prompt need not *assert* a want — it can **ask**; under B the answer is a want too, so assert and
ask land in one place.)*
