# LoopingRules — a society of small rules

**A semantic spreadsheet.** The state is a pile of statements — *subject → relation → object* — and a
crowd of tiny rules changes it, one small scored step at a time. Nothing is hidden: every step is
written down, a run can be replayed exactly, and the machine can always show its work.

It is small on purpose, and almost everything surprising about it comes from the *organization* — the
crowd — not from any one rule. This book explains how it works, and why it is shaped the way it is.
It is written in the spirit of Marvin Minsky's *The Society of Mind*: one idea to a chapter, each
resting on the one before.

## Why you should keep reading

A workflow describes **one path**. Every new case needs a new script, and the meaning of the data gets
lost in the glue code. LoopingRules turns this around: the state is a knowledge graph with explicit
semantics, and the moves are small, local and reusable.

But that is the *pattern*. What I have not seen elsewhere is a **cycle**:

> **A person, in ordinary language, at run time, causes a *machine* to be assembled from a
> *description* — and the same engine then runs it.**

A prompt comes in; the first thing it meets is the **router**. It matches the words against the packs'
**vocabulary** and the **machines already on the sheet**, and routes **by vocabulary and context** —
to the **assembler** (a **description**, which builds or changes a machine) or to an **assembled
machine** (a **command**, delivered to it). So the system works by **assembling a machine at run
time**, and then **driving it**:

<div class="lr-anim" data-scene="frontdoor" data-autoplay="true"></div>

<noscript>
  <p><em>The diagram needs JavaScript. In words: a prompt meets the router. It routes by vocabulary and
  context — a description to the assembler (which builds or changes a machine), or a command to an
  assembled machine. So the system assembles a machine at run time and then delivers commands to it.</em></p>
</noscript>

Four things happen at once, and they are the thing to watch:

- **at run time** — the assembly happens while the system is live, not as a build step;
- **user-driven** — a person steers it, in ordinary words;
- **assembled from a description** — the parts are data; the system *lands* each requirement into a
  piece, it does not run code;
- **and then it runs** — the assembled machine is executed by the same engine, by the same tick.

### How it is different

Every *ingredient* here is old — production systems, blackboards, Petri nets, Datalog, utility AI,
model-driven engineering, controlled natural language — but the neighbours each close only *some* of
that cycle:

| | at run time | user-driven | a machine from a description | then runs |
|---|:--:|:--:|:--:|:--:|
| **LoopingRules** | ✓ | ✓ | ✓ | ✓ |
| an LLM prompt / agent | ✓ | ✓ | ~ hidden in the weights | ✓ |
| live programming (Lisp, Smalltalk, hot reload) | ✓ | ✓ | ✗ you write code | ✓ |
| self-adaptive systems (MAPE-K, OSGi) | ✓ | ✗ the system drives it | ~ the parts are code | ✓ |
| model-driven engineering / low-code | ✗ a build step | ~ | ✓ | ✓ |

The two closest are **LLMs** and **live programming**, and neither assembles a machine from a
*description*: the LLM keeps it implicit in its weights, and live programming is code you write
yourself. The systems that *do* assemble from a description — model-driven engineering, low-code — do
it **offline**, as a build, not from a person's words while the thing is running.

### What it is not

- **It does not think ahead.** No planning and no lookahead: it takes the best move available *now*
  and repeats. When the design wants search, search is a *tool* off to the side.
- **It does not rewrite itself.** Nothing in a normal run grows a rule; a person assembles and
  ratifies. The engine runs what it is given.
- **It does not guess.** Where it cannot proceed — a word it does not know, a requirement it cannot
  land — it **asks**, and the ask is itself made of statements.
- **It is honest about the edge.** The cycle above is the *design and the frontier*: today the
  assembler runs as a build verb, and the whole book marks what is built and what is still a bet.

!!! quote "The house rule"
    **A story may be a story; a number must be a run.** Prose here is allowed to be prose. But every
    claim about how the machine *behaves* is backed by a real run, pasted as it came out — and every
    place the metaphor strains is marked, in a short note that closes each chapter: **"Where the story
    stops."**

## Read on

This page is the pitch. The [Overview](overview.md) is the map of the machine and of the book — its
parts, one tick, and where the ideas fit. The parts are the deep read; **[Part I · The promise](part-1-the-promise.md)**
is where to start. And the [appendix](state-of-the-machine.md) is the re-runnable evidence behind the
claims.
