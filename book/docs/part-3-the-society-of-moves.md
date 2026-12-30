# Part III — The society of moves

Here is the crowd. A **move** is a small, scored proposal to change the board. Many are awake at once;
each has an opinion about how much it wants to happen; one wins each step. This part is about the moves,
how they are ranked, and what a step looks like.

---

## 1 · Many small moves

A move is built out of three small pieces, and nothing else.

**Matches.** A move lists a few patterns over the board. Each pattern that matches contributes something
to the move's desirability. This is where a move says *what it looks for*.

**Weights.** Each match carries a weight. Most matches contribute their weight when they match; a match
that carries a *value* — a small sum like "the gap between the two numbers" — contributes its weight times
that value. And a match marked **hard** is not a preference at all: if it does not match, the move does
not exist. A hard match is how a move states a **precondition**.

**A squeeze.** The contributions are combined (by a sum, or one of a few other small rules) and squeezed
into a range between −1 and 1 — monotonically, so a bigger score still means more wanted, and a score of
zero means "at rest". This is what makes two moves comparable.

That is a **utility machine** in miniature, in the sense of utility AI: score every option, take the
biggest. Two things fall out for free. A precondition is just a hard match — there is no separate idea of
"gate" to invent. And the score is *readable*: you can point at each match and say exactly what it added.

Here is that last property doing real work. Suppose a move wants to fix a wrong number, and a *value*
measures how wrong it is. With a plain match, the move contributes the same amount whether the number is
off by 10 or by 60 — so a tie, broken by an arbitrary first. With the value attached, the same move
contributes `0.1 × gap`, and it fixes the larger error first. The run below is from the machine's own
benchmark: the boolean move scores `0.1`, the valued one `0.5`, and given two errors of 10 and 60 the
valued move takes the bigger one.

!!! note "Where the story stops"
    A move is not an agent that *decides* anything. It is a rule that reports a score for one specific
    change in one specific state. It has no memory of what it did before and no view of the other moves.
    It cannot fire itself; the engine wakes it, reads its one number, and moves on.

---

## 2 · Buckets, and where the goal went

If the only rule were "best score wins", one class of move could never work: the move whose whole job is
to *intervene*. A loop-breaker, a stop, an urgent recovery — these must not be outbid by ordinary
preference. So every move also carries a **priority bucket**, and the engine takes buckets in order.

The rule is short: **the highest bucket that has an applicable move wins; within that bucket the best
score wins; and each bucket has its own floor.** Two buckets are enough — a **normal** bucket for ordinary
work, and an **override** bucket for interventions that must not be outbid. A bucket is a *priority*, not
a veto: it only decides what is considered first. Validity is a separate gate entirely.

The floors matter more than they sound. A score is squeezed to lie between −1 and 1, so a floor left at
zero would refuse every negative score — and some real decisions are *rankings that go below zero*. The
folder example's normal bucket had to be set to a floor of −1, no floor at all, or the run stalls. The
floor is load-bearing.

And now the quiet part: **there is no goal.** Nothing declares a target. A run is *started* by a state —
a few triples placed on the board — which wakes some moves; the moves act, round after round; and the run
continues **until nothing scores above its floor**. We humans look at that resting point afterwards and
call it "the goal being reached". The machine never had the goal. It had a drive that decayed to rest.

!!! note "Where the story stops"
    "Goal" and "drive" are our words for the shape of a trace. An old model could end in two ways — on an
    authored *stop* move, or when nothing at all applied. In the move-based engine those collapse: a run
    ends when activity falls below the floor, so an explicitly authored stop is often redundant. The
    machine stops because there is nothing more it wants; it does not stop because it knows it is finished.

---

## 3 · One voice at a time

A step — the machine calls it a tick — is a loop with three filters, and the filters are what keep it
cheap.

1. **A change wakes the judges that might care.** Every rule declares a **read set**: the small list of
   facts it looks at. When something on the board changes, only the rules whose read set it touched are
   woken. A rule that reads nothing relevant does not run.
2. **A judge that fires wakes the moves that listen to it.** A move names the judges it reads. A judge
   that found something wakes the moves that named it; a judge that found nothing wakes nobody.
3. **The woken moves each propose, and one wins.** Each computes its score; the engine takes the highest
   bucket that has an applicable move, the best score within it, above its floor — and commits that one
   change. Then the loop begins again, on the slightly different board.

The order is fixed, so the same state always yields the same choice: ties go to a stable order, not to
whichever row the database happened to return first. That is what lets a run be replayed.

One honesty point matters here. Unlike an operation (below), a **move is not checked against the shapes**
when it commits. The reason is that getting to a valid state can mean passing through an invalid one — a
half-built plan, a price with no cost yet. So a move's *effect* is bounded (it goes through the same
small templates, writes only the board) but its *content* is not guarded; protected knowledge is the one
thing it may not delete. The run is simply recorded as having been unvalidated at that step.

!!! note "Where the story stops"
    "Wake" and "listen" describe an index of read sets, not attention. And "one voice wins" is not a
    negotiation: no move is aware that it lost. The society has no meeting; there is only a change that
    happened to score highest this time.

---

## 4 · The small change and the opaque operation

Almost every move's change is tiny: one fact added, one removed. This is on purpose. A small change
touches a small read set, so the next filter is cheap; a small change is easy to undo, easy to explain,
easy to learn from.

But some work is not worth chopping into steps — a big update, a call out to a tool, anything that would
be far too slow to do piece by piece. That is an **operation**: one declared, coarse act that commits all
at once. The two are different things, and the machine keeps them apart.

| | the small move | the operation |
|---|---|---|
| what it is | one fact added or removed | a large update, or a tool call |
| who proposes it | a move, competing on score | nobody — it is built, then run |
| when it runs | one step among many | one declared step |

The part that ties them together: **an operation is assembled, then executed, exactly like a tool call.**
Move after move places the operation's inputs on the board — a train here, a seat there — and when
every required input is present the operation is *ready*, and the engine runs it in a single step. A
booking, for example, gets built from a train and a seat and then *runs*. Nothing ranks the operation:
there is no score over operations at all. The moves decide; the operation just effects.

This is why the machine can look, from the outside, like both a fine-grained society and a coarse
workflow. It is the society all the way down; the coarse steps are just operations the society has
finished building.

!!! note "Where the story stops"
    "Assembled" is literal: the inputs are ordinary triples that sit on the board until they are all
    present. It is not a call stack holding an incomplete frame. And an operation, once ready, does not
    compete — it is run as deterministically as a tool call, which is the one place the machine acts
    without a vote.

---

*Next: the rules that only report — the judges.*
