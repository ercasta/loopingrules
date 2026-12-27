# Scaling the effects map — does it, and where does it stop?

> **Design note** — discussion, not a decision.

*Started 2026-12-27. The plan for the next experiment on the effects layer (`policy_engine.md`
§1.13, P11): a wide-deep probe, `bench_effects_wide.py` (extends
[`bench_effects_coding.py`](../../engine/benchmarks/bench_effects_coding.py),
[`bench_effects_accrual.py`](../../engine/benchmarks/bench_effects_accrual.py), and
[`bench_effects_scope.py`](../../engine/benchmarks/bench_effects_scope.py)). It is also the **first
real test** of the algorithm-tool contract ([`algorithm_tools.md`](algorithm_tools.md)).*

## 1. Why this is the next experiment

The effects map is **authored data** — *dimensions*, *effects* (values), a *dominance* order, and
*canonical names* — plus a **flow** (the effect of a span) and a **library** (effects as a pack, P7).
Composing is a join on dimensions, so the obvious cost is `O(length × dimensions)`: cheap. The risk is
not the algebra; it is the two things that can grow without bound:

- the **name space** — lexicalization (`sort ∘ reverse = "reverse sort"`, `dwarf = man ∧ short`) can
  *explode* (the MDL optimum of the effect vocabulary, §6);
- the **inverse** — analysis (code → effect) is a forward map; **synthesis (effect → causing program)
  is a search**, and *that* is where "no intelligence" (analysis is mechanical) meets its boundary.

So the probe must answer *"does it scale?"* **and** *"which of these two breaks first?"* — because
the answer decides the next move.

## 2. The probe — `bench_effects_wide.py`

Six axes; the first four are cheap numbers, the last two are the real questions.

| | axis | what it sweeps | what it reports |
|---|---|---|---|
| **A** | **width** | #dimensions `D` × #effects `E` | compose cost vs `L·D` — *stays linear?* |
| **B** | **depth** | sequence length `L` (long) | does dominance **converge** — is it a well-founded lattice? |
| **C** | **graph breadth** | flow over a whole module (real `pyast` graph, cross-calls) | read set / cost per tick — does it degrade to `ALL`? need delta? |
| **D** | **library / transfer** | one pack bound by `m` domains, `k` rules | the transfer slope: `k + m` vs `k · m` (the hub bet, D56) |
| **E** | **name space** | compose random sequences; count composites | how many **named composites** appear — bounded or exploding? |
| **F** | **inverse** | a target effect → candidate causes | branching factor of `effect → causing fragments` |

## 3. Measurements & the verdict each returns

- **A, B** — log-log **slopes**. If composition is linear in `L·D` and dominance converges, the
  *algebra* scales.
- **C** — the **read set** of the flow and its per-tick cost. `ALL` or super-linear ⇒ the *engine* is
  the bottleneck, not the map (D57 / RETE, `patterns.md` §6).
