# Agents in LoopingRules

> **Design note** — discussion, not a decision. Parts are implemented; see D49–D52.

*Design, not a decision (2026-12-06). Nothing here is built except where it cites an existing
decision; read it together with D34–D37, D41, D45 and D48. It refines the proposer/controller
model of D35/D36 into a single picture — **proposers generate, a net of rescorers chooses** —
and adds a learning story on top. The driving example is [`examples/train-trip`](../../examples/train-trip)
(`train_planner.md`). The named moves it is composed from — patterns and antipatterns, the
recipe language, and the G×S efficiency frame — are collected in [`patterns.md`](patterns.md).*

An **agent** is anything that helps decide, from the sheet, what happens next. Today that is a
controller (D20/D34) or a proposer (D35–D37). This note generalizes both and fixes the shape.

---

## 1. The shape

A tick has exactly **one choke point** — the engine's selection (D35) — and, below it, two kinds
of node:

| Node | Role | In | Out |
|---|---|---|---|
| **Proposer** | generates candidates | the sheet (a declared read subset) | proposals: *operation + bindings* (+ score) |
| **Rescorer** | ranks candidates | the sheet, the candidates, their scores | scores for those candidates |

- **Proposers are roots.** They never read another node's proposals to *transform* them. The
  built-in matcher is one of them (D34/D36).
- **Rescorers are the rest of the net.** They may reweight, gate (weights as a function of
  context), sum or mix — *they never add, amend or drop a candidate from the proposal set by
  identity; they only change scores*. "Dropping" is a score low enough not to win.
- **The engine stays the only writer.** Every candidate is still checked exactly as today
  (`lr:where` with the bindings, guards, effects, knowledge protection, `lr:ensures`, SHACL —
  D36). A rescorer cannot smuggle in an effect, because it never proposes one.

This is a deliberate simplification of D36: a proposal is no longer a thing the net reshapes, it
is a **score function over data**. That keeps the whole assembly **pure data** (D9): a rescorer
is, in the simplest case, an `lr:Controller`/`lr:OperationController` — a SPARQL query returning
`?score`.

### Agents run in the engine

For performance, agents run **in the engine's process**. The interface, not the runtime, is fixed:
a proposer gets a read-only subgraph and returns proposals; a rescorer gets context + candidates
and returns scores — both as triples. So the runtime can be:

- **code registered by the host** (`Engine(proposers=)`, D35), for trusted callers;
- **declared Python**, given only its `lr:reads` and run once approved (D37);
- **WASM** (a later tier): no I/O, fuel-metered, so approval is unnecessary;
- **ONNX / another numeric runtime** — only for the *rescorer* role, and only if we choose that
  family (see §7 on representations).

Adding a runtime is an adapter. It never changes §2–§5.

---

## 2. Proposers, and support completeness

The built-in proposer (D36, option A) enumerates **every candidate of every operation** — but only
for the operations it is meant to propose. Two declarations carve out exceptions:

- `lr:proposes` (D35): an operation that **only** a given proposer proposes; the built-in skips it.
- **manual-only** (`lr:manualOnly true`, built): an operation that is **never a candidate for an
  agent** — a human affordance like `help` (D48), `list`, `show` in `train-trip`. It is still
  offered in the UI; it is never proposed to autopilot or to a proposer.

> **Coverage invariant.** Let *agent-eligible* operations be all operations except the manual-only
> ones. The support of a tick is complete iff every agent-eligible operation is proposed by the
> built-in (if it is not `lr:proposes`-owned) or by a registered proposer (if it is).

