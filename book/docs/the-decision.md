# How a decision is made

The machine does one thing per tick: **commit one change.** That single act turns out to be **five
roles**, and — this is the part the later work forced — the architecture named only two of them.

Getting the five straight is what makes the [forces](forces.md) readable: every force is a place one
of these roles was hard, and the [pilot](pilot-binding-combinatorics.md) is written in their language.

## The five roles

**1 · Support — *what is possible*.**
The set of well-formed candidate applications `(operation × binding)` in the current state. It is the
raw material, and it carries the **identities** of the options — *which* operation, *which* bindings.
Its owner is the **proposers / operations** (the match). The one thing it must hold is
**completeness**: the winner is *in* it.

**2 · Staging — *what region we are in*.**
State that **conditions** the others: which candidates are *eligible*, and which preferences *apply*.
Its archetype is a **marker** — a triple deposited by a decision, which **binds an operand**, **gates**
support *and* **scopes** scoring. (An authored scope, a phase, the goal-in-the-context are its
relatives.) Its owner is the **policy**, acting as *state*.

**3 · Selection — *how to find the best cheaply*.**
Order the work, expand lazily, stop at the first valid winner — and keep that stop *sound* with a
**bound**. It never says what is good; it *finds* what is. Its owner is the **engine**.

**4 · Scoring — *how good*.**
The **preference**: named considerations combined by a fixed algebra, in two levels (an operation
score, then a candidate score within). Its owner is the **policy**; Utility AI is its shape. It
**rescores only** — it never adds or drops a candidate by identity.

**5 · Projection — *facts about the state*.**
A transformation that yields **facts** — not candidates, not preferences: the effect of a span, a
reachability, a lint finding. Its owner is a **derivation** or an **algorithm tool**. It must be
**pure, deterministic, and read only what it declares**.

## The pipeline

> `state → projection → staging → support → selection → scoring → commit`

And **staging loops**: depositing a marker is a *commit* that reshapes the next tick's state. That
loop is what turns a single decision into a *sequence* of them.

## Don't confuse them

- **Projection *describes*; scoring *prefers*.** One yields a truth or a value; the other an order.
- **Staging *shapes*; support *is*.** Staging is the reason some candidates are in or out and how
  they're ranked; support is the resulting set.
- **Selection *finds*; scoring *says*.** One is *how* to locate the best; the other is *what* best is.

## Where each role is written

This is not pedantry — it draws the **language boundary**, and it answers "is SPARQL the problem?"
(It isn't; using it for the wrong role is.)

| role | written in | why |
|---|---|---|
| **support** | **SPARQL** (a safe subset) | declarative matching — within a *bounded universe* |
| **staging** | conditions (**SPARQL**) + a **scope** | a marker is a join today; a *scope* primitive is missing |
| **selection** | the **engine** (control *around* the queries) | the queries are *inside* selection, not it |
| **scoring** | the **soft algebra** over **named features** | SPARQL supplies the *features*; composition is not a query |
| **projection** (simple) | derivations (**SPARQL**) | declarative facts |
| **projection** (algorithmic) | an **algorithm tool** (code over a slice) | SPARQL is not a traversal / iteration language |

The smell, if it ever appears: a score written *as a query*, or an algorithm written *as operations* —
both are a role that lost its home.

## Two things naming the roles exposes

1. **Staging had no home.** A marker must appear in *both* layers — its gate in support, its scope in
   scoring — so today it is threaded into every operation's precondition. Real, but a duplicated
   "loose signature"; a **scope** declared once and *referenced* twice is the fix.
2. **Projection had no name.** Algorithms were written as *operations* — the effects flow as a
   tick-per-step SPARQL fixpoint is the example: correct, and slow. They want the
   [**algorithm tool**](https://github.com/ercasta/loopingrules/blob/main/doc/notes/algorithm_tools.md)
   boundary — and only *then* is "should it be WASM?" a real question.

## Next

With the machine's anatomy in hand, the forces become readable. Start with the first — the state a
decision reads. [**F1 · Reasoning with no hidden state →**](f1-markov.md)
