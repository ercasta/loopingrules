# Read sets, the `ALL`, and the closed universe

> **Design note** — implemented (D57).

*Design note, 2026-12-12. Not built. Extends D33; diagnoses the cost D55 (dimensions) and D56
(hubs) both paid, and proposes the fix. Read it with [`patterns.md`](patterns.md) §6/§7,
[`vocabulary.md`](vocabulary.md) §6, [`derivations.md`](derivations.md) (D54),
[`hubs.md`](hubs.md), and D3 (sugar over SPARQL, not a new engine).*

D33 keeps candidates and scores across ticks, rebuilding only what a change *could* affect —
"could affect" decided by **read sets**. Its safe answer for a dynamic name is blunt: *a variable
predicate reads everything* (`ALL`). So the generic rules the last two slices are built on — a
constraint filter over `?dim` (`ar:select`), a hub rule over `?role` (`hub:overBudget`) — are
re-matched every tick. This note asks **why**, and finds that the `ALL` is not the language's
fault.

## 1. The symptom

D33's `readsets.py` parses a pattern and returns a set of **keys**. A constant predicate `p` reads
key `p`; `?x a C` reads `(rdf:type, C)`; **a variable predicate reads `ALL`** — the safe answer.
A changed triple `(s, p, o)` touches key `p`; if it touches nothing in an operation's read set, the
operation's candidates from last tick still hold and it is not re-matched.

So a rule written to be *generic* — `?d ?dim ?wanted` to read a design's value on any dimension —
pays with `ALL`: it is re-matched every tick, whether or not anything relevant changed. The tempting
fix is to **forbid** variable predicates (the README already floats it). That trades the cost for the
feature: the generic rule stops being expressible. The rest of this note shows there is a third way.

## 2. The diagnosis: the analysis is schemaless, not the language

`?x ?p ?o` can match *any* predicate, so — losing no information — it reads everything. The reason
the analysis cannot narrow `?p` is that **RDF is schemaless**: nothing declares which predicates can
appear, so a static pass must assume all. The syntax is incidental; the **schemalessness** is the
cause. SPARQL is where an unbounded name *appears*, not why it is unbounded.

## 3. The observation: our dynamic names are bounded

The generic predicates are not open. They are **constrained to a declared class**, and the members
of that class are **knowledge** — immutable (D28), known at load:

```turtle
?d ?dim ?wanted . ?dim a ar:Dimension .      # ?dim ∈ { ar:hosting, ar:license }   (knowledge)
?class hub:budget ?role . ?x ?role ?value .  # ?role ∈ { ar:budget, ar:totalCost }  (knowledge)
```

So the universe is finite and computable at load. The same holds for a **variable class**:
`?x a ?class . ?class hub:budget ?role` bounds `?class` to the subjects of `hub:budget` in
knowledge (`{ ar:Design }`), so `?x a ?class` is not "every `rdf:type` key" but `(rdf:type, ar:Design)`.
Two shapes bound a dynamic name:

- **class membership** — `?x ?p ?o` with `?p a C` gives `?p ∈ instances(C)`;
- **a role binding** — `?x ?p ?o` with `?s P ?p`, `P` in knowledge, gives `?p ∈ objects(P)`.

## 4. The rule (a domain-aware read set)

When a variable predicate is joined to a declared class or an immutable binding, compute its
universe at load and read the members — plus the key that would *change* the universe:

> read set of `?x ?p ?o` bounded by `?p a C` = `{ (rdf:type, C) } ∪ { p | (p, rdf:type, C) ∈ knowledge }`
> read set of `?x ?p ?o` bounded by `?s P ?p` = `{ P } ∪ { o | (s, P, o) ∈ knowledge }`

**It is sound.** A change that *adds or removes a member* touches `(rdf:type, C)` (resp. `P`), which
is in the set, so the rule re-matches and sees the new member. A change to a *value* on an existing
member touches that member's predicate, also in the set. Any other predicate is genuinely irrelevant,
and now provably so — this is the whole point. `ALL` is the answer when the universe is *open*;
here it is *closed*, so the answer is a small finite set.

## 5. What it buys, and what it costs

- **D33's shape is kept** — still a finite set of predicate keys, just not `ALL`.
- **Generic rules stay generic *and* pruned** — the dimension filter and the hub rule read a handful
  of keys, not everything, and they were never specialized by hand.
- **Adding a dimension or a role is still knowledge-only** (D55/D56): the universe is resolved from
  knowledge at load, so a new member is picked up with no rule change *and* no `ALL`.
- **Cost:** resolve the universe once at load (knowledge is immutable, so nothing invalidates it at
  runtime). The equivalent rewrite is a `UNION` over the members — cheap, because dimensions and
  roles are few. A member added to the *sheet* instead of knowledge still re-triggers correctly,
  through `(rdf:type, C)`.

