# Reuse: the map, the judges, and the ledger

> **Design note** — the design that maximizes reuse. Discussion, not a decision. Out of the circles /
> bootstrap work ([`waists.md`](waists.md) §16) and the worked examples *"make it client-server"* and
> *"create a 2-story building"*. Designed, **not built**.

## 1. The frame — a map, not a path

- **state** = the sheet (the frames), plus the goal and the path so far.
- **map** = the reachable sheets — the state space.
- **edge** = a rule: **lower** (concrete → coordinate), **higher** (coordinate → concrete), **within**
  (coordinate → coordinate).
- **goal** = a **condition** on the sheet (a bundle of judges), not a destination *state*.
- **navigation** = the engine's step — match → score → apply — repeated: a **search**.

A **workflow** is *one path*. A sheet-and-rule system is the **map**; the path is **found**. (Total
reachability is not the aim — a refusal is a wall, and some states are irreversible. The aim is a map
**dense enough** that the goals we want are reachable from the states we get.)

## 2. The layers

```
context ──project──> waists ──judge──> deltas ──control──> rules (edges) ──path──> the goal
```

- **context** — the situation (an app, a building, a document), **projected** onto waists.
- **waists** — the coordinates (a value + its own rules + refusal).
- **judges** — one per `(waist, target)`: write a **structured delta**.
- **controllers** — policies over deltas: **score operation applications** and pick one.
- **rules** — the edges.
- **patterns** — **macros**: cached paths (derived, not the source).

## 3. Judges are *not* controllers

- A **judge** measures **one waist** against a target → a **delta**.
- A **controller** acts on deltas → a **move**.

If a controller embeds its judges, every controller re-implements every judge: `m × n`. Separated:
adding a judge is **+1** (every controller sees it); adding a controller is **+1** (it uses them all) —
**`m + n`**. The real payoff: **a new judge composes with the old controllers, untouched** ("no
regression", "egress", "the invariant holds") — every controller then navigates by it.

And the **goal falls out**: *a goal is a bundle of judges* (each with its target). The system does not
know a destination state; it knows a bundle of **directions**.

## 4. Deltas are structured — like any waist element

A delta is **not** a number. It is a *structured* value, with **its own** rules (no shared merge law):

- `deployment` → the **set of misplaced blocks** (not "0.7" — *which* ones);
- the formula → `sympy_eq`'s verdict **plus the symbolic difference** `code − spec`;
- the day-count → `effx:differs` + the **target** + the **node and line**.

So a delta is **the witness of the gap** — and usually **exactly the action's parameters**. That is why
controllers can act: they read the **localization**, not a score. And each waist composes (or refuses)
in its **own** way.

## 5. The reuse ledger — the six joints

| joint | defined **once** | reused by | added cost |
|---|---|---|---|
| context → | a **projection** into a waist | every goal | **+1** per waist |
| waist → | a **judge** per `(waist, target)` | every controller | **+1** |
| judge → | a **controller** | every goal | **+1** |
| controller → | a **rule** (a move) | every path | **+1** |
| path → | a **pattern** (a macro) | similar situations | **+1** |
| goal → | a **bundle of judges** | — | **+0** |

At every joint the failure is **embedding** the layer below. The design: **share at its own axis;
compose at use; never embed.**

## 6. The closure rule — interactions become coordinates

A controller sometimes needs several waists at once ("day-count **and** rounding"). Written as
`judge × judge`, that is `m × n`. So:

> a recurring **cross-waist dependency** is lifted to a **new (relational) waist**, which gets **one**
> judge.

`effx:differs` (a coordinate whose value is a *relation between two frames*) is the case in point.
**`m+n` is kept by naming interactions, not by enumerating them.**

## 7. Any carve is a coordinate

The phases (plan / generation), "recognition", "families" — each is a **projection onto a coordinate we
chose**, not an intrinsic boundary. (The plan/generate split is itself a projection onto a coordinate
that carries the concept of *phases*.) The only intrinsic things are **states, rules, and a goal**.

## 8. A worked trajectory (one path) — and it is substrate-neutral

"Make it 2-story" and "make it client-server" are the **same trajectory**. The target — code, a
building — is only where the realization lands.

| step | client-server | 2-story |
|---|---|---|
| **introduce a coordinate** | `deployment {client, server}` | `story {1, 2}` |
| **project** | each block → client/server | each element → a story |
| **partition** | client / server | story 1 / story 2 |
| **relate (crossings)** | the boundary calls | **loads**, **stairs** |
| **generate** | endpoints, serialization | a slab, a staircase |
| **rewrite** | local call → remote | extend the walls, move the roof |
| **relocate** | the invariants → the server | a room moves up |
| **reconcile** | dominance (caching, auth …) | the extra floor strains the foundation |
| **verify** | the client gets data | the loads hold |

**Nine edge kinds** — introduce a coordinate · project · partition · relate · generate · rewrite ·
relocate · reconcile · verify — and they do **not** depend on the target. A *pattern* is a trajectory
over this alphabet (a **macro-edge**).

## 9. Support, not bridges — the CYC contrast

| | CYC | this design |
|---|---|---|
| shared | the **vocabulary** | the **work** (coordinates, judges, controllers, moves) |
| a context | **import** a microtheory | **project** onto waists |
| the pairwise cost | **bridges** | **none** — search over shared coordinates |
| completeness | total | **refuses** (`chk:Unchecked`) |
| the goal | know the world | a **bundle of judges** |
| paths | authored | **found**, cached as macros |

CYC shared the ontology and paid for **bridges** (microtheory × microtheory). Here the **reasoning** is
shared and the cost is **search**, which the **closure rule** keeps additive. The objectives differ:
CYC optimized **coverage**; this optimizes **marginal cost per capability** (`m + n`).

## 10. What is built, and what is missing

**Built:** the sheet; the rules; refusal; bounded read sets ([`readsets.md`](readsets.md), D57); the
effects / interference; the **act-back** (which *is* a controller reading a structured delta); judges
in passing (`sympy_eq`, `chk:compare` → `chk:Differs`). **And the first slice** (2026-12-28,
`bench_judge.py --check`, on the real substrate): a **judge** as a separate **derivation** writing a
structured delta (`on` / `target` / `got`); a **reader** over the delta, with **no comparison in it**;
a **goal as a bundle of judges** (conforms iff the bundle is empty); and a **controller over deltas**
(an `lr:OperationController` that scores an operation addressing an open delta). Reading: a **bundle**
reader is byte-identical as the judge set grows; an **enumerating** reader costs +1 per coordinate —
`m+n` vs `m×n`; and a new judge composes with the controller, untouched (+1 judge + a join). It also
confirmed that **derivations over derivations** (a stack, "hidden layers") are the DAG case of D38.

**Missing:** the **closure rule** as a lint; the **meter** for the ledger; and — a gap the slice found —
a controller (and a derivation) **cannot read the model's triples about an operation** (a fact whose
subject is `a lr:Operation` folds into the model), so the pack's **thin join** has no home a controller
can read: key it on the *coordinate*, or expose the model.

**Risks — what would falsify the bet:** a definition that depends on the **context**, not the waist; the
closure rule **not firing**; the **search cost** outrunning the saving. Our own corpus is currently on
the wrong side (**0 shared** across the bases; **18 copied** rules) — so `m + n` is the **target**, and
the meter is how we check.
