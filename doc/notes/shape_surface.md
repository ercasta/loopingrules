# The shape surface — shapes-first authoring over RDF

> **Design note** — discussion, not a decision. **Deferred**: designed here, *not built* — except
> the `vocab:refines` **compile**, now in the engine (`taxonomy.py`; D61's first slice).

*Started 2026-12-27, out of the effects probe and the vocabulary delta
([`effects_scaling.md`](effects_scaling.md) §7, [`vocabulary_delta.md`](vocabulary_delta.md) §10).
It takes [`patterns.md`](patterns.md) §4 (recipes: procedures as data) to its general form, and it
is the surface that would make **D57** ([`readsets.md`](readsets.md)) intrinsic. Read it with
[`hubs.md`](hubs.md), [`slm.md`](slm.md) §2, [`vocabulary_learning.md`](vocabulary_learning.md),
[`code_manipulation.md`](code_manipulation.md), and D3 (sugar over SPARQL, not a new engine).*

## 1. What motivates it

Three findings and one pain, all from the effects/vocabulary work:

- **The break is *transfer*, not algebra.** Composition is linear and the state space closes under
  interference ([`effects_scaling.md`](effects_scaling.md) §7, axes A/B); the thing that failed was
  sharing a *rule* across a second domain — `hub:overBudget` fits architect, not purchase.
- **The cost is `ALL`.** A *generic* rule reads a variable predicate, so it re-matches every tick
  (axis C); D57 would bound it, **if** the universe is declared.
- **A second goal is cheap; a second domain is its own vocabulary.** The vocabulary delta
  ([`vocabulary_delta.md`](vocabulary_delta.md) §10): the `py:`/`math:` code vocabulary is *reused*
  (k+m), the domain's vocabulary is the delta.
- **And the triples are hard to read.** A rule is a SPARQL string that *silently fixes a shape*; to
  change the shape you edit the string.

One sentence ties them together: **the unit of sharing is the *shape*, and the thing RDF omits is
exactly a first-class shape.** Today the shape is implicit (in a `WHERE` clause) and the binding is
half-done (words, not edges). This note proposes making the shape the *surface*.

## 2. "Shape" means three things — the surface unifies them

| sense | today | the surface |
|---|---|---|
| **grammar** | a `sh:NodeShape` on a class | the shape's slots and their kinds/constraints |
| **join arrangement** | implicit in a rule's `WHERE` | the shape's slots and how they connect |
| **declared universe** | nothing (hence `ALL`) | the shape's roles, bound per domain |

## 3. The surface (sketch): a shape, a rule, a binding

You **never write the `WHERE`**. You declare a **shape** (an anchor + named **slots**), write rules
**against the slots**, and the engine **generates** the SPARQL. The hub, shapes-first:

```text
shape OverBudget
  thing    : a class
  budget   : a number  on  thing
  spend    : a number  on  subject
  subject  : a class   reached from thing by link
  check    : spend > budget

rule report-over-budget reads OverBudget
  once
  emit  Finding  "over budget: {spend} > {budget}"  about thing
```

A domain **binds** the shape (one line per slot):

```text
bind OverBudget                       # architect
  thing = ar:Design ; budget = ar:budget ; spend = ar:totalCost
  subject = ar:Design ; link = self
```
```text
bind OverBudget                       # purchase
  thing = buy:Request ; budget = buy:budget ; spend = buy:total
  subject = buy:Quote ; link = buy:chosen
```

**Both fit** — because *where the spend lives* is answered by the binding (`self` vs `buy:chosen`),
not frozen in the rule. The **lowering** (generated) for purchase:

```sparql
?thing a buy:Request . ?thing buy:budget ?budget .
?thing buy:chosen ?subject . ?subject a buy:Quote . ?subject buy:total ?spend .
FILTER(?spend > ?budget)
```

**The read set falls out for free** — `{ (rdf:type,buy:Request), (rdf:type,buy:Quote), buy:budget,
buy:chosen, buy:total }`. That is **D57 by construction**: the shape *is* the universe, so there is
no `ALL` and no analysis pass guessing one.

**The shape wall becomes a load error, not a runtime shrug.** Bind `spend` on the anchor (the old
way) and it refuses:

```text
error: OverBudget needs 'spend' reachable from 'thing' by 'link';
       buy:Request has no such slot. Bind 'link = buy:chosen' with
       'subject = buy:Quote', or declare an adapter.
```

The hub's evolution, in one line each: `spend on thing` (architect only) → `spend on subject reached
by link` (both) → `thing.link.total` as **sugar** for a run of roles (§5).

## 4. One operation, three faces: resolve-late, bound-the-universe

Everything the surface touches is the **same move** — and it is the move [`hubs.md`](hubs.md) §1
already named (*resolve an abstract name against the available vocabulary, late*):

| level | the name | the universe | move |
|---|---|---|---|
| **NL** | a surface word | a slot's candidates | word → term |
| **hub binding** | a role | a class's bindings | predicate → role |
| **slot path** | a walk | the graph's edges | walk → slot |

`nl.py` **already consumes this shape vocabulary**: `?class a lr:InputGoal ; lr:slot ?p` and each
slot is matched by its `sh:class`/`sh:in`/datatype. So **the surface is not a new thing beside NL —
it is the same shapes, extended from *input* to *rules*.** Two consumers, one artifact:

- **NL** fills a shape's slots (a sentence → `slot = value`);
- **a rule** reads a shape's slots (an operation over them).

And each face obeys one rule: **collapse a name into a slot iff it is unambiguous; otherwise expose
the step (roles) or ask.** The word, the predicate, and the walk are collapsed the same way — which
is why the surface and NL are the same design, and why a path is safe exactly where the graph makes
it unambiguous.

**What each gives the other.** The surface gives NL a *bounded* candidate set per slot (ambiguity
shrinks; *"ambiguity → ask"* fires less, and precisely). NL gives the surface a lexicon seed — a
slot's label plus its bound predicates' labels ([`vocabulary_learning.md`](vocabulary_learning.md)
step 2, whose target becomes *(shape, slot)*).

## 5. Paths: sugar over roles (and a D57 obligation)

A slot is a **path over roles**. Roles are the primitive (bindable, max compatibility); a path is
**sugar** for a run of roles — concise, and safe **only where unambiguous**:

| form | example | reaches |
|---|---|---|
| anchor (0 hop) | `spend on thing` | a value on the anchor |
| one edge **role** | `spend on subject reached by link` | one bindable hop |
| fixed chain (**sugar**) | `thing.link.total` (`a/b`) | named hops, collapsed |
| open (**avoid**) | `link+` / `link*` | any number of hops → `ALL` |

**Compatibility vs concision.** Compatibility comes from making the topology a *role* — that is what
let purchase fit. A fixed path is *more concise* but *less flexible* than per-hop roles (it fixes the
hops). So: roles are the primitive; collapse a run into a path iff unambiguous, else expose the hops.

**The read set is not free.** `readsets.py` sends any property `Path` straight to `ALL`. A finite,
declared path must read the **union of its edge keys** (bounded); only `*`/`+` stay `ALL` — correctly.
So **D57 must cover paths, not just variable predicates** ([`readsets.md`](readsets.md) §9).

**An adapter is a shape.** A bridge (purchase's `chosen.total` reaching toward `cost`) is a
*projection*, i.e. a shape. So *"the road must have the same shape becomes: can domain shape D be
adapted to pack shape S by a chain of bindings/paths?"* — checkable, hence a lint.

**Probe (`engine/benchmarks/bench_shape_language.py --check`).** A first cut, green. On **one
vocabulary** — a single node kind (`a vocab:Vocabulary`), so there is no "class vocabulary" beside a
"token vocabulary" and *usage is position*, not kind — and one relation (`vocab:refines`). The compile
turns each edge into entailment judges whose **entailment is position-determined** (the type side
fires where the node is used as a type, the property side where it is used as a predicate; the other
is inert); each judge is *constant-predicate*, so every read set is **bounded** — D57 stays finite (no
`ALL`). On that, a **translation language** — a small fixed *edit alphabet* (`swap` cost 0/exact,
`collapse` cost 1/lossy, `interpose` cost 1/invented) — decides the `hub:overBudget` wall: a
**closure over the declarations** finds the path and its cost (the edit distance — *what we found*,
not a proven minimum), and the **engine** confirms it on a sample graph (`architect` 0 edits,
`purchase` 1 collapse; the answer is a *path* of declared pieces, never a composite). Two controls: an
unreachable domain refuses; an **arrangement trap** (the nodes are reachable, the value is on the
wrong node) fools the coarse closure but not the sample — which is why the closure is paired with
"apply it to a sample graph". Open before it is a *lint*: the alphabet's completeness (does any real
mismatch factor into the fixed kinds?), a canonical shape form, and the cost/fidelity threshold.

**Stress (`engine/benchmarks/bench_shape_stress.py --check`, green).** A family of 15 domains on three
arrangements of the wall: the closure and the engine **agree 2/3** — the divergence is *exactly* the
**off-axis** class (the value on a different node), so the coarse closure's false positives are named,
and the sample application is what rejects them. At scale the compile is **2N judges** (both sides per
edge), the load-time derive is **roughly linear**, and every read set stays bounded (D57). The
**ordered** derive reaches **any** chain length: the load-time derive always did, and the **search's**
own derive now does too — it was a fixpoint with a round budget that stopped at **L = 7**, and is now
**incremental** (each ordered judge's output is added at once, visible to the next), so one pass reaches
any length and the horizon is gone. A `refines` **cycle** is *refused at load* (D38, no fixpoint), and a
**punned** node (used as a type and a predicate) gets **both** entailments. **Lifted into the engine
(2026-12-30):** `taxonomy.py` compiles `vocab:refines` itself now, so both probes **declare the
relation and let the engine compile it** — one constant-predicate judge per side per edge (2N for N
edges), the ordered derive chaining the edges, the cycle and the self-loop refused at load, the punned
node uniform, every read set bounded (D57), and a model with no `vocab:refines` compiling none.

## 6. The constraints — the "right shapes/patterns" the surface must embody

1. **A shape is the unit of sharing** (roles + arrangement), not a term, not a rule
   ([`vocabulary_delta.md`](vocabulary_delta.md), [`hubs.md`](hubs.md) §5).
2. **Every dynamic name declares its universe** (D57), or it reads `ALL` — a shape with an open name
   is a smell.
3. **A rule binds every edge it reads** (the recipe's `rc:link`), never only value words.
4. **A new domain pays:** its vocabulary *and* an adapter where the shape differs — count adapters.
5. **Interference needs an absorbing meet** (axes B/E): a dimension with no dominance order explodes
   the name space; prefer *absorb* over free composition.
6. **The inverse is a set, not a function** (axis F): no canonical cause; a preference among causes.
7. **Extract, don't invent** ([`grounding.md`](grounding.md) §5): a role/shape only when a *second*
   domain needs it; a term pays rent ([`patterns.md`](patterns.md) §6). **Additive, never amended**
   (§5). **Share the word, never the value** ([`grounding.md`](grounding.md) §2).

These are the patterns the scaling work must respect — and the surface must enforce (§4's rule).

## 7. What decides it: the scaling program (do this first)

The surface is a **hypothesis**, and scaling is its **falsifier**. Do *not* build it until the
measurement holds. The experiments to run, posed in **shape** terms:

- **The shape-transfer probe (decisive).** *Built and green — `bench_effects_wide.py` axis **D2***:
  the same **shape-bound** rule (a `link` role) fires in **2 of 3** synthetic domains of *differing
  topology* with a **binding alone**, and in **3 of 3** once the one domain whose graph genuinely
  differs (a spend reached in **two hops**) adds an **adapter**; the *word-bound* hub fires **0**
  (it needs a rule per shape). So a shape-bound pack is **`k + m + adapters`**, the word-bound one
  `k · m` — **the hypothesis holds: the shape is the unit.** *Caveats, both live:* the shape-bound
  rule reads **`ALL`** today (a role join — **D57** must bound it, and reach *paths*), and the
  **adapter** is the real rent (count it). Proceed to the experiments below before building.
- **D57 in the loop (the engine track).** Re-run axis C's per-tick cost with **declared universes**
  (the pruned regime), to price the engine work the surface would make intrinsic.
- **Scale the library.** More dimensions/effects/domains, measuring the slope *with the shape
  discipline* (each rule a shape; each dynamic name bounded) — [`effects_scaling.md`](effects_scaling.md)
  §5's "scale the library" branch, now constrained.
- **The paired twin** ([`expert_cooperation.md`](expert_cooperation.md) §8): price the blackboard
  (`k + m` vs `k · m`) with shapes as the unit.

**The recorded decision (a convention, not an engine change):** adopt the **shape** as the *unit of
measurement and authoring intent* now; implement the surface only if the shape-transfer probe holds.

## 8. Open questions

1. **Notation & home.** Turtle sugar (a `shape:`/`sh:`-style vocabulary + a **compile pass**) — keeps
   the model inert and shareable (D3/D9) — vs a standalone DSL (prettier, a second parser). Lean
   sugar; the UI renders the pretty view.
2. **Paths.** One hop or many? Multi-hop only as unambiguous sugar; the read set of a path is the
   union of edge keys (§5).
3. **Subsume, don't add.** A shape should *unify* SHACL grammar, hub roles and the `cr:RecipeUse` —
   not become a fourth vocabulary beside them.
4. **Where a shape lives** — a *definition* (it generates operations), beside SHACL shapes.
5. **Migration.** Re-express the hub and a recipe first; nothing else needs to move.
6. **Does it stay total?** Conditions are a fixed expression grammar; no functions, no loops — the
   surface must not become Turing-complete (D9, and D56's warning).

## 9. On-ramp (when the probe holds)

`hub:overBudget` + architect + purchase, shapes-first: the compile pass (surface → `lr:Operation`),
the generated operations asserted **query-equivalent** to today's and their read sets the **D57**
sets, `report-over-budget` **firing on purchase with no bridge**, and an unfit binding as a **load
error**. That one slice delivers legibility + D57 + the fit-check — the three threads of the effects
work — with no change to the execution engine.
