# Part IV — The judges

A move changes the world. But some of what we want to *know* is not a change at all — it is a
consequence of how the world already is. "This folder has twelve text files." "This project is over
budget." The machine has a rule for these, and it is not a move, because it does not compete.

---

## 1 · A rule that reports

A **judge** is a rule that writes facts and keeps them current. Where a move proposes a scored *change*,
a judge proposes a plain *report*, and the machine writes every report, all the time. Because a judge
does not act, many judges can be "on" at once without ever competing.

A judge is a query that produces triples — and it may use the full power of the query language, counting
and grouping included, which a move may not. Counting is the classic example: "the number of `.txt` files
per folder" is one line.

Its output is called the **derived** layer. Three properties make it what it is:

- **Kept current, never stored.** The machine recomputes a judge when, and only when, a change touches
  what it reads. The result is never written into the journal — a consequence is not a decision — and
  deleting the whole journal and replaying still gives the same derived triples, because they are a pure
  function of the state.
- **Nothing is retracted, because nothing is asserted.** A number that stops being true simply stops being
  computed. There is no rule to remove it and no way for it to go stale. This is how the machine gets
  current consequences *without* the hard problem of truth maintenance.
- **Everyone sees it.** Once derived, a triple is ordinary. A move, an operation, a shape or the screen
  reads it like any triple that was always there.

The cost of a run of judges comes back as a single number: in the folder example, adding two judges took
a tick from about 7.6 to 10.6 milliseconds — not free, and paid only where a judge's inputs actually
change.

!!! note "Where the story stops"
    "Reports" is a figure of speech; a judge is a query over the state that the engine runs on a schedule
    set by read sets. It has no opinion and no timing of its own. What makes it feel like a report is
    only that its result is always equal to the truth of the moment.

---

## 2 · A view, not a fact

The temptation is to make *every* interesting thing a judge. The design says no, and the distinction is
worth stating plainly:

> **A view answers from what you already have; an acquisition obtains what is not there.**

A judge is the right home only when the answer is a **pure**, **cheap**, **narrow**, **shallow** function
of the state that should be **always current**. A total, a count, a comparison — those are views.
Anything that has to *go and get* something — a measurement, a search, a person's judgement, anything
with a timestamp you actually care about — is an **acquisition**. You obtain it once, on an occasion, as
a real change written on the board, and you retract it explicitly when it is no longer true.

The test is a sentence, not a rule of thumb: if the answer must **survive** — if it is a snapshot you
want to keep — it is an acquisition, even if a view could compute it. "How many turns have been played"
*as a fact of now* is a view. The same question *as an answer that was given at a moment* is a
snapshot, and only a move may write it.

And there is one graceful failure built in. If a derived triple would break one of the shapes that guard
the state, it simply **disappears**, with the reason shown, and comes back when it is valid again. It
never blocks a move. The derived layer yields; the authored state does not.

!!! note "Where the story stops"
    The distinction between view and acquisition is a *policy*, and it is a proposed one: today the
    machine computes judges eagerly, whenever their inputs change, whether or not anyone is reading. The
    design to compute them only on first demand is written down but not built. Right now, an unread judge
    is still paid for.

---

## 3 · Judges over judges

A judge may read another judge's triples — they run in order, so a derived fact can feed a second one.
This is how the machine turns a small declaration into a whole hierarchy of consequences.

The example worth keeping is a *category*: "a sparrow is a bird, a bird is an animal." Written once as
facts, the machine compiles the relation into judges — one small rule per step of the chain — so that
anything that reads the view simply sees "the sparrow is an animal" without a single rule mentioning
sparrows. A model with no such hierarchy compiles no judges and runs exactly as before.

What is forbidden is the loop: a judge may not read its own output, not even through another judge. The
chain has to be a directed order — each rule reads only what ran before it — so the machine evaluates the
whole stack in one pass and never needs to iterate to a fixpoint. A cycle is refused when the model is
loaded.

This is a real limit and a deliberate one. It is why the machine can promise that a run of judges
terminates, and why a derived fact is never in doubt about its own value.

!!! note "Where the story stops"
    "Judges over judges" is a stratified stack, not recursion. A consequence that genuinely feeds back
    into itself — the kind of thing a spreadsheet's circular reference warns about — is not something the
    machine can express as judges at all; it would have to become a sequence of moves, with the work of
    staying consistent done by the rules.

---

## 4 · A judge that is code

Some consequences are not one query. A reachability, a closure, a matching, a traversal — these are
awkward or impossible to write as a single query, and trying to write them as a chain of moves makes a
correct thing run very slowly (one tick per step). For that, a judge may be **code instead of a query**.

An algorithm judge declares the slice of the board it is allowed to see and the facts it will write. The
engine hands it exactly those triples and takes back exactly those facts; the result joins the derived
layer and is kept current like any other. A chain of sixty nodes, whose closure a move-per-step approach
would crawl to in about sixty ticks, comes back complete — all 1830 facts — in a single evaluation.

Two things about it are chosen with care. First, its **output is not checked against the shapes**: an
algorithm may build through facts no shape would accept, and the design keeps them, because the point of
the tool is to compute a large structure the shapes were never written to admit. The *effect* is still
bounded — the facts go to the derived layer, never the journal — but the content is not. Second, because
this is code, it runs **only once the reader has approved that exact file**, pinned to the file's bytes;
change the file and the approval is withdrawn. And the honest label: this is not a sandbox. It bounds what
the code may *change*, not what it may *compute*.

!!! note "Where the story stops"
    An algorithm judge is code, and the machine's promise elsewhere is "no user code, only pure data"
    precisely so that models can be shared safely. The algorithm judge is the honest exception: it is code
    the reader must personally trust, and it is kept out of what a model can carry to you.

---

*Next: what the board remembers about time.*
