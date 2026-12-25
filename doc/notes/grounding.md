# Grounding: where reasoning bottoms out, and what to share

> **Design note** — discussion, not a decision.

*Design discussion, not a decision (2026-12-06). Nothing here is built. Read with D49–D52 and
[`agent_net.md`](agent_net.md) §6–§8 and §11.2; the running example is
[`examples/train-trip`](../../examples/train-trip) (`train_planner.md`). The moves it relies on are
named in [`patterns.md`](patterns.md).*

The learning story (D49) imitates a person's choices from traces. Two questions decide whether
that can work, and they turn out to be the same question: **what does it mean to skip a
reasoning step, and where is the system allowed to stop deriving?** This note records how far we
got.

## 1. Do humans skip reasoning steps?

A person using the sheet does not walk the model's intended procedure. They decide in one leap —
*book the 8:10*. That leap can be three different things, and they need different answers:

| The skip | Test | It is not | The response |
|---|---|---|---|
| **Compressed but complete** | everything they conditioned on is a triple in the state | a missing *label* | nothing: imitation is granularity-agnostic (§2) |
| **Hidden state** | they used a fact never written — a commitment, a phase, a preference | recoverable by more traces | **elicit** it (an ask; §4) |
| **Missing structure** | a coarse action or a direct edit the model can't express | a *policy* gap | **author** it (promote the edit into an operation) |

The first row matters most. **Imitation is agnostic to granularity.** §6's Markov discipline —
condition only on the current state, and keep everything you condition on a triple — makes
`(context, choice)` a valid record whether the human took one step or ten. Skipping intermediate
*states* is free; skipping intermediate *facts* is not.

**Classify, don't compare.** This is exactly D50's discard classification: a choice in the
support ranked below #1 is a **ranking label**; a choice outside the support is a **coverage or
manual-only gap**, *not* a label; a direct edit is a **modelling signal**. The activity log
already records enough to tell them apart (D51/D52).

Consequences for how we collect data:

- **Prefer stepping (DAgger) to "teach every step."** D50's gate — the net proposes, the human
  approves or *acts* — gives labels at the policy's own states without forcing a decomposition.
  A "teach mode" that asks the user to perform each step makes them act like a decomposer; you
  then learn the *teaching* policy, not theirs. If such sessions are run, record the **mode** and
  treat the result as a prior, not ground truth (the discipline §9 already applies to
  uncertainty-only, paired with a random floor).
- **Promote recurring direct edits into operations.** A skip that repeats is an operation the
  model is missing; that turns "the learner is confused" into "the model can't say this yet."

## 2. A skip hides the chain — and the chain is the point

Accepting case 1 as a label still throws something away. Take *"avoid a train that risks being
late, because of the appointment"*. That is three links:

1. **the reason** — `train:reason pur:Appointment`, a resource from *another domain*;
2. **the preference it implies** — "a delay matters" → `riskAversion high`, a *judgement*;
3. **the choice** — downweight trains with poor `onTime` reliability.

Imitation over `(context, choice)` learns only the shadow of 1–3 on link 3. Even when the reason
*is* a triple, `reason → choice` directly is the **M×N** problem: the chooser must see every
(context feature, choice feature) pairing, and what it learns is entangled and unexplained.

What the chain buys, and the flat mapping does not:

- **the why** — you can read the reason off, so the decision is inspectable;
- **generalization across contexts** — the same appointment in a different trip is not a fresh
  corner if the shared middle is exposed;
- **generalization across domains** — `pur:Appointment` is not a train concept; only the
  *answerer* reuses it;
- **statistics** — no spurious context-keyed correlate (a cheap train that happens to be early
  in these samples) that fails to transfer.

The design's fix is already written down (§6, *Eliciting the why*): make the reason a triple,
and **elicit the preference as an ask** — the net proposes a subgoal, the answerer writes
`riskAversion`, and the chooser keys on *that*. That is the **M+N** split: `reason → preference`
is the **answerer** (shared, cross-domain, trained on the ask/answer records), and
`preference + candidates → choice` is the **chooser**.

