# Translations: reading a shape as another shape

> **Design note** — partly built (the first slice, its tests, and the compile probe). Discussion,
> not a decision.

*Design note, 2026-12-29, out of the pack-authoring / NL-ingestion conversation and the question
"does x have a weapon when x is a soldier". Read it with [`waists.md`](waists.md) §16 (the circles,
per-circle rules, paths vs shortcuts), [`reuse.md`](reuse.md) §1/§6/§9 (lower / higher / within; the
closure rule; support, not bridges), [`hubs.md`](hubs.md) §1/§5 (resolve to a role; the shape wall),
[`matching.md`](matching.md) (the cost) and [`policy_engine.md`](policy_engine.md) §1.7/§1.18/§1.19
(exact vs lossy; a lens; a projection never competes). The slice is
`engine/loopingrules/translations.py`, `engine/tests/test_translations.py`, and the compile probe
`engine/benchmarks/bench_translation_compile.py`.*

## 1. The claim

A **translation** reads one shape as another. It is what lets a question asked once, over a shared
**coordinate**, be answered by a vocabulary that does not state that coordinate — *without* writing
the question per vocabulary (`M + N`, not `M × N`). "Does x have a weapon" resolves to the shared
role `hub:carries`; "x is a soldier" is the domain's wording; a translation is the one line that
reads the second as the first.

In the circles picture ([`waists.md`](waists.md) §16): the question is **inner** (shared), the facts
are **outer** (a vocabulary), and the translation **lowers the fact inward**. So a translation goes
**vocabulary → coordinate**, never vocabulary → vocabulary. Inward is one hop per vocabulary
(`+1`); sideways is the CYC bridge and it blows up (`reuse.md` §9). This is the whole discipline.

## 2. A translation is a pass (the compiler frame)

A translation is a **micro pass**: match a shape → check it is legal to read it → rewrite → carry
what it preserves, with a **cost** deciding whether it is worth it. That framing settles four things
the older, scattered forms never stated: a **precondition** (the join shape), a **legality check**
(the shape wall, [`hubs.md`](hubs.md) §5), a **rewrite** (`lower` / `higher` / `within`,
[`reuse.md`](reuse.md) §1), and an **invariant** (what it preserves — here: *nothing about the sheet
changes; only the reading does*).

And unlike a compiler, it has a third outcome: a compiler fails, we **ask** ([`grounding.md`](grounding.md) §5).
A chain that cannot reach a match, or a lossy one past the threshold, raises a hand.

## 3. What is built (the first slice)

- **`lr:Translation`** — a definition (like a judge, D28), carrying **`lr:query`** (a SPARQL
  CONSTRUCT) and **`lr:enabled`** (default true). It is loaded like a judge; its triples do **not**
  go to the shared view.
- **The fallback.** `Engine.decide_actions` competes as before; **only when nothing matches exactly**
  does it read the view through the translations into an **overlay**, retry the competition against
  that overlay, and take the winner if one appears. The overlay is **never merged** — not the sheet,
  not the derived view. It is **three tiers** now (D60): the **compiled lookup** (`Engine.macros`, one
  hop per verified macro), then the greedy depth-N walk (`Engine._translate`, recency order), then —
  if neither unstalls — the **search** over the readings (`Engine._search_unstall`). The greedy pass is
  the search's depth-1, no-backtracking special case, so a chain the single pass misses is still
  reachable.