This is **checkable at load**, and should be a lint (extending `lint_proposers`, D35): an
`lr:proposes`-owned operation with no registered proposer; an operation declared both manual-only
and `lr:proposes`-owned (a contradiction). The existing but partial message ("nothing proposes
…") becomes this check.

**Note** If no proposer emits the *right binding* of an owned
operation, no rescorer can conjure it. So coverage is a static, authorial responsibility, and the
lint is the only place it is enforced. This is the honest limit of "rescore only".

---

## 3. Rescorers, and arbitration completeness

The reason rescoring suffices for arbitration:

> **Proposition (arbitration completeness).** Let S be the support of a tick. If a rescorer may
> assign an arbitrary score to every element of S as a function of (context, candidate), then for
> any a\* ∈ S there is a scoring that ranks a\* first. Hence the net — rescorers alone — is a
> *complete* arbitration mechanism over S.

It has exactly two preconditions, and they are the two things to keep honest:

1. **Support completeness** (§2): a\* must be *in* S. Enforced by the coverage invariant and its
   lint.
2. **Expressiveness** (§7): "arbitrary scores" must be *expressible* in the rescorer's hypothesis
   language, and *learnable* from traces. Existence is free; expression is the open problem.

With those named, "combiners only rescore" is sound and loses nothing: it cannot lose a choice that
the support already contained.

**Worked check — the pacer.** `rubik-show`'s `show:pace` (D36) today *proposes* `show:wait` when a
turn is unshown. As a rescorer it just downvotes the solver's move while the turn is unshown; the
built-in already proposes `show:wait` (a no-op, unowned) at 0, so it wins. Same behaviour, no new
candidate — which is the general case: the *alternative* to doing X is already in the support
(D21's stop principle, generalized).

> *Where a rescorer's scores come from — whether "arbitrary" is *expressible* and *learnable*,
> precondition 2 — is the open problem. A note, [`intent.md`](intent.md), proposes making intent
> **data**: a *want* is a triple (operation, about, weight, because, source), one fixed scorer
> composes wants, and the net lives in the graph (sources, gates, derived wants). It separates the
> named features the learner fits from the fixed combination, and keeps the floor and the weights
> as cheap, composable state.*

---

## 4. The net is cheap pruning — by ordering, not truncation

The point of a net rather than one flat layer is cost: a single softmax needs every candidate
scored (O(N)); a net can settle most of the decision early and score few survivors.

The **sound** form of that pruning is **order + lazy evaluation**, which generalizes D34:

- A cheap layer produces a **global order** over the support (coarse: operate on operations, on
  the goal, on a phase — D34's operation controllers).
- The engine walks that order top-down, matching, scoring, building and validating **only as far
  as it must** — it stops at the first valid winner (D36: effects for the winner only).

A **soft layer may not truncate** the support: the winner could be below the cut. Truncation is
sound only for a **hard filter** (§5), which removes candidates that a declared constraint
excludes. So the layering is coarse-to-fine:

```
hard filters  →  cheap global order  →  fine per-candidate scoring  →  selection
(human-only,      (operation-level      (within the winner)
 vetoes)           rescorers)
```

Cost is preserved because the two-level factorization (D34) is preserved: rescore *operations*
globally and cheaply, then rescore only the **winner's** candidates. The support stays small at any
moment.

---

## 5. Filters vs score

Two parallel layers:

- **Filters** (hard, authored): a candidate-wise predicate that *keeps or drops*, independent of
  the soft scores. Un-outvotable. SHACL is already the validity filter (D4); *vetoes* are
  policy filters beyond validity ("never do X even though it is valid"). A filter must be total
  enough not to deadlock: dropping the last candidate just stops the run (D21).
- **Rescorers** (soft, authored or learned): reweight the survivors.

Rescoring can *simulate* a veto, but soft mixing can renormalise or outvote it, so hard filters
stay a distinct layer. Anything *learned* belongs in the soft layer; hard vetoes are authored and
explicit.

---

## 6. The context is the state (Markov)

The decision we learn is a function of the **current** context — not of how we got here. This is
not automatic; it is a discipline:

> Anything a human conditions on must be a triple.

The engine's transition is already Markov (state + application → state). The user's policy fails to
be Markov only when something they condition on is **hidden state** — the goal, a commitment, a
phase, a progress fact. The tools to surface it already exist:

- **the goal is in the context** (below);
- **derivations (D38)** compute mechanical facts a policy keys on ("this folder has 12 `.txt`
  files", "phase = Look");
- **asks** elicit a preference the context only implies — a judgement, not a computation (below);
- **goals (D16)** and **occasions (D45)** surface intent.

What this buys, and what it does not:

- the **policy is stateless** — learn from (context, choice) pairs; no trajectory model;
- **evaluation is sequential** — the value of a policy is a trajectory property, so it is judged by
  simulating runs;
- **stopping is externalized** — termination is path-dependent (D8: a Markov policy can cycle), so
  "done" must be a state property (a stop/wait, D21) or recorded progress, not inferred from the
  policy's shape.

### The goal in the context

If the goal lives only in the user's mind, the same state maps to different choices and the traces
are noise. So: **the goal must be a triple**, and the user is expected to keep it updated
(a modelling discipline the model can support with shapes/operations). With it:

- the imitation we learn here is **goal-conditioned**;
- **goal-reaching is a separate procedure**, and — because the model *is* the transition function —
  it can be **search/planning over operations**, not a learner. The learned imitation policy is the
  **heuristic** (the design's own picture: greedy best-first search, controllers as the heuristic).
  This is D31's territory; the dream phase (§8) supplies `goal reached` labels with no user.

### The routing table: goal-conditioned policies, options, and the compression

A goal-conditioned policy is a map `(situation, goal) → move`. Written out as a **routing table** —
from every situation, the move that serves the goal — it answers *"how do I get there"* explicitly,
and reaching a goal becomes a walk over the model graph. Two questions decide whether that is a gain.

**The compression is in the *shared* paths, not in the table.** A per-`(situation, goal)` table is
`|Goals|·|Situations|` entries — a control-flow graph *per goal*, i.e. the **memorized answer**, not
the reasoning. The saving appears only when a goal's path shares sub-paths with other goals: then
the description is `|Goals| + |options|` for a *library of options* (macro-actions), and that
library's optimum is an **MDL** one — the *vocabulary optimum* of [`patterns.md`](patterns.md) §6,
with options in place of predicates. It is the call-graph lemma
([`expert_cooperation.md`](expert_cooperation.md) §8) with the axes swapped: *goal × situation*
replaces *situation × action*.

Three levels, only one of which is the blackboard:

| level | what is written | cost | |
|---|---|---|---|
| **memorize** | `π` per `(situation, goal)` | `\|G\|·\|S\|` | a CFG of every case — the product |
| **route** | shared options + a per-goal routing over them | `≈ \|G\|·K + \|options\|` | a hierarchical automaton |
| **reason** | local rules + preferences; the routing is computed per tick | `\|R\| + \|V\|` | the blackboard — the routing is *emergent* |

Level 3 **explains** level 2: the sub-policies worth caching *are* the macros the rules generate, so
writing them down gains nothing and loses reach (they cannot serve a goal or a situation nobody
enumerated). "Memorizing versus reasoning" is **compiled versus interpreted**
([`patterns.md`](patterns.md) §4): a CFG compiles the composition at author time; the engine composes
at run time.

**Reaching a goal is *parsing*.** A goal is an **acceptance region** of the graph (a financial review
is a predicate over states, not one node), and a path is a derivation of the current state into it.
Then "common paths" have a precise name: the shared sub-derivations — the **chart** of a chart parser
(Earley/CYK), where sub-parses are memoized and reused across goals. So "compression vs a CFG" is
**grammar vs enumerating its sentences**, or the **product `G ⊗ S` vs its expansion**: the expansion
is the CFG, the product is the compressed policy, and the rules are the generator
(`G ≈ L·log₂b / D`, [`patterns.md`](patterns.md) §6). The static form of "the routing table" is
[`vocabulary.md`](vocabulary.md) §6's reachability graph (a plan search); the engine's per-tick
`pick` is its dynamic form.

**Where it breaks — the same wall.** Two preconditions, both already named:

- **The goals must factor.** `G × H` is `|G| + |H|` only if the skeleton `H` is goal-independent;
  goals that need different skeletons give the product back. That is the **interaction term**
  ([`patterns.md`](patterns.md) §6 ceiling 2; [`expert_cooperation.md`](expert_cooperation.md) §1):
  the compression is a property of *factoring*, not of graphs.
- **The nodes must be abstract.** "Situations" must be predicates/types, not concrete sheets, or the
  table is exponential and there is nothing to share — which is why the **vocabulary** (and its MDL
  optimum) is the lever, not the raw graph.

**And it is discovered, not authored.** Nobody writes `π(situation, goal)`. The shared skeleton is
found as the recurrent structure of the enabling graph (subgoal discovery;
[`vocabulary.md`](vocabulary.md) §6's SCCs) or learned from the activity log — either way the learned
rescorer of §7 is **goal-conditioned**, and the goal is a triple (§6). In the intent frame
([`intent.md`](intent.md)) a goal-conditioned policy is a scorer over **wants** — a want is a
goal-specific preference — and the shared skeleton is the operations.

*A hub ([`hubs.md`](hubs.md), D56) is that shared skeleton made a pack: a domain-free vocabulary
of roles many rules name, which domains bind to their own words — so a hub is a **highway**
through the computation, and the "common paths" above are the paths that go through it.*

### Eliciting the why: asks, not derivations

A preference often comes with a **reason**: an important appointment implies little tolerance for
being late; a holiday with luggage implies a dislike of changes. If the reason lives only in the
user's head, the preference is hidden state (above), and the same sheet maps to different choices.
So the reason — or the preference it implies — has to become a triple, and there are two ways, not
equivalent:

- **Derive it** (a D38 derivation): authored, always on, a view. It bakes the mapping in and hands
  the policy a pre-computed fact, which *hides* the very inference we may want to learn — and
  dictates the rule.
- **Elicit it** (an **ask**): the net proposes an operation that creates a **subgoal** ("what is the
  risk aversion for this trip?"), and something answers it — a rule, an agent, the user, a tool —
  writing the attribute as a triple. The inference becomes a *decision* (proposed, scored, gated),
  and the ask/answer is *recorded*, so `reason → preference` becomes supervised data. This is D31's
  request/answer, D45's occasions, and "pull, then push", in one shape.

We prefer the ask for anything whose mapping is a **judgement** rather than a computation.
Derivations keep their place for mechanical views ("this folder has 12 `.txt` files").

**Why it factors the learning (M×N → M+N).** Learning `context → choice` end to end is M×N: every
(context feature, choice feature) pair must be seen. Introducing a **shared** intermediate splits it
into `context → preference` (the **answerer**) and `preference + candidates → choice` (the
**chooser**) — M+N — with two independent learners, each with its own data (the ask/answer records;
the choice records). The payoff needs the intermediate to be **shared** across decisions (and
ideally domains) and **elicited as data**; a private, one-off intermediate gives no factorization.

**The reason is a resource from another domain.** A trip links to one (`train:reason pur:Appointment`;
in the example the `travel-reasons` pack carries the taxonomy), and the train model never says what
a reason is. The **answerer** is the bridge: it reads the
reason (a plain category) and writes the *train* preference. So the reason is reusable across
domains, and *that bridge* is the thing worth learning later.

**The cost, kept honest.** An ask costs a tick and can go unanswered, so *when to ask* is itself a
decision — active feature acquisition. A derivation is free and always consistent. Hence the rule:
**derivations for mechanical computed views; asks for inference and judgement.** In the first
scenario the answerer is **authored** (and the user can answer too); learning the answerer is the
later step this section exists to frame.

---

## 7. Learning the assembly from traces

**What we learn:** the **rescorer(s)** that wrap the frozen agents. For v1, the hypothesis space is
**operation-level only** — weights and a few context rules over operations (the D34 survey found
most controllers are operation priorities in disguise; that is the tractable core).

**The representation is symbolic, not a vector.** The output is **SPARQL score functions** — the
form `lr:Controller`/`lr:OperationController` already has. So the learned assembly is *data*:
shareable (D9), explainable (you can read why it chose), deterministic, replayable. A fixed-length
embedding is needed only if we deliberately add a neural runtime (§1); it is an adapter's concern,
never the core.

**The data.** One decision record per tick:

- the **context before the decision**;
- the **full applicable set** — not what the assembly surfaced. This matters: a manual choice is
  made among *all* applicable candidates, so training on the full set keeps the data unbiased by
  the current assembly (no feedback collapse);
- the **choice** (including "stop"/no-op, D21);
- the **attention** — what the user looked at. Today uncaptured; it predicts the choice and names
  the context features that matter;
- the **outcome**, when it exists.

Collect from **user-driven** states; autopilot-driven states are policy-shaped and should be treated
as off-policy or left out of the choice model.

**The objective** is imitation (goal-conditioned), weighted by outcome where one exists. It is not
goal achievement — that is §6's separate procedure. Absent `lr:reached`, "better" means either
*agreement with held-out user choices* or *solves generated tasks* (§8); be explicit which.

**The log.** The activity log is a **durable training dataset**, distinct from the resettable
journal (D17: "delete `.lr/` to start over"). Append-only, never reset by gameplay, each record
pinned to a **model version** — because editing an operation invalidates learned weights, and
retraining must be reproducible. Full graphs need not be stored: the engine is a deterministic
replay, so context is reconstructable from (seed + journal + recorded tool results + model version),
provided the tool side is in **deterministic mode** (D35) while recording. *(Built: `~/.loopingrules/activity.jsonl`,
beside trust; one JSON record per manual decision, tagged with its project — the choice, the full
support, the model version and the journal position; read back with `GET /api/activity` (its context rebuilt from the journal and hash-verified by `activity.reconstruct`, D52). Autopilot
records, attention and outcome come later.)*

**Personal, not shareable.** A learned rescorer imitates *one* user's choices. Unlike agents, it is
**personal** — keep it local (like trust, D10). Sharing it means sharing a *prior*, not ground truth.

---

## 8. Wake – sleep – dream

Borrowed as a shape from DreamCoder, not as machinery. Offline and batch, with an explicit *apply*.

| | LoopingRules |
|---|---|
| **wake** | record decisions — real sessions, plus generated tasks |
| **sleep** | compress the records into a rescorer (weights, then small rules) |
| **dream** | generate tasks from the model; solving them supplies the labels |

- **Wake** is §7's records. Deterministic; tools replay from the activity log.
- **Sleep** is induction (§7). **Compression needs no reward**: the shortest assembly that explains
  the traces is already a principled structure (anti-unification/RIPPER — `info.md`).
- **Dream** manufactures what is missing: if `goal reached` is unavailable, *generate tasks for
  which it is defined* — sample seeds and goals from the model, let the engine solve them with the
  frozen agents + current assembly, and keep only the non-trivial ones (agents disagree, or the run
  is long). It also explores **safely**: catastrophes can be tried in simulation at zero cost, so
  the "cliff" never has to be walked by a user.

**Coverage is generalization, not exploration.** A dangerous action is *not in the action set*
(guards, filters), so there is nothing to explore there; the residual is learning which of several
legal choices a user prefers, and that generalizes from similar contexts. Exploration, where it
happens, happens in the dream.

**Recipes make the same loop a compilation.** When the decisions come from an explicit procedure — a
recipe — this loop *compiles* it and keeps it as the teacher, anchor and reference: the beginner
follows the instructions, the expert no longer needs to. It is [`grounding.md`](grounding.md) §3's
"a skip is a compiled macro" turned into a loop, with the recipe kept as the definition. See
[`slm.md`](slm.md) §3.

---

## 9. Stepping mode: the human gate that labels the wake phase

Stepping mode is how §7 gets its data. It is §8's **wake**, run interactively, with the **net
driving**: the engine computes the step the net proposes (`pick`/`decide`) and **does not apply
it**; the user **approves** (the engine applies the net's pick — a positive label) or **discards**.

**On discard, the user performs the operation themselves** — the UX they already have (`/`, the
operation row). It is more practical than picking from a ranked list, and it yields the *true*
action; the list is only an aid (a toggle, below). After the user acts, the **net resumes** at the
new state, so a run interleaves "net proposes → approve → the engine applies" and "net proposes →
discard → the user applies". That is the DAgger shape: net-driven states, human labels — better
than watching a human drive, which only visits the human's states.

**A discard is classified, not compared.** When the user acts after a discard, their first action
is checked against the recorded support:

| The user's action | Signal |
|---|---|
| in the support, ranked below #1 | a **ranking error**: the pair `net's #1 < user's action` |
| not in the support | a **manual-only** operation or a **coverage gap** — *not* a ranking label ("outside the agent's action space") |
| several operations, or a direct edit | the *first* action is the label; the edit is a modelling signal (a gap) |

Without that classification, a discard would teach the net to propose the manual-only operations
of §2.

**It is cheap, and it is the same shape as the tool gate.** Choosing and applying are already
separate (`pick`/`decide` vs `apply`), so stepping is "autopilot with a confirmation gate" — the
shape of D10's tool approval and `lr run`'s "ask before every command". It composes with D10 (a
shell call inside an approved step may still need approval), D21 (approving a no-op is a stop), D25
(listening waits anyway) and app mode. Headless, the gate is `lr:Approve`/`lr:Discard` on `lr:in`,
so `lr run --step` works over a pipe. The engine stays the only writer: the human gates, the net
pilots.

**Toggles** (each a preference, not a rule):

- **next-best** (off by default): the net dims its #1 and re-proposes, so a run of discards is a
  *ranking* over its list.
- **uncertainty-only** (off by default): step only when the net is unsure — top-1 vs top-2 margin,
  or the mix entropy — with a rate cap. **Caveat:** that biases the dataset toward hard states; pair
  it with a small **random floor** (log confident steps at random too, or weight) and record the
  mode and the uncertainty per step, so the bias is visible to the fit.

**Every step is one record** (§7's durable log, model-version pinned): the context, the **full
support**, the net's proposals (the D37 report), the decision, the mode and the uncertainty. The
journal stays the runtime. Watch the **discard rate**: it is the share of the trajectory that is
human-driven (off-policy) rather than net-driven.

---

## 10. What this changes in the current design

- **D36**: combiners are **rescorers**, not proposers-with-inputs. `show:pace` becomes a rescorer
  (§3). The net is a DAG of score functions; the only proposals are the roots'.
- **D35/D36**: support is over **agent-eligible** operations; manual-only operations (below) are
  excluded by declaration, and the coverage invariant becomes a load-time lint.
- **D48**: `help` (and `list`, `show`, the tutorial's human-only operations) are declared
  **manual-only**. This is what makes "support completeness" true while some operations are, by
  design, never for agents. (D48's "models proposing their own rest" gets a home here: the rest is
  a *wait* operation, agent-eligible, that the net can downvote against.)
- **D10/D25**: stepping (§9) is a second gate beside tool approval — the same "autopilot asks
  before acting" shape.
- **Filters**: D4's SHACL guard is the validity filter; policy vetoes join it as authored hard
  filters (§5).

Built so far: §2's manual-only declaration and its lint, and §7's activity log. Still to build:
§3's rescore-only net, §7–§8's induction and the dream, and §9's stepping gate.

---

## 11. Open questions

1. **The induction algorithm.** The hypothesis *form* is fixed (SPARQL score functions, operation-level
   for v1); the *search* (anti-unification vs compression vs rule learning) is open. It blocks §8.
2. **Expressiveness of the rescorer class.** Which score functions are reachable, and how they
   compose (gate/weight/sum) as data. This is precondition 2 of §3.
3. **Negotiation among independent agents.** Agents are developed and trained in isolation; a
   project composes them. Needed: a **manifest** (capabilities, reads, interface version, default
   weight/calibration) and an **assembly artifact**. Trust stays per agent; the assembly grants
   nothing.
4. **Evaluation protocol.** Replay agreement vs held-out choices, and dream-success. Off-policy
   evaluation is high-variance; name the one that counts.
5. **Attention capture.** What the UI must record (focus, visible set), and where it is stored.
6. **Runtime adapters.** WASM (deadlines via fuel; no approval) and, if ever, a numeric rescorer.
7. **The UI.** Today it shows the selection (D37); the net's inner outputs (what a gate held back)
   are still unseen.

*The decomposition side of questions 1–2 — how far to lower a decision, what is derived vs
elicited, and what may be shared — is developed in [`grounding.md`](grounding.md); the reusable
moves are named in [`patterns.md`](patterns.md).*

---

## 12. Driving example and first experiment

**Example:** `examples/train-trip` (`train_planner.md`), made **choicier** so the decisions are
real and frequent:

- a search returns several trains that trade off (`price`, `departs`/`arrives`, `changes`, a
  reliability signal), and it **saturates** — searching again only sometimes improves things, so
  *book* versus *search more* is a genuine call;
- the trip carries the constraints it is planned under (`budget`, `arriveBy`), so the same trains
  resolve differently as the constraints change (the goal is in the context, §6);
- after a search the operations **compete** — *book* a train, *adjust* a criterion and search
  again, or *wait* — an operation-level choice, with the train or the criterion chosen within it
  (D34's two levels);
- a preference is **elicited, not derived**: the trip points at a **reason from another domain**
  (`train:reason pur:Appointment`, from the `travel-reasons` pack), which spawns a subgoal, an
  authored **answerer** reads the reason and writes it (`riskAversion`, `preferFewChanges`), and
  the chooser keys on it (see *Eliciting the why*, §6).

**First experiment** (falsifiable, small):

1. Declare the human-only operations **manual-only** and add the coverage lint (§2). *(Done.)*
2. Record decision records (§7) for a handful of manual sessions: context, full applicable set,
   choice, model version. *(Done — `~/.loopingrules/activity.jsonl`.)*
3. Fit a rescorer from the records — operation-level (book vs adjust) and within an operation
   (which train, which criterion) — and, from the asks, the answerer's `reason → preference`.
4. **Evaluate by replay:** on held-out ticks, does the rescorer rank the user's choice first, and
   does the answerer match the user's preference? Compare with the authored controllers.
5. Dream a few tasks (a trip that needs a search; a search that returns options) and check the
   learned rescorer reaches `chosen` where the authored one does.

If (4) reproduces the user's choices above the authored baseline, the spine holds and §7 can grow.
If it does not, the failure is informative: either the hypothesis class is too weak (§11.2) or the
context is missing a triple (§6) — both of which the experiment is designed to expose.

---

## 13. A synthetic recovery test (before the human sessions)

The human falsification (§12) needs sessions the user drives. Before that, test the **pipeline** with a
policy whose answer is already known — and keep it honest with **negative controls**: a policy the
learner *must not* recover is what makes "recovered" evidence rather than a tautology.

- **Features** — named, computed by SPARQL over the candidate and the context: `price`, `changes`,
  `minutesLate` (vs `arriveBy`), `onTime`, `inBudget`.
- **A linear score**, so the learned artifact is a SPARQL `lr:Controller` — `score = Σ wᵢ·featureᵢ`
  (data, no vector); fitting `w` is a small convex problem.
- **Policies** (a stand-in for a user):
  - `P_real`: among the `choose this train` candidates that satisfy `budget`/`arriveBy`, the best by
    `price + k·lateness + m·changes`; if none fits, `also allow a change` (re-search), else
    `raise the budget`. Operation- and candidate-level, context-dependent.
  - `P_random`: pick uniformly — a **control** (must not be recovered).
  - `P_hidden`: pick by a fact never written to the sheet — a **control** (the hidden-state failure).
- **Drive** the engine headless with each policy; decisions go through the same `record_decision`.
- **Fit** the weights per policy; **check**: `P_real` is recovered (weights ≈ the known ones; its choices
  reproduced on held-out decisions), the controls are not.

Ships as `benchmarks/learn_recovery.py` (built 2026-12-06, `engine/benchmarks/learn_recovery.py`; the decisions it settled are D51: a pure-Python conditional logit, the budget as an authored hard filter, `P_real` as a softmax sample, two-level controllers) — synthetic, deterministic, a regression target. Passing proves
capture + reconstruction + a first learner; failing is diagnostic: features too weak (§11.2) or the
context missing a triple (§6).
