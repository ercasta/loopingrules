# Part VIII — Machines that build machines

Everything in this book so far arrived ready-made. The vocabulary was given, the moves were given,
the judges were given, even the packs were given. A person wrote them; the machine loaded them; then
it ran. That does not scale, because if every new machine has to be written by hand, the machine has
helped build nothing new — it has only run what we already knew how to say.

This part is about the machine's answer, and it may be the least obvious idea in the whole design: **a
machine can be *described* instead of written, and assembled out of parts that already exist —
sometimes while it is already running.** The thing that assembles it is not a new kind of engine. It
is a pack like any other, made of the same small rules.

---

## 1 · The idea: a machine you describe, not write

Recall what a pack is (Part II): a complete feature, shared as plain statements — a few operations,
some judges, some shapes. A pack can carry three faces, and naming them plainly is most of the idea:

- **the machine** — the rules that *run* a concept: whose turn it is, how a move applies, when someone
  has won;
- **the assembler** — the rules that *build* a machine of that kind;
- **the assembly language** — the **shapes**: what an admissible description may say, and how a
  requirement turns into a piece of the machine.

The middle thing an assembler builds from is a **description**: the machine's *requirements, filled
in*. A game's description says the board is seven by six, the win is four in a row, the pieces fall.
It is **not yet a machine** — nothing runs from a description — but it is also not nothing. It is the
whole machine, stated, waiting.

The assembler's job, done once, is small: read the description, and for each requirement **land a
piece** — emit the rule, or name the tool, that the machine needs there. What is left over is not a
crash but a question: a requirement with no piece is an **ask**.

Why this matters is where the design's whole bet shows up. Everywhere before, the *law of composition*
— how two concepts join — has lived in the engine's own code. Here it moves out into **data**. The
engine does not grow a new feature per machine; it keeps one loop and gains a **part**. Add a machine
and the loop is untouched. That is the same accounting the design has kept all along — the sum of the
parts, not their product — now applied one level up, to the machines themselves.

And the three faces come with four **verbs**, all over the one substrate: **run** a machine (the
tick), **assemble** one (a description → a machine), **analyze** one (ask a machine a question — the
search), and **query** the description (read a count off it — a tool). They are not four languages.
They are a few laws over machines-as-data.

**Dynamic** is the word in this part's title, and here is why. Assembly is not only a step you take
before the run. Because the assembler is itself a pack, a *running* machine can reach for it: a judge
notices that the run is stuck or broken, an intervention move fires, and an operation (or a tool)
performs the assembly — a coarse, one-shot, irreversible change, approved and written to the journal
*before* it commits. So the machine can build a machine in mid-run, and repair one that has gone
wrong. Building and mending are the same move, aimed at different states.

!!! note "Where the story stops"
    "Assembled" is literal: the pieces are ordinary rules and judges, and they *are* the machine once
    they are loaded. There is no assembly "mode" and no new engine class — the assembler is a pack,
    and a different assembly strategy is a different pack with the same role. And the machine does
    **not** rewrite itself: the *act* of assembling is a tool, run on an occasion, approved and
    journaled; its product is data the tick then runs exactly as it runs everything else. A
    requirement that cannot be landed is not patched around — it is an ask.

---

## 2 · The pipe: one sentence, one description, one machine

The whole thing is a pipe with three stages: **a sentence → a description → a machine.** The middle
stage is the pivot, and both of its neighbours are the *same move*, run in opposite directions.

A person's sentence meets the machine's vocabulary: each pack declares the words it understands and
the slots it will accept. It is also **routed** first — a **command** to a machine that is already
running, a **question** to an ask, a **description** on to be assembled — so one front door serves
running, asking and building. And the sentence resolves against those words into a **description** —
the requirements, filled in. The assembler then takes that *same* description and matches each
requirement against what the packs **offer**, yielding a **piece**. Whichever way it faces, the move
is the same one: match, at a cost, compose, check — and when the vocabulary is silent, **ask** rather
than guess.

| | the parser (a sentence → a description) | the assembler (a description → a machine) |
|---|---|---|
| the input | a span of words | a requirement |
| matched against | the pack's **words** | the pack's **offers** |
| the output | a requirement | a piece |
| on a gap | an ask | an ask |

