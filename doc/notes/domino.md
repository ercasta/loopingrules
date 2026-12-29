# A domino of judges

> This is a design discussion, not a settled decision. It was worked out in conversation on
> 2026-12-29. If something here is not what you meant, say so and it changes.

*Read it with [`reuse.md`](reuse.md) (judges and controllers), [`policy_engine.md`](policy_engine.md)
(utility scoring; the read-set and cost work), and [`orchestration.md`](orchestration.md) (building a
call step by step). The original seed is kept word for word just below.*

## The seed

> A domino of judges
> i.e. subgoaling without explicit subgoaling. That's what we need the system to be able to unleash.
>
> Moreover: no decision is parametric: some decisions decide the op  then some decide the params
> (because they "wake" judges saying the miss a param). Operation building at runtime is thus a
> waist; and we could automatically "compile" some judges by author operation declaration. If
> operation declaration is structure and not sparql, they can be projected to waist too, bottoming
> out only to some very basic sheet modification ops by some very inner waist.
>
> **Other notes:** Boost recency (i.e. a new judge spawn gets a small boost). Autobridge (propose
> mappings based on structural similarity).

## The whole idea in one paragraph

Everything the engine does is a single loop: something proposes a change to the shared board, and the
engine picks one. Call the role that proposes it an **action proposer**, and the proposal itself,
with its score, an **action**. A **judge** is the same kind of role, except that what it proposes is
a **fact** — an evaluation, often a score — rather than a change, and facts are not picked. They are
all written, all the time. So the domino is **not a new mechanism**. It is simply what you get once a
half-built action is allowed to be ordinary facts sitting on the board: "recursion" turns into more
steps, and the call stack turns into state.

## Plain words first

- **the board (the sheet)** — the shared place where everything lives, as simple three-part facts
  ("a subject, a relation, an object").
- **a change** — a small edit to the board, usually adding or removing one such fact.
- **a judge** — a role: a rule that writes down an evaluation. It never acts; it only reports, very
  precisely, and it keeps its report up to date by itself. Because it does not act, many judges can
  be "on" at once without competing.
- **an action proposer** — a role: a rule that proposes a change. In plain words it says "given how
  the board looks now, this is the change I would make, and this is my score for it." It is called a
  *proposer* because what it produces is offered, not imposed.
- **an action** — what an action proposer proposes: a small scored change. The word is borrowed from
  utility AI, which scores every action and takes the biggest. An action competes; only the winner
  is committed to the board.
- **utility** — the score an action proposer gives its action, between 0 and 1.
- **a read set** — the small list of facts a rule looks at. If a change does not touch that list,
  the rule does not need to run. This is what keeps the loop cheap, and it is already how the
  engine's computed facts work.
- **a prompt** — the starting state of the board. It is the whole input; there is no separate goal
  object.

## The one switch: does my proposal compete?

"Judge" and "action proposer" are not two mechanisms. They are two **roles** over one kind of object
— a scored proposal — told apart by a single question: **does my proposal compete, or is it simply
kept?**

- A proposal of a **fact** (an evaluation, a score) does **not** compete. It is written, and it
  stays written and up to date. Many of these are active at once, and they never rank against each
  other. This is the role of the **judge**.
- A proposal of a **change** **does** compete. Exactly one wins each step, and it is committed to
  the board. This is the role of the **action proposer**, and the engine's "pick the best action and
  apply it" step is where their actions compete.

That is the whole distinction. Calling one role "evaluation" and the other "action" is a naming
choice, not a second engine. Keeping both roles named is still worth doing, because they behave
differently at runtime: the facts are always available; the changes are chosen one at a time.

## The roles, and the words for them

The engine already has words, and they must not collide with the new ones, so here is the picture
plainly. There are two roles and one coarse thing.