Note the detail *"risks to be late"*: it is a **risk judgement** (reliability), not deterministic
lateness. So the chooser needs the **interaction** `riskAversion × reliability`, which means the
hypothesis language must reach the elicited triple — not just the raw candidate fields (§11.2).
In the synthetic benchmark `train:onTime` was a distractor; in the real scenario it is the signal,
*conditioned on* the elicited preference.

## 3. Where the chain bottoms out (Feynman, read as a rule about premises)

Split the chain at its seam:

- **Descriptive links** — late → misses the appointment → someone is left waiting → they get
  angry. These are *derivable*: causality, other agents' expectations, a social norm.
- **One evaluative link** — "and that is bad." This is **not** derivable. It is where reasoning
  stops and a **terminal value** begins (the is–ought seam).

So *reason from first principles* is best read as **epistemic, not ontological**: the demand is
*don't accept an unexplained premise*, not *descend to the smallest parts*. "Late is bad" is an
unexplained premise (too high). "The traveller is a quark field" explains nothing relevant (too
low). The right move is the derivation that reaches a **projectible kind** — and then either the
derivation continues (mechanical) or it stops at a value the user holds.

And the primitive should be as *general* as possible, so it is shared: *"making someone I care
about angry is bad"* is a better atom than *"being late is bad"*, because it recurs across
trains, meetings, deadlines. Pushing down also **changes what the system conditions on** — once
the floor is "the other person's expectation," the feature stops being `lateness` and becomes
*who is waiting and how binding the commitment is*. Decomposition is not just explanation; it
improves the features.

**A skip is a compiled macro.** First-principles reasoning is the un-compiled form (composable,
explainable, slow); a skip is a function call (fast, opaque, non-portable). It is *fine* iff the
macro is **defined somewhere** — a derivation, an operation, a shared value — and *wrong* iff it
is an **undefined gap**, which is precisely what the compressed trace hides.

## 4. Over-lowering is the other failure (Fodor)

Lowering is not free, and "as low as possible" is the wrong target. Two Fodorian prongs:

- **Multiple realizability / autonomous levels.** A social kind — *"a commitment you don't want
  to break"* — is realized by heterogeneous lower-level mechanisms. Push it down and you do not
  reach something more fundamental; you reach a **gerrymandered disjunction** that supports none
  of the generalizations the higher-level kind did. The right level is wherever the
  generalization **projects**, and that can be *higher*, not lower.
- **Atomic concepts.** Not everything decomposes: *kill* is not *cause to die*. Some kinds have
  no definition; they are the correct stopping points not because they are terminal in some
  cosmic sense, but because lowering them is simply **false**.

This bounds the learner, and it is the same bound as §11.2's expressiveness: **if the relevant
kind is not in the primitive vocabulary, no data recovers it** — Fodor's poverty-of-stimulus.
Which puts a ceiling on the DreamCoder story (§8): anti-unification can build macros only from
primitives **already in the language**. The system can **discover compilations; it cannot invent
a new atom.** So the division is:

- the system **learns and plans over given kinds** — weightings, selections, compositions;
- the **atoms** — genuinely new concepts, atomic values — are **authored or elicited**.

The answerer is exactly where those atoms live: *appointment → a delay matters* may simply be an
atomic association, and expecting to derive it is the over-lowering mistake.

## 5. Foundational packs: share the language, not the values

The natural consequence is a set of **foundational packs** for shared concepts — a partial,
pragmatic LOT. Split "fundamental" in two, because shipping the wrong half is the classic
failure.

- **The shared *vocabulary*.** A small, stable base of primitive kinds and relations the system
  composes with: event, agent, commitment/expectation, time, quantity/money, part-whole, and a
  **preference/value seam**. Structural and tiny — a schema, not an encyclopedia. This is the
  Fodorian move done right: the atoms the learner cannot invent get authored.
