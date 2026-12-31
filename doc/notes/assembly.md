# The tower: machines assembled from waists

> **Design note** — discussion, not a decision. **Not built.** The companion to
> [`rule_triples.md`](rule_triples.md) (the rule *language*): that note settles how a rule is written;
> this one says what a **pack** is and how the whole thing **stacks**.

*Started 2026-12-30, out of "what is a prompt, really?", "what would a pack look like?", and "does the
tower bottom out?". Read it with [`pack_authoring.md`](pack_authoring.md) §1 (a sentence is admissible
iff it parses to a shape; the packs are the grammar), [`waists.md`](waists.md) §3–§4 (facet = port =
signature; the meet and the sum) and §14 (a pack's signature), [`interpretations.md`](interpretations.md)
§2–§3 (a pack names only what it *requires*; a reading projects), [`translations.md`](translations.md) §9
(composition), [`matching.md`](matching.md) §4 (a lift, not a bridge), [`reuse.md`](reuse.md) (support, not
bridges; the closure rule), [`policy_engine.md`](policy_engine.md) §1.7/§1.13 (the soft algebra; the
effects), [`games.md`](games.md) §5 and [`mnk.md`](mnk.md) (the family), [`domino.md`](domino.md) (the
miner), [`conflict.md`](conflict.md) (the choice's home — engineer it or tune it), and
[`algorithm_tools.md`](algorithm_tools.md) §9 (a tool). The seeds that exist are `rules.py`
(the `when / then` language and its direct matcher) and the packs `game` / `grid` / `turn`.*

## 1. The claim

A **prompt** is not a pile of facts and not a program. It is:

> **instructions to *assemble* a machine out of waists, *configure* it, and *point it* at a goal — after
> which the machine runs *autonomously*.**

The engine's **tick** is the running; the prompt is the assembly. "Once set in motion it just runs" is
the whole behaviour: the tick drives to rest (nothing above the floor, or the goal holds), and nothing
has to keep prompting it.

This is not a property of *our* engine — it is what a prompt does to an LLM too (§10). What we would add
is that the assembly be **explicit** (data), so it is checkable, durable, shareable, and small.

And the missing piece is one thing: today the **composition law** lives in code (`taxonomy.py`,
`boolean.py`, `compile.py`). For a prompt to *assemble*, the law must live in the **vocabulary**.

## 2. A pack has three faces and four verbs

A pack is not "concepts here, rules there". It has three faces:

| face | what it is | example (`game`) |
|---|---|---|
| **the machine** | the rules that *run* the concept | whose turn; apply a move; win / draw / over |
| **the assembler** | the rules that *build* a machine of that kind from a description | the landings (§3) |
| **the assembly language** | the **shapes**: what an admissible description looks like, and how a requirement lands into a piece | the description schema |

and it exposes a small set of **verbs** over the same substrate:

| verb | over | how |
|---|---|---|
| **run** | the machine | the tick |
| **assemble** | a description → the machine | the landing rules (a rewrite) |
| **analyze** | the machine + a *question* | the **search** (running is the search with an *action* goal; analysis with a *question* goal) |
| **query** | the description | a **read** (a count is a **tool**) |

The verbs are **not separate languages**. The *vocabulary* is one (the waists); the verbs are a few
**laws over machines-as-data** — which is M+N again, one level up: add a waist, and every verb can talk
about it.

## 3. Worked: the `game` pack and `tic-tac-toe`

**The `game` pack** provides the game *machine* (the rules that run a turn-based game) and the game
*assembler* (the language for describing one). Its **description schema** is a shape — what any game
must supply:

```turtle
game:A_GameDescription  a rl:Shape ;
  rl:requires ( game:Board game:Pieces game:Players game:MoveRule game:WinCondition ) .
```

and its **landings** turn each stated requirement into a concrete piece of the machine, joined on a
**shared coordinate** (a "line of marks" reads the `grid` line coordinate; a mismatch is a lint, not a
shrug):

```turtle
# "the win condition is a line of marks"  ->  land a WinJudge wired to the line coordinate
game:landsWinCondition  a rl:Rule ; rl:law rl:Judge ;
  rl:when ( [ rl:s rl:v:d ; rl:p game:win ; rl:o rl:v:w ]
            [ rl:s rl:v:w ; rl:p game:readsCoordinate ; rl:o game:LineOfMarks ] ) ;
  rl:then ( add [ rl:s rl:v:d ; rl:p game:hasPiece ; rl:o [ a game:WinJudge ] ] ) .
```

**`tic-tac-toe`** is then a **description, not rules** — the machine is assembled for it:

```turtle
ttt:game  a game:GameDescription ;
  game:board   [ a game:Grid ; game:rows 3 ; game:cols 3 ] ;
  game:pieces  ( ttt:mark ) ;
  game:players ( ttt:X ttt:O ) ;
  game:move    [ a game:PlaceOnCell ; game:on game:Empty ] ;
  game:win     [ a game:LineOfMarks ; game:length 3 ] .
```

Each field is a requirement; the assembler lands each into a piece: `game:board` → the grid's cells (and,
if the length-3 lines are a computation, a **tool** derives them); `game:move` → the *place* proposer
wired to `Empty`; `game:win` → the *line-of-marks* judge; `game:players` → the turn cycle bound to the
player list. **No hand-written machine rules in tic-tac-toe** — it *describes*, and the `game` pack
*assembles*.

Two consequences:

- **The description can arrive at runtime.** The landings rewrite a description into the machine *while
  the engine runs* — so the rules can be *given* at runtime, and then it plays.
- **"Cow tic-tac-toe" is the same description** with its *material* changed (eaten grass for a mark) and
  one **reading** ("eaten grass reads as a mark on a cell"). Same assembled machine, a different reading —
  which is why reuse survives a *semantic* change ([`interpretations.md`](interpretations.md) §3).

And the *verbs* pay off: **"is the position won?"** is the **search** with a *question* as the goal (the
present-winner question is just the machine's own judge); **"how many players?"** is a **read** of the
description (a count → a **tool**). Assembly, analysis and querying are three verbs of the same language.

## 4. Assembly recurses; the tower bottoms out

The `game` machine is not itself the bottom: it is assembled from **submachines** — `grid` (a space),
`turn` (whose), its *precedence* (a line is an order), *ownership* (a mark on a cell), *outcome*
(settled). Each of those is in turn assembled from smaller ones, and a submachine is **shared** (`grid` is
in tic-tac-toe *and* four-in-a-row), so the tower is a **DAG of assemblies**, not a tree.

For the whole claim to be *finite and checkable* — "express anything as data" — the recursion must
**bottom out**. It does, at the **machinery** (§5). Any machine is then a *finite* assembly down to the
bottom; nothing is circular.

## 5. The bottom: operations, not a taxonomy of algebras

The recursion bottoms out — but **not** at a set of "fundamental algebras". It bottoms out at the
engine's **machinery**, which is very small:

1. the **triple substrate** — a rule is a *pattern* (a match) and *edits* (a change);
2. the **control** — derive → compete → check → apply, and the step / the search;
3. the **tool seam** — an opaque computation that writes facts.

The engine runs **operations** — a **match**, a **join**, a **closure**, a **tool** — never **axioms**.
So there is **no algebra in the engine**. A *meet*, a *lattice*, a *preference*, a *time* is a **machine**
(rules over data) or a **tool**, not a primitive. (The "meet" one is tempted to reach for is really the
engine's **own** monotone fixpoint — the truth lattice of the derived layer — an implementation detail,
not a domain algebra.)

**A machine is simpler than its concept.** Because the engine works with *operations*, *to a machine* a
lattice is not a partially ordered set with meets and joins (a chapter) — it is a `below` relation and a
closure (two or three lines). The **axioms** are *constraints the data happens to satisfy* — the author's
concern, never the engine's. The concept is the **theory**; the machine is its **minimal operational
shadow**. The abstraction is bigger than any instance, and only the instance runs.

**The spectrum of a machine** — and the simplest is a **table**:

| a machine is | what it is |
|---|---|
| a **table** | data + a read (a hardcoded answer *is* a machine) |
| **rules** | data + rules + a closure |
| a **tool** | an opaque computation |

So "how does this concept compose with that one" is never a question for the engine — it is whatever the
table, the rules, or the tool say.

**The trap.** Deriving a *computation* from *facts* (or a soft readout from hard ones) is the confident-
wrong — a **bridge** where a **lift** was needed ([`matching.md`](matching.md) §4). If it is a
computation, it is a **tool**; the machine must say so.

**Built (probes).** `bench_machine_flow.py --check` (a prompt assembles a flow/mix machine — water + dirt
= mud — and answers), `bench_machine_energy.py --check` (the same flow **gated** on a *tool*: 2 kW powers
A and C, B is left unpowered — **no mud**; 4 kW — mud), and `rules.py` (`step` = one pass in rule order,
`run` = to a fixpoint).

**The machines are Petri nets.** Structurally, a machine is a **high-level (colored / predicate–transition)
Petri net**:

| Petri net | here |
|---|---|
| a place | a **predicate** |
| a token (colored) | a **triple** (`(subject, object)` is the token's colour at place `predicate`) |
| a transition | a **rule** (its pattern = the input places + the binding; its edits = consume / produce) |
| a marking | the **graph** (the set of triples) |
| firing / a firing sequence | one rule's edits / **`step`** |
| the reachability set | the **derived layer** to a fixpoint |
| a transition fires when **enabled**, non-deterministically | the **competition** and the **search** |

So "the state space **closes**" (`waists.md` §4, the effects probe) is just *"the net is **bounded**"* —
finite reachability — and an unbounded facet (`scale`) is an **unbounded** net, which is why the name
space explodes. **Composition is *place-sharing***: two machines compose by sharing a predicate — which is
exactly the "shared coordinate" / the join. (The project already said so: [`vocabulary.md`](vocabulary.md)
§6, *"writes enabling reads = a guarded Petri net … bounded reachability from a seed"*.)

**The language is bounded; the tool is the Turing seam.** A classic Petri net is **not** Turing complete,
and neither is the rule language *as designed*: a safe rule introduces **no new terms** (the head's
variables are all bound by the body; no function symbols), so for a finite domain the **Herbrand base is
finite** and the fixpoint terminates — it is Datalog-shaped, decidable, and deliberately so (D9, D56). But
the **system** is Turing complete, and the reason is one line: **a tool is arbitrary code** (D59). A tool
is a **black-box transition** — a Turing machine plugged in as a transition — so the *whole* is strictly
more powerful than a Petri net, *by delegation*. The escapes that would make the **language** itself
Turing complete are exactly the ones to watch, and each is a leaf we refuse or confine: **minted names**
(fresh terms = function symbols, D8), an **unbounded** facet, and **unstratified negation**. The design
stance: keep the rule surface **bounded and decidable**, and where you cross into Turing completeness,
**say so** — it is a tool, isolated behind the seam (D9), not the language.

## 6. A theory is a machine (the machine is the operational definition)

The floor above §5: you can assemble a machine **over the theories themselves** — a machine whose elements
are **algebras** and whose facts are their **axioms**. So the theory is not kept in the author's head; it
is **data**, and reasoning over it is an operation.

**"What if I take a group and remove associativity?"** — a machine over structures:

```text
has(group, associativity) ; has(group, identity) ; has(group, inverse) ; has(group, closure)   # axioms, as data
minus(group, associativity) -> ?                                                                # an edge, or a table
```

and the answer is a **read** — a *loop*, or whatever the facts say. It can be a **hardcoded table**
(`group − associativity = loop`); a table **is** a machine, the simplest kind. You do not have to *derive*
it; you have to *declare* it. And this is the point: the machine **encodes the definitions**, so the
answer is *declared*, not guessed — **the machine is the operational definition**. ("Is it a monoid? I'm
not sure" is exactly why you build it.)

**The circle of fifths.** The same one machine over keys: elements `C, G, D, A, E, B, F#`; an edge *add a
sharp* (= up a fifth); the question *"C major + two sharps?"* is a **two-step walk** (or a table `+2` from
C) → **D major**. A machine over music; the same verbs.

So the tower **recurses upward** too: a machine over a domain · a machine over machines (the assembler) · a
machine over the **theories** (whose facts are the axioms). The engine's operations are only the *how*; the
*what* can be **anything** — including the theories. Which is why "a machine over the algebras" needs no
special capability: it is the same one — assemble the domain (now structures and axioms), and read.

## 7. Why very different machines compose (the substrate is uniform *and open*)

A game, a budget, a lattice, the circle of fifths are *very different things*, yet their machines compose.
Not because they are alike — because of the **substrate**, which is two things:

- **Uniform.** Every machine is triples + judges + action proposers, so any two are **connectable**: a
  machine's output (a triple) can be another's input (a pattern) *without one knowing the other*. No type
  wall, no pairwise wiring; communication is the state, not a call. In the Petri-net reading (§5),
  composition is **place-sharing**.
- **Open.** This is what buys *dissimilarity*: the **meeting** between two different machines is a
  **coordinate you can add as data** — a binding, or a **reading** that projects one's material onto the
  other's coordinate. Not an adapter in **code**.

The second half is the whole difference. With a **fixed** type system, two very different machines compose
only through an adapter someone *writes* — the integration tax, and it is N². Here the adapter is **data**,
so **dissimilarity is cheap to bridge**, engine untouched. The substrate removes the N² *wiring*; the open
vocabulary removes the N² *meaning*.

But **connectable is not meaningful**: two machines that share a predicate but *mean* different things by it
connect and run and produce nonsense — the confident-wrong, a **bridge** where a **lift** was needed
([`matching.md`](matching.md) §4). A composition *works* only where the shared triple means the same to
both, and it takes two more things beside the substrate: **the control drives it** (the competition and the
search *find* the firing order, so no one writes the schedule), and **the check judges it** (cost and
fidelity, the two verifiers, the ask) — or a spurious composition runs and lies.

One line: **the substrate makes any two machines *connectable*; the open vocabulary makes very different
ones *meetable*; the control makes the composite *run*; and the check makes it *true*.**

## 8. The composition as a machine (the missing piece)

If assembly **recurses** — machines → submachines → … — then the **composition is applied at every level**.
A compiler can assemble *one* level; a recursive assembly needs the composition to be **data**, so the
*same* composition joins parts into submachines and submachines into machines and **stops at the machinery**
(§5).

Today we *have* a composition, in code (`taxonomy.py`, `boolean.py`, `compile.py`). The missing piece is to
lift it into the vocabulary — a **composition machine** (rules that join parts), or a **tool** where the
join is a computation. Then:

- an **assembly** is data (parts + wiring + regulation + goal),
- a **builder** is a pack (meta-rules that lower an assembly into the machine's rules),
- and a machine can **assemble machines** — the closure that makes "assemble at runtime" real.

## 9. Not a general language (the disciplines)

- **No control flow in an assembly.** It selects, binds, regulates, points — the autonomy is the engine's.
  Add a loop and it has become code.
- **A new part is a waist; a new control is a tool.** The instruction set (select / bind / regulate /
  point) is fixed; the vocabulary grows.
- **Regulate, don't reach in.** A machine orchestrates its submachines by *deriving the coordinates they
  score and gate on*, or by **preempting with its own move** — never by editing them.

## 10. The LLM parallel

A prompt that states a game's rules and asks an LLM to play is *exactly* this architecture, with two
things left implicit:

| here | the LLM |
|---|---|
| the waists | the concepts in the model's weights |
| the assembly (parts + wiring + regulation + goal) as data | the rules prose |
| the builders (meta-experts) | the model assembling in context |
| the tick | the forward pass |
| the journal | the growing context |

So it is *not black magic* — it is assemble-and-run in a language of shared concepts. The three things we
would do differently are the three the explicitness buys: **assemble once and run** (not re-read the rules
every step), **check it** (form and meaning, not "looks like it's playing"), and **share it** (a pack, not
fragile prose).

## 11. Falsifiers

- **The tower does not bottom out.** If expressing a corpus keeps needing new **engine** features (not
  assemblies), the machinery is growing and the bet has failed — the meter of §5.
- **A lift that is a bridge.** A pack that "assembles" by deriving a soft readout from hard facts, or a
  computation as a rule, is the confident-wrong — the *join* was never met.
- **Assembly that is a program.** An assembly that needs a loop, a branch, or a computation to land is
  code wearing data's clothes; it must be a tool, named as such.
- **A machine that cannot be described.** A game a person can state but whose requirements do not land
  into pieces (a missing shape, an unmet join) is a missing **part** — an honest *ask*, not a silent
  patch.
- **Analysis that lies.** A "won" reported past the search's bound without saying so; the honest outcome
  is *unknown within N*, and a full solve is a **tool** that says so.

## 12. Open

1. **The composition's home.** Is the composition law a **machine** (rules that join parts) or a **tool** —
   and how it carries cost and fidelity ([`shape_surface.md`](shape_surface.md) §5).
2. **The landing vocabulary.** How a *requirement* is written so a landing can match it, and how a piece
   is *emitted* as data (the "assemble at runtime" mechanics).
3. **The regulation in an assembly.** Whether an assembly *declares* the gates / score coordinates /
   priorities of its parts (§9), or leaves them to the parts.
4. **The verbs' homes.** Are `assemble` / `analyze` / `query` *packs*, or faces of one "language" pack —
   and which are libraries (in-engine) rather than engine features (D16).
5. **The machinery, tested.** Run the meter (§5) over a real corpus (the [`games.md`](games.md) /
   [`mnk.md`](mnk.md) family first): how many *machines* vs how many *engine changes*.
6. **Boundedness, checked.** The safety condition is *the net is **bounded*** (§5, a finite reachability,
   D57). The lint that a model is a bounded net — and the honest report when it is not — is the sibling of
   the read-set lint.
7. **The first slice.** Lift **one** composition out of code and into the vocabulary — re-express
   `boolean` or `taxonomy` as rules *in the language* (or as a **table**) — the premise of assembly-as-data.
