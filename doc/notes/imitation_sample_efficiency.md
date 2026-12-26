# Why imitation is sample-efficient — the rungs as an amortization argument

> **Design note** — discussion, not a decision.

*Recorded 2026-12-26, after the MVP ladder ([`mvp_code_markers.md`](mvp_code_markers.md) §11–14). Read
with [`policy_engine.md`](policy_engine.md) §1.10 (what HRL teaches) and §1.11 (the joint claim).*

**The observation.** Learning by **imitation** dominates the cheap end of learning — in nature
(social/cultural transmission) and in the machine (pretraining) — while learning from **outcome**
("research") is rarer and dearer. The MVP's rungs give a precise *mechanism* for why, not just the
observation.

**The mechanism.** Rung 4 recovered the marker operand from **two** decisions. Why so few: imitation
converts the hard problem into an easy one.

- **Outcome-based learning must pay** **exploration** (an open, risky search) and **temporal credit**
  (delayed, and it dilutes over the horizon) — the two hardest things in RL (`policy_engine.md` §1.10).
- **Imitation gets both for free:** the **action label** (no exploration); the **timing** (one step, so
  credit is *local* and the context *visible*); and the **not-chosen side** (the recorded support, D50 —
  the contrast).

So imitation is **supervised, one-step, local**; outcome learning is **unsupervised, sequential,
delayed**. That is the whole asymmetry, and rung 4 is its demonstration — not its proof.

**The teacher is a cache.** Imitation borrows a cost already paid: the teacher (or its lineage) *did* the
exploration and the credit assignment; imitation *reads the result*. Teaching and culture are the
**transmission protocol**; imitation is the **read**. (Boyd–Richerson: social learning is favoured
exactly when individual learning is costly.) "Outcome learning is rare" means it is *expensive* — so
wherever a cheaper channel exists, selection prefers it.

**The boundary — the falsifiable part.** Imitation works **iff the teacher's context / reason is
re-derivable** (rung 4 recovered the operand *because* it is a function of the visible state). Its
failure is the **`P_hidden` control**: a choice *not* derivable from the visible context →
unrecoverable → either blind copying (over-imitation) or fall back to outcome learning.

**Know-how vs know-why.** Imitation carries the **act**; outcome learning builds the **why**; the
**miner** (rung 4) is the bridge — it turns *few* demonstrations into a **rule**, i.e. *abstraction*,
which is plausibly the seed of **language** (a word or rule = a compressed "why", transmitted cheaply —
Tomasello's ratchet). Three modes: **outcome** (build the why — expensive), **imitation** (copy the act
— cheap), **abstraction** (compress the act into a why — cheap *and* generalizing).

**Corrections, kept honest.**

- "Most learning is imitation" is too strong. *Social/cultural* transmission is imitation-heavy, but
  *individual* learning — conditioning, trial-and-error, insight — is common too, just slower. Two
  channels; imitation is the cheap one, favoured when the other is dear.
- Imitation is itself a *product* of outcome-based learning (evolution) — layered on it, not opposed.
- The rungs **explain** the mechanism and **predict** the boundary; they do not **prove** nature's
  asymmetry — that step is an argument by structural analogy.
- Imitation is cheap but **narrow**: you get the policy, not the model, so it *mismatches* when the
  context shifts. Sample efficiency is not the only axis.

**The echo.** Pretraining (imitation of text) is sample-efficient and broad but goal-blind; RL (outcome)
is rare, expensive and narrow. And the system bets the same way **by design**: the operations are
**authored** (the cost already paid) and the board is **visible** (the context is triples →
*re-derivable*), so the learner can *imitate* (rung 4) — and outcome learning (dream, judges) is reserved
for the rare residual.