- **D** — the **`k + m`** slope. Flat `k·m` ⇒ no sharing (the hub doesn't pay).
- **E** — the **named-composite count** as `L` grows. Bounded (recurrence/rent) ⇒ the MDL optimum
  holds; unbounded ⇒ a vocabulary explosion (Fodor/MDL ceiling).
- **F** — the **inverse branching**. Small and prunable ⇒ synthesis is searchable; exploding ⇒ the map
  needs a learner/search after all — i.e. the "no intelligence" claim is **bounded**, not retired.

## 4. Falsifiers (built into `--check`)

- composition **super-linear** in `L·D` → the algebra does not scale;
- dominance **not well-founded** (a cycle / no convergence) → the map is not a lattice;
- composites grow **without bound** → the vocabulary explodes (E);
- flow needs **`ALL`** or **delta** matching → the engine (D57/RETE) is the next move, not the map (C);
- the **inverse blows up** → synthesis needs a search/learner (F).

Any one of these is a *result*, not a failure — it names the ceiling.

## 5. What the result decides

The whole point: the probe is a **scout**, and its outcome selects the next track.

| if the probe shows | then the next move is |
|---|---|
| algebra linear, names bounded, transfer `k+m` | **scale the library** — more dimensions, more domains; effects as a real pack |
| flow needs `ALL` / delta matching | the **engine** track: D57 (bounded universe) and/or RETE/DBSP |
| flow is a single traversal that wants speed/sandbox | an **algorithm tool** ([`algorithm_tools.md`](algorithm_tools.md)) — *then* decide the substrate (Python vs WASM) |
| the name space explodes | a **vocabulary-ceiling** problem — rent/recurrence, or the frontier moves to structure search |
| the inverse explodes | **synthesis needs search** — the "no intelligence" claim is bounded (P8 / the bias floor) |

So the probe does double duty: it measures the effects layer **and** it tells us — rather than guessing
— whether the engine or the tool substrate is the real next cost.

## 6. Open questions

1. **The named-composite optimum** (§6, E): how *close* can the MDL proxy be computed, and when is a
   composite name retired?
2. **The inverse, honestly** (F): is there a *canonical* effect → cause, or only a set (⇒ a
   preference over causes ⇒ the policy engine again)?
3. **The flow's granularity** (C): recompute, or a delta? — is that the tool's job or the engine's
   ([`algorithm_tools.md`](algorithm_tools.md) §8.5)?
4. **The library's home** (D): a hub of *effects* — the same pack as the marker vocabulary (Open 15),
   versioned/pinned (D49/D56).

## 7. Result (2026-12-27) — the probe, run

`bench_effects_wide.py --check` (six axes, all green):

| axis | reading |
|---|---|
| **A** width | compose is **linear in the length, flat in the width** — log-log slope `+1.00` vs `L`, `+0.00` vs `L·D` |
| **B** depth | the reachable state set **closes** under interference (30 states) and is **unbounded** under free composition (a `scale` ring hits the cap) — a well-founded lattice *only where interference absorbs* |
| **C** breadth | the flow's read set is a **bounded, declared** key set (19 keys, no `ALL`); a *role-binding* rule (the hub) reads **`ALL`** — the **D57 gap**, named |
| **D** library | **`k · m`** — a *word-bound* rule binds value words, not the edge — see below |
| **D2** transfer | a **shape-bound** rule (a `link` role for the edge) is **`k + m`** — it crosses differing topologies with a *binding*; an **adapter** only where the graph's shape differs (the decisive probe for [`shape_surface.md`](shape_surface.md) §7) |
| **E** names | named composites **converge** under dominance, **explode** under free composition |
| **F** inverse | a target effect has many causes (12 at `L=4`, 130 at `L=5`) and the count grows — the inverse is a *set*, so synthesis needs a preference over causes |

**Axis D came back `k · m` — the preliminary vocabulary delta.** The hub's *rule* does not transfer
to the second real domain: `hub:overBudget` needs budget and cost on **one node**; architect's
`ar:Design` carries both, but purchase's cost (`buy:total`) sits on the *quote* — the rule fires for
architect, does **not** for purchase, and fires again only once purchase adds its own **bridge**
(the shape wall, [`hubs.md`](hubs.md) §5). On same-shape domains the pack is `k + m` (k rules once
+ one binding per domain); across *shapes* each domain needs its own rule, so the site count is
`k · m` (measured: `k=4` hub ops constant, twin ops `4 → 12 → 24`).

**Axis D2 — the decisive probe: is a *shape-bound* rule `k + m`?** D above binds only value *words*.
If the rule **binds the edge too** (a `link` role — the recipe's move), the picture flips:

- the same shape-bound rule fires in **2 of 3** synthetic domains of *differing topology* with a
  **binding alone** (different edge names, different subject classes), and in **3 of 3** once the one
  domain whose graph genuinely differs (a spend reached in **two hops**) adds an **adapter**;
- the *word-bound* hub on the same domain fires **0** — it would need its own rule per shape.

So the *shape* is the unit: a **shape-bound** pack is `k + m + adapters`, while the word-bound one is
`k · m` (one rule per shape). **This is what the (deferred) shape surface rests on — and it holds.**
Two caveats, both live: the shape-bound rule reads **`ALL`** today (a role join — **D57** must bound
it, and D57 must reach *paths* too), and the **adapter** is the real rent (count it).

Per the scout's contract the outcome **picks the track**: the *transfer* broke before the name space
or the inverse did, so the move is **the full vocabulary delta**
([`vocabulary_delta.md`](vocabulary_delta.md) §10, `bench_vocabulary_delta.py`) — price *which*
vocabulary transfers, before scaling the library. Two side findings still name tracks: **C** names
the **engine** (the role-binding join reads `ALL` → D57/RETE), and **B/E** name the ceiling that a
non-absorbing dimension (`scale`) has **no bound** — the MDL optimum holds only for interference.
