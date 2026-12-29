# Subsumption: the safe translation

> **Design note** — the first slice is built (`taxonomy.py`, compiled subsumption judges, a probe).
> Discussion, not a decision.

*Written 2026-12-29, out of the pack-bootstrap conversation ([`hubs.md`](hubs.md),
[`matching.md`](matching.md) §3–§4, [`translations.md`](translations.md),
[`readsets.md`](readsets.md), [`pack_authoring.md`](pack_authoring.md)). Read it with
[`patterns.md`](patterns.md) §2/§5 (name the interface; extract, don't invent) and
[`grounding.md`](grounding.md) §5 (a term must pay rent).*

Bootstrapping the system with packs that "work with everything" — a **boolean algebra** first —
raises one need: a domain's types and predicates must be usable where a pack's more general ones are
expected. That is **subsumption**, and this note argues it is not a new kind of thing but the **safe
end of a translation**.

## 1. The claim

**Subsumption (`rdfs:subClassOf`, `rdfs:subPropertyOf`) is the *lossless* translation: always on,
automatic — the way an object system treats a subclass.** An instance of `Sub` *is* a `Super`; the
entailment is **one-way** and adds no fact the ontology did not already imply. So it wants none of the
machinery the lossy lens needs (a fallback overlay, a stall, a refusal, an ask): it simply holds.

The other end is [`matching.md`](matching.md) §4–§5: a **cross-waist lens** maps one coordinate system
to another and **adds** facts (a "soldier" has rank and allegiance the pattern never had), so it must
run only when the tick would stall, refuse the unrepresentable, and propose or ask. Subsumption is that
move with nothing added — the degenerate case. **Keep them apart:** `lr:Translation` stays the lossy,
stall-gated lens; subsumption is native and always on.

## 2. What the system has, and what it lacks

| layer | follows `rdfs:subClassOf`? |
|---|---|
| **Shapes / validation** | **yes** — pySHACL follows it for `sh:class` and targets, and [`validation.py`](../../engine/loopingrules/validation.py) falls back to a full check when a `subClassOf` triple changes |
| **Rule matching** (operations, judges, action proposers, translations' queries) | **no** — `?x a C` is a literal type test |
| **Read sets** (D57) | **no** — but see §3: they stay sound *through* the derived triples |
| **The NL matcher** ([`matching.md`](matching.md) §3) | **designed, not built** — subsumption is constraint containment, a small reported cost |
| **Translations** ([`translations.md`](translations.md)) | a *lossy* lens, run only in a stalled tick's fallback |

The gap for a pack that reaches every domain is the **rule** layer (and, at the property level, the
predicate a rule names).

## 3. The mechanism: compiled subsumption judges

> **Built** (first slice): [`taxonomy.py`](../../engine/loopingrules/taxonomy.py) computes the closure
> and emits the judges; `Engine.reload_model` compiles them beside the assembled ones.

Subsumption is materialized as **derived triples**, computed by ordinary **judges**:

1. compute the **transitive closure** of `rdfs:subClassOf` and `rdfs:subPropertyOf` over the
   definitions and the knowledge (`taxonomy.subsumption`) — a tiny hierarchy, so the closure is cheap;
2. emit **one judge per `(Sub, Super)` pair**, and one per `(subProperty, superProperty)` pair:
   `CONSTRUCT { ?x a <Super> } WHERE { ?x a <Sub> }`, and `CONSTRUCT { ?s <SuperP> ?o } WHERE { ?s
   <SubP> ?o }`;
3. they run in the normal **judge phase** ([`engine.py`](../../engine/loopingrules/engine.py)), so the
   derived layer carries the entailed triples.

Everything that reads the view — operations, action proposers, the mirror — then subsumes with **no
change to matching**: `match` reads `self.view`, which includes `derived.graph`. And read sets stay
**sound** for free: a new `?x a Sub` wakes the closure judge, whose `?x a Super` is a change that
touches the operation's `(rdf:type, Super)` key, so the operation re-matches. This is **data, not code**
(D16): the closure is knowledge, the judges are ordinary `lr:Judge`s, and a model with no hierarchy
emits none — so every existing model is **unchanged**.

## 4. Why not the two alternatives

- **Query expansion** (rewrite `?x a C` to `?x a ?c . ?c ⊑* C` at each match) would touch *every*
  matcher — the mirror, the rdflib fallback, read sets, the NL matcher — and each place it is missed is
  a silent bug. Compiling the closure fixes it **once**, in the one place everything already reads.
- **A lossless `lr:Translation` flavor** would make subsumption wait for a stall, which is exactly
  wrong: it is always available, so it must not be gated.

## 5. The NL matcher — a cost, not a gate

The matcher already models subsumption as **constraint containment**: `dwarf ⊑ man` is `dwarf = man ∧
short`, so a sub-type fills a port at a **small, reported cost**, never a silent widening
([`matching.md`](matching.md) §3/§5). The bridge ([`mapping.py`](../../engine/loopingrules/mapping.py))
is where the hierarchy will reach the matcher's typing; that wiring is a later slice.

## 6. The operand ladder (what the packs reuse)

Three ways to reach "everything" are **not alternatives — a ladder of suppliers** for one abstract
operand ([`hubs.md`](hubs.md) §1, *resolve an abstract name against the available vocabulary, late*):

1. **Roles** — the domain writes an explicit binding (`ex:isActive` serves `bool:operand`). The hub
   move, one line per domain, the most controlled.
2. **Property subsumption** — the domain writes `ex:isActive rdfs:subPropertyOf bool:flag`, and the
   **engine** resolves it (§3). The explicit line replaced by the safe translation.
3. **Reified propositions** — instead of naming a predicate that *carries* a boolean, the statement
   itself becomes a term, so *any* triple is an operand. This changes **what an operand is**, not how it
   is named.

So the algebra is written over an **abstract operand**, and the suppliers plug in. Roles and property
subsumption first; reification is an *additional* supplier we add later without touching the algebra.

## 7. The first packs

Each pack is a **library** (`lr:library true`) with roles and rules, and its reuse is *measured* (`k +
m` vs `k · m`, [`waists.md`](waists.md) §14–15). A first batch: **boolean algebra** (the worked case,
the operand ladder), **lists / todos** (a list waist), **planning** (the recipe program,
[`patterns.md`](patterns.md) §4). Discipline throughout: **extract, don't invent** — add a role or a
type only when a *second* consumer needs it ([`grounding.md`](grounding.md) §5).

## 8. Open

1. **A cycle** (`Sub ⊑ Super ⊑ Sub`) is meaningless; the closure still terminates, but a **lint** should
   name it.
2. **How much to materialize.** One judge per `(Sub, Super)` pair is simple and bounded by the tiny
   hierarchy; a single transitive-query judge would be fewer rows but a property path (tier F4, reads
   `ALL`). The per-pair judges keep every rule **bounded and cheap**.
3. **Datatype subsumption** (`xsd:integer ⊑ xsd:decimal`?) is a *separate* question — it is not
   `rdfs:subClassOf` and is not this slice.
4. **The property case, measured.** `?s SubP ?o ⇒ ?s SuperP ?o` materializes a copy per superproperty;
   watch the cost when a predicate has many superproperties.
5. **The closure's home** — compiled judges (this slice) vs a built-in derived step. Judges keep it
   data and incremental; a built-in step would be smaller but is code.

## 9. Where it stands

Built (the first slice): [`taxonomy.py`](../../engine/loopingrules/taxonomy.py) (the closure and the
judges), the engine compiles them at load, and `bench_subsumption.py --check` shows a rule over a
`Super` firing on a `Sub` instance — class and property — with a control that does nothing without the
hierarchy. **Next:** the read-set verification (the §3 claim, as a test), the matcher wiring (§5), and
the boolean pack (§6–§7).
