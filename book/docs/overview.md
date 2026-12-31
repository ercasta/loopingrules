# Overview — the machine at a glance

**LoopingRules is a semantic spreadsheet.** Its cells are not numbers but *statements*: a thing, what
it relates to, and to what. A pile of such statements is the whole state — you can read it, and the
machine keeps it consistent, works out what *follows* from it, and changes it one small, scored step
at a time.

This page is the one-page map. The [parts that follow](part-1-the-promise.md) are the deep read: one
idea to a chapter, each resting on the one before.

## The parts

Everything the machine runs is built from a handful of small pieces.

| piece | what it is |
|---|---|
| **the sheet** | the state: a set of statements, and the only thing a run ever writes |
| **moves** | tiny rules that each propose one small change, scored by how much they want it |
| **judges** | statements that *follow* from the state — a count, a sum — kept current like a spreadsheet's formulas |
| **operations** | coarse acts, built up move by move, then run once when all their inputs are present |
| **packs** | complete features — rules, shapes, facts — shared as plain statements |
| **tools** | the one way to touch the outside world; every call needs approval |
| **the journal** | every change, kept: the memory, and undo |

## One tick

The machine moves by a fixed loop, and the loop is the whole of its behaviour.

<div class="lr-anim" data-scene="machine" data-autoplay="true"></div>

<noscript>
  <p><em>The diagram needs JavaScript. In words: one tick is derive (judges report what follows),
  compete (small moves score), check (the winner is tested against the shapes), apply (one change is
  committed) — then it repeats, and every change is written to the journal.</em></p>
</noscript>

## The core idea: a machine that builds machines

A **pack** is a complete feature shared as plain statements, and one of the things a pack can carry is
worth knowing before you read on: **a machine can be *described* instead of written, and assembled out
of parts that already exist — sometimes while it is already running.**

The pipeline is short. A **prompt** in ordinary words meets the **router** first: matching the packs'
**vocabulary** and the **machines on the sheet**, it routes by **vocabulary and context** — a
**description** to the **assembler** (which builds or changes a machine), or a **command** to an
**assembled machine**. A description becomes the machine's **requirements, filled in**, and the
assembler **lands** each requirement into a **piece** of the machine. The parser and the assembler are the *same move*, run in opposite directions, over **one
shared vocabulary**; and where the vocabulary is silent, the machine **asks** rather than guesses.

<div class="lr-anim" data-scene="pipe" data-autoplay="true"></div>

<noscript>
  <p><em>The diagram needs JavaScript. In words: a sentence is resolved against the packs' words into a
  description; the assembler lands each requirement as a rule or a tool; the pieces are the machine; and
  then the tick runs it.</em></p>
</noscript>

[Part VIII · Machines that build machines](part-8-machines-that-build-machines.md) takes this apart: the
three grades of a landing, the ask, assembling while it runs, and the tower of machines assembled from
machines.

## How to read this book

Read it front to back. The chapters are short on purpose, and each assumes the ones before it. Every
claim about how the machine *behaves* is backed by a real run, pasted as it came out; where the
metaphor strains, a short note closes the chapter — *"Where the story stops."*

| part | what it introduces |
|---|---|
| **[I · The promise](part-1-the-promise.md)** | Why a crowd of small rules at all: the sheet, the smallest move, and the rule that nothing is hidden. |
| **[II · The board](part-2-the-board.md)** | The shared ground the rules read and write — state and knowledge — and how the world outside gets onto it. |
| **[III · The society of moves](part-3-the-society-of-moves.md)** | What *can* happen, what *should* happen, and how one voice wins each step. |
| **[IV · The judges](part-4-the-judges.md)** | Rules that only report: statements that are *consequences*, kept current by the machine. |
| **[V · Memory and time](part-5-memory-and-time.md)** | What just happened, and the journal that loses nothing. |
| **[VI · Reading the world](part-6-reading-the-world.md)** | One sentence meeting many domains, reading one shape as another, and when to ask. |
| **[VII · Growing](part-7-growing.md)** | Learning a rule from watching, and the vocabulary that grows with use. |
| **[VIII · Machines that build machines](part-8-machines-that-build-machines.md)** | Describing a machine instead of writing it, and assembling it from parts — even in mid-run. |
| **[IX · The honest edge](part-9-the-honest-edge.md)** | Where this machine ends and the metaphor begins. |

There is also an [appendix](state-of-the-machine.md): the re-runnable evidence behind the book's claims.

*Start reading: [Part I · The promise →](part-1-the-promise.md)*
