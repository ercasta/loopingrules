# Rules as triples: the rule as first-class data

> **Design note** — discussion, not a decision. **Not built.** This is the note the handoff names as the
> first action for the "rules as triples" thread.

*Started 2026-12-30, out of the games / shape-language probes and the question "can a rule be data we
can search, not a string we edit?" It takes the composition law of [`rule_ir.md`](rule_ir.md) and the
shape-edit language of [`shape_surface.md`](shape_surface.md) §5 (D61) one step further: make the
**rule's body and head triples** the surface, and SPARQL an internal notation. Read it with
[`waists.md`](waists.md) §3–§4 (facet = feature = port = signature; a shape is an arrangement of ports)
and §14–§16 (a pack's signature; the circles), [`translations.md`](translations.md) §9 and
[`rule_ir.md`](rule_ir.md) (composition, the F0–F2 fragment), [`games.md`](games.md) §5 (why the `game`
pack forks), [`pack_authoring.md`](pack_authoring.md) §1 (the packs are the grammar),
[`policy_engine.md`](policy_engine.md) §1.3/§1.16 (a novel composition; the language boundary),
[`domino.md`](domino.md) (the miner), and [`matching.md`](matching.md) §3 (a type is a coordinate). The
pieces that already exist are `engine/loopingrules/fragments.py`, `readsets.py`, `compile.py`,
`taxonomy.py`, `boolean.py`, and the search (`search.py`).*

## 1. The claim

Today a rule is a **SPARQL string**: a judge and a translation carry `lr:query` (a CONSTRUCT), and an
operation carries `lr:where` / `lr:insert` / `lr:delete` (a pattern and a delta). The **shape** — which
nodes and edges the rule reads, and how they join — is *implicit* in that string, so changing the shape
means editing the string.

The claim is one sentence: **the rule is the data, and the string is only a notation.** A rule is a
**pattern** (a small graph of triples, with variables), a **delta** (the triples it adds and removes),
and a **law** (what kind of rule it is). Written that way, a *variation* of a rule is a **graph edit**
(change one triple, one predicate, one variable), and a generator can **search** variations instead of
an author editing text. SPARQL stays useful as an **internal notation** the engine may render or match,
but the thing we author, store, share and search is triples.

This is not a new idea in the project — it is the direction the games probes opened
([`games.md`](games.md) §5: a rule change is cheap only as far as the packs are factored), and it is
what `compile.py` already does: to compose two translations it *reads the string back into* a pattern
and a head. That reading is the proof that the triple form is the real content.

## 2. Why triples, not a string

Four reasons, each already felt:

- **Legibility.** A `WHERE` clause silently fixes a shape ([`shape_surface.md`](shape_surface.md) §1);
  the triples say the shape out loud, so a person can see it and a UI can draw it.
- **Variation.** A variation of a rule is a graph **edit** — add a triple, swap a predicate, move a
  value — not a string rewrite. That is what lets an external tool **propose typed mutations** and an
  evaluator score them (the "search pack", §10).
- **Composition.** Composition is defined on *patterns* (unification plus a join), not on text
  ([`rule_ir.md`](rule_ir.md) §3). Working in triples makes the composition law the primitive and the
  string a rendering.
- **The universe (D57).** A pattern's read set is computed from the *declared types* of its variables.
  In triples those types are explicit; in a string they are re-derived every time.

## 3. A rule is a pattern, a delta, and a law

A rule is three parts:

| part | what it is | example |
|---|---|---|
| **pattern** | a set of triple patterns (a small graph), with variables and their declared types | `?cell a gm:Playable ; gm:mark ?owner` |
| **delta** | the triples to **add** and to **remove** | add `?cell gm:markedBy me` |
| **law** | the *kind*: how the engine treats it | a **judge** (derive), an **action** (compete), a **reading** (a lens), a **change** (an operation) |

The **law** is the thing that must stay separate, because the same pattern-plus-delta means different
things. A *reading* (a translation) is speculative — it writes to an overlay and is never merged; a
*change* (an action) is committed and journaled; a *judge* derives a fact and never competes
([`policy_engine.md`](policy_engine.md) §1.19). So the data is shared and the law differs:

| law | output | composes? | competes? |
|---|---|---|---|
| **judge** | a derived fact | within F0–F2 | never |
| **reading** (translation) | an overlay fact | **must** (it is the compile's customer) | never |
| **action** (action proposer / operation) | a committed change | no — moves run one at a time | yes |

This is the whole of [`translations.md`](translations.md) and [`interpretations.md`](interpretations.md)
restated at the level of data: a reading and a move are **both a delta** (the search already treats them
as one `Step`, in `engine/loopingrules/search.py`), and what distinguishes them is the law, not the
representation.

## 4. The waists: fixed composition, growing algebra

A rule is **stated over waists**. A waist is a **coordinate**: a name, the finite set of values it
ranges over (its universe, D57), and a tiny **algebra** — the law for combining two of its values
([`waists.md`](waists.md) §4). A **shape** is an *arrangement* of waists (its ports and how they join),
and a rule's pattern is a shape.

The one discipline that makes this tractable ([`waists.md`](waists.md) §4, [`rule_ir.md`](rule_ir.md)
§6):

> **The fixed part is *composition*. The growing part is the *waists* (data).**

Composition is fixed — it is unification plus a join, and it only works inside the conjunctive fragment
(F0–F2, §7). Everything that grows is a waist: you add a waist *with its own tiny algebra*, and it
composes with the rest because the *composition* did not change.

The waists the project already carries, each with its little algebra:

| waist | values (universe) | algebra (the meet) | where |
|---|---|---|---|
| **turn** | whose turn it is | a flip — a two-state cycle (determinate) | the `turn` pack |
| **boolean** | true / false over predicates | and / or / not — a boolean lattice | `boolean.py` |
| **refines** | an is-a partial order | transitive closure — a meet | `taxonomy.py`, D61 |
| **grid** | cells, directions, lines | an arrangement (a line is a run of cells) | the `grid` pack |
| **game** | win / draw / threats | an outcome (over / settled) | the `game` pack |
| **requests** | open / answered | a protocol that closes | the `requests` pack |
| **hub role** | the predicates bound to a role | a role binding (the degenerate case) | [`hubs.md`](hubs.md) |
| **math value** | a number; a formula tree | sum, a conditional — a fold | `math:` / `pyast` |
| **edit alphabet** | swap / collapse / interpose | an edit distance (a cost) | [`shape_surface.md`](shape_surface.md) §5 |

The first three are **compiled** today (into ordinary judges), which is the pattern: a waist's algebra
lives in the model as data, and the engine compiles it into the derived layer. Adding a waist is adding
a small pack, not editing the engine.

## 5. One loop, N algebras

Why this is not a programming language, and why that is the point ([`waists.md`](waists.md),
[`policy_engine.md`](policy_engine.md) §1.16):

- **The control flow is fixed.** The engine's tick — *derive → compete → check → apply*
  ([`domino.md`](domino.md)) — is one universal loop. It **interprets** rules; it is not rewritten per
  rule or per waist.
- **An algebra plugs in as data it discovers.** The engine does not call into a waist's code; it reads
  the waist's declarations (a universe, a merge law) and compiles them into ordinary derived facts. The
  loop never grows.

A general programming language grows the other way: its classes *encapsulate* an algebra, but to use
them the framework must be **written to call them** — so the framework grows **per algebra**. Here it
does not: one loop, N algebras — **M + N, not M × N**.

The price is exactly the constraint: the rule surface **cannot** express *any* algebra, only the small
ones that compose. That is a feature (D9 keeps models pure data; D56 warns against Turing-completeness),
not a limitation to remove.

## 6. Leaves and the boundary: a count is a tool, not a rule

Some things are **not composable**, and the honest move is to name them, not to force them into the rule
surface ([`rule_ir.md`](rule_ir.md) §3). An **aggregate** — a `COUNT`, a `SUM`, a fold
`total = Σ term` — is a **leaf**: it does not factor through a join, so it cannot be a rule.

The target shape (settled 2026-12-30):

> **Keep the graph-edit language as the *rule* surface, and move what it cannot express — a `COUNT`, a
> fold, an aggregate — out to a *tool / assembled operation*, which may lean on an in-engine general
> language.**

So the boundary is clean:

- the **rule surface** stays small and composable (F0–F2), which is what keeps rules shareable and
  searchable;
- the **tool / assembled operation** is where code lives — a D59 algorithm judge, or an operation built
  step by step — and it **produces facts** (or a change) that the rules then read as ordinary triples.

A count does not disappear; it moves to the one place the engine already runs code, and it keeps the
rule surface small. (This is the same fork [`algorithm_tools.md`](algorithm_tools.md) §9 named: a code
reference now, our own safe declarative language later.)

## 7. SPARQL becomes an internal notation; F0–F2 is the check

When the rule is triples, SPARQL is no longer the *definition* — it is a **notation** the engine may
render (to execute on rdflib, or to show an author) and **read back** (as `compile.py` already does).
Two things follow:

- **The fragment is a property of the pattern, checkable by construction.** A pattern of plain triples
  with a join is **F0**; adding a union or a bounded path is F1; a stratified negation is F2. A rule only
  **composes** inside F0–F2 ([`rule_ir.md`](rule_ir.md) §3), and building the rule from triples makes the
  tier a *check on the pattern*, not a guess about a string. `fragments.py` already classifies a query
  today; the triple form makes the classification mechanical.
- **The read set is by construction (D57).** Each variable's declared type is its universe; a pattern
  with no declared type is a smell (`readsets.py`). The "reads `ALL`" problem — a generic rule that
  re-matches every tick — is exactly a pattern with an unbounded port, and the triple form makes it
  visible.

## 8. What it composes with (the built surface)

Nothing here is a new engine. It is the same moves the engine already makes, on a new surface:

- **The compile** (`compile.py`) already reads a rule into `(heads, bodies)` and composes by unification
  and join. That *is* the rule-as-triples IR; today it is reached by parsing the string, and the
  proposal is to store it directly.
- **The waists** are already compiled as data (`taxonomy.py` for `refines`, `boolean.py` for
  and/or/not); a waist is a small pack that compiles to ordinary judges (or a tool).
- **The search** (`search.py`) already treats a reading and a move as one delta (`Step`), so a rule's
  delta is the same object the tick applies.
- **NL** lowers a sentence onto a **shape** (`mapping.py`, [`nl_mapping.md`](nl_mapping.md)) — and a
  shape is exactly a rule's pattern. So the triple form is also the target the NL parser already aims
  at: *sentence → shape → triples* ([`pack_authoring.md`](pack_authoring.md) §1).

## 9. The driving packs: lists / todos, and planning

The two bootstrap packs are the test: if the rule surface is right, they are written almost entirely in
it, with a small tool for the aggregate.

### lists / todos

The waists: **membership** (an item is in a list), **order** (a successor relation), **status**
(open / done / blocked), **prerequisite** (an item needs another). The rules:

- *"an item is next when it is open and everything it needs is done"* — a judge, a composition of
  `status` + `prerequisite` + `order`;
- *"mark an item done"* — an action (a delta on `status`);
- *"when an item is done, open the items that need it"* — a judge (the derived layer composes).

The **aggregate** — *"how many are still open?"* — is **not** a rule: it is a **tool** (§6) that writes
`list:openCount N`, which a rule or a report reads.

### planning

The waists add **dependency** (a DAG edge), **duration** (a value), **resource** (a value). The rules:
*"a task is ready when all its prerequisites are done"*; *"schedule the ready task with the earliest
deadline"*. The **critical path** (a longest path / a sum of durations) and any resource **utilisation**
are aggregates — **tools**. The interesting part: the DAG closure is a waist (a transitive closure,
like `refines`), so it composes; the lengths are leaves, so they are tools.

## 10. The search pack (a variation is a graph edit)

Once a rule is triples, an external tool can **propose typed mutations** — change an offset, swap a
predicate, add or drop a clause — the engine **runs** each variant (the derived layer composes, as
`bench_slide` / `bench_corners` show), an **evaluator** (`lr check` or a probe) scores it, and a
**selector** promotes one (the handoff's *search pack* direction). Two caveats already recorded, kept
here:

- **The objective is authored.** The system reports *form*, not *fun* — the corners variant is a forced
  draw ([`games.md`](games.md) §5). A searched rule is only as good as the score you wrote.
- **The engine does not self-modify or search.** The loop is a *tool*; a running model never grows its
  own rules (D60's "the engine reads; it must not cause").

Bounded **by construction** — each waist's algebra is small — not by discipline.

## 11. Falsifiers and controls

- **Equivalence.** A rule written as triples must derive the **same facts** as the SPARQL it replaces —
  a differential test, the same instrument the compile uses (`bench_translation_compile.py`). If it
  does not, the triple form is lossy and the string stays the definition.
- **The fragment.** A pattern outside F0–F2 must be **refused** for composition, with the tier named
  (`fragments.py`), never silently composed.
- **The leaf.** An aggregate must be *impossible* to write as a composable rule — the failure that
  proves the boundary is real (a `COUNT` that "composes" is a bug, not a feature).
- **The loop (M + N).** Adding a waist must change **zero** bytes of the engine's control flow; measure
  it. If a new waist forces an edit to the tick or the matcher, the bet has decayed to M × N.
- **The search.** No spurious rule: a mutation that "improves the score" but is unjustified is the
  confident-wrong failure, and the miner's falsifier ([`domino.md`](domino.md)).

## 12. Open

1. **Notation and home.** Triple sugar (a small `lr:`/`sh:`-style vocabulary + a **compile pass**) keeps
   the model inert and shareable (D3/D9); a standalone DSL is prettier but is a second parser. Lean
   sugar, as [`shape_surface.md`](shape_surface.md) §8 does.
2. **The canonical form of a pattern.** Variables by name or position; how a body and head alias one
   variable; blank nodes forbidden (the compile already refuses them).
3. **When the string is still needed.** Do `lr:where` / `lr:insert` / `lr:delete` and `lr:query` all
   become the triple form, or only new rules — and is SPARQL kept forever as the execution notation?
4. **Where a waist's algebra lives.** Compiled into judges (as `boolean` / `refines` are) or run as a
   tool when it is a leaf — and the lint that says which.
5. **Composition vs saturation.** Explicit composition and cheapest path, or an **e-graph** that
   saturates and extracts ([`rule_ir.md`](rule_ir.md) §9 open 3).
6. **The aggregate boundary, precisely.** Which leaves become tools, which become operations, and how a
   tool declares the coordinate it provides (`waists.md` §14's pack signature).
