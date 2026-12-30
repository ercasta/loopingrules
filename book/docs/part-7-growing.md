# Part VII — Growing

Everything so far was given to the machine: its vocabulary, its moves, its judges. That does not scale —
there would be far too many to write by hand. This part is about the machine's design for growing its own
rules from watching how it is used. Some of it is built and measured; the last of it is the frontier, and
it is marked as such.

---

## 1 · Watching the teacher

Start with the smallest true thing: the training unit is not a whole run. It is **one hop** — the state at
a waypoint, and the move taken from it. A person driving the machine leaves a chain of such hops, and each
one is small, local, and already labelled: the move they chose *is* the answer.

From a handful of hops, the machine **mines a contrast**: it looks at the move that was chosen and the
moves that were live and were not, and searches a small library of condition-fragments for the pattern
that separates the two. What it finds is emitted as a move the engine can load — a rule, with its
condition turned into a consideration.

The result is measured, and the measurement is the point:

- On forty training hops, the miner recovered the teacher's policy *exactly* — each rule with a contrast
  of `+1.00`, a perfect separation — and reproduced the choice on twenty held-out hops.
- The control matters more: shuffle the labels and the miner recovers **nothing** (`0.25`). So it is
  finding structure, not memorising a tautology.

The miner's output is a **draft**, never a decision: a person ratifies it before it is used. And the
numbers behind the choice are meant to be fit afterwards — on the same real data, an engine replay of the
fitted weights reproduces the teacher's choice `0.95`, where always-taking-the-cheapest scores `0.68` and
chance is `0.11`. A fit on shuffled choices recovers `0.32`.

!!! note "Where the story stops"
    This is not a mind learning to act. It is a small program searching a library of condition templates
    for the one that separates good examples from bad, over a corpus the machine already recorded. And it
    ships as a *benchmark*, not as a feature: nothing in the running engine mines anything on its own. The
    loop is a tool a person runs, and the machine itself does not self-modify.

---

## 2 · Mining a change

A rule has two halves: *when* to fire, and *what to change*. The miner above learns only the first. The
second — the actual move — is harder, because that is where a genuinely new transformation appears, and it
is learned by **anti-unification**: look at the diffs a person actually made, keep what they share, turn
what differs into variables, and see whether one template generalises them all.

On a real journal — three real edits, each a review created about the same project but through a different
lens — the miner recovered the *structure* of the move: a review, about the project, with a lens that is
typed as a lens by the state it was made in. The draft loads, and every observed edit matches its shape.
The controls hold too: a single observation is *an example*, not a rule, and two edits with no shared shape
recur into nothing.

The honest caveat is written into the result: a template is only as general as its observations. In that
run every review happened to be about the same project, so the template kept the project constant. A
second project is a second episode, and only then does the variable widen.

And the discipline that keeps invention in check: **a change that would need a concept the state does not
hold is not a template at all — it is a question.** The machine does not invent the missing word. It asks.

!!! note "Where the story stops"
    Anti-unification finds *a* generalisation, not the *right* one — it reports what it found, over the
    examples it saw, and nothing more. That is exactly why the rule is small, checkable, and ratified by a
    person before it runs.

---

## 3 · The flywheel of words

The machine's failures at reading a sentence (Part VI) were not failures of capacity; they were missing
*words*. So the machine collects them — carefully.

Every time a person resolves a sentence into triples, the machine records it: the utterance, what the
converter proposed, and what the person actually kept. The gaps between proposed and kept are the signal.
From many records, a word that repeatedly lands on one term becomes a **candidate** — a proposed synonym
for that term — and a word that lands on two terms becomes the opposite of a candidate: an **ambiguity**,
which the machine routes to a question rather than a guess.

The candidates are collected with their checks and offered, unapplied, for a person to accept. Nothing is
written into a pack automatically, and the reason is a specific, embarrassing bug the benchmark found:
adding the word "logging" as a synonym for one capability silently *shadowed* another capability called
"audit logging". A synonym is not an append; it is a change to a matching space, and it has to be checked.

So the loop is not "collect and grow". It is **propose → check → repair**, with a person at the seam — the
same shape as everything else in the machine.

!!! note "Where the story stops"
    The collector and the runtime converter ship; the learner is a prototype. And the learning stays in
    the *words*: an utterance whose gap is structural — a phrasing the converter simply cannot express —
    is flagged for a person to author a rule, never silently inferred.

---

## 4 · Growing new organs

The last question is the largest: can the machine grow a **new kind of thing** — a concept, a scope, a way
of seeing the board — that nobody wrote? This is the frontier, and the design answers it in a shape that is
both ambitious and bounded.

Two directions are written down. One is **inventing new markers**: a rule notices a region of the board
where the current concepts cannot explain a decision, mines the *residual* — the part left over — and asks
whether it is the shape of a *step* (which wants a new named scope) or a *slope* (which wants a curve).
What it finds is emitted as a bundle: the new name, the rules that read it, and how it ends. Then the
machine prices it: does the new concept compress the residual more than it costs to carry? If not, it is
dropped. The discipline is the same as for a hub: a term must pay rent.

The other is **rules as triples** — writing a rule not as a query string but as a small graph of facts,
so that a variation of a rule is a *graph edit* and a program can search the space of rules. The idea
underneath is worth stating plainly: the machine does not grow a general programming language, because a
language must grow until it can express anything. Instead it keeps one fixed loop — derive, compete,
check, apply — and adds small *algebras* as data the loop discovers. One loop, many algebras; the cost is
the sum of the parts, not their product.

!!! note "Where the story stops"
    This is the frontier, and most of it is not built. The marker study runs through four rungs, each
    green, but its last rung meets synthetic data rather than the real engine's; the rule-as-triples
    writing is done, but the first slice is still a single rule, differential-tested. This part is a
    direction, honestly labelled — not a description of a machine you can run.

---

*Next: where all of this ends, and what the machine will not do.*
