# Games, and what the system adds over a game engine

> **Design note** — discussion, not a decision. The probe is built (`bench_slide.py --check`).

*Written 2026-12-29, out of the pack-bootstrap and the m,n,k exercise ([`mnk.md`](mnk.md),
[`ask.md`](ask.md), [`waists.md`](waists.md), [`patterns.md`](patterns.md) §2/§5). Games are the
system's clearest testbed — crisp moves, crisp wins — so they are the honest place to ask what the
system is *for*.*

## 1. The question

Would building tic-tac-toe *here* beat building it on a **game-engine library**? Concretely: would this
system let you do something a library makes hard — e.g. *"tic-tac-toe, but players may place **or
move** their tokens"*?

## 2. The honest split

| | a game-engine library | this system |
|---|---|---|
| **speed** | compiled, fast | SPARQL per tick — much slower |
| **state** | arbitrary structures | triples (a real constraint) |
| **search / lookahead** | minimax, alpha–beta, recursion | **none** — forward, tick by tick; D38 refuses cycles |
| **rules** | code | **data** (RDF + SPARQL + SHACL) |
| **derived facts** | you *call* functions | they *are facts* every rule reads, kept current |
| **AI** | hand-coded evaluation | **scored proposers** competing, tuned by weights (data) |
| **questions** | you build an event system | **requests/answers** are first-class ([`ask.md`](ask.md)) |
| **reuse** | import code; the author fixes the extension points | **packs, byte for byte** ([`mnk.md`](mnk.md): four packs shared by two games) |
| **sharing / trust** | ship a binary | rules are data — no code, no trust boundary (D9) |
| **inspection** | logs you add | query, diff, replay, **explain** each tick |

**The verdict:** a library gives you a **game**; this gives you a **rule universe you can reshape,
query, share and mix**, and it pays for that in speed and expressiveness. For "a good tic-tac-toe", the
library wins outright. The system's bet is only interesting when the "game" is really *a decision
problem over knowledge*.

## 3. The "taking turns" waist

`turn` is already the waist-in-waiting: **ports** (`tn:turnOf`, a `tn:Move`), an **algebra**
(alternation — derived from the moves, no stored toggle), and a **thin join** (a domain says what a
*move* is). Formalizing it (naming the three, moving the alternation into a declared stage) is worth it
**when a second, non-game consumer needs it** — a chores roster, a review pipeline. Not yet: rent.

## 4. The place-or-move probe — what actually happened

`bench_slide.py` plays a **slide** (move one of your own tokens into the cell that completes a line,
instead of placing a new one) on the real m,n,k packs, and compares it to the ordinary *place*:

```
slide (the variant): winner Alice=True  moves=6  a token slid into the line=True
place (the control): winner Alice=True  moves=7  (one more move: a new token)
```

Both times the **same `gm:judgeWin`** fired — the derived layer does not care *how* a token arrived. It
reads `?m gm:cell ?c ; tn:by ?p`, so a move-semantics change is local. And `gm:winningCell` (the
threat judge) was **reused unmodified** — the slide aims at the same derived "the mover completes a
line here".

**What this shows:** the composition is real. The move is **one `lr:ActionProposer` node**; the
derived layer, the threats, and the whole `game`/`grid`/`turn` chain are reused.

## 5. The finding (the caveat)

**"Place or slide" is degenerate:** placing always works, so the slide changes nothing about who wins.
A *meaningful* variant must **restrict** placing (say, only on the opening). And *that* **forks the
`game` pack** — because the pack **bundles its judges (win/draw/over/threats) with its moves
(winNow/block/develop)**. So the change can no longer be an added layer; it must copy the pack.

**The lever is factoring.** If the pack were split — `game-judges` (the derived layer) and `game-moves`
(the proposers) — then a variant with *different moves* would reuse `game-judges` byte for byte and add
its own moves. That is the same lesson [`waists.md`](waists.md) §14–15 and [`patterns.md`](patterns.md)
§2 reach from the other side: **name the interface, so the axis you vary is a separate artifact.**

So the honest answer to §1: **yes, the system makes rule *additions* cheap and composable, and rule
*changes* cheaper than code — but only as cheap as your packs are factored. A library hides the move
semantics in code, so you fork there; here you fork a *data pack*, which is cheaper, inspectable and
shareable — but still a fork.**

### The corners variant — the cost, measured

Take your sentence: *"you may only place on a corner; then you may slide a token, or place a new one in
a free corner."* `bench_corners.py --check` builds it on the real packs and counts the edits:

1. mark the four corners (**4 triples**, knowledge);
2. one line in `playable` (`?cell a ttt:Corner`);
3. one `slide` ActionProposer.

**Three edits for the rules** — and to *ask* **"where can I put my next token?"**:

4. one judge deriving `ttt:legalMove` (**+1 node**), which **reuses `playable`**, so the answer
   **cannot drift** from the moves.

**Four data edits; the packs `turn` / `grid` / `game` / `requests` / `boolean` reused byte for byte; no
engine change.** And the two *design* consequences come back honestly, because the system only runs the
rules you wrote: each token is **born** on a corner and then **moved**, so the **birth zone** is four
cells / two players = two tokens each — under optimal play no line of three forms, **a draw** (skip a
placement and the opponent takes a third corner and wins); the *birth zone* is the one data knob to
widen — and **a slide is always applicable, so the tick never rests** (it needs a stop
rule). Cheap rules; the game design is still yours. That is the honest answer to "one sentence changed
the rules": *the system makes the change cheap and the question free; it does not make the game good.*

## 6. Where the system is *decisively* different

Precisely where a library has no answer, because the problem is not a game:

- **Rules that span domains** — a "move" that is a *shell command*, a "board" that is an *architecture*
  ([`expert_cooperation.md`](expert_cooperation.md)), an "opponent" that is a *policy*. One rule set.
- **Rules you edit live and share** — the model *is* triples; you reshape the game in the sheet, and a
  whole rule set is a `.lr.zip`.
- **Rules you can *ask*** — "is there a fork?" is a `req:Request` a pack answers; the question is data.
- **Goal / condition-driven forward chaining** — you *state* what's wanted (a request, `lr:reached`),
  and the engine applies whatever applies until nothing does. Not a search — a **production system over
  declarative rules** — and the *same* facts serve the game, the audit, the plan.
- **Explainability** — every tick says *why* this move won.

## 7. Where the library wins

Speed, arbitrary state, and especially **search**: the system has no recursion or fixpoint (D38), so
lookahead (minimax, "the opponent's best reply") is *not* natural here — the AI is heuristic scoring,
not planning. For *playing* a game well, a library wins.

## 8. Where it stands

Two probes are built: `bench_slide.py --check` (a slide composes over the shared derived layer; the
control shows place and slide reach the same win) and `bench_corners.py --check` (the corners variant —
four data edits, the free question, and the two design consequences it surfaces). **Next, if the axis
matters:** factor the `game` pack into judges and moves (the finding of §5), so a move-semantics variant
reuses the derived layer byte for byte.
