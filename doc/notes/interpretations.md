# Interpretations: searched readings over a free state

> **Design note** — partly built: the delta stack (`store.DeltaStack`), `Engine.search`, its
> **wiring into the tick's fallback** (`Engine._search_unstall`), and the judges running on the read
> state (so a reading can wake a judge). Discussion, not a decision.

*Design note, 2026-12-30, out of the tic-tac-toe / cow-game conversation. It answers one question —
**how does a pack's rule reach material it does not name?** — with: the state is free, a **meaning is
a reading** (a translation), and the engine **searches** the readings, which are **authored**. Read it
with [`matching.md`](matching.md) (a cost, not a distance), [`translations.md`](translations.md) (a
reading, not a fact), [`rule_ir.md`](rule_ir.md) (the composable fragment), [`waists.md`](waists.md)
§14–16 (the pack signature; the circles), [`hubs.md`](hubs.md) (the role binding this replaces),
[`games.md`](games.md) §5 (why the `game` pack forks), [`domino.md`](domino.md) (action proposers —
the shape a translation borrows), and [`policy_engine.md`](policy_engine.md) §1.18–1.19 (a lens; a
projection never competes). The pieces that already exist are `engine/loopingrules/translations.py`,
`engine/loopingrules/fragments.py`, and `store.Overlay`; the probe is
`engine/benchmarks/bench_search.py` (to be written).*

## 1. There are only packs

Everything is a **pack**. The code distinguishes a *project* — a pack that carries a **sheet**
(state) — from a *pack*, but that is the only difference, and it is a mechanical one. There is no
"domain": a so-called domain is just a pack. So a game is a pack that **leverages** a pack of
coordinates.

The universal interface is therefore the **pack signature** — the concepts and rules a pack
**provides** and the ones it **requires** ([`waists.md`](waists.md) §14) — and "does this pack fit?"
is a lint: a required name nobody provides (an unanswerable request), a provided name nobody requires
(no rent). (Today the loader has `lr:extends` / `lr:library` and a conflict check; a provides/requires
manifest and a content-pinned version lock are the open gap, [`pack_authoring.md`](pack_authoring.md)
§3.)

## 2. The claim

A pack's **material** stays in its **own** words — it never has to rewrite its data into the
vocabulary of another pack. But the boundary between two packs *is* crossed by a **translation**, and a
translation **names the concepts of the pack it requires** (that is its target). So the honest
statement is not "no pack names another pack's words"; it is:

> **A pack names the words of the packs it requires, and never the words of the packs that require
> it.** A framework pack is agnostic to the packs built on it; each pack built on it names its
> framework.

Within that:

- the **state is free** — any triples; any pack may transform it however it likes, even
  destructively (replace tokens with cows, a board with grass, add a fence);
