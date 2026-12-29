# The NL mapping: from a loaded model to the matcher's inputs

> **Design note** — partly built: the matcher (`semantic.py`) and the **bridge** (`mapping.py`,
> `bench_mapping.py --check`), now wired into the runtime (`nl.py`); the `names` map is deferred.
> Written 2026-12-29.

*Read it with [`matching.md`](matching.md) (the cost, and the closed vocabulary),
[`pack_authoring.md`](pack_authoring.md) §1 (two grammars, one pipeline), [`hubs.md`](hubs.md) §6
(a role surfaces a slot), [`ask.md`](ask.md) §4 (the worked case, "who's winning"),
[`rule_ir.md`](rule_ir.md) and [`fragments.py`](../../engine/loopingrules/fragments.py) (the pattern
walker that tells us a pattern is clean enough to compose), and [`slm.md`](slm.md) §2 (runtime NL
input).*

The shared matcher (`engine/loopingrules/semantic.py`) turns a sentence into **shapes**, and it is
**pure**: the caller hands it four pieces of data and reads the candidates back. The missing piece is
the **bridge** — the function that reads a **loaded model** and produces those four pieces. This note
says what the bridge emits, where each piece comes from in the model, and how it reads a query pattern
down to a shape.

## 1. What the bridge emits

`semantic.parse(sentence, lexicon, shapes, cues, names)` takes four pieces:

- a **lexicon** — `[(term, [type, ...], [surface, ...])]`: a term, the types it can be, and the words
  that name it;
- **shapes** — `[(name, relation, {port: type})]`: an arrangement of typed ports a sentence may
  conform to;
- **cues** — `{relation: [word, ...]}`: the words that cue a relation kind;
- **names** — `{term: (shape, binding)}`: a term that *is a name for* a shape, so mentioning it lowers
  onto the shape, at a cost of 1.

The bridge is a function from a model (a set of RDF graphs) to those four. It adds no matching of its
own; it only *finds* what the model already says.

## 2. Every element has a read side and a write side

The model's element kinds already carry the two halves the matcher needs. This is "the packs are the
grammar" made literal:

| element | reads → a **shape** | writes → a **name** or a change |
|---|---|---|
| **judge** | its `lr:query` WHERE pattern | the fact it CONSTRUCTs: a predicate that *names* the shape |
| **action proposer** | `lr:where` and its considerations' `lr:pattern` | `lr:insert` / `lr:delete`: change fragments (the authoring target) |
| **operation** | its `lr:where` | its `lr:insert`: the way back |
| **translation** | its `lr:query` read side | its CONSTRUCT: a shape *read as* another shape — a **lens**, the cross-waist name ([`matching.md`](matching.md) §4) |
| **definition** | — | the term itself: a name ("an expense is a payment") |

So the **read** side of an element is a shape a sentence may lower onto, and the **write** side is a
name (or the change an author would write). A translation is the cleanest fit for `names`: it already
says *this shape reads as that shape*.

## 3. Where each input comes from

| input | built from |
|---|---|
| **lexicon** | the model's vocabulary — the labels (`rdfs:label` / `skos:prefLabel` / `skos:altLabel`) and local names, as `nl.py` already collects; plus each term's `rdf:type` (what it can be) |
| **shapes** | **SHACL node shapes** for the *ports and types*, and the **read patterns** of judges / proposers / operations / translations for the *arrangements in use* |
| **cues** | the predicates' names and labels, plus the small authored synonym table `bench_authoring` already carries |
| **names** | judges and translations reduced to `(shape, binding)`, and definitions where a name is declared |
| **hubs** | a slot's surfaces gain the labels of the roles bound to it (§6) |

Two sources, two jobs, and the split is the engine's own: **SHACL says what a node may carry** (the
declarative surface — what may be *stated*), while a **judge or proposer says what is reasoned over**
(what is *used*). A shape earns its rent when something reads it, which is the same discipline
[`hubs.md`](hubs.md) §5 and [`pack_authoring.md`](pack_authoring.md) §2 already apply to terms.

## 4. The reduction: a pattern down to a shape

