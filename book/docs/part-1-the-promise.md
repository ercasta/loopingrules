# Part I — The promise

Three small ideas, and then everything else follows from them. Read this part first, and slowly: the
rest of the book assumes it.

---

## 1 · A sheet that argues with itself

This machine begins with an ordinary idea, taken unusually seriously: **the state of the world is a set
of small statements, and nothing else.**

A spreadsheet looks a little like this. Each cell says one thing — that this cost is 40, that this
total is the sum of that column — and the sheet as a whole is just all those little statements side by
side, with the sums following along. The sheet does not keep its "current situation" in a secret place.
Look at the cells, and you know everything.

This machine does the same, one size more general. Instead of cells in a grid, it keeps statements of
the form *subject → relation → object*: `file13` *has extension* `txt`; `folderA` *has been scanned*;
`goal1` *is reached*. A statement like that is called a **triple**, and a pile of triples is the whole
state. The sheet you see on screen *is* that pile.

Then comes the turn. Around the sheet sits a crowd of tiny rules. Each rule may read the sheet and, if
the moment is right, add or remove one or two statements. These rules are called **operations**. A rule
does not run on a schedule, and does not know the other rules exist; it is simply *possible* or *not
possible* right now, depending on what the sheet says.

So when the machine moves, it is always in the middle of an argument. One rule says *now I can*. Another
says *so can I*. The engine picks one, lets it speak — **one change, and no more** — and then the whole
crowd looks again at the slightly different sheet and starts over.

A spreadsheet computes by a fixed recipe. This machine computes by a standing argument, and the argument
itself is made of statements you can read.

!!! note "Where the story stops"
    "Argue" is a metaphor, and a loose one. Nothing in the machine weighs, doubts or convinces. At each
    step the engine asks a mechanical question — *which rules match the sheet right now?* — and scores
    the answers. The argument has no arguer.

---

## 2 · The smallest move

Look at one operation — the whole of it:

```turtle
ex:classifyFile a lr:Operation ;
  rdfs:label "classify file" ;
  lr:where "?file a ex:File ; ex:name ?name .
             FILTER NOT EXISTS { ?file ex:extension ?any }" ;
  lr:insert "?file ex:extension ?ext ." .
```

Read it as three parts. **What it acts on:** a thing that is a file and has a name. **The condition:**
this file does not yet have an extension — that is what `FILTER NOT EXISTS` says, "no such statement is
on the sheet". **The change:** give it one.

That is all the rule knows. It does not know why it exists, what happened a moment ago, or which other
rules are waiting. It cannot act unless the sheet happens to be arranged for it — and then it can act,
and only then.

We are used to thinking that a clever program is a large program. This is the reverse. Each move is
deliberately too small to be clever, and the cleverness, if there is any, lives somewhere else: in the
crowd, not in the rule.

Two habits keep each move small. It is **local** — it looks at a small neighbourhood of the sheet, not
the whole of it. And it is **declarative** — it describes *what* must be true and *what* changes, never
*how* to find those things or in what order to do them. The machine works the rest out by matching.

!!! note "Where the story stops"
    An operation is not an agent that decides to fire. It *cannot* fire: the engine asks whether its
    pattern matches, and matching is a database query, not a choice. Deciding is the crowd's business —
    *which* moves are possible, and which one wins — never one move's.

---

## 3 · Nothing is hidden

A machine that makes decisions has to answer one question honestly: *why did it do that?* The most
common way to fail is to hide part of the answer where the sheet cannot see it — a counter in the code,
a "last time we did this", a flag on some object that is not a statement. Then the same visible state
can produce two different decisions, and nobody can say why.

Here is the rule this machine keeps instead: **everything a rule is permitted to depend on is a
statement on the sheet.** If a rule cares about something, that something is a triple. There is no
second place to look.

The payoff is not elegance; it is that a run can be replayed exactly. Every change the machine commits
is written down in a **journal**, one entry per step, as the statements it added and the statements it
removed. Throw away the current state, rebuild it from the starting sheet plus the journal, and you get
the same state back. Nothing depends on the road not taken.

Here is one real entry, from a run of a small example:

```
TX .
H time "2026-12-27T10:39:07+00:00" .
H kind "tick" .
H label "grant the machine" .
H bindings "?frame=job:aFrame" .
D <https://example.org/job#aFrame> <https://loopingrules.org/ns#status> <https://loopingrules.org/ns#Pending> .
A <https://example.org/job#aFrame> <https://loopingrules.org/request#answer> "true"^^<http://www.w3.org/2001/XMLSchema#boolean> .
A <https://example.org/job#aFrame> <https://loopingrules.org/ns#status> <https://loopingrules.org/ns#Done> .
A <https://example.org/job#A> <https://example.org/job#holds> <https://example.org/job#Machine> .
TC .
```

One step. It removed one statement, added three, and named itself at the top. Nothing about "where we
were" lives anywhere but here.

!!! note "Where the story stops"
    "Everything a decision depends on is on the sheet" is true of the *policy* — the rules and their
    scores. It is not a claim that the machine keeps no other state at all: the engine may hand the
    rules a few computed, read-only facts (the time of a step, a place in the journal), and the journal
    itself is state. The honest version is narrower, and still strong: **the sheet, plus facts computed
    from the sheet, are the only things a rule may read — and none of it is private to a rule.**

---

*Next: the shared board those rules read and write, and where the world outside it comes in.*