- **Operation** — the coarse, powerful effect. It is kept **separate** from action proposers, because
  what it does is not expressible as a small scored step: a complex update, or a call to a tool.
  It is *assembled* and then *executed* by the engine, the same way a tool call is (see "The small
  change, and the opaque operation").
- **Judge** — the role that evaluates: it writes a fact. This is what the engine called a
  **derivation**, and we now simply call it a judge.
- **Action proposer** — the role that proposes a small scored change. Its output is an **action**:
  the change itself, with its score. The word "action" is borrowed from utility AI, and the set of
  possible actions is the "action space" the notes already speak of.

Several old words retire here, and this is the clean note the seed asks for. First, the engine's
**derivation** is simply renamed a **judge** — the same thing, a rule that writes facts and keeps
them current.

Second, in the current engine a **controller** is a rule that only *scores* candidates, a
**proposer** is a rule that only *generates* candidates, and a **rescorer** is a rule that only
*reweights* them. All three merge into the single role of the **action proposer**, because an action
proposer generates, carries, and scores its own change in one piece. So the old "proposer /
rescorer" machinery is retired, and "controller" is retired as the name of a separate scorer. What
we keep, and keep distinct, is the **definition** of an action proposer (the rule an author writes
or a learner fits) from an **action** it produces (a concrete proposed change in the current
state) — the same definition-versus-instance split the engine already has for operations.

Two things follow from this.

First, the old words are **absorbed**, not renamed: an action proposer is no longer a scorer that
looks at candidates some other object produced; it *is* the source of the candidate, and it carries
its own score. That is a real simplification.

Second, an operation becomes a **phase**: a coarse chunk of work that a group of action proposers
builds up step by step. And this is why operations are worth keeping even though the interesting
action is now fine-grained: **the record of what a person does is written in terms of operations,
and that record is exactly the supervision for the little action proposers that build those
operations.** The trace says "a phase of this kind happened here"; the fine action proposers learn
to produce that phase, step by step. The coarse chunk gives the boundaries and the label; the fine
action proposers give the steps. (This is close to the markers work, where a repeated phase is a
learned scope — except here the boundaries are handed to us by the operation traces instead of being
searched for.)

## The runtime loop

This is the heart of it, and it is built for efficiency. A run begins with a **prompt**: an initial
state of the board. Then, over and over:

1. **A change wakes the judges that might match it.** Each judge has a read set — a cheap list of
   the facts it looks at. A judge whose read set the change did not touch is never computed. The
   read set is deliberately an *over-approximation*: it wakes judges that *might* match, cheaply,
   not only the ones that certainly will.
2. **A judge that actually fires wakes the action proposers that listen to it.** An action proposer
   **names the judges it listens to**. Only a judge that produced a report wakes the action
   proposers that name it; a judge that found nothing wakes nobody.
3. **Each woken action proposer is handed its own state** — the board, plus the facts of the judges
   it named — and proposes and scores its action.
4. **The winner is chosen and written.** The engine takes the **highest bucket** that has an
   applicable action, picks the **best score** within it (see "Priority buckets"), and writes that
   action's change to the board. Its change is the input to the next round.
5. **Repeat**, until nothing scores above the threshold (see "Where the goal went", below).

### Why this is cheap

There are three filters stacked, and each one throws work away before it happens:

- a judge whose read set was not touched is never computed;
- a judge that finds nothing wakes no one;
- an action proposer is only ever asked about the judges it named.

So the work per step is roughly proportional to *what changed*, not to how many judges and action
proposers exist in total. The one expensive moment is the first sweep after the prompt; everything
afterwards is incremental. This is the same idea the engine already uses: a computed fact is only
recomputed when a change touches what it reads.

And there is a fresh argument here for the **tiny change** that I did not see before: the small step
is what makes this loop cheap. A tiny change touches a tiny read set, so re-evaluation is small. A
big opaque operation touches many facts at once and forces a broad re-evaluation — that is the real
price of opacity, added on top of losing the ability to interrupt and explain.

### "Its own state", and incompatible judges

Because an action proposer assembles only the judges it named, we never need one globally consistent
board. Two judges may disagree — even contradict each other — and that is fine, because nothing is
merged into a single verdict; an action proposer simply reads the facts it chose. "Incompatible" is
therefore handled *per action proposer*, not globally.

This suggests one clean rule and three cheap checks:

- **The rule:** judges only **add** facts. Adding is what makes disagreement harmless, because two
  facts can quietly coexist. The moment a judge also *retracts*, we are back to needing separate
  little worlds, which reopens the deferred decision about keeping disagreeing views apart.
- **Check — an action proposer names a judge that does not exist.**
- **Check — an action proposer names two judges that genuinely cannot both hold.**
- **Check — a judge nobody listens to.** It pays no rent, so it should be dropped (our standing rule
  for shared vocabulary).

## The small change, and the opaque operation

**The primitive change is small.** Usually it is one fact added or removed. This is the "bottom" of
the system, and it is tiny on purpose: small steps are uniform, easy to interrupt, easy to explain,
easy to learn from — and, as above, cheap to re-evaluate.

**A complex operation stays opaque and commits in one step.** Sometimes a move is not worth
expressing as many tiny steps — a large database update, a call to an internal or external tool, or
anything that would be far too slow to do piece by piece. Those are declared as one operation that
does its whole change at once.

| | the small change | the opaque operation |
|---|---|---|
| what it is | one fact added or removed | a big update, or a tool call |
| which role makes it | an action proposer | a declared operation |
| why | uniform, interruptible, cheap to re-check | not expressible in small steps, or too slow |
| when it runs | as one step among many | as one declared step |

Even for an opaque operation, **building up its inputs still happens step by step**, with small
judges and action proposers. Only the final act is opaque.

**An operation is assembled, then executed** — exactly the shape of a tool call. A tool call is
built up (its arguments placed on the board) and then the engine runs it; an operation is the same.
Action proposers place the operation's inputs on the board, step by step, driven by the judges; when
every required input is present the operation is *ready*, and the engine executes it in one step —
a complex update, or a tool call — gated by approval exactly as a tool call is. So the two kinds
divide cleanly: **action proposers decide** (the small changes that build up the call, and choose
what to do), and **operations effect** (the one opaque act). Choosing which call to build is itself
just actions competing; **operations do not compete at all** — once the call is built, it is simply
run, exactly like a tool call.

## What an action proposer is

An action proposer is a little **utility machine**. It has three parts:

1. **A list of matches** over the board. Each match contributes something to the score of the action
   it proposes.
2. **One aggregation rule** over those contributions, in the spirit of utility systems — a sum, a
   weighted sum, a product, a minimum, and so on. (We keep it to a small, fixed menu.)
3. **A squeeze to 0..1**, so that each action's score is comparable with the others when they
   compete.

Two things fall out of this shape for free:

- **Preconditions are just matches.** A match that does not fire contributes nothing, which is
  exactly what a precondition should do. There is no separate "gate" to invent; a gate is a match
  that must fire for the score to be high.
- **The score is readable.** You can point at each contribution and say what it added, which is what
  makes the whole thing learnable and explainable.

A concrete shape, in plain words: an action proposer might say "when a judge reports a day-count
difference, replace the wrong number; score 0.9, made of +0.6 because the difference is real and
+0.3 because the correct number is known." Each of those two pieces is a match with a value; the
aggregation adds them; the result is squeezed to 0..1; the action competes with the others.

And the discipline that turns this loop into something that aims:

> **An action proposer always looks at two things: something in the context (the board), and
> something a judge wrote.**

The judges hold all the evaluation; the action proposers stay deliberately dumb. An action proposer
that matches a judge's "not yet" and proposes the step that flips it to "done" is, by construction,
a step toward the thing we would call the goal.

## Priority buckets (so an intervention can cut in)

One thing a flat "best score wins" cannot do is let a **meta-action** cut in — a loop breaker, a
stop, an urgent recovery. If everything simply competes on score, an ordinary preference can outbid
the one move whose only job is to get the system out of trouble. So action proposers carry a
**priority bucket** — a property of the proposer itself, not of the single action it emits — and the
engine considers buckets in order.

The rule is short: **the highest bucket that has an applicable action wins; within that bucket the
best score wins; and each bucket has its own threshold, which decides whether anything happens at
all.** The buckets are therefore a first, coarse ranking, and the score is the fine ranking inside a
bucket. A per-bucket threshold is what lets the override bucket be tuned to fire easily — even on a
low score — while the normal bucket fires only when there is real value.

Keep the set tiny — **two buckets are enough to start**, in the spirit of a dual utility: a
**normal** bucket for ordinary work, and an **override** bucket for interventions that must not be
outbid. A third, if it ever earns its place, is a *middle* bucket, not a ladder. This is deliberately
*not* a general salience system; it is the smallest thing that lets a loop breaker do its job.

The archetype is the loop breaker: a judge notices the state repeating (that is just a fact, always
on), and a proposer in the **override** bucket intervenes — for example, damping the edge that
closes the loop — no matter what the ordinary proposers would prefer. The same slot holds a model's
own *stop*, and an urgent re-sense.

Note what this is **not**: a bucket is a **priority, not a veto**. A veto *drops* a candidate; a
bucket only *reorders* which one is taken first, and the validity guard (a shape) still drops what
is genuinely invalid.

## How action proposers are written (the mechanism)

There is **no new language**. An action proposer, like everything else here, is RDF that the engine
reads — the same way operations and shapes are already written. A surface syntax could come later as
sugar; the load-bearing thing is the *structure*, because the learner must be able to point at one
piece and change it.

So the mechanism is a small vocabulary, and it is the shape above made concrete:

```turtle
effx:judgeDayCount a lr:Judge ;          # what the engine calls a judge today
  lr:query "CONSTRUCT { ?f effx:delta ?d . ... }" .

effx:fixDayCount a lr:ActionProposer ;
  lr:listensTo effx:judgeDayCount ;      # the judges it reads, by name
  lr:priority lr:Normal ;                # normal | override (see "Priority buckets")
  lr:consideration [ lr:pattern "?f effx:delta ?d . ?d effx:on effx:basis" ; lr:weight 0.6 ] ;
  lr:consideration [ lr:pattern "?d effx:target ?t ; effx:got ?g" ; lr:hard true ] ;
  lr:consideration [ lr:pattern "?d effx:target ?t ; effx:got ?g" ;
                     lr:value "?g - ?t" ; lr:weight 0.1 ] ;   # a *value*, not only yes/no
  lr:combine lr:Sum ;
  lr:params "d" ;
  lr:insert """ ?d effx:addressed true """ .
```

Read it piece by piece:

- **`lr:listensTo`** names the judges this proposer reads. It is what wakes the proposer at runtime,
  and a lint checks that the patterns below actually read only the board or these named judges, so
  the declaration stays honest.
- **`lr:priority`** puts the proposer in a bucket — `lr:Normal`, or the `lr:Override` bucket for an
  intervention that must not be outbid (see "Priority buckets"). Leave it out and you get the normal
  bucket.
- **each `lr:consideration`** is a small pattern plus a weight; a consideration marked `lr:hard` is a
  precondition (no match, no action), and one with an `lr:value` — a numeric expression over what the
  pattern binds — contributes `weight * value` instead of only its weight (the bridge to the
  learner's numeric expressions).
- **`lr:combine`** picks one rule from the small fixed menu (sum, weighted sum, product, minimum,
  maximum).
- **`lr:params`** and **`lr:insert`** / **`lr:delete`** are the change — the same template language
  operations already use, usually adding or removing one fact, and free to read the values a judge
  just wrote.

The two edits the learner makes land exactly here: **add a `lr:consideration`** to grow a condition,
or **change an `lr:weight`** to dampen one. And because it is ordinary RDF, a person can write one by
hand, an author and a learner can edit the same thing, and it shares and versions like any pack.

## Where the goal went

Nothing declares a goal. It is an illusion — a structure we humans lay over the trace afterwards.
What actually happens is:

- the **prompt** wakes some judges;
- the action proposers act, round after round;
- this continues **until nothing scores above a threshold**;
- and *that* is what we call "the goal being reached" — the drive decaying to rest.

Two consequences:

- The earlier idea of a **declared goal resource** is not needed here. A run is *activated* by a
  prompt, not aimed at a declared target. The prompt's only job is to wake the right judges, which
  is a much smaller kind of input than a target.
- **Stopping is a threshold**, not a condition met. This is close to the engine's existing idea that
  stopping is a state property; here it becomes a plain, general rule — activity below the floor
  means "done."

Two cautions to keep written down: a threshold invites **hovering** (nudging just above and just
below the line forever), which the loop-breaker — the memory that notices a state repeating — is
what prevents; and "the prompt wakes judges" needs its own small rule for *which* judges, and
whether that set shrinks as judges get satisfied. My guess: yes, the active set changes over the run,
and that changing set is the closest thing to "progress" a goal would have given us.

## Two kinds of judge, and how the system is trained

There are two ways a judge comes to exist, and they play different roles.

**1. Authored judges (used at runtime).** An author — ideally with a subject-matter expert — writes
a judge directly. This is the primary, human way of saying *what counts as good*, and it complements
giving examples: sometimes the fastest teaching is to write the evaluation down, sometimes it is to
show a few good and bad cases. Authored judges run at runtime; they are what the action proposers
read to drive.

**2. Judges derived from examples (training only, then discarded).** The author gives a context with
**positive examples** (what should happen) and **negative examples** (what should not). The system
builds **discriminator judges** by comparing the two groups: it finds what the positives share and
the negatives lack, and writes that as a judge, drawing on a **library of judge templates** (the
same small set of ideas we already use: match together, match either, match except, count, compare
values, and so on).

These derived judges are **scaffolding**. They are **not used at runtime.** Their job is to score
each example episode and give it a **loss** — one number saying how badly the system did. And that
loss is used to update the action proposers.

**The update.** The action proposers that took part — the ones whose matches fired — are changed in
one of two ways:

- **grow a condition**: add a match that would have separated the good case from the bad one; or
- **dampen a weight**: lower the value of a contribution that pushed the wrong way.

To keep weights inside 0..1, either (a) let weights be unbounded and squeeze only at the end, where
"dampen" is just decay, or (b) keep weights literally in 0..1 and, to apply negative evidence,
**raise all the weights a little and dampen the offending ones**, so the ones we want lose ground
relative to the rest. The second is the honest way to fit negative evidence into a non-negative
budget; the first is simpler. Worth deciding between them.

**Credit assignment is free.** Which action proposers took part is already visible in each one's
trace: the list of which matches fired. That trace is the explanation we wanted anyway, so the "who
is to blame" signal costs nothing extra.

**Two signals combine.** The derived judges give a **dense** signal — "this consideration should
have fired, that one should not" — for every decision. The record of what was chosen gives a
**sparse** signal — "this was picked, that was not." The dense signal is what lets us learn from a
handful of examples instead of thousands; the sparse signal keeps the choices honest. Use both.

## How judges and action proposers get made — the learning loop

If every judge and every action proposer had to be written by hand, the system would be impractical:
there would be far too many. So they are not all authored. **The system proposes them, an author
approves or edits, and only then are they tuned.** Three tiers, in rising order of how automatic:

| tier | what | who writes it |
|---|---|---|
| **the vocabulary** | the predicates, object kinds and dimensions a rule is built from | an **author** (or an SLM's draft, ratified) |
| **judges and action proposers** | the rules themselves: a **transformation** (a small move) with its **considerations**, or a shared **judge** | **discovered by the system, approved by an author** |
| **weights** | the numbers on the considerations | **fitted automatically** from the traces |

**Tier 0 — the ground is the vocabulary.** Two things were once both called "atoms", and they split.
The **vocabulary** — the predicates, object kinds and dimensions — is given: the system composes over
it and cannot inject a new one. But the **transformations** — the small moves, *when this condition
holds, add or remove these triples* — are **not** part of the ground any more. They used to be
**authored** (an operation); now they are **discovered and approved** (an action proposer). So the
authored part has shrunk from *the vocabulary and the moves* to *the vocabulary alone*, and the moves
themselves are learned. (Two edges stay: a transformation that would need a *new predicate* is not
discoverable — it is a vocabulary atom, so it is asked or elicited; and a *coarse, opaque* operation,
a complex update or a tool call, is still authored, because it is an effect, not a small move over
the vocabulary.)

**Tier 1 — the system proposes the rules; the author ratifies.** A rule has two parts — a
**transformation** (when this condition holds, make this small change) and its **considerations** (how
much to want it) — and both are compositions of the known vocabulary, so both can be proposed. The
repo has already shown the *scoring* half learns from very few decisions. The method is **mining
contrasts**: from the recorded choices, find the pattern that separates the chosen action from the
alternatives, and turn it into a draft —

- a **consideration** (a small pattern with a weight), when the contrast is local to one proposer; or
- a **judge** (a shared judge), when the same contrast recurs and is worth lifting to a name.

The **transformation** itself — which triples the move adds or removes — is the *harder* discovery,
because it is where a genuinely new move appears. That is the search the notes call the unsolved core,
and it is exactly why a rule is **approved by a person** and kept **small and checkable** before it is
used.

The signal is already captured. The recorded **support** gives the not-chosen side for free (the
alternatives that were live and were not taken), so a contrast needs only a *few* decisions — the
markers work recovered an operand from **two**. The **counterfactual** — re-running from a decision
with a different choice, which the deterministic journal makes possible — is the *strong* verifier:
where the weak signal is ambiguous, it settles what *would* have happened. The draft carries its
evidence, and the author accepts, edits, or rejects it under live preview — exactly the
generate → check → repair loop the engine already uses for authored packs. Two disciplines are
non-negotiable, and both are already written down: **ask, don't guess** (a contrast that would need a
new atom becomes a question, never a silent invention) and **reuse, don't invent** (prefer an
existing judge or predicate; propose a new one only where it pays rent).

**Tier 2 — the weights tune themselves.** Once a rule is approved, its weights are fit from the
traces — the *thin deviation*, not the rule. This is the part the repo has already built end to end:
named features as data, a conditional logit that fits their weights, and the artifact emitted back as
the engine's own score functions, all reconstructed from the journal alone. The authored rule is the
skeleton; the fit is the deviation from it. Since the gap closed, the artifact is emitted as the
**action proposer's considerations** too (`bench_fit`): each feature is an `lr:value`, each fitted
weight an `lr:weight`.

**Why the pieces fit together.** Every part of the loop exists in the repo, and they join here:

- the **contrast miner** of the markers probe → proposes a consideration;
- the **recorded support** (the not-chosen side of a decision, D50) → the contrast, for free;
- the **counterfactual replay** (branch the deterministic journal, D52) → the strong signal, and the
  outcome residual where imitation is not enough;
- **features as data + the conditional-logit fit + emitting the artifact** (`learn_recovery.py`,
  D51) → the tuning;
- the **activity log** (D49) → the labels;
- the **ask** (elicit the why: reason → preference → choice, `grounding.md` §2) → the atom the machine
  must not invent;
- **defaults-as-priors** → ship the skeleton, learn the deviation.

**Episodes are waypoints, not whole trajectories.** An operator works in coarse jumps — sometimes
editing the sheet directly, but mostly moving from operation to operation, or making a tool call. So
the training unit is not the whole run; it is **one hop: the state at a waypoint, and the operation
(or tool call) taken from it.** The trajectory is a chain of waypoints, and what we learn is the
*movement between them*, given the context — never end-to-end navigation. This is far more feasible:
each episode is local (one step, so credit does not have to travel), supervised (the operation is the
label), and its alternatives are already recorded (the other operations that were live) — exactly why
imitation needs only a few examples. It is also what the engine already captures: a recorded decision
is the state, its support, and the choice.

Two kinds of episode, and they must be told apart — this is the skip classification,
[`grounding.md`](grounding.md) §1. A **waypoint** (an operation or a tool call) is a *ranking label*:
learn a preference over it. A **direct sheet edit** is a *modelling signal*: the machine cannot yet
express that move, so the response is to author or propose the operation it implies, never to learn
from it as a preference.

How the fine action proposers fit: the waypoint is the **coarse** choice (*which operation to head
for*), and the action proposers are the **movement** between waypoints — the small moves that build
the call and take it. A large part of that movement is not learned at all but **compiled from the
operation's own declaration**: an operation declares its inputs, and each input is a slot to fill —
the original seed's *"compile the judges from the operation declaration."* So what is learned is the
**waypoint choice** plus the residual choices; the assembly is largely mechanical.

There is **no operation-level *fit***, and this is worth stating plainly, because it is the easy
mistake. The old two-level ranking (operation controllers over operations, then controllers over the
candidates) is on the *throw* list above — its job is now **activation by judge**. An operation is not
*ranked* and then *fit at that level*: it is **built** — its declared inputs are placed step by step by
action proposers, and when they are all present it is *run*, like a tool call. The coarse choice is
already an action proposer (one that *heads for* the operation); what the weights fit is the residual
(`bench_fit`), never a separate score over the operation set.

### Result (2026-12-29) — the miner, first slice (built)

*`engine/benchmarks/bench_miner.py --check`, green. It watches an operator over the `learn_recovery`
contexts — one waypoint each — mines a rule per operation from a small library of conditions, and
emits it as an `lr:ActionProposer` the engine loads.*

On 40 training waypoints it recovered the operator's policy exactly — `choose` when a train is in
budget; `allowChanges` when it is not and changes are forbidden; `stretchBudget` when it is not and
changes are allowed — each with a **contrast of +1.00** (perfect separation), and reproduced the
choice on 20 held-out waypoints. A **shuffled-label control recovers nothing** (0.25), so the mine is
not a tautology. The rules emit as RDF the engine loads (three action proposers). *The draft is a
proposal, not a decision: an author ratifies it before it is used.*

Two things the slice makes concrete. First, the **episode unit works**: *(state at a waypoint → the
operation taken)* is enough to mine from, with no whole-trajectory navigation. Second, the
**representational gap is closed** (see the result below): the miner's conditions are boolean
**patterns**, and the existing learner (`learn_recovery.py`) uses numeric **expressions**, so a
consideration now carries a **value** (`lr:value`, a small numeric expression over what its pattern
binds) and contributes `weight * value` — the learner's score `Σ wᵢ·fᵢ` is exactly a `lr:Sum` over
such considerations. (Caveat: the operator picks `choose` in ~95% of contexts, so the
held-out margin over the most-common baseline is thin; the load-bearing evidence is the +1.00
separation and the failed control.)

## The template library (how the system writes a rule, without an LLM)

The system never writes a SPARQL fragment from scratch, and it never uses a language model to do it.
It has a **library of small, parameterized fragments** and it **selects and composes** them. A rule
has two parts, so there are two libraries:

- **condition fragments** — the patterns that make a candidate *fire* or *score* (the "judge
  templates"): a triple pattern with a comparison, `and` / `not` / join combinations, a count;
- **change fragments** — the transformation templates that say what a move *does* (its add / remove).

The search is over three choices together: **which fragments**, **combined how**, and **slot-filled
with which vocabulary terms** (a template has holes; the terms are given). That is what keeps it
inside the bound — the *structure* is composed, the *terms* are authored. Three rules keep it honest:
the composition must be in the engine's D23 subset (the schema is the grammar); the library grows by
**extraction** — from authors, and from existing operations' and judges' own fragments — never by
invention; and if a small model is ever used, it only *proposes library entries* for approval, never
the running rule.

## The change library (the harder half)

The miner's first slice learns the *condition* of a rule; the harder half is the **change** — the
atomic transformation itself. The method is **anti-unification**: observe the diffs (the triples an
operator's edit adds or removes) and find the most specific template that generalises them — shared
constant predicates kept, differing terms turned into variables, each variable *typed* by the entities
it ranges over in the before-state. What the template captures is the *structure* of the move (*set
the trip's chosen train*); *which* instance is chosen is the residue the scoring decides. A change
that would need a value the state does not hold is not a template at all — it is an **ask** (ask,
don't guess). And, like the conditions, the change templates come from a small library — `add`,
`remove`, `set`, `retype`, `replace-constant`, `rename` — slot-filled from the vocabulary.

### Result (2026-12-29) — the change miner, on real edit traces (built)

*`engine/benchmarks/bench_changes.py --check`, green. It reads a **real journal**
(`examples/architect/.lr/history.rdfp`), groups each `edit` transaction by the shape of its change,
anti-unifies the recurring shape into a template, and emits it as the `lr:insert` of a draft
`lr:ActionProposer` the engine loads. (The first slice ran on six *synthetic* diffs — a trip's chosen
train, with the recovered join `?obj forTrip ?sub` — and refused shapeless diffs; the corpus is now
real.)*

An edit is a *set* of triples about one node, so the miner groups each transaction by its subject and
anti-unifies across observations. From three real edits — each creating a review about `ar:proj`, with
a different lens — it recovered the structure of the move: `?sub a rev:Review ; rev:about ar:proj ;
rev:lens ?lens`, with `?lens` **typed** `rev:Lens` by the before state (the lens types live in a
*layer*, so the miner reads the model *and the layers*). The draft loads; every observed edit matches
the template's shape and constants; the variable's value is of its declared type in every before
state. The controls hold on real data: the session's **mixed** shapes (a review and a budget) are
refused, a **single** observation is an example not a rule, and `train-trip`'s two edits share no
shape, so nothing recurs. Caveat: the template keeps `ar:proj` constant because every observed review
happened to be about `ar:proj` — a template is only as general as its observations (a second design is
a second episode).

### Result (2026-12-29) — the tick drives the action proposers (built)

*`Engine.step` now chooses with the action proposers (`decide_actions`): activation by judge, the
bucket/threshold selection. Green: `pytest engine/tests` **500 passed** (9 new in `test_actions.py`),
and `bench_actions` reads the new tick.*

- **Activation by judge.** A proposer with no `lr:listensTo` is always awake; otherwise it is awake
  only when a judge it names has a current report (`derived.outputs`). A judge that found nothing
  wakes nobody — the bench's `awake` and the engine now agree by construction.
- **Buckets and thresholds.** The highest `lr:Override` / `lr:Normal` bucket that has an applicable
  action wins, the best score within, above that bucket's floor (`lr:Normal lr:threshold`; a
  proposer's own `lr:threshold` overrides it). Nothing above the floor is **"done"** — the drive
  decaying to rest, as above.
- **The shapes do not gate an action.** Getting to a valid state may mean passing through an invalid
  one, so an action is checked for its postconditions (`lr:ensures`) but **not** the SHACL shapes; the
  committed change is journalled `validated false`. The old `pick` / `decide` paths keep their guard
  exactly.
- **The operations still run while no action is awake** (the "alongside" slice of the order of work).
  A model with both action proposers and ordinary operations uses the proposers first, then falls back
  to the ordinary tick — so nothing is thrown away on day one. (When an operation is assembled by
  actions, the fallback goes.)
- **A model with no action proposer is byte-for-byte unchanged:** `step` only enters `decide_actions`
  when `engine.action_proposers` is non-empty; `test_actions.py` proves it by failing if the path runs.
- **The miner's held-out number is an engine-replay check now.** `bench_miner.py --check` (Part 6)
  loads the mined `lr:ActionProposer`s — the contrast carried as the `lr:weight` — and runs them
  through `Engine.decide_actions` on the held-out waypoints: the engine's own pick reproduces the
  standalone agreement (**1.00**), and the shuffled control stays at **0.25** through the engine too.
  (The mined conditions are mutually exclusive on this corpus, so the weight is not yet load-bearing;
  it is the hook for overlapping conditions.)

**Next, in order.** (a) the miner reading the acquisition log instead of capturing live; (b) the
**ask** — elicit the atom the machine must not invent (`grounding.md` §2).

**What would falsify it.** A proposed rule that does not transfer to a second corpus (memorisation,
not abstraction); a proposed rule that needs an atom the machine cannot invent and does not ask for;
and tuned weights that overfit a handful of traces — which is exactly why the rule is proposed and
*approved* first: the structure is the regulariser, the weights are the deviation.

### Result (2026-12-29) — a consideration carries a value (built)

*The representational gap between the miner's boolean `patterns` and the learner's numeric
`expressions`. Green: `pytest engine/tests` **503 passed** (3 new in `test_actions.py`), and
`bench_actions.py --check` Part 6.*

- **`lr:value`.** A consideration may carry a numeric expression over what its pattern binds; it then
  contributes `weight * value`, while a bare consideration still contributes just its weight. So the
  learner's score `Σ wᵢ·fᵢ` is exactly `lr:combine lr:Sum` over considerations
  `[ lr:value "fᵢ" ; lr:weight wᵢ ]` — the fitted weights now have a home.
- **The squeeze is order-preserving.** It was a hard clamp to 0..1, which flattens any magnitude; it
  is now `s / (1 + |s|)`: monotone and 0 at rest, so a competition keeps the order of the combined
  scores and a negative one never rises above a bucket's floor.
- **The demonstration, on the real substrate** (`bench_actions` Part 6): the accrual delta's gap
  (365 − 360 = 5) reaches the score — a boolean consideration contributes `0.1` whatever the gap, a
  valued one (`lr:value "?g - ?t" ; lr:weight 0.1`) contributes `0.5`. And the value *decides*: in
  `test_actions.py`, two items with gaps 10 and 60 — the boolean version ties and takes the first, the
  valued version takes the larger gap.

### Result (2026-12-29) — the weight fit, emitted as considerations (built)

*Tier 2's second half: the fitted weights land on considerations. `bench_fit.py --check`, green, on
the real `train-trip` substrate (`learn_recovery`'s learner).*

- **What it fits** is the *candidate* preference — among a trip's trains, which one — because that is
  where a numeric value is needed (price, changes, hours late). The operation level (which operation
  to head for) is the miner's boolean territory (`bench_miner`); together they are Tier 2 in the
  action-proposer world.
- **What it emits** is the fitted weights as an `lr:ActionProposer` whose considerations carry each
  feature as an `lr:value` and the fitted weight as `lr:weight`, with `lr:combine lr:Sum` — so
  `w_price·price + w_changes·changes + w_late·hours_late`, the learner's score exactly. The in-budget
  filter is the anchor, and the proposer sets `lr:threshold -1`: its score is *relative* (it always
  proposes its best candidate, the score only ranks).
- **The reading.** The engine's own tick (`decide_actions`) on held-out contexts reproduces the
  operator's train **0.95** (always-cheapest 0.68, chance 0.11); a fit on shuffled choices recovers
  **0.32**. The recovered weights have the right *directions* (all negative penalties), up to the
  scale softmax leaves free.

### Result (2026-12-29) — the acquisition record (built)

*The one object the loop shares. `bench_record.py --check`, green, on the real `train-trip` substrate.*

- **The tick writes.** A model with action proposers records each autopilot decision
  (`Engine.decide_actions(record=True)`, which `step` passes) to the activity log: the state's
  reference, the choice with its utility, and the full **support** — every competing action. (Manual
  decisions already wrote the same object, D50.)
- **The miner reads.** From the operator's records **alone** — no live state — each context is
  rebuilt from the journal (`activity.reconstruct`, hash-verified) and the candidate weights fit; the
  support hands over the not-chosen side for free.
- **The replay re-runs.** The fitted proposer, on the *reconstructed* context of each record,
  reproduces the recorded choice **0.95** (a shuffled fit, 0.32).

So the loop closes on the real substrate: a decision is captured once, and the same record feeds the
miner and the replay — the shared object the seed asked for.

### Result (2026-12-29) — the assembly: an operation is built, then run (built)

*The seed's "compile the judges from the operation declaration", and the answer to "no
operation-level fit". `bench_assembly.py --check`, green.*

- **The declaration.** An operation says what it needs, as structure: `lr:subject [ lr:param ;
  lr:class ]` (the node it assembles) and `lr:input [ lr:param ; lr:class ; lr:via ]` (an input, the
  kind it must be, and the property it rides on).
- **The judges are compiled.** The engine turns each `lr:input` into a *judge* the author did not
  write: `?subject lr:openInput <via>` while the subject lacks a `<via>` of the input's class. Structure
  in, judge out.
- **The build.** Fine action proposers read that fact and fill one open input per tick; the operation's
  own `lr:where` then matches and it **runs** — a booking built from a train and a seat, then run.
- **Uniform with tool calling.** An assembled operation runs in the **tool phase** (`tool_phase`) —
  the same place, and the same "built, then run" timing, as a tool call: a call is a call. It is *not*
  a D34 candidate (`pick` never selects it), and it needs no approver (a tool call does).
- **The control.** With no fillers nothing is filled, nothing matches, and the operation never runs.
- **No operation-level fit.** Nothing ranks the operation; it is built and run. This is the shape that
  replaces the thrown two-level ranking — and it is why there is no operation-level score to fit.

### Result (2026-12-29) — the migration gate: call-protocol, run unchanged (built)

*Order-of-work step 2, and the honest answer to "can we delete the old concepts yet".
`bench_migrate.py --check`, green.*

- **What migrated.** `examples/call-protocol` — three operations chosen by a two-level operation
  controller (`req:pendingFirst`) — was expressed with **action proposers** (a hard consideration is
  the anchor and the base score), the driver as a **consideration**, and no two-level scoring.
- **The run is unchanged.** Same trace (`ask for the sum → answer: sum → take the sum → done`) and the
  same result (total 5; the frame answered and `lr:Done`), so the existing `test_call_protocol.py` is
  untouched.
- **The finding — what is reducible.** The driver's soft score (+5) is **redundant here**: each step
  has exactly one applicable proposer, so applicability alone decides; dropping the driver changes
  nothing. That is the point of the gate: a cleanup may remove what a migration *proves* redundant,
  and nothing else. (The soft driver returns for Phase 2, where requests compete — the note's own
  deferral.)
- **What this does not license.** Deleting the old mechanism wholesale: one three-operation example is
  migrated; the examples with controllers (41 uses), `lr:steps` (25), experts (15) and tools are not.
  The delete is earned example by example.

### Result (2026-12-29) — the redundant deletion, shipped (built)

*Order-of-work step 3, first item: delete what the migration proved redundant.
`examples/call-protocol` now **is** the migrated form, and `bench_migrate.py --check` still passes.*

- **What was deleted.** `req:pendingFirst` — the driver controller — is gone from the example's
  `layers/requests` copy, and its three moves (`cli:ask`, `cli:adopt`, `adder:sum`) are
  `lr:ActionProposer`s. This is exactly the redundancy Part 3 proved, and nothing more.
- **The run is unchanged.** `test_call_protocol.py` is untouched and green (the callee answers, the
  caller resumes; the run is interruptible between steps). The gate now freezes the old form
  (`ORIGINAL_*` in `bench_migrate`) so it still compares the old mechanism with the new.
- **What was kept, and why.** `cli:Sum req:servedBy adder:sum` stays: it is the protocol's
  **capability declaration** (orchestration.md §5, "static capability"), independent of the driver, so
  the gate does not license deleting it.
- **What this still does not license.** The other three copies of `layers/requests` (`purchase`,
  `train-recipes`, `two-jobs`) keep their drivers: they are not migrated, and their runs are not the
  gate's to change. That is the next move — and there the controller is *not* redundant, so its soft
  score *must* become a consideration.

### Result (2026-12-29) — the second migration: folder-scan + big-folders (built)

*Order-of-work step 3, the case where the controller is **not** redundant.
`engine/benchmarks/bench_migrate_folders.py --check`, green.*

Unlike `call-protocol`, nothing here is deletable: folder-scan offers two counting strategies and its
controllers (plus the `big-folders` pack) *choose* between them by score. The migration is faithful —
the migrated run is identical, trace and counts — and it names what the old mechanism provided:

- **A judge for an aggregate.** A consideration is a D23 pattern, so it cannot `COUNT`. The pack's "a
  folder has more than N files" test becomes a **judge** (`ex:isBig`); and the pack's successor
  is exactly that judge — the pack no longer *scores* the shared proposer (rescorers are gone), it
  *signals*, and the base proposer reads the signal. Without the layer, per-file counting wins; with
  it, the batch does. This is the concrete answer to "how a pack steers a shared proposer without
  rescorers" (open Q6): **write a judge the proposer reads.**
- **A floor below zero.** D34 is a *pure ranking* — it takes the best score, negative or not, and
  stops only when nothing applies. A consideration score is squeezed to `(-1, 1)`, so the Normal
  bucket's threshold must sit below the ranking's minimum (`lr:Normal lr:threshold -1`: no floor at
  all). The bench's Part 4 shows a floor at 0 stalls the run: the floor is load-bearing, and it is
  the one thing the new mechanism asserts that the old one did not.
- **Two levels collapse to one sum.** D34's operation score and D36's within-operation score add into
  one consideration total (the pack's `+5` operation score and `+1` within-operation score become
  `+6` on the `countLinesBatch` proposer).

**What it keeps.** The old mechanism is *not* a candidate for deletion here: the ranking and the
aggregate are real work. The honest read is that folder-scan needs **a judge, a floor, and a sum** —
the old two-level controller is *expressed*, not thrown away. (So the "delete what a migration proves
redundant" rule cuts both ways: a migration can also *prove* something is load-bearing.)

### Result (2026-12-29) — the third migration: two-jobs, and the soft score returns (built)

*The case the soft driver was kept for (orchestration.md §9, Phase 2).
`engine/benchmarks/bench_migrate_two_jobs.py --check`, green.*

`call-protocol`'s driver was redundant because only one action ever applied; here **two** apply each
competition — `job:grant` of *A's* frame and of *B's* — so a soft score is what picks between them.
That is the "genuinely returns": the score does load-bearing work, and the migration makes it **data**.

- **The per-requester weight is a sheet fact.** The old model hard-coded the priority as a
  within-operation controller (`job:serveBFirst`, keyed to B); the migration reads
  `?job job:servePriority ?w` as a consideration's `lr:value` on the shared answerer, so "weigh
  independent intentions" is a triple you *write* (`job:B job:servePriority 2`) — the Phase 2 successor
  to *wrap, don't amend*. A third requester, or a new weight, is data, never an edit.
- **The naive driver is a consideration.** `req:pendingFirst`'s `+5` becomes a consideration on the
  answerer — a *constant* here (it only matters against a non-serving op), which is the next finding's
  doing.
- **The explicit stop op is redundant.** The old run ends `stopped` on the empty no-op `job:wait`
  (D21); the action-proposer model stops on its own (nothing above the floor), so `job:wait` is gone.
  This is "stopping is a threshold, not a condition met", made concrete.

The migrated run is unchanged in **moves and finish order** (naive A then B; steered B then A; one
machine slot throughout) — the only difference is the tail: `stopped` on `job:wait` becomes `done`.
That difference *is* the last finding, so the bench asserts it rather than hiding it.

### Result (2026-12-29) — the fourth migration: architect's candidate rank (built)

*The **within-operation candidate rank** (D36) — the one kind the first three left untouched.
`bench_migrate_rank.py --check`, green, on architect's real catalog.*

- **The rank is a consideration with a *value*.** `ar:cheap`'s `BIND(-?cost AS ?score)` becomes
  `lr:consideration [ lr:pattern "?c ar:licenseCost ?cost" ; lr:value "-?cost" ; lr:weight 1 ]`. A
  design that accepts any hosting leaves a genuine tie in the catalog (Keycloak 0 vs Auth0 20;
  Postgres 0 vs RDS Postgres 30), so the rank does real work: the original picks the free components,
  and the migration picks the same.
- **Two levels collapse into one sum.** `ar:serve`'s operation score (3) is the anchor's hard weight;
  `-cost` is the valued consideration; they add into one total, exactly as `folder-scan` found.
- **The value is load-bearing.** Drop the consideration and the tie moves to the *expensive*
  component (the enumeration order decides) — so the bench fails. The value is the numeric feature the
  learner already fits (`bench_fit`), and it has a home.

### Result (2026-12-29) — the fifth migration: the ordered steps (built)

*`lr:steps`, which the table above puts on the throw list. `bench_migrate_steps.py --check`, green, on
the real `hello-channels`.*

- **A step is a for-all cleanup.** `hello-channels` states the idiom in a comment: *"the main pattern
  answers once, and the step deletes the message, one row per triple."* The step is
  `lr:where "?m ?p ?o" ; lr:delete "?m ?p ?o"` — it exists so the main pattern binds only `?m` (one
  answer), and the enumeration lives in the step (D22, `decisions.md`).
- **It becomes two small actions — and no new atom.** The answer stays a proposer; the cleanup becomes
  one **shared** `ex:collect` reading the `lr:replyTo` the answer already wrote (the reply *fact* is the
  marker). Each answer gains a `FILTER NOT EXISTS { ?out lr:replyTo ?m }` guard so it does not answer
  twice while the collect catches up. The model takes two ticks where the operation took one —
  interruptible, the point of a small step.
- **The naive lift is idle.** Move the cleanup into the answer's *own* `lr:delete` and it changes
  nothing — the anchor never binds `?m`'s triples — so the message is never consumed and the answer
  loops on. The step's own `WHERE` was doing the enumeration; that is the control.

### Result (2026-12-29) — the sixth migration: the guards (built)

*The guard (`lr:requires`), the other refactor-list item. `bench_migrate_guard.py --check`, green, on
the tutorial's real unlock.*

- **A guard is a hard consideration.** `tut:introduce`'s
  `lr:requires [ rdfs:label "unlocked in lesson 5" ; lr:ask "… ?k >= 5" ]` becomes
  `lr:consideration [ lr:pattern "…" ; lr:hard true ]`, the anchor being `where` and guard joined —
  exactly as D22 evaluates them together. Blocked in lesson 4, taken in lesson 5: unchanged.
- **A guard with no join key is a cartesian join.** The tutorial's guard reads the lesson, the `where`
  reads the people: the anchor is their product — a global precondition. Cheap here (both sides
  small), but worth naming.
- **The guard's *label* is lost.** The old path could list a matched-but-blocked application with its
  named reason ("blocked by: unlocked in lesson 5"); a hard consideration that fails yields no
  candidate, so the explanation has no home. That is the residue — the one thing to give a home (a
  judge, or the router).

**The migrations, together.** `call-protocol` deleted a redundant driver; `folder-scan` kept a
load-bearing controller (a judge, a floor, a sum); `two-jobs` turned a hand-written priority into sheet
data and dropped the stop op; `architect`'s candidate rank became a valued consideration (two levels,
one sum); `hello-channels`'s steps became a shared collect (no new atom); the tutorial's guard became a
hard consideration (its label the residue). Only the *kinds* are covered; the remaining controller,
`lr:steps` and guard uses wait — example by example. The rule holds throughout: a migration names what
the old mechanism provided, and removes only what it proves redundant.

### Result (2026-12-29) — the old path is removed (built)

*Order-of-work step 3, finished. The mechanism is now the **only** engine.*

With the kinds proven, the old path was deleted: **`controllers.py`** (D34), **`experts.py`** (the
hand-raise router, D41 — its only job was ranking operations for `pick`), the two-level
**`pick`/`choose`** path, the **D33** controller reuse, **`lr:steps`**, **`lr:requires`**, and the
UI/API/CLI controller surfaces. `Engine.step` is now just `decide_actions` + the tool phase; a model
with no action proposer does nothing (there is no fallback).

The **examples were retired**, not migrated: with the **circles** and **waists** review pending they
want rebuilding anyway, so each became a **high-level trace** in
[`example_traces.md`](example_traces.md) and the folders were deleted. Only `call-protocol` still
ships (the new form). The **suite was rebuilt down** — the tests that used the old path or a retired
example are gone and want re-adding against small inline models. *The table above ("What changes in
the engine"), once a plan, is now the state: controllers, steps and the restart paths are gone;
guards are a hard consideration; judges and read sets stay.*

## The two side-notes from the seed

**Boost recency.** When a judge produces a brand-new report, give the action proposer that would
address it a small, fading bonus. In the runtime loop this is natural: a freshly-fired report is
what *wakes* its action proposers, so the boost is simply making a fresh report outrank older ones
for their attention. It must be small, must fade, and must be recorded, so a run can still be
replayed exactly.

**Autobridge.** When a new pack of knowledge arrives, its words must be connected to the boards they
match against. That connection is delicate and, today, hand-made. The seed suggests *guessing* it by
**structural similarity**: if a new word is shaped like an existing one (it connects to the same
kinds of things in the same way), propose that they mean the same, and let a person approve the
guess. This is "bridging by shape", instead of writing every bridge by hand.

## What changes in the engine

This is a restructure, not a rewrite from scratch. Most of the engine is untouched; the change is
that the *choice* layer becomes action proposers, and the *effect* layer stays operations.

| today | under this model | verdict |
|---|---|---|
| store, journal, snapshot, mirror | unchanged | keep |
| security, vocabulary, validity shapes | unchanged | keep |
| derivations (always-on facts) | renamed **judges**; just referenced by name | keep, rename |
| read sets (don't recompute what a change didn't touch) | become the **activation** for the whole loop | keep, promote |
| operations (coarse, opaque, or a tool call) | the **effect** layer: assembled, then executed | keep |
| operations' ordered internal steps (`lr:steps`) | replaced by building the phase with small actions | probably throw |
| guards and postconditions (`lr:requires`, `lr:ensures`) | re-expressed as **hard considerations** / checks | refactor |
| controllers (separate scorers) | **merged into the action proposer** | throw |
| two-level scoring (rank operations, then candidates) | its job is now done by activation-by-judge | throw |
| proposer machinery (triggers, softmax, arbiter, temperature) | replaced by judge-subscription; keep sampling only if we want exploration | **thrown** (retired 2026-12-29) |
| the rescorer net | there is no net: a proposer's score is a flat list of considerations and **one** combine rule, and proposers are compared by taking the best | **thrown** (retired 2026-12-29) |
| wants / intent as data | folds in: a want is a fact a judge writes, read by a consideration | fold |
| the hand-raise router | absorbed into read-set activation | fold or throw |

The headline: the engine's **proposer / rescorer / controller** trio collapses into one kind (the
action proposer) — and the rescorer **disappears entirely**, because a proposer is *simple*: a flat
list of considerations, one combine rule, and a change. What remain are exactly the two roles —
judges and action proposers — plus operations, kept separate as the effect layer and executed on
build exactly like a tool call.

**What replaces steering-by-wrapping.** The old rescorer also let a pack nudge a proposal it did not
own, without editing it. With rescorers gone, steering is done the same way everything else is:
**write facts (judges) that the proposers read, and add competing proposers.** A pack that wants a
different outcome supplies a judge that signals it, or its own proposer, and lets the best action
win — additive, never an edit. (If we also want a shared pack's *weights* to stay personal, the
lighter option is to make a weight an overridable slot — a declared default a user can override.
That is not a rescorer, and it is worth deciding, but it is not required for the model to work.)

**Order of work (so nothing breaks).** Do not throw anything away on day one:

1. add the mechanism *alongside* the current engine — the new kind, the judge-subscription, the
   activation edge — and prove it on the slice we already have (the accrual judge plus its fix);
   **done** (`actions.py`, the tick, `bench_actions`).
2. migrate one small example and check the run is unchanged; **done** (`call-protocol` →
   action proposers, `bench_migrate`, the existing test untouched);
3. then delete what the migration proves redundant, and fold the rest; **started** — the
   `call-protocol` driver is deleted for real (the example ships the migrated form); `folder-scan` +
   `big-folders` is *migrated but not deleted* (the controller is load-bearing — a judge, a floor, a
   sum); `two-jobs` is *migrated but not deleted* (the priority becomes sheet data, the stop op goes).
   The rest is example by example, not wholesale;
4. only then grow the training loop on top.

## What this borrows (so it is a synthesis, not an invention)

Almost everything here is already in the project, reorganized into one picture:

- the old **judge / controller split** ([`reuse.md`](reuse.md)) — now one switch, "does my proposal
  compete";
- **derivations**, which we now simply call **judges** — the always-on, always-current half;
- the **operation + selection** split — the coarse half, and the competing half;
- **utility scoring** ([`policy_engine.md`](policy_engine.md)) — the shape of an action proposer,
  made explicit; and the word "action" comes from there;
- the **read-set work** — the engine's existing trick for not recomputing what a change did not
  touch; now the whole loop's efficiency;
- the **journal of choices** — the sparse training signal;
- the **"mining contrasts"** idea — the dense, example-derived training signal, which already learns
  from about two decisions and then throws the scaffolding away.

The new parts are small and mostly vocabulary: **put the change and its scoring into one role — the
action proposer — whose output is an action** (retiring the current engine's "controller",
"proposer" and "rescorer"); **rename "derivation" to "judge"**; give an action proposer a
**declared list of judges it listens to**; keep **operations** separate as the effect layer,
assembled like a tool call and then executed; write it all as **plain RDF** (no new language); and
make the goal an emergent effect of a prompt and a threshold instead of a declared object.

## Questions still open

1. **How weight update works**: unbounded weights squeezed at the end, or weights literally in 0..1
   with "raise all, then dampen some"?
2. **The aggregation menu**: sum plus one multiplier for hard preconditions is probably enough; the
   utility-systems menu (product, weighted sum, minimum, maximum) is the reference to pick from.
3. **One action or a family?** A proposer can offer one action per match, and if its considerations
   may read the matched values then instances can differ — so a family is allowed. The open part is
   how much of a family's ranking lives in the considerations, versus needing its own proposer.
4. **The prompt's wake-up rule**: which judges does a given prompt wake, and does the active set
   shrink as judges get satisfied?
5. **An opaque operation's declared shape**: since its inputs are built by small steps, it must say
   which inputs it needs and of what kind, so the steps have something to fill.
6. **How a pack steers a shared proposer, now that rescorers are gone**: write a judge the proposer
   reads, add a competing proposer, or make a weight an overridable slot? (The old "a pack steers by
   wrapping" pattern needs a successor.)
