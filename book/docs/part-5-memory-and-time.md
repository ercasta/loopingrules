# Part V — Memory and time

A judge is a pure function of the state, which means it can say what *is* but not what *just happened*.
Yet many decisions want exactly that — "the last change was a commit", "we have been here before". This
part is about the machine's two memories: a short one it computes, and a complete one it writes down.

---

## 1 · What just happened

There is a chapter in Minsky's *Society of Mind* about **K-lines**: a memory that does not store a fact
but *re-awakens a past state*, by turning on the very agents that were active then. The machine has a
small, literal version of this, and it is one of the clearest places the metaphor was already true.

The machine keeps a **ring of the last events** — the most recent entries of its journal — turned into
triples you can read like any other. The ring is off unless a model asks for it, by declaring a memory and
a size. When it is on, the ring holds, for each recent event: which position in the journal it was, what
kind it was (an add, a removal, a modification), the places it touched, and the actual triples that
changed — restated in the machine's own vocabulary, so that even a triple that was *removed* survives in
its slot as a record.

That last detail is the subtle one. The board no longer holds a fact that was deleted, but the memory
does. The memory is the backup.

Any rule can read the ring: a judge can notice that the last change was of a certain kind, a move can
condition on what just happened, a shape can see it. And it is kept current *incrementally* — only the
one new event and the one event it pushes out are touched — so the cost is a flat few milliseconds per
tick whether the ring holds sixteen events or two hundred and fifty-six.

The first thing the design wants to read it is a **loop-breaker**: a rule that notices the *state* has
recurred — not that a move repeated, but that the world has come back to where it was — and intervenes
from the override bucket. That is a computation awkward to do in a query, and a natural one for an
algorithm, so the ring and the algorithm judge are built to be used together. That reader is the next
thing to write, not something that ships today.

!!! note "Where the story stops"
    Minsky's K-lines *re-awaken a mental state*; this ring merely *reports recent changes*. Nothing is
    re-activated — a rule that reads the ring reads triples, like always. The resemblance is real but it
    is a resemblance, not an implementation of the theory.

---

## 2 · Nothing is lost

Behind the ring is the machine's real memory, and it is not a ring at all: it is a written record of
every change, kept forever.

Each step — every tick, every edit, every tool result, every undo — is appended to a journal as one
entry: the triples it added, the triples it removed, and a small header naming the step. The journal is
append-only; the machine never rewrites it. The authoritative state is **the starting sheet plus a replay
of the journal**, and nothing else. Throw away the current state, rebuild it from the start and the
journal, and you get the same state back.

Three things fall out of this that a person can feel:

- **Saving is automatic.** Nothing is ever "unsaved"; the state is the journal, and the journal is
  written as it happens.
- **Undo is honest.** Undo does not reach back and delete from the journal. It computes the inverse of the
  last change and *appends* that, so the record of what happened stays whole. You can undo across a
  restart.
- **Any past moment can be rebuilt.** The machine can reconstruct the state as it was at any journal
  position — not the live sheet, but that moment — and check its reconstruction against a fingerprint. So
  a decision made last week can be re-opened with exactly the state it saw.

The one concession to cost is a periodic **snapshot**: every so often the machine writes down the current
state, so a replay starts from the snapshot instead of the beginning. Delete the runtime folder and the
project is back at its seed — which is also the "start over" button.

!!! note "Where the story stops"
    "Nothing is lost" is true of *this* machine's record, within a project, on your disk. The journal is
    verbose — every step a full entry — so a long run is a large file, and that is a known cost of the
    guarantee, not a bug. And a fidelity caveat: replay needs the same model and the same answers from the
    outside world; a tool that behaved differently today would not replay identically, which is why tool
    results are recorded too.

---

*Next: how a sentence in your own words meets the machine's vocabulary.*
