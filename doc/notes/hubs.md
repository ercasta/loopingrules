# Hubs: shared vocabulary packs, and the highways through them

> **Design note** — partly implemented (D56, the hub pack and the role binding); the **NL half**
> (§6, a role surfaces a slot) is now built and wired into the runtime
> ([`nl_mapping.md`](nl_mapping.md)).

*Design note, 2026-12-12. The first slice is **built** (`examples/hub`, installed as
`examples/architect/layers/hub`, `engine/tests/test_hub.py`). Read it with
[`patterns.md`](patterns.md) §1/§2/§5/§6, [`grounding.md`](grounding.md) §2/§5,
[`vocabulary.md`](vocabulary.md) §3/§6, [`agent_net.md`](agent_net.md) §6 (the routing table),
[`slm.md`](slm.md) §2, and D28/D53/D55/D56.*

Two observations, one mechanism.

**Observation 1 — shared concepts want their own pack.** A concept like **budget** recurs across
domains: `ar:budget` (a design), `train:budget` (a trip), `buy:budget` (a request). It, and its
companions (`cost`, `deadline`, `priority`), are not any domain's. Left in each domain, every rule
that uses one is written per domain. Moved to a shared pack — a **hub** — many rules reach many
goals without a dedicated path. That is the image worth keeping: **a hub is a highway.**

**Observation 2 — the NL converter is already adaptive, so why not rules?** `nl.py` maps a
sentence to the *available* vocabulary: it renders a term's `rdfs:label`/`skos:altLabel` and picks
the one in the sentence, so "budget" resolves whether it is defined here or in a more generic pack.
A **rule** could resolve the same way — against whatever pack provides its words.

## 1. One move, two duals

Both are the same operation — *resolve an abstract name against the available vocabulary, late*:

| | resolves | when | kind | mapping lives in |
|---|---|---|---|---|
| **NL → SPO** (`nl.py`) | a **surface form → a term** | runtime | lexical, fuzzy | the **lexicon** (data) |
| **a rule** (this note) | a **role → a predicate** | load | structural, exact | the **binding** (data) |

When a user's word and a rule's role both resolve to the same **hub term**, the path through the
hub is shared — the highway. NL adapts over an *extensible lexicon*; a rule adapts over an
*extensible binding*. Neither compiles the mapping in.

## 2. A hub is the shared sub-path

In the routing picture ([`agent_net.md`](agent_net.md) §6) a hub **is** the shared skeleton `H`
that lets goal policies *factor* (`|Goals| + |options|`, not `|Goals|·|Situations|`). In the
model graph ([`vocabulary.md`](vocabulary.md) §6) it is an **articulation point** many paths fun-
nel through. So hubs are what make "common paths" cheap: the vocabulary that recurs across goals
is exactly what a hub names once. The `paired_twin` ([`expert_cooperation.md`](expert_cooperation.md)
§8) can price it: a hub term used by *k* rules in *m* domains is *k·m* sites in a scripted twin,
*k + m* here.

## 3. What a hub is, and what a domain does

A hub is a **library pack** (`lr:library true`, D31/D53) carrying:

- **roles** — a term in the hub's namespace (`hub:budget a hub:Role`), the *words* a rule may name;
- **rules** — operations/judges that name only roles, never a domain predicate;
- (later) a **lexicon** — the surface forms the NL converter resolves to the roles.

A domain **binds** each role to its own predicate, one line, in **knowledge** (D28):

```turtle
ar:Design  hub:budget ar:budget   ; hub:cost ar:totalCost .   # architect
buy:Request hub:budget buy:budget ; hub:cost buy:total .       # purchase
```

This is the `cr:RecipeUse` idea (from the retired `train-recipes` example) — a **role** is a
predicate whose object is the domain's term (`?use rc:option train:Train`) — one level *down*: a
single rule rather than a recipe, and shared **attributes** as well as verbs. `travel-reasons` is
another hub, of *values* (a shared reason taxonomy other domains point at).

## 4. The first slice (built)

`examples/hub` carries `hub:budget`, `hub:cost` and one rule, `hub:overBudget` — a thing whose
measured cost exceeds its budget. `examples/architect/layers/hub` installs it and one knowledge
line binds architect's words (`ar:Design hub:budget ar:budget ; hub:cost ar:totalCost`), so the
**architect's own over-budget operation is gone** (D55's example): over budget is not architect's
code. `test_hub.py` drives the *same, byte-identical* pack over a **second synthetic domain** with
only a binding line changed, and checks the rule text names no domain word.