The two directions also share **one vocabulary**: the term the parser *writes* ("the pieces fall") is
the very one the landed rule later *reads*. One word, used up and down the pipe — which is what lets
a single idea be stated once and understood in both directions.

Here it is moving. Step through it, or press play:

<div class="lr-anim" data-scene="pipe" data-autoplay="true"></div>

<noscript>
  <p><em>The diagram above needs JavaScript. In words, the pipe runs in eight steps:</em></p>
  <ol>
    <li>It starts with one sentence, in ordinary words.</li>
    <li>The machine resolves it against the packs already loaded: the words a pack declares are the whole
        vocabulary the sentence can land on.</li>
    <li>What comes out is not a machine, but a description: the machine's requirements, each filled in. A
        requirement left unstated is an ask, never a guess.</li>
    <li>The assembler reads the description and lands a piece for every requirement — it is a pack, made of
        the same small rules.</li>
    <li>One requirement lands as a rule: a judge that reads a value the description carries.</li>
    <li>Another lands as a tool: the rule language cannot count, so a computation is named as a tool.</li>
    <li>The pieces are ordinary rules and judges; put together, they are the machine.</li>
    <li>Then the tick runs it — nothing was written for this game; it was assembled.</li>
  </ol>
</noscript>

And here is the real end-to-end, pasted from the machine's own benchmark (trimmed where a line was
just another game move). The prompt is one sentence; the description falls out of it; the board is
computed by a **tool** and the move landed as a **rule**; and the assembled machine then plays the
game *identically* to the hand-written app. A prompt that leaves a requirement unstated names it as an
ask, and no machine runs:

```text
prompt: 'A board seven by six, four in a row, and the pieces fall.'
-> board 7 by 6: True   length 4: True   pieces fall: True
the description (7 triples) is the intermediate -- no machine yet

the tool derived 584 triples -- equal to the shipping board: True
the rule landed the playable judge: True   unmet requirements: []

the parser wrote `game:falls` on the move; the landed judge reads `game:falls` on the
board -- the same term, up and down: True

assembled: 15 moves -> done;  shipped: 15;  identical: True
  develop   c_3_0   by alice
  develop   c_3_1   by bob
  ...

prompt: 'A board seven by six, and four in a row.'
the description names a move but not how a piece is placed -> unmet: ['falls']
first tick 'done', moves 0
-> the assembler reports the missing requirement; no machine runs: True
```

Read the last block twice. The honest end of the pipe is not a confident guess at how a piece is
placed; it is a statement that the description left that requirement open. The machine is allowed to
grow only in the direction of **asking**.

!!! note "Where the story stops"
    This lowering is deliberately **lexicon-first**: the words are declared as data, and the resolver
    is a small fixed loop over them — no learned model and no embeddings. That is the claim under
    test, and it is stated as a falsifier: *if lowering a sentence needs a learned model rather than
    declared words plus a cost plus an ask, the bet fails.* The parser here is a prototype, not a
    shipped feature. And the pipe has a second, unbuilt half — a prompt that **edits** a machine
    rather than creates one (change a value, add a gate, swap a part). That is the same move aimed at
    **repair**, and it is this part's frontier.

---

## 3 · Landing a piece: three grades

The assembler's whole job is to turn one requirement into one piece. Where the piece's *body* comes
from gives three grades, and the boundary between the last two is the shape of the rule language
itself:

- **select** — the piece is canned: a fixed rule or judge, emitted exactly as it was written;
- **bind** — the piece is one *generic* rule, and the value it reads is **copied in** from the
  description as an ordinary fact;
- **compute** — the piece is a **tool**, because the rule language cannot count.

<div class="lr-anim" data-scene="grades"></div>

<noscript>
  <p><em>The diagram needs JavaScript. In words: each requirement lands a piece in one of three
  grades — select (a canned rule), bind (one generic rule plus a value copied from the description),
  or compute (a tool).</em></p>
</noscript>

**Bind is the grade that pays**, and the proof is small. The machine's two shipping games —
tic-tac-toe and four-in-a-row — each carry their *own* rule for "which cells you may play", because
one thing differs between them: whether a piece **falls** to the bottom. Landed as *select*, that is
two canned rules. Landed as *bind*, it is **one** rule plus a value: the description says
`falls false` or `falls true`, the landing copies the value onto the board, and the same rule reads
it.

