# hub — a shared vocabulary other packs bind to

A **hub** is a library pack that carries a small, domain-free **vocabulary** — *roles*, not
workflows. A rule names a role; a domain supplies the **words** for it with a **binding**, one
line per role. So one rule serves every domain that binds its roles, and a new domain does not
recreate a dedicated path.

```turtle
# the hub: the roles, and a rule that names only them
hub:budget a hub:Role ; rdfs:label "budget" .
hub:cost   a hub:Role ; rdfs:label "cost" .

hub:overBudget a lr:Operation ; rdfs:label "report: over budget" ;
  lr:where """
    ?x a ?class .
    ?class hub:budget ?budgetRole ; hub:cost ?costRole .   # the binding: role -> the domain's word
    ?x ?budgetRole ?budget ; ?costRole ?cost .
    FILTER(?cost > ?budget) ... """ .

# architect binds it — one line, its own words
ar:Design hub:budget ar:budget ; hub:cost ar:totalCost .

# a second domain binds the same rule with its own words
buy:Request hub:budget buy:budget ; hub:cost buy:total .
```

This is the `cr:RecipeUse` idea from [`layers/core`](../train-recipes/layers/core) — a **role**
is a predicate whose object is the domain's term (`?use rc:option train:Train`) — one level *down*:
not a recipe but a single rule, and not just verbs but shared **attributes** (`budget`, `cost`).

## Why "hub"

In the model graph ([`vocabulary.md`](../../doc/notes/vocabulary.md) §6) a hub is an
**articulation point** many paths funnel through, and in the routing picture
([`agent_net.md`](../../doc/notes/agent_net.md) §6) it is the **shared sub-path** — the skeleton
that lets goal policies *factor* (`G + H`, not `G × S`). Going through a hub is taking a
**highway**: many goals are reached without a road built per goal. See [`hubs.md`](../../doc/notes/hubs.md).

## The discipline (it is data, so it must earn its keep)

- **Extract, don't invent.** Add a role only when a *second* domain needs it
  ([`grounding.md`](../../doc/notes/grounding.md) §5); a hub nobody binds is pure description
  length (the SKOS trap, [`patterns.md`](../../doc/notes/patterns.md) §3).
- **Share the word, never the value.** `budget` as a role is fine; the number, the threshold, the
  norm stay the domain's ([`grounding.md`](../../doc/notes/grounding.md) §2/§5).
- **The road must have the same shape.** A role binds a *predicate*; the rule also fixes the
  *join shape* it reads it in (here, budget and cost on the *same* node). A domain whose cost sits
  on another node needs a bridge (a derivation) or a different rule — the role is not enough.
- **Additive, never amended** ([`patterns.md`](../../doc/notes/patterns.md) §5): a role's meaning
  is fixed; a new one is a new term, so learned weights pinned to a role stay valid (D49).

`examples/architect/layers/hub` is this pack installed; `engine/tests/test_hub.py` drives the
*same* pack over a second, synthetic domain with only a binding line changed.