## 5. The walls (all named before, all real)

- **The ontology trap.** A hub nobody binds is pure description length (the SKOS trap,
  [`patterns.md`](patterns.md) §3; the CYC antipattern, §2). **Extract, don't invent**: add a role
  only when a *second* domain needs it ([`grounding.md`](grounding.md) §5); **a term must pay
  rent** (§6's MDL optimum).
- **The value seam.** Share the **word**, never the **value**: `budget` as a role is fine — the
  number, the threshold, the norm are the domain's ([`grounding.md`](grounding.md) §2/§5). A hub
  ships vocabulary and defaults-as-priors, and the deviation is learned (D49).
- **The road must have the same shape.** A role binds a *predicate*, but the rule also fixes the
  **join shape** it reads it in. `hub:overBudget` needs budget and cost on the **same node**; it
  fits architect (`ar:Design` carries both) but **not purchase**, whose chosen quote's `buy:total`
  sits on another node. Sharing the *word* is not enough if the *sentence* differs — the domain
  needs a **bridge** (a judge putting the quote's total on the request) or a different rule.
- **Ambiguity → ask.** If two packs define "budget", which wins? `bench_nl_input` found the
  residual *was* ambiguity, answered by **asking**; a synonym must be **checked**, not appended
  (the shadowing bug). An adaptive rule binding needs the same: a *lint* for a class bound twice
  to one role.
- **The read-set cost, again.** Role resolution is a variable-predicate join
  (`?class hub:budget ?role . ?x ?role ?value`), so the rule reads `ALL` (D33) — the same cost D55
  paid for dimensions. The fix is **D57** ([`readsets.md`](readsets.md)): the role's universe is
  *declared* (`hub:budget`'s objects in knowledge), so the read set is finite and the rule stays
  generic **and** pruned — no `ALL`.
- **Additive, never amended** ([`patterns.md`](patterns.md) §5): a role's meaning is fixed; a new
  one is a **new term**, so weights pinned to a role stay valid (D49). A hub is a versioned
  dependency (D28's gaps: pinning on `lr:extends`, install/disable).

## 6. The NL half — the same resolution, made shared

The converter today resolves a surface form against the labels of the term a slot names. With a
hub, a slot's surfaces should also include the labels of the **roles it is bound to**: a domain
binds `ar:budget hub:budget …`, and `hub:budget`'s label/altLabels ("spend limit", "budget")
surface the slot — so "budget" is defined **once**, in the hub, and every domain inherits it. That
is the concrete convergence of Observation 2: the *same* hub that lets a rule adapt lets the
converter adapt. Not built; a small change to `nl.py`/`suggest.py` (walk the binding), plus the
**ambiguity → ask** branch above.

## 7. Open questions

1. **The binding's home.** A binding is knowledge about a *class*, so it lives in the projecting
   pack, not the hub. Is there a case for a hub to ship *default* bindings — "if a class has a
   `?x ?p ?v` that looks like a budget, bind it"? (A hub advertising the roles it can serve from a
   matching shape is proposed, and risky: it is inference the author did not write.)
2. **Shape, not just word.** Should a role declare the **join shape** it expects (budget and cost
   on one node), so a rule and a binding can be checked for fit at load — the "road has the same
   shape" wall made a lint?
3. **The role vocabulary's optimum.** The MDL optimum of [`patterns.md`](patterns.md) §6, for
   *roles*: how many verbs/attributes a hub should name before it is an invented ontology.
4. **A hub of hubs.** `core` (verbs), a shared-attributes hub, `travel-reasons` (values) — is a
   hub itself a member of a hub (the `Pool ⊑ Expert` trick, [`experts.md`](experts.md))?
5. **Compile or interpret the binding?** Load-time expansion (constant predicates, one place per
   domain) vs the variable-predicate join (`ALL`). The D54 trade again.

## 8. Next

- **Purchase's bridge** — a judge putting the chosen quote's `buy:total` on the request, so
  the same `hub:overBudget` rule serves a second *real* app (the shape wall paid).
- **The role-aware lexicon** (§6): `nl.py` follows the binding, so a hub word surfaces a slot in
  every domain; and the **double-binding lint**.
- The **`paired_twin`** ([`expert_cooperation.md`](expert_cooperation.md) §8), so "one rule, many
  domains" is a *measured* slope, not an assertion.