The value is load-bearing. On a 3×3 board, `falls false` makes nine cells playable; `falls true` only
the bottom three. Both assembled games then play *identically* to the hand-written apps, and a
description that omits the value lands **nothing**. What was a difference between two machines became
**data a rule copies**, instead of a branch or a second canned piece.

**Compute is the grade for anything that must enumerate or calculate.** Four-in-a-row is assembled
from a description that carries **only the numbers** — seven columns, six rows, four in a row. The
board's 584 facts — its cells and its lines — are derived by a **tool**, while the move is landed as
a rule, side by side in the same description; the derived board equals the hand-written board triple
for triple, and the assembled game wins on its derived line. The rule to keep: a landing that must enumerate or
calculate is a tool, **named as such** — never a query spliced together from a template, which is
code wearing data's clothes.

There is a fourth outcome, and it is not a failure to hide: **nothing lands**.

<div class="lr-anim" data-scene="ask"></div>

<noscript>
  <p><em>The diagram needs JavaScript. In words: a sentence that says nothing about how a piece is
  placed leaves a slot open; the assembler reports that requirement as an ask, and no machine
  runs.</em></p>
</noscript>

A requirement that finds no piece is reported as an **ask** — the requirement, stated plainly as the
thing that could not be decided — and no machine runs. This is the same discipline the machine keeps
at every seam (Part VI): it may grow in the direction of *asking*, never of *guessing*.

!!! note "Where the story stops"
    A landing is small on purpose: a rule, or a **named** tool — never a program in disguise. *Bind*
    copies a value as a fact; it does not pass a parameter into code. And a *compute* landing is a
    one-time bridge: the tool runs when the machine is built, and what it produces is ordinary rules
    the tick then runs like any other. Nothing about a landing is new engine machinery — the engine's
    run is unchanged; the assembler only writes rules.

---

## 4 · Assembling while it runs

Everything so far could sound like a build step: describe, assemble, *then* run. But the assembler is
a pack like any other, so a **running** machine can reach for it. That is the "dynamic" in the title,
and it takes no new mechanism — only the ordinary roles the engine already has, in three beats:

- a **judge** notices the trouble — the run has come to rest with its goal unmet, a state has come
  back around, or a shape is violated;
- an **intervention move** fires — the machine's override bucket, the same bucket that holds the
  loop-breaker, whose whole job is to act when ordinary preference must not win;
- an **operation, or a tool, performs the assembly** — because "build a machine" is a coarse,
  one-shot, **irreversible** change, it must be the coarse seam and not a fine move.

That last beat is the **commit**, the point of no return, and so it is **approved, journaled, and
checked before it commits**. A runtime assembly also changes the run's version, so it must enter the
journal, or replay breaks. The content stays data — the parts and the rules — so the loop stays pure:
the engine *runs* the assembled machine but never writes its own rules.

Done once, the assembler's job is **six small steps**, and every one is an ordinary operation over the
same substrate:

1. **Inventory** — read the packs' signatures (what each *provides* and *requires*) and find the
   unmet requirements. Resolution is *monotone* (a newer provider only adds names, never redefines
   one), so this is a greedy pick, not a backtracking solve.
2. **Land** — for each requirement, land a piece (§3).
3. **Glue** — where a provider and a requirement are stated in *different shapes*, insert a
   **reading**: a small rule that reads one shape as another. Its cost is the edit distance in a fixed
   alphabet — *swap* (exact), *collapse* (lossy), *interpose* (invented). A cost-0 glue is just a role
   binding, the degenerate case.
4. **Adapt** — when a reading is not enough (neither side may name the other, or a second consumer
   needs the same projection), lift the glue into an **adapter machine**: a shared pack both sides
   name.
5. **Check** — the connections, in two tiers. **Form**: the glue sits in the safe composable fragment,
   and the reads and the state space stay bounded. **Meaning**: apply the glue to a sample and confirm
   it preserves the coordinate. A connection that connects but *lies* is refused or asked, never
   silently merged.
6. **Configure** — emit the machine *and its configuration surface*: the handful of values the
   assembled machines introduced — a caution, a preference, a threshold — each with a default.

