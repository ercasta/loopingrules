# Part II — The board

Part I said the state is a pile of triples and a crowd of small rules argues over it. This part is about
the pile itself: what is on it, what its names are worth, and how the world outside gets onto it.

---

## 1 · The board

Everything the machine can see is one **view**, and the view has four layers stacked into one readable
surface:

| layer | what it holds | can it change? |
|---|---|---|
| **the sheet** | the current state — the triples the run has built | yes; it is what the rules change |
| **knowledge** | facts that sit beside the state and are never edited during a run | no |
| **derived** | consequences the machine computes from the first two (Part IV) | recomputed, never stored |
| **memory** | a short tail of what just happened (Part V) | recomputed, never stored |

A rule never gets to choose which layer it reads. When a rule looks at "the sheet", it is really looking
at all of this at once. That is deliberate: a rule that counts the files in a folder should see the
folder's totals (a consequence) without being told they are special.

The two layers worth pausing on are the **sheet** and **knowledge**, because the difference between them
is the difference between *changing* and *knowing*.

- The **sheet** is the state. A rule may change it. It is the only thing a run ever writes.
- **Knowledge** is read-only. It is loaded from plain files and sits beside the state; nothing a run does
  can alter it, and it is never written into the journal. A pack of shared facts, a hierarchy, a table of
  allowed values — knowledge.

There is no special file format for any of this. A project is just a folder of small text files full of
triples, and the machine sorts them by *what they say*: this subject is an operation, that one is a shape,
this one is an operation proposer — everything left over is knowledge. A **pack** is the same thing shipped
as a unit — a folder of triples that adds new rules, new shapes and new knowledge at once.

!!! note "Where the story stops"
    "The board" is one word for four graphs. They are kept apart on purpose — only the sheet is ever
    written, only knowledge survives a reload unchanged — and a reader that needs to know which layer it
    is looking at can always ask. The metaphor flattens a distinction the code does not.

---

## 2 · Names that stay put

If you write down every step of a run — and this machine does (Part V) — then the steps have to be able
to *point at things*. A step that says "give the file an extension" had better name a file that still
exists when you read that step back next week.

So the machine has a small rule about names: **at runtime, nothing is anonymous.** When a rule or a tool
needs a new thing, the machine mints it a stable name of the form `gen:3f2a9c1e` — short, unique, and
written into the journal like any other name. When you type a blank node (the `_:x` of Turtle) into the
sheet, it becomes a promised name the same way. Nothing in a run is a nameless thing that vanishes.

This is why **knowledge may not contain blank nodes**. Knowledge is reloaded from its files at every start,
so a nameless thing in it would be a *different* thing after each load; a name has to be written down to
be the same name twice. Definitions are allowed blank nodes, because nothing in the journal ever refers to
a definition.

The payoff is the whole point: because every runtime name is stable, a run can be replayed, undone, and
reconstructed from its log, and every reference still lands. A name is a promise that the thing will be
there.

!!! note "Where the story stops"
    Minted names are not meaning, only identity. `gen:3f2a9c1e` says nothing about what the thing *is* —
    two runs that reached the same state by different routes will have minted different names for what a
    person would call "the same" file. Names survive a replay of one run; they do not make two runs agree.

---

## 3 · The world outside

A pile of triples cannot, by itself, look at a folder or ask a model a question. Something has to reach
out of the machine and come back with facts. The machine calls that a **tool**, and the only tool so far
is the shell.

A call is itself just triples on the board: a request to run a command, marked pending. The engine runs
it between ticks — never in the middle of a decision — and writes the result back as triples: the exit
code, the output, the status. So "count the lines in this file" is a triple that asks for `wc -l`, and the
number that comes back is a triple too. A tool that prints a structured answer can declare it and its
output is added straight to the sheet as triples.

The one thing that makes this safe is that **every call needs approval**. Autopilot pauses and waits for
a person to say yes — unless the command matches a **trusted template** the person has already agreed to,
like `wc -l < '{}'`, where each quoted argument is a hole and nothing may be appended to the command.
Crucially, trust belongs to the *reader*, not the project: the templates live in your own file on your own
machine, scoped to the project's path, so a shared model cannot bring its own approvals. A model can ask;
it cannot grant itself the right to act.

!!! note "Where the story stops"
    The engine is not choosing *whether* to reach the world; it is only ever asking. And a tool is a
    dumb pipe: it returns facts, never a decision. Where a fact comes from is not the machine's business;
    what to do about it always is.

---

*Next: what the crowd of small rules actually is — the moves, and how one of them wins.*
