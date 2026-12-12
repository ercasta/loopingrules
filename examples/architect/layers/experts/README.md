# experts — wrap the `architect` operations as a pool

A hierarchical **router over the owners of operations** (design:
[`doc/experts.md`](../../../../doc/experts.md)). Each **expert** owns a set of the base
model's operations and **raises a hand**, by a cheap rule, when it might want to intervene.
The pool's **controllers** rank the experts that raised a hand — *who to trust* this tick —
and only the winning expert's operations are candidates. The shapes, guards, vetoes and the
base controllers are unchanged: this layer **wraps**, it edits nothing.

The three experts are the base's own tiers, named:

| expert | owns | raises when | `lr:weight` |
|---|---|---|---|
| `ar:provideExpert` | `select`, `selectWaived` | the design needs a capability (a `Design` exists) | 3 |
| `ar:repairExpert`  | `check`, `resolve` | the design has settled, or a `Finding` exists | 2 |
| `ar:tidyExpert`    | `defaultHosting`, `waive`, `clearResolved` | a `Design` or a `Finding` exists | 1 |

A hand is a **trigger** (D35): `lr:predicate rdf:type ; lr:object ar:Design`, say. It must
be far cheaper than matching the operations — that is the point: an expert with nothing to
do is never walked. An operation no expert owns (`reportOverBudget`, the `review` pack's
operations) stays a candidate (appended after the experts), so the layer never hides work
it did not wrap.

## The pool's controllers

A pool doesn't list its controllers; **each controller names the pool it scores
(`lr:pool`)** and the pool **sums** their weighted scores — D34, one level up. That is what
lets a pack add a term without editing the pool:

```turtle
ar:designPool a lr:Pool ; lr:member ar:provideExpert , ar:repairExpert , ar:tidyExpert .

ar:tierTrust a lr:PoolController ; rdfs:label "trust by declared weight" ; lr:pool ar:designPool ;
  lr:query """SELECT ?expert ?score WHERE {
                GRAPH lr:hands { lr:this lr:expert ?expert . ?expert lr:weight ?score } }""" .

# off by default (like the base's ar:preferMature): a second, independent term
ar:repairOnDrift a lr:PoolController ; rdfs:label "trust repair when a finding exists" ;
  lr:pool ar:designPool ; lr:active false ;
  lr:query """SELECT ?expert ?score WHERE {
                GRAPH lr:hands { lr:this lr:expert ?expert }
                ?f a lr:Finding .
                VALUES (?expert ?score) { (ar:repairExpert 5) } }""" .
```

`lr:hands` carries the pool (`lr:this lr:pool <pool>`), each raised member
(`lr:this lr:expert <member>`), and **each member's own triples** — its *manifest*
(`lr:weight`, capability, cost, …). So a controller scores "who to trust" from the state
and the manifest. `lr:weight` is the base term; turn on `ar:repairOnDrift` and repair is
trusted whenever a finding exists — the same route, steered by one more summed query, with
no edit to the pool or to `tierTrust`. Each pool's controllers are its own: a sibling
pool's never apply.

**Nothing changes about the run** while only `ar:tierTrust` is active: the same components
are chosen, the same findings are raised (the expert order reproduces the base
controllers', tick for tick). That is the test — `engine/tests/test_experts.py`.

**Intensity.** A controller may also `SELECT ?intensity` — how strongly a member's hand
rises. A pool's intensity is its controllers' per-member contribution, else the loudest
raised member, and a parent reads it as `?expert lr:intensity` in `GRAPH lr:hands`. So
**trust** (who wins, horizontal) and **intensity** (how loud, from below) are two channels;
nothing combines them automatically (`doc/experts.md`, *Intensity: trust vs demand*).

**Inertia.** The engine keeps a **decaying momentum** per node (the winning path gains 1
each applied tick, all decay by `Engine.momentum_decay`) and exposes it as `?expert
lr:momentum`. `ar:inertia` (off by default) scores it, so the pool prefers the incumbent and
doesn't swap experts every tick — while a persistent challenger still takes over as the edge
fades (`doc/experts.md`, *Inertia: damping the swap*).

**Steering.** `ar:steered` (active, but inert until used) reads a slot in the **sheet**:
`?expert lr:trust ?score`. So the pool is steerable live — the user adds a triple, or an
operation or a derivation writes one:

```turtle
ar:tidyExpert lr:trust 5 .     # in the sheet: trust tidy now (lifts its declared weight)
```

No edit to the pool or to any controller — a slot is just a triple a controller reads
(`doc/experts.md`, *Steerability: the slot*). It only steers among members that **raised a
hand** (a pruned expert isn't a candidate).