That last step is the quiet payoff of the machine's rule to prefer engineering to tuning: assembly
**names** the few run-time values, so the run itself stays mostly silent.

And when a machine goes wrong, the same assembler gives a **repair ladder**, whose rungs are exactly
the four homes a choice can live in:

| rung | the repair | where it lives | a new machine? |
|---|---|---|---|
| 0 | damp a recurring edge (the loop-breaker) | structure, in place | no |
| 1 | change a value — a gate, a caution, a threshold | configure | no |
| 2 | re-assemble — swap a part, land a submachine, re-glue | assemble | yes (the assembler) |
| 3 | invent a part | ask, or a named tool | an ask |

Rung 0 is the simplest repair machine — no new machine at all. Rung 2 is "a machine that fixes
machines", and it is not a new capability, because a machine *about* machines is the same one. Rung 3
is the rung that must stay honest: a repair that invents a part instead of **asking** has crossed the
line.

!!! note "Where the story stops"
    The engine does **not** self-modify. The content of an assembly is data the engine merely runs;
    the *act* of assembling is a tool, run on an occasion, and its product is ordinary rules. A
    runtime assembly is *sanctioned* exactly because it is explicit, approved and journaled — the
    promotion the machine elsewhere refuses to do silently. And "dynamic" is a capability, not a
    habit: if a corpus needs the assembler to fire mid-run *often*, the static part is too weak — that
    is the falsifier, not a feature.

---

## 5 · The tower

A machine is assembled from submachines — whose turn it is, the space of cells, the rules of winning —
and each of those is assembled from smaller ones, and so on.

<div class="lr-anim" data-scene="tower"></div>

<noscript>
  <p><em>The diagram needs JavaScript. In words: two apps (tic-tac-toe, four-in-a-row) are descriptions
  assembled from the same submachines (turn, grid, game), which are themselves assembled from the
  machinery — the triple substrate, the fixed control, and the tool seam. One grid serves both apps,
  so the tower is a DAG, not a tree.</em></p>
</noscript>

For the claim to be finite and checkable — "express anything as data" — the recursion must **bottom
out**. It does, but not at a set of "fundamental ideas". It bottoms out at the **machinery**, which is
very small: the triple substrate (a rule is a match and a change), the **control** (derive → compete →
check → apply), and the **tool seam** (an opaque computation that writes facts). The engine runs
*operations* — a match, a join, a closure, a tool — never *axioms*. So there is **no algebra in the
engine**: a meet, a lattice, a preference, a time is a machine or a tool, never a primitive.

Two things follow, and both are worth stating plainly.

**A machine is simpler than its concept.** To a machine, a lattice is not a partially ordered set with
meets and joins (a chapter of mathematics) — it is a *below* relation and a closure, two or three
lines. Only the instance ever runs; the axle is smaller than the wheel. The concept is the *theory*;
the machine is its minimal operational shadow.

**A theory is a machine.** Because the axioms are just data, you can assemble a machine *over*
theories: "take a group and remove associativity" is an edge or a table, and the answer is a read. The
circle of fifths — add a sharp, go up a fifth — is the same one machine over keys. Reasoning *about*
the algebras needs no new capability; it is the same loop over facts.

There is a precise reading underneath all of it: the machines are **Petri nets**. A place is a
predicate, a token is a triple, a transition is a rule, and the marking is the graph. Then *composition
is place-sharing* — two machines compose by sharing a predicate, which is exactly the "shared
coordinate", the join — and "the state space closes" is simply "the net is **bounded**". The language
is deliberately bounded and decidable (no arithmetic, no fresh names); the *system* is Turing-complete
only by delegation, because **a tool is arbitrary code** — the one escape, isolated behind the seam
and named as such.

!!! note "Where the story stops"
    That the recursion bottoms out is a design claim with probes behind it, not a theorem; its
    falsifier is the *meter* — how many machines versus how many **engine changes** it takes to
    express a corpus. The Petri-net reading is a way to *see* the machine, not a second
    implementation. And the bounded, decidable language is a **choice**, held only by refusing the
    three escapes — fresh names, unbounded facets, unstratified negation — and confining
    Turing-completeness to a tool, where it can be honest about being code.

---

*Next: where all of this ends, and what the machine will not do.*