- a **meaning is a reading** — a *translation* projects the state onto a **concept** ("this is a
  mark on a cell");
- **belonging** to a coordinate is a **property of the read** — a reader *recognizes* structure, and
  what it recognizes is what belongs. Nothing is declared to be a dimension; a reader finds it;
- the engine **searches the readings** — it forks over the possible interpretations, explores each,
  and backs out of the ones that dead-end.

This replaces the **role binding** (one pack declares that a predicate *is* another pack's role) with
a **reading** (a pack *projects* its material onto another pack's coordinate). A role binding is the
**degenerate case**: a reading of cost zero.

The two worked cases:

- **the cow game.** Tic-tac-toe is reshaped into "each player has one cow, a turn means the cow eats
  the grass under it, and a row of eaten grass wins." The **board** and the **lines** are reused
  unchanged; only the *material* changes (a token → eaten grass). The line logic fires because
  "eaten grass" **projects onto** the same "mark on a cell" coordinate the token did.
- **cows, grass, a fence.** A different reshape, with *no* cells and *no* lines. Here the board
  readers **stop** — not because anything was forbidden, but because there is nothing left for them
  to recognize — and a *different* reader recognizes "an enclosure."

So reuse is not a mapping between two vocabularies (a *bridge*); it is a **projection** onto a shared
coordinate, and the boundary of reuse is simply **whether the transformation preserved the
coordinates a reader needs** — a read, decided at runtime, not a constraint imposed up front.

## 3. Packs leverage packs, and a pack's judge reads through its translation

There are no "concepts here, conditions there" packs: **every pack provides concepts *and* rules** (and
the judges, action proposers and actions to work with them) — a concept with no rule is nothing. Packs
differ only by **level**: one provides a **framework**, and a pack that leverages it provides an
*instance* within it. Worked down the tower:

- **`geometry`** provides the geometry — points, cells, directions, lines — with rules about them (a
  line is a straight run of cells) and a judge for a cell's centrality.
- **`games`** *leverages* geometry. It provides a **framework for games**: the concepts of a *game*, a
  *rule*, a *phase*, a *turn*, an *outcome*; rules about them (a game is turn-based; a game has
  phases; a rule applies to some phases; a game ends when won); and the machinery to work with it — for
  instance a **judge for a rule violation**.
- **`tic-tac-toe`** *leverages* games. It provides a **specific game** within the framework: its rules
  (a line of three wins; an empty cell in a live game is playable), its board data, and the
  **translation** from its material (tokens on cells) into the framework's concepts (a mark on a cell).
- **`cow-game`** *leverages* games. It provides its own rules and its own translation (eating → the
  mark).

So a judge states its rules **over the concepts in play** — and *where those concepts live depends on
where the pack boundary is drawn*: they may be the judge's own pack's concepts, or the concepts of the
packs it requires. Where a pack's **material** and those concepts are not the same words, a
**translation** the pack provides joins them (a token reads as a mark). Today `gm:judgeWin` names its
concepts directly — `gm:cell`, `tn:by`, `gd:hasCell` — so a variant that reads the board differently
has nothing to swap; and together with the pack's own moves, that is why it **forks the pack**
([`games.md`](games.md) §5). The design **separates** the reading into its own authored
**translation** (its own `lr:Translation`, its own pack if it is shared).

The ways a pack can supply the projection, cheap to dear:

| how the pack supplies it | uses a name? | cost |
|---|---|---|
| **use the coordinate's name directly** (write `gd:hasCell`, `gm:cell` — what tic-tac-toe does today) | the providing pack's coordinate name | exact, zero |
| **declare a role binding** (my predicate *is* the coordinate) | the coordinate name | zero |
| **declare a translation** (my *structure* projects onto the coordinate) | the coordinate name | small, and reported |
| let the other pack **recognize** it with no anchor at all | none | search; the "inference the author did not write" risk |

The first three share one thing: the meeting point is a **coordinate name**, and the *projection* is
the requiring pack's. The last — recognition with no anchor — is what the search is for, and it is
also the confidence risk ([`hubs.md`](hubs.md) §7): so it proposes or asks, never silently refills.

**The framework/instance boundary.** What is a *framework* rule (about any game — a game is turn-based,
a rule applies to a phase) versus an *instance* rule (about this game)? A judgement, with a **second
consumer** as the signal: the framework notion belongs to the framework pack only once a second game
needs it ([`patterns.md`](patterns.md) §6, rent).

## 4. A translation is a micro pass

A translation is a **micro pass** — the compiler frame from [`translations.md`](translations.md) §2:
*match a shape → check it is legal to read it → rewrite → carry the invariant*. Two things make it
the right unit here:

- **The invariant is "no fact changes."** A translation writes to an **overlay**, never merged
  ([`translations.md`](translations.md) §4). So a reading is *speculative* by construction — which is
  what makes the search cheap.
- **It borrows the shape of an action proposer** ([`domino.md`](domino.md)): a small, self-scored
  move — here, a move in *interpretation* space. So a **translation proposer** is the guided,
  competing chooser of readings, exactly as an action proposer is the chooser of moves.

**Composability, and the consolidation cache.** A translation must live in a **safe, composable
fragment** — the conjunctive, Datalog-shaped core (F0–F2 in [`rule_ir.md`](rule_ir.md) §3). That is
what lets chains of readings be **consolidated** offline into direct, composite translations
([`translations.md`](translations.md) §9). The cache is the point: at runtime a single *step* can be a
composite covering a long authored chain, so the search's **reach is far more than the per-step bound
N** — the cache buys reach without depth.

## 5. The search

The engine searches the readings. The mechanism is ordinary **depth-first search with chronological
backtracking** (the shape of SLD resolution), over a tree that is **virtual**, because every step is a
delta on an overlay and nothing touches the sheet.

- **State.** A **stack of deltas** over the sheet; the state at depth *d* is the sheet with the stack
  up to *d* applied, folded to an `Overlay` (`store.DeltaStack` -- the base is never copied).
- **Step.** A delta from a *reading* (a translation's CONSTRUCT) or from a *move* (an action
  proposer's `lr:delete` / `lr:insert`, built in the overlay). Both are reversible; both push — and a
  move's own score only *orders* it, the search explores them **all**, not just the tick's winner.
- **Choice point.** The applicable choices — the readings and the actions that apply — enumerated in a
  **deterministic, score-ordered** list. The order must be canonical so a run replays (D52).
- **Cursor.** Each node remembers which alternatives it has tried and **advances on backtrack**: after
  alternative *i* fails, take *i+1*, never *i* again. This is the literal "do not choose the same path
  again" — and it is why the search **cannot** be the tick's argmax, which would always re-pick the
  same winner and so could never move sideways. (The deterministic ordering habit already exists —
  `enumerate_applications` sorts applications by parameter tuple, so "ties go to the same application
  on every run".)
- **Surrender.** The floor action: when a node has nothing to do, it fires, and the engine **pops
  exactly the latest delta** — back to the *immediate* parent, whose cursor then advances. Popping one
  step at a time is what makes it a **tree** walk; popping the whole branch would only ever retry the
  first path.
- **Visited set.** A state seen anywhere in the tree is pruned. A state is a set of triples, so a
  **canonical hash** (sort, hash) is a deterministic signature. This kills reconvergent and cyclic
  paths (readings commute, so *A∘B* and *B∘A* collapse; a recurrence of *state* is exactly what D38
  refuses). It is sound because the state is **Markovian** — the triples determine the future, so the
  path taken is not part of the state. *(Nuance: include the remaining budget N in the signature, or
  accept the incompleteness — this is a bounded search, and its fallback is the **ask**, never a
  guess.)*
- **Nogoods (refinement).** Record `(state-signature, choice)` when a choice leads to failure, and
  prune it wherever it recurs. The visited set catches the same *state*; nogoods catch the same
  *choice from a state* reached by a different route.
- **Bounds.** Depth is bounded by (the number of forks × N steps per fork); the width by the
  alternatives per node. Only the **winning path** is journaled — the speculative tree is not, so the
  sheet and the journal stay linear.

## 6. Actions in the search, and the no-return point

Inside the overlay the engine performs **actions** as well as readings — an action is a delta, so it
is a step like any other; the moves are the engine's **action proposers** (`include_moves=True`). The
asymmetry is **reversibility**: a pure step (a reading, or an
operation's graph edits) pops cleanly; an **external effect** (running a tool) does not. So the search
explores the reversible steps freely, and commits the effectful one only on the winning path. The
engine **reads**; it must not **cause** ([`policy_engine.md`](policy_engine.md) §1.19) — and what it
does cause, it journals.

This is also the "point of no return": an effectful step **cannot be popped**, so it is not a node the
search walks back through. It is the **commit**, and the search must resolve *before* it.

## 7. The objective must be justified, not just "something fires"

A search scored only by "the tick unstalls" will happily find a **spurious** reading — one that lets an
action fire and *means nonsense*. That is the confident-wrong failure the project exists to refuse
([`waists.md`](waists.md) §2; [`grounding.md`](grounding.md) §4, "over-lowering is false"). So a
winning reading must be:

- **bounded by cost** — never past the ask threshold ([`matching.md`](matching.md) §5), and
- **explained** — the recognition reports which structure it saw, so a weak reading cannot look
  strong (the evidence contract; the per-tick explanation of `reports.py` is the same shape).

Search plus explanation, or it hallucinates.

## 8. Operations and tool calls (a side question)

The useful axis is **reversible vs irreversible**, not "operation vs tool":

- **action** — the tick step: the *decision* (compete, choose);
- **operation / tool call** — the *executed step*: one concept, a delta, tagged by effect. A pure
  operation is reversible; a tool call with external effects is the **commit point**.

Keep "action" as the tick step and collapse the other two into "the executed step".

## 9. The probe (built)

`engine/benchmarks/bench_search.py --check`, beside the engine as the other probes are. **Tic-tac-toe and
the cow game, with readings only and no bindings.** A `geometry` and a `games` framework pack, and two
instance packs that share the framework's concepts and each supply their own rule and their own readings;
the engine must **find** the reading on its own.

It is built into the engine too: `store.DeltaStack` (the delta stack) and `Engine.search(goal, ...)`
(`engine/loopingrules/search.py`) -- a DFS over the engine's readings and, optionally, its moves. A
second probe, `engine/benchmarks/bench_search_engine.py --check`, runs it *through* the engine
(`test_search.py` covers the stack and the search). The tick calls it on a stall
(`Engine._search_unstall`), and -- §3's point -- the **derived layer inside the search is computed on
the read state**: each node carries the judges that fired *there*, so a reading that wakes a judge
wakes the proposer that listens to that judge (a probe part and a test cover it).

### Result (2026-12-30) — green

- **No binding.** With no reading applied, no rule fires. By search alone the engine finds the chain:
  tic-tac-toe's reading (`ttt:01Board … ttt:04Token`) reads alice a win; the cow's (`cow:01Field …
  cow:04Bite`) reads bob a win. Each instance's rule is stated over the *required* concepts; neither
  binds a name.
- **A tree, walked once.** The per-node cursor and the visited set give 37 states explored with 17
  repeat entries pruned; with the visited set **off**, the same run walks 40 states twice (60 in all).
  The chain is identical on a second run — it replays.
- **The safe fragment.** Every reading is F0 (composable), and a reading that mints a blank node is
  refused — the check that keeps the reading space finite.
- **The bound.** The true reading needs N = 4 steps; at N = 2 it cannot be reached, so the honest
  outcome is a **stall**. Admit a *lossy* shortcut past the ask threshold and it fires two bogus winners
  (a player "wins" for having moved) — which is why a winning reading must be cost-bounded.
- **A move plan.** A second model, a counter: the goal (3) is reachable only by *moves*. With
  `include_moves=True` the search finds three `add one` steps, **backing out of** the higher-scored
  `jump` (a dead end) — it explores *all* the moves, the score only orders them.

**What it does not show.** It runs the *readings* only — the search over *actions* in the overlay (the
same mechanism: a delta) is a separate slice — and the two instance rules are the same *shape* here, so
the toy does not exercise the framework/instance boundary with genuinely different conditions.

The reading, and the falsifiers:

- **Read.** Does the line logic fire with *no binding*, on both games, by search alone? Is the reading
  space bounded (a translation **outside** the safe fragment must make it unbounded — the failure that
  proves the fragment matters)? Does the search cost stay under the stall it fixes?
- **Falsifiers.** A spurious reading wins (fires but is unjustified); the reading space is infinite (an
  unsafe translation slipped in); the search cost outruns the saving (`waists.md` §16's falsifier); the
  per-node cursor fails to prevent a repeated path (a branch is walked twice); or the cow pack cannot
  state its condition over the games concepts *without* a binding — which would mean the reading does
  not actually carry it, and the role binding was load-bearing after all.

## 10. Open

1. **The framework/instance boundary.** What belongs in a framework pack (concepts and rules about
   *any* game) versus an instance pack (about *one* game)? A judgement, with a second consumer as the
   signal.
2. **The reading's home when it is shared.** The material's pack always provides it; a *shared* reading
   (a second pack needs it) lifts to a "readings" pack — and a reading pack nobody requires is the
   description-length trap ([`hubs.md`](hubs.md) §5).
3. **The choice order.** Score-ordered today; the tie-break, and the exact score (from
   [`matching.md`](matching.md) §5's costs), are a benchmark.
4. **The signature's budget.** Include the remaining N in the visited signature (complete but larger)
   or not (smaller, incomplete)?
5. **The commit policy.** *Built (2026-12-30).* A stalled tick first tries the cheap depth-1 greedy
   read (`Engine._translate`), then the **search** (`Engine._search_unstall`); it stops and commits
   only when a state where a proposer applies is reached, applies the **one** winning action, and
   never merges the reading. A budget exhausted with no goal is the **honest stall** -- the ask is
   the fallback, never a guess.
6. **Where the search runs.** *Built (2026-12-30).* The tick calls it: a stalled `decide_actions`
   searches the readings for a state where a proposer applies (`include_moves=False` -- the readings
   carry the state, the one winning action is the commit). `Engine.search` stays the tool a loop or
   a probe drives directly; a **move plan** (`include_moves=True`) is that tool's, not the tick's.
7. **Where an interpretation is recorded.** *Built (2026-12-30).* The winning chain reaches the tick
   **report** (`TickReport.translated`, with `explored`/`pruned`) and the durable **activity record**
   (`choice.readings`, plus a `readings` block pinning the flat depth, D52; the model version already
   pins the enabled set). The speculative tree is not kept -- a lost exploration never needs replaying.
