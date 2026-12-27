# LoopingRules — how it works, and why

**A machine that decides from declared data — and can say why.**

This is the *guided tour*. It explains **how the machine works** and **why it is shaped the way it
is** — the forces it tames, and where the naive fix fails — and it doubles as a **review**: what is
hardcoded, what actually works, what scales, and what cannot yet.

It is not a reference guide (that is [`doc/`](https://github.com/ercasta/loopingrules/tree/main/doc))
and not a decision log (that is
[`doc/adr/`](https://github.com/ercasta/loopingrules/blob/main/doc/adr/README.md)).

!!! quote "The house rule"
    Every number in this book is a **real run**, pasted verbatim. A claim with no run behind it is an
    opinion, and it is marked as one.

---

## The unit: a force

A chapter is one **force the design tames**, not a feature or a file — and every chapter has the same
stops:

> **force → why the obvious fix fails → what we do → read the code → audit → references**

Four of the six stops are links or executables. The only owned prose is the two or three sentences
that tie them together.

<div class="grid cards" markdown>

- :material-cog:{ .lg .middle } **How a decision is made**

    ---

    The anatomy of a tick: the five roles — **support, staging, selection, scoring, projection** —
    and which language each is written in.

    [:octicons-arrow-right-24: The anatomy](the-decision.md)

- :material-table-large:{ .lg .middle } **The forces — the matrix**

    ---

    Thirteen forces in one spreadsheet: the ceiling, the naive thing that fails, the pattern, the
    decision, **where to read the code**, and the honest **audit**.

    [:octicons-arrow-right-24: The matrix](forces.md)

- :material-numeric-3-circle:{ .lg .middle } **Pilot — `operation × bindings`**

    ---

    The template applied end to end. Why scoring every application is ruinous (slope `2.00`,
    `3191×`), the two-level fix, and the exact methods to read.

    [:octicons-arrow-right-24: The pilot](pilot-binding-combinatorics.md)

- :material-clipboard-check:{ .lg .middle } **State of the machine**

    ---

    The **generated** audit: which benches pass, the test inventory, hardcoded *flags*, and every
    recorded open point.

    [:octicons-arrow-right-24: The audit](state-of-the-machine.md)

</div>

## How to read it

- **Recapping or onboarding:** start with [how a decision is made](the-decision.md) — the anatomy —
  then **F1 → F3** in [the matrix](forces.md) — what the machine *is* — then F4–F13 for the *why*. The
  [pilot](pilot-binding-combinatorics.md) shows the full depth one chapter reaches.
- **Reviewing the implementation:** the *Read the code* column is your reading path; the *audit* is
  the finding, and [state of the machine](state-of-the-machine.md) is the re-runnable half.

!!! tip "It reads on a phone"
    Every page is built to read comfortably on a small screen.