## 6. Would another language avoid it?

Only by making the universe **closed**. The determinant is closed vs. open, not the syntax:

| Language / engine | The dynamic name | Effect |
|---|---|---|
| SPARQL over RDF, today | `?p` unconstrained | `ALL` — schemaless |
| **SPARQL + a declared class** | `?p a C` | finite set — *this note; still SPARQL* |
| Datalog / SQL over a fixed schema | a `role`/`relation` column | prunes by key — *same effect; you now own the schema* |
| Rete / DBSP incremental matcher | plan order | evaluates `?p a C` first, binds `?p`, derives the same set from the **plan** |
| another surface over the same store | `?p` | identical |

A non-schemaless language avoids the *syntactic* `ALL`, but you then maintain a schema — which we
already have (shapes, dimensions, roles). And a plan-aware matcher gets the same result by **join
ordering**. Nothing about SPARQL forces the conservatism: **the improvement axis is analysis/sugar
over SPARQL, not a new engine** (D3). The Rete/DBSP work D23 anticipates would close it from the
plan; this note closes it from the declared vocabulary, sooner.

## 7. The residual, and a lint

A genuinely **open** name — `?s ?p ?o`, a delete-by-name (`cr:close`) — still reads `ALL`, and
*should*: it is a claim that any predicate may matter. So the design guidance is not "never a
variable predicate" but **bound its universe**: a generic rule declares the class (or binding) its
dynamic name ranges over. That is checkable: a **lint** for *a variable predicate not bounded by a
declared class* (the D23 pattern lint, [`patterns.md`](patterns.md) §7).

## 8. What it corrects

D55 and D56 both named a "middle path" — factor the coupling into a **derivation** of
`ar:compatible`, keeping constant predicates with one place to edit. That path is **blocked**: D38
forbids variable predicates in derivations, so such a derivation would enumerate dimensions by hand.
The operation-level **domain-aware read set** is strictly better — fully knowledge-only *and* narrow.

## 9. First slice

Extend `readsets.py`: when a variable predicate (or class) is joined to `?p a C`, or is the object
of an immutable `P`, emit `(rdf:type, C)` / `P` **plus** the universe's knowledge members, instead
of `ALL`. It needs the model and knowledge at load, so the read set becomes `reads(query, universe)`
computed once per operation and controller. Two checks:

- an assertion that `ar:select` reads `{ (rdf:type, ar:Dimension), ar:hosting, ar:license }` and
  `hub:overBudget` reads `{ (rdf:type, ar:Design), hub:budget, ar:budget, ar:totalCost }` — not `ALL`
  (today the tests assert the opposite, D55's "honest cost"; they would flip);
- the D33 equivalence test still holds on every example (`pick()` with reuse chooses exactly what it
  does without it), and `bench_scaling` shows the idle operations stop being re-matched.

## 10. Result (2026-12-27) — the first slice, built

`readsets.py` resolves the universe at load: `reads(query, universe)` and
`pattern_reads(pattern, prefixes, universe)`, with `universe` the **knowledge** graph, passed by
the engine in `reload_model`. A dynamic name is bounded, all read off knowledge:

- a **class membership** (`?var a C`) → the members of C (key `(rdf:type, C)`);
- a **binding** (`?s P ?var`, `?var P ?o`) → the objects/subjects of P (key `P`);
- **chaining** — a variable predicate whose own name is bounded bounds its partners (the recipe's
  `?use ?role ?value`: `?role` from a `cr:of` makes `?value` the role's objects);
- a **finite path** reads its edges (`SequencePath`/`AlternativePath`/`InvPath`); `*`/`+`
  (`MulPath`) still reads `ALL`.

An **empty** universe is *no* bound — a name over nothing declared reads `ALL`. Measured:

- `ar:select` reads `{ (rdf:type, ar:Dimension), ar:hosting, ar:license, … }` — **not `ALL`** (the
  D55 test flips, [`test_architect.py`](../../engine/tests/test_architect.py));
- `hub:overBudget` reads `{ (rdf:type, ar:Design), hub:budget, hub:cost, ar:budget, ar:totalCost, … }`
  (a new test);
- the **recipe** interpreter is bounded too (`cr:stepSelect` was `ALL`; now finite) — the chaining;
- the **D33 equivalence** holds on every example (`test_reuse`), and the whole suite is green.

The **lint** (`unbounded_names`, `lint.lint_unbounded`) names a dynamic name D57 cannot bound; it is
scoped to the **project's own** operations (a library pack is not the model author's to fix), and
exempts a **delete by name** (`?n ?p ?o`, which *should* read `ALL`).

**Still open.** The universe is **knowledge** only — a binding or member written by a *derivation*
at runtime would need the universe recomputed when its key is touched (the residual).