A read pattern is noisy — filters, `BIND`, `NOT EXISTS`, and the engine's own triples. The bridge must
reduce it to a **shape**: an arrangement of domain predicates with typed ports. The steps:

1. parse the query to its algebra (the same walk [`fragments.py`](../../engine/loopingrules/fragments.py)
   and [`readsets.py`](../../engine/loopingrules/readsets.py) already do);
2. keep the **domain** triple patterns; drop `FILTER` / `BIND` / `NOT EXISTS` and the engine's `lr:`
   triples;
3. **type** each variable — from its own `?x a ?class` pattern, from `sh:class` on the shape, or leave
   it untyped;
4. **name** the shape (the element's label, *"open items"*) and **seed its cues** from the predicates'
   names.

[`fragments.py`](../../engine/loopingrules/fragments.py) is what tells us a pattern is clean enough to
compose at all: keep the read sides whose tier is **F0–F2** and refuse the rest with a report
([`rule_ir.md`](rule_ir.md)). This is extraction, not a new grammar — the same move as the fragment
library in [`pack_authoring.md`](pack_authoring.md) §5.

## 5. Settled: a pattern is split, one shape per predicate

SHACL node shapes and query patterns are **multi-predicate arrangements**, but the matcher wants a shape
*selected by a cue* and filled by typed ports. The resolution, taken in the build: **split a pattern into
one shape per domain predicate**, each selected by its own cue — exactly the probe's format (relation =
the predicate, ports = its subject and object, typed). No new multi-predicate shape format is needed, and
every shape stays selectable. The earlier "head predicate, the rest as ports" idea is set aside as
needlessly clever.

## 6. Slice 1 — role resolution over hubs

The first feature the bridge must get right, and the smallest: **a slot's surfaces include the labels of
the roles bound to it** ([`hubs.md`](hubs.md) §6). A domain binds a role with one line in knowledge:

```turtle
hub:budget a hub:Role ; rdfs:label "budget" .

ex:Design  hub:budget ex:designBudget .   # the role hub:budget -> this domain's predicate
buy:Request hub:budget buy:budget .       # a second domain, the same role
```

So the word **"budget"** — defined once, in the hub — surfaces the slot in *every* domain that binds the
role. The move is small: a slot's surfaces are its own labels, plus the labels of the roles whose binding
points at it. Nothing else: no join shape, no value.

**Built:** `engine/loopingrules/mapping.py` — the binding walk and `slot_surfaces`, plus the `lexicon`
— and `test_mapping.py`, with two domains that bind one role to different predicates and share the
single label.

**Not** here: *ambiguity → ask* when a word resolves to two slots (slice 2), and the role-as-value case
("winning" → a `req:Want` role, [`ask.md`](ask.md) §4), which is the value half of the map.

## 7. Where it stands

Built in `engine/loopingrules/mapping.py`: the **lexicon** (the model's words and types), the
**shapes** (SHACL and the read patterns of judges / proposers / operations / translations, split per
predicate, §5), the **cues** (seeded from those predicates), and the **hub half** (§6). `bench_mapping.py
--check` reads the `requests` app as a **loaded model** and lowers the worked case — *"who's winning"*
lands on the `wants` shape — with a control that collapses; `test_mapping.py` pins the properties.

**Wired into the runtime.** `nl.py` now reads its words through the bridge, and its **input surface**
from the packs: a property shape flagged `lr:input true` is what a person may *state*. So `lr:InputGoal`
is **retired** — the declaration lives with the shape, one line, and the hub's word surfaces the slot
(`test_nl.py`). A question is no longer an `lr:about` node either: it is the **ask waist**
([`ask.md`](ask.md)), an ordinary shape the bridge supplies.

**Deferred:** the **names** map. A term that *names a shape* needs a declared definition edge, and its
form is open ([`matching.md`](matching.md) §7), so it is not guessed here.

**Reconcile in the sweep:** [`pack_authoring.md`](pack_authoring.md) §2 and
[`shape_surface.md`](shape_surface.md) still describe `lr:InputGoal` as the input registry to
*generalize*; that is superseded by the `lr:input` flag above.
