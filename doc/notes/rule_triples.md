# Rules as triples: a `when / then` rule, and the graph-edit language

> **Design note** — partly built. The first slice (the `when / then` reader, the direct matcher, and the
> `add` / `remove` edits), the second (a **comparison**, and the rule as a **judge** the engine runs) and
> the third (the **action** form — a `when / then` **move**, with its score) are in
> `engine/loopingrules/rules.py`, `judges.py` and `actions.py` (`Engine._rule_judge`, `Engine._compete`);
> `test_rules.py` (17), `test_rule_judge.py` (6), `test_rule_action.py` (7), `bench_rule_triples.py
> --check`, `bench_rule_action.py --check`. Discussion, not a decision.

*Started 2026-12-30, out of the games / shape-language probes and the question "can a rule be data we
can search, not a string we edit?" It takes the composition law of [`rule_ir.md`](rule_ir.md) and the
shape-edit language of [`shape_surface.md`](shape_surface.md) §5 (D61) one step further: **drop SPARQL
entirely** and make a rule a **`when / then` pair** — a declarative **condition** (a pattern) and an
imperative **action** (a bounded sequence of graph edits). **The companion [`assembly.md`](assembly.md)**
takes this up a level — what a *pack* is (a machine, an assembler, and a set of verbs) and how the whole
tower stacks. Read it with [`waists.md`](waists.md) §3–§4
(facet = feature = port = signature; a shape is an arrangement of ports; a monoid with absorbers) and
§14–§16 (a pack's signature; the circles), [`translations.md`](translations.md) §9 and
[`rule_ir.md`](rule_ir.md) (composition, the F0–F2 fragment), [`games.md`](games.md) §5 (why the `game`
pack forks), [`pack_authoring.md`](pack_authoring.md) §1 (the packs are the grammar),
[`patterns.md`](patterns.md) §4 and [`orchestration.md`](orchestration.md) (a procedure as data; the
loop-breaker), [`policy_engine.md`](policy_engine.md) §1.3/§1.16 (a novel composition; the language
boundary), [`domino.md`](domino.md) (the miner), and [`matching.md`](matching.md) §3 (a type is a
coordinate). The pieces that already exist are `engine/loopingrules/patterns.py` (the pattern subset),
`fragments.py`, `readsets.py`, `compile.py`, `taxonomy.py`, `boolean.py`, and the search (`search.py`).*

## 1. The claim

Today a rule is a **SPARQL string**: a judge and a translation carry `lr:query` (a CONSTRUCT), an
operation carries `lr:where` / `lr:insert` / `lr:delete`. The **shape** — which nodes and edges the rule
reads, and how they join — is *implicit* in that string.

The claim is three sentences:

1. **A rule is `when <pattern> then <edits>`** — a declarative **condition** and an imperative
   **action** (a graph-edit program). It is data (triples), not a string.
2. **The shape-edit language is the action language.** The edits — add / remove a triple, and the
   costed shape edits `swap` / `collapse` / `interpose` (D61) — are how a rule *changes* the graph.
3. **SPARQL goes away entirely** — surface and internals. What the pattern can express is a **subset of
   SPARQL** (a join of triple patterns, comparisons, unions, negation); what it cannot — a `COUNT`, an
   arithmetic, a fold — moves to an **engine tool**.

The **condition stays declarative** and the **action is imperative**, and that split is the whole
design (why below). A variation of a rule is then a **graph edit** — change one triple, one predicate,
one edit — so a generator can **search** variations instead of an author editing text.

## 2. The rule: `when / then`

A rule is a **condition** and an **action**:

| part | what it is | expressed as |
|---|---|---|
| **when** | a **pattern**: triple patterns joined by shared variables, with declared types and match constraints | triples |
| **then** | a bounded, flat **sequence of edits** | triples |

A sketch (the exact vocabulary is open, §14):

```text
ex:answer-request
  a rl:Rule ; rl:law rl:Judge ;
  rl:when  ( ?r a req:Request ; req:wants ?w .  ?t ?w true ) ;
  rl:then  ( add  ?r req:answered true ) .
```

This is a **production rule** (an event-condition-action rule), and it is the shape the engine already
has (`lr:where` + `lr:insert` / `lr:delete`). Two things change: the condition is a **triple pattern**
(not a string), and the action is a **program of named edits** (not two raw templates).

**Built (first slice, 2026-12-30).** `engine/loopingrules/rules.py` reads a `rl:Rule` (the condition a
list of triple patterns, the action a list of edits), **matches the condition directly** (a nested-loop
join -- no CONSTRUCT is rendered), and applies the `add` edits; `reads` is the D57 read set and the tier
is F0 by construction. A variable predicate reads `ALL` and is refused, as is an unsafe head. The
behavioural control (`bench_rule_triples.py --check`) checks the same facts as the SPARQL judge it
replaces on a sample.

**Built (second slice, 2026-12-31) — the comparison, and the rule as a judge the engine runs.** Two
things, and one framing:

- **A comparison** is a condition item with `rl:op` (`rl:gt` / `rl:lt` / `rl:ge` / `rl:le` / `rl:eq` /
  `rl:ne`) instead of `rl:p`; it reads `rl:s` and `rl:o` and is checked **after** the join, like a
  `FILTER`. It adds no read key (the triples bind its variables), so the read set stays bounded. So the
  hub's `?s > ?b` stays **in the condition** -- a *match* -- while a *computation* stays a tool (§5).
- **A `when / then` pair whose law is `Judge` is an ordinary `lr:Judge`** (`rl:when` / `rl:then`, no
  `lr:query`): the loader reads it as a judge with a **Pattern** instead of a query, and the engine
  matches it **directly** (no query rendered) and puts the derived facts in the **derived layer**, kept
  current by its read set and ordered after the judges it reads -- like any other judge. A judge is
  **add-only**: a `then` with a `remove` is refused (that is an action's edit, §6).

**The framing (2026-12-31): `when / then` is *code*, not inert data — and it is evaluated by the judge
machine, which does the same working in the sheet.** A rule is a small program (a condition and an
imperative action); what makes it *shareable* is that it is written as triples, and what makes it *safe
and transparent* is that the **engine's own judge machine** runs it -- the ordered derive over the
sheet's view, its facts in the derived layer, no separate evaluator. So the working is **in the sheet**
(a derived fact is a triple like any other), identical to the SPARQL judge it replaces (the behavioural
control), and the engine grows no per-rule code.

The **shape edits** (`swap` / `collapse` / `interpose`) are read but not applied -- their parameters are
open (a separate slice).

**Built (third slice, 2026-12-31) — the action form: a `when / then` move, with its score.** A move is
the same `when / then` shape as a judge, with the **law** flipped: it adds **and** removes, it
**competes**, and if it wins it is **committed** (journaled) -- §6's second law. The body is `rl:`
(`when` / `then` / `consideration` / `introduces`); the competition is the engine's model
(`rl:consideration [ rl:when … ; rl:weight w ; rl:hard … ; rl:value <expr> ]`, `rl:combine`,
`rl:priority`, `rl:threshold`, `rl:listensTo`, `rl:params`). The engine's **judge machine** runs it: the
condition matches **directly**, the score is read off the **same bindings**, the change is committed --
and it makes the **same decision** as the SPARQL action proposer it replaces (the behavioural control).
Two things the form forces, both resolved:

- **The value is a small `math:` expression.** `rl:value` points at a `math:` tree (`[ math:op math:sub ;
  math:left rl:v:a ; math:right rl:v:b ]`), evaluated by a **small evaluator** over the bindings -- no
  query, and *not* a tool call (a value is small arithmetic, `code_manipulation.md`). The `math:`
  vocabulary is shared with the definitions, and it is what the **`math` pack** will own -- this is the
  first **stacking**: the rule language reuses `math:`.
- **A move often creates a node** (its move). The language refuses **minted names** (a fresh term is a
  function symbol -- §5, `assembly.md` §5), so the rule names the head variables in `rl:introduces` (an
  RDF list) and the **engine mints** them (`gen:` names, D8), one set per application. So the language
  stays bounded, and a move can still create its move.

`rules.read_action` / `ActionProposer.rule_candidates` / `rule_score`; `Engine._compete` runs the rule
form; `test_rule_action.py` (7), `bench_rule_action.py --check` (green).

## 3. Why the condition stays declarative

The declarative condition is not a style choice — four things rest on it:

- **Composition** (the compile and the macros). Two patterns compose by **unification plus a join**
  ([`rule_ir.md`](rule_ir.md) §3). Two *programs* compose only by concatenation, which is weaker and
  loses the shortest-path-over-shapes the compile uses.
- **Read sets (D57).** A pattern's reads are the triples it matches — computed statically. A program's
  reads depend on what a previous edit wrote; boundable, but only as a declared dataflow.
- **The tick (D38).** The derived layer is built by running judges in **topological order**, assuming
  they are **monotone** (derive, never withdraw). An imperative judge that removes facts can oscillate —
  no fixpoint. So a *judge's* edits are **add-only**.
- **The search.** The delta stack and the visited set rely on a step being a **set** of triples (so
  reconvergent paths collapse). A program is a sequence whose **net** is a set — fine — but the
  intermediate states are the program's business.

## 4. The action: the graph-edit language

The action is a **bounded, flat sequence** of edits — no loops, no recursion. Starting vocabulary:

| edit | what it does | algebra | kind |
|---|---|---|---|
| **add** a triple | state a fact | idempotent (add twice = once) | a plain edit |
| **remove** a triple | unstate a fact | idempotent | a plain edit |
| **swap** a node | refine it (`vocab:refines`) — `Sub` reads as `Super`, position-determined (D61) | cost 0, **exact** | a shape edit |
| **collapse** a value | move a value up a link, dropping an intermediate node | cost 1, **lossy** | a shape edit |
| **interpose** a node | introduce a (reified) node | cost 1, **invented** | a shape edit |

Two things make this work, and they are the same thing:

- **Each edit carries an algebra** — a **cost** and a **fidelity** (exact / lossy / invented), exactly
  the shape-edit alphabet of [`shape_surface.md`](shape_surface.md) §5. That is *why* a sequence of
  edits composes instead of exploding: the costs add and the fidelity takes the worse, so a program has
  a determinate cost and a bounded reach ([`waists.md`](waists.md) §4: "a monoid with absorbing
  elements").
- **A plain edit is a fact; a shape edit is a reading.** `add` / `remove` change the state; `swap` adds
  an entailment; `collapse` / `interpose` are **lenses** — they project a reading, at a cost, and are
  never merged. So the edits line up with the three laws (§6).

**No loops.** A loop is the one construct that would need the **loop-breaker**
([`orchestration.md`](orchestration.md) §5); it stays out of the rule surface for now. A rule is a flat
sequence, which is what keeps it bounded **by construction**, not by discipline.

## 5. The boundary: a computed value is a tool, not an edit

Some things are **not composable**, and the honest move is to name them, not force them into the rule
surface ([`rule_ir.md`](rule_ir.md) §3). The line:

- **A comparison is part of the match** and *stays* in the condition: `?s > ?b` means "matches where
  this holds". The hub's central example **needs** `FILTER(?s > ?b)` to be a rule, so a constraint
  cannot become a tool.
- **A computation is a tool**: an **aggregate** (`COUNT`, `SUM`, `GROUP BY`), **arithmetic** and other
  expression functions, a `BIND` computation, a fold, `OPTIONAL`. A computed value does not factor
  through a join, so it becomes a **D59 tool** (code) or an assembled operation that **writes facts**
  the rules then edit around.

**This is a real migration, not a corner case.** The corpus's three aggregate judges — `tn:turns`,
`gm:wins`, `gd:degree` ([`rule_ir.md`](rule_ir.md) §4) — are exactly leaves: each becomes a tool.

The rule surface stays small and composable (F0–F2); the general language lives where the engine
already runs code, which is the fork [`algorithm_tools.md`](algorithm_tools.md) §9 named.

## 6. The three laws

The same `when / then` shape carries three laws — the law decides the **destination** and the
**permitted edits**:

| law | edits | destination | composes? | competes? |
|---|---|---|---|---|
| **judge** | **add-only** (add a triple; a `swap`) | the derived layer | within F0–F2 | never |
| **action** (action proposer / operation) | add **and** remove, plus shape edits | committed and journaled | no — moves run one at a time | yes |
| **reading** (translation) | add; `collapse` / `interpose` | a fallback **overlay** (never merged) | **must** (the compile's customer) | never |

This is [`translations.md`](translations.md) and [`interpretations.md`](interpretations.md) restated at
the level of data: a reading and a move are **both a delta** (the search already treats them as one
`Step`, in `engine/loopingrules/search.py`), and what distinguishes them is the law.

## 7. The waists: fixed composition, growing algebra

A rule is stated over **waists**. A waist is a **coordinate**: a name, the finite set of values it
ranges over (its universe, D57), and a tiny **algebra** ([`waists.md`](waists.md) §4). A **shape** is an
*arrangement* of waists, and a rule's condition is a shape.

The discipline ([`waists.md`](waists.md) §4, [`rule_ir.md`](rule_ir.md) §6):

> **The fixed part is *composition* and the *match language*. The growing part is the *waists* and the
> *edit vocabulary* (data).**

Add a waist, or add an edit *with its own algebra*, and it composes with the rest because the
*composition* did not change. The waists the project already carries, each with its little algebra:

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

## 8. One loop, N algebras

Why this is not a general programming language, and why that is the point
([`waists.md`](waists.md), [`policy_engine.md`](policy_engine.md) §1.16):

- **The control flow is fixed.** The engine's tick — *derive → compete → check → apply*
  ([`domino.md`](domino.md)) — is one universal loop. It **interprets** rules; it is not rewritten per
  rule or per waist.
- **An algebra plugs in as data it discovers.** The engine does not call into a waist's code; it reads
  the waist's declarations (a universe, a merge law) and compiles them into ordinary facts. The loop
  never grows.

A general programming language grows the other way: its classes *encapsulate* an algebra, but the
framework must be **written to call them**, so the framework grows **per algebra**. Here it does not:
one loop, N algebras — **M + N, not M × N**.

The price is the constraint: the rule surface **cannot** express *any* algebra, only the small ones
that compose. That is a feature (D9 keeps models pure data; D56 warns against Turing-completeness).

## 9. Execution: drop SPARQL, match directly

Today everything is rendered to a SPARQL string and run by `graph.query` — a `CONSTRUCT` for judges and
translations, a `SELECT` for an operation's guard. At target the pattern is executed **directly by the
matcher**: the engine already matches operation patterns, `patterns.py` already names the subset, and
the mirror is the incremental matcher it anticipates. So we delete **both** the string and the
rendering.

Consequences:

- **Tests become behavioural, not byte-identical** — the same facts and the same decisions on a corpus,
  not the same query text. The compile's **differential test** (a macro must derive what its chain
  derives) stays; it is about meaning, not bytes.
- **The read set is by construction (D57).** Each variable's declared type is its universe; a variable
  with no declared type is a smell. The "reads `ALL`" problem is a port with no universe.
- **The fragment is a property of the pattern.** A join of triples is F0; a union or a bounded path is
  F1; a stratified negation is F2. A rule only **composes** inside F0–F2, and building the rule from
  triples makes the tier a *check on the pattern* (`fragments.py` already classifies a query today).

And it lines up with NL: `mapping.py` lowers a sentence onto a **shape** ([`nl_mapping.md`](nl_mapping.md)),
and a shape is exactly a rule's condition — so *sentence → shape → a `when / then` rule* is one pipeline
([`pack_authoring.md`](pack_authoring.md) §1). One pattern language serves the runtime input, the rules,
and the search.

## 10. Composition at two levels

- **Patterns** compose by unification plus a join (the compile, [`translations.md`](translations.md) §9)
  — the conjunctive fragment F0–F2.
- **Edit programs** compose by their edits' **algebras** — a sequence of edits is a program with a
  **cost** and a **fidelity**, so a chain collapses to one costed program (the shape-edit distance,
  [`shape_surface.md`](shape_surface.md) §5). This is the macro mechanism at the level of edits.

Between them, the compile's shortest-path and the search's delta both keep working; only the substrate
changed from strings to triples.

## 11. The driving packs: lists / todos, and planning

If the rule surface is right, the two packs of the series are written almost entirely in it, with a small
tool for each aggregate.

**lists / todos.** The waists: **membership**, **order** (a successor), **status** (open / done /
blocked), **prerequisite**. The rules:

- *"an item is next when it is open and everything it needs is done"* — a judge, a condition over
  `status` + `prerequisite` + `order`;
- *"mark an item done"* — an action (`remove` the old status, `add` the new);
- *"when an item is done, open the items that need it"* — a judge.

The **aggregate** — *"how many are still open?"* — is a **tool** (§5) writing `list:openCount N`, which
a rule reads.

**planning.** The waists add **dependency** (a DAG edge), **duration**, **resource**. The rules: *"a
task is ready when all its prerequisites are done"*; *"schedule the ready task with the earliest
deadline"*. The **critical path** and any **utilisation** are aggregates — tools. The DAG closure is a
waist (a transitive closure, like `refines`), so it composes; the lengths are leaves, so they are tools.

## 12. The search pack (a variation is a graph edit)

Once a rule is triples, an external tool can **propose typed mutations** — change an edit, swap a
predicate, add or drop a clause — the engine **runs** each variant (the derived layer composes, as
`bench_slide` / `bench_corners` show), an **evaluator** (`lr check` or a probe) scores it, and a
**selector** promotes one (the handoff's *search pack* direction). Two caveats already recorded:

- **The objective is authored.** The system reports *form*, not *fun* — the corners variant is a forced
  draw ([`games.md`](games.md) §5).
- **The engine does not self-modify or search.** The loop is a *tool*; a running model never grows its
  own rules (D60's "the engine reads; it must not cause").

## 13. Falsifiers and controls

- **Behaviour.** A judge re-expressed as `when / then` must produce the **same facts and decisions** as
  the SPARQL it replaces, on a corpus. If it does not, the triple form is lossy and the string stays.
- **The fragment.** A condition outside F0–F2 must be **refused** for composition, with the tier named
  (`fragments.py`), never silently composed.
- **The loop.** A rule with a loop must be **inexpressible** — and an aggregate must be *impossible* to
  write as a composable rule. A `COUNT` that "composes" is a bug, not a feature.
- **M + N.** Adding a waist or an edit must change **zero** bytes of the engine's control flow; measure
  it. If a new edit forces an edit to the tick or the matcher, the bet has decayed to M × N.
- **The cost.** Every edit carries a cost and a fidelity, and a lossy chain past the ask threshold must
  **ask** (`matching.md` §5), never silently refill.

## 14. Open

1. **Notation.** Triple sugar with a small `rl:` vocabulary (keeps the model inert and shareable,
   D3/D9) — the sketch in §2 — vs a compact surface the UI renders. Lean sugar.
2. **The pattern vocabulary.** How a triple pattern, a declared type, and a comparison are written; how
   a body and a head alias a variable; blank nodes forbidden (the compile already refuses them).
3. **The edit vocabulary's first cut.** `add` / `remove` / `swap` / `collapse` / `interpose` to start;
   the bar for a new edit is its **algebra** (a cost, a fidelity, an invariant) and a **second
   consumer** ([`patterns.md`](patterns.md) §6, rent).
4. **Which tools the aggregates become.** A D59 algorithm judge vs an assembled operation, and how a
   tool declares the coordinate it provides ([`waists.md`](waists.md) §14's pack signature).
5. **Where SPARQL survives.** Only as a legacy import (read an old `lr:query` into a `when / then`), or
   as a debug rendering — never as the definition.
6. **Composition vs saturation** for patterns ([`rule_ir.md`](rule_ir.md) §9 open 3).