- **Non-competing.** A translation is never a candidate; it only *awakens* a judge or a proposer.
- **Disableable.** `lr:enabled false` turns one off; `Engine.set_translations(False)` turns the whole
  system off for a session (**the hallucination lever**, D37's shape).
- **The chain.** Up to a flat **N** passes (`lr:translations lr:depth N` in knowledge, default 1),
  each pass seeing the previous one's triples.
- **The order.** **Recency**: the translation touching the newest change first (a fresh fact is
  usually the one whose vocabulary is not yet joined), ties by IRI — deterministic, so the run
  replays (D52).
- **The evidence.** A tick that used the fallback records the **chain** in its report
  (`TickReport.translated`), the decision's explanation — never on a triple.

## 4. It is a reading, not a fact — so no provenance

The temptation is to tag each derived triple with where it came from. We do not (`translations.md`
conversation, 2026-12-29): the control is *which translations are on* and *when they run*, and the
scope of the fallback **is** the provenance. The overlay is dropped when it is not needed and never
merged, so a lossy reading cannot pollute the regular view. The **evidence contract**
([`pack_authoring.md`](pack_authoring.md), principle 8) survives where it already lives: the per-tick
**explanation**, which can name the chain a decision leaned on.

The one thing to keep: a **durable** decision taken through the fallback is journaled like any move,
so replay needs the **enabled set and N pinned to the model version** (D52). Lighter than
provenance — but not nothing.

## 5. The three bounds — and where the ask belongs

A fallback is bounded by **N** (length), by the **cost threshold** ([`matching.md`](matching.md) §5:
exact 0 < within/higher < lower < cross-waist; past it, **ask**), and by the **enabled set** (trust).
Fidelity **composes**: one lossy hop makes the whole reading *default-true*, one refusing hop blocks
the chain. So the honest knob is **cost, not length** — a long chain of exact passes may be fine; a
short chain with one lossy hop should raise a hand. (This is why a *single* flat N is only the first
slice: it is a termination and hallucination bound, not a quality model.)

## 6. The engine's use — where they run

Split by *when*; the first slice builds the third:

| when | what it is | built? |
|---|---|---|
| **load** | resolve a signature by lowering terms to inner circles (the D54 compile-or-interpret choice) | no |
| **match** | a `within`/`lower` read that brings a read set into a shape a rule expects (part of the read-set closure, not a step — [`policy_engine.md`](policy_engine.md) §1.19) | no |
| **tick** | the fallback: nothing matched exactly, **search** the readings for a state an action applies in | **yes** |
| **authoring** | the semantic parse is itself a lowering ([`matching.md`](matching.md) §4, "a trooper" → `armed`) | via the probe |
| **verify** | the lints (meet, shape-wall, round-trip — [`policy_engine.md`](policy_engine.md) Open 21) | no |

## 7. Composition, not bridges (the guard)

A translation must **meet** another to compose — `X → C` and `C → Y` compose at the shared coordinate
**C**; if two do not meet, the outcome is a **refusal** or an **ask**, never a silent map
(`reuse.md` §6). A chain is a **path** in that graph, and "up to N passes" is "a path of length ≤ N":
the compiler's fixed pipeline is the special case where every path is a chain. So the eventual shape
is a **cost-bounded search** (cheapest path, fixed tie-break), and a **frequent chain is a macro** — a
learned shortcut, verified against its expansion ([`waists.md`](waists.md) §16). The meter is the
**routing**: do matches form a chain through a shared middle, or does each jump direct? Each pass is
`+1`; the price is **search** (`reuse.md` §9).

## 8. The worked case (built)

The m,n,k family. A resolver answers "which cell is **most central**?", reading `ex:central` — which
**no judge derives**. A translation reads the grid's `gd:degree` (lines through a cell) as
`ex:central`:

```turtle
ex:degreeAsCentral a lr:Translation ; rdfs:label "a central cell is a central thing" ;
  lr:query """CONSTRUCT { ?cell ex:central ?d } WHERE { ?cell gd:degree ?d }""" .
```

With the translation off, the want is unanswerable and the tick **stalls** (the request stays open).
With it on, the fallback fires, the resolver answers `b:c_1_1` (the centre, 4 lines), and
`(b:c_1_1, ex:central, 4)` is **never** in the view or the sheet. That is the whole mechanism: a
shape read as another shape, only when the exact computation would stop, without changing a fact.

## 9. Compiling the composition (AOT)

Authoring *passes* (M+N) is small and maintainable; **searching** a chain at runtime is the price
([`reuse.md`](reuse.md) §9). The compiler's answer is to pay that price **once, offline**: compile
the compositions into **direct translations** (a flat table) and let the runtime *look up* instead of
walking. Authored M+N → compiled M×N → verified → run the flat form.

The disciplines:

- **Derive from traces, not a blind closure.** Enumerating every pipeline is exponential in *paths*
  and most never occur; derive the chains the corpus uses ([`waists.md`](waists.md) §16, *do not
  classify — observe*; the miner's stance, [`domino.md`](domino.md)).
- **A shortest path, not path enumeration.** For each (start shape, target shape), the **cheapest
  chain ≤ N**: a shortest-path over the translation graph with the costs of
  [`matching.md`](matching.md) §5. The useful output is the *pairs* — **including pairs whose target
  is an intermediate shape**, so the table is closed and any shape is one hop — and **the cheapest
  wins**: an authored direct edge beats a longer chain, so no spurious macro is emitted for it.
- **Fidelity composes**, so the macro carries the composite: exact only if *every* hop is exact; one
  lossy hop makes it **default-true**.
- **Verify against the path.** A derived macro is run against its **expanded chain** (a differential
  test, the compiler's *translation-validation*). Each macro's contract is its own **target shape**,
  and the table is **closed over every shape the chains reach** — intermediates included — so a
  reader has a one-hop macro for whatever it wants. The check is **seeded on the macro's start
  shape**, because the chain also fires on unrelated data. This is the one place the *checker* may
  track derivation; the runtime reading never does.
- **The path stays the definition; the table is a cache.** The search is the ground truth; the
  compiled form is an optimization, regenerated when an authored pass changes (the recipe-version gap
  of [`slm.md`](slm.md) §6) and pinned to the model version (D52/D49).

**The trade — runtime memory.** The flat table is not free: more `lr:Translation`s loaded, more read
sets checked when a tick stalls, and a build/regeneration step with an invalidation rule. So the
offline step must be **demand-driven** and **gated on a measured hot cost** — derive a macro only for
a pair the traces show is looked up often and whose chain is longer than one hop ([`waists.md`](waists.md)
§16's falsifier: *the search cost outrunning the saving*).

**Built.** The engine **compiles the table itself** now (`engine/loopingrules/compile.py`, D60):
`Engine.macros` is the composite of the authored translations, up to the flat depth N, and a stalled
tick **looks it up first** (one hop), then the walk, then the search. A macro joins two translations at
a shared predicate, produces the **intermediate** (never reads it) and writes only the **final** shape,
so the intermediates get their own macros (the closure); the cheapest composite wins per (input shape,
output shape) pair, and an authored **direct edge** beats a longer chain. Only the **conjunctive,
BGP-only** subset composes — a body of plain triple patterns, no FILTER, UNION, OPTIONAL, path or
aggregate — and anything else is **refused**, never guessed. Every macro is **verified against its
chain** on a sample before it is kept (the differential test); off unless the model asks with
`lr:translations lr:macros true`, so a model that does not opt in is unchanged.
`engine/benchmarks/bench_translation_compile.py --check` now drives that engine compile (it used to
re-implement a toy): it shows the macros, confirms each agrees with its chain, catches a **mangled**
macro (so the test is not vacuous), and shows the authored direct edge is not re-emitted.

And `engine/benchmarks/bench_search_rounds.py --check` makes the cache **iterative** — the
**multiround** search: promote a found chain to an *atomic* translation, search again. On a 32-pass
chain with a step budget R = 2, the reach grows **geometrically** (`R**k`: 2, 4, 8, 16, 32 in five
rounds), so the per-round budget is a *step size*, not a wall. The catch it measures: this holds only
if each round promotes the macros for **every anchor** (the full pair set); promote only the *longest
chain from the origin* and the growth is **linear** (2, 3, 4, … — the macro is anchored and cannot
chain with itself). So the **library is the cost** (O(L²) macros), which is why the trade above stays
*demand-driven*; the differential test keeps every promoted macro honest.

The **fragment** that makes a composition sound — why full SPARQL resists it, and what to borrow from
Datalog and compilers — is [`rule_ir.md`](rule_ir.md).

## 10. Open

1. **Which translations to try.** Recency is the first policy; a cost-ranked order, and a secondary
   key (specificity) so recency cannot be gamed by churn, are open — and `waists.md` §16 says
   *observe*, so this is a benchmark, not a proof.
2. **N: flat or per-reader.** Flat now; a per-reader "how hard will you think" is the alternative.
3. **The read-set cost.** A translation reads more (and a rewritten name may read `ALL`, D57); the
   fallback only runs when stalled, which bounds it, but the lint is missing.
4. **The lazy view.** A per-match overlay is what is built; a *cached* view of a translation (a
   deferred projection) is the departure from [`policy_engine.md`](policy_engine.md) §1.19 that is
   **not** taken — kept uniform until a measured residual demands it.
5. **The lints** — the meet lint, the shape-wall lint, the round-trip lint, and "a translation no
   rule can use" (rent).
6. **A translation in the shipped examples.** Inert as written: the m,n,k tick never stalls
   (`develop` always applies), so a shipped translation would never fire without new content (an
   unanswerable want, as §8). To be decided with the example owners.