- **The *value content*.** *"Not upsetting someone I care about matters"* is a terminal value,
  and it is personal and contested. Shipping that as a shared pack is a category error — it is
  what D49 already calls personal (a learned rescorer imitates one user; sharing it shares a
  *prior*). Share the vocabulary for values; never the weights as ground truth.

The middle that makes it work is **defaults-as-priors**: ship *default* mappings (appointment → a
delay matters; holiday → fewer changes) as an authored prior, let the user confirm or override
(the ask), and **learn the deviation** (the answerer). That is D49's *sharing a rescorer shares a
prior* applied to values, and it is what `examples/travel-reasons` gestures at. It also disposes
of the atom problem: *appointment → risk* is authored, but *this user's* risk weight is elicited
and learned.

The discipline that keeps this from becoming CYC:

- **Extract, don't invent.** Promote a concept to a foundational pack only once **two or more
  domains** need it — the stance already set for app packs. An upper ontology designed up front
  is either vacuous (so abstract it constrains nothing) or wrong (it commits to a worldview).
- **Two tiers, two rules.** Shared tier: vocabulary + *mechanical* derivations (time arithmetic,
  money, commitments, waiting). Personal tier: values and the mappings that carry weight.
- **Version it hard.** A foundational pack is a dependency of everything, and D49 pins learned
  weights to the model version — so bumping it invalidates trained rescorers. Keep it small and
  stable; make *adding an atom* cheap and additive.
- **Watch the coupling.** A universal pack is a monoculture and a single point of failure. Minimal
  and pinnable. Packs *can* extend packs (D28, built — the D19 restriction was superseded): a
  foundational pack others build on is ordinary layering, not an obstacle. What remains is **version
  constraints on `lr:extends`** (still title-only, so a bump cannot be pinned) and installing or
  disabling a layer without deleting its folder; a small library-pack catalog would help.
- **A starter set, deliberately small:** `core` (agent / event / commitment / time / quantity /
  value-seam), `time`, `money`, `reasons` (exists), and an overridable `norms` (punctuality,
  waiting). Each proven by two apps before it ships.

**Yes to foundational packs, no to a foundational worldview.** The atoms and the vocabulary are
shared; the values are elicited. It is the same seam as §3 again.

## 6. What this means for the next experiment

- Run the human session of §12 **natural** — no forced decomposition — and instrument the three
  skip classes (§1).
- Let the **ask** fire and **record the ask/answer too**, so the dataset carries both
  `(reason, preference)` and `(context, choice)`; falsify **both** stages, not only the flat
  chooser.
- Keep the **reason** in the context and the **preference** as the hinge; do not let the chooser
  read the reason directly, or the chain is buried one level up and the cross-domain reuse is
  lost.
- The feature vocabulary must reach the **elicited** preference and form the **interaction**
  with the candidate's reliability (§11.2).

## 7. Open questions

1. **The primitive level.** §3's criterion (shared / cheap to elicit / stable / projectible) is an
   engineering *criterion*, not an algorithm. Choosing the foundational vocabulary is a judgement;
   who makes it, and how is it versioned?
2. **When to ask.** Eliciting every reason is itself a bias and an interruption; §6 already calls
   *when to ask* active feature acquisition. The flat imitation needs no asks at all.
3. **Imitate vs optimize.** Over-expansion helps reach a goal well but can move away from what the
   user actually does; the shortcut *is* the ground truth for imitation. The design splits these
   (values imitated, chains planned) — but the boundary is unproven.
4. **New atoms from data.** Anti-unification discovers *composition* (§11.2). Is there any path
   from traces to a genuinely new primitive, or must every new atom arrive by authoring or asking?
   §4 says the latter; that is a strong claim to hold ourselves to.