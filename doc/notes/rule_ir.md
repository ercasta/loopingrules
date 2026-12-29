# The rule IR: a composable fragment, and the composition law

> **Design note** — partly built (the tier classifier). Discussion, not a decision.

*Design note, 2026-12-29, out of "would a different language make translations easier to compose?"
([`translations.md`](translations.md) §9, the compile step). It answers with a **fragment** and a
**composition law**, not a new surface syntax. Read it with [`waists.md`](waists.md) §4 (an algebra
for determinate composition) and §14 (an IR is a contract; here it is only a substrate),
[`reuse.md`](reuse.md) §6/§9 (the closure rule; search, not bridges),
[`grounding.md`](grounding.md) §3/§4 (a compiled macro; over-lowering is false),
[`algorithm_tools.md`](algorithm_tools.md) §9 (a Python reference now, our own DSL later),
[`readsets.md`](readsets.md) (a static read-set pass, the shape of the lint below), and
[`policy_engine.md`](policy_engine.md) §1.7/§1.18 (exact vs lossy; a lens that refuses). The probe
that composes today is `engine/benchmarks/bench_translation_compile.py`; the tier classifier is
`engine/loopingrules/fragments.py` (`bench_fragments.py --check`).*

## 1. The question

Compiling the composition of two translations ([`translations.md`](translations.md) §9) means
composing two rules: bind the second's body against the first's head, and the composite is the
first's body with the second's head. That is easy for *some* rules and impossible for others. So the
question is not "which syntax" — it is **which language is expressive enough to be useful and small
enough to compose.**

## 2. Why full SPARQL resists composition

A translation is `CONSTRUCT { H } WHERE { B }`. Composition is clean only when both bodies are a
**join of triple patterns** ("conjunctive"). Everything the rest of SPARQL adds fights it:

- **`OPTIONAL`, `UNION`** — the composite's body stops being a conjunction; the branching and its
  scope must be re-derived.
- **`NOT EXISTS`** — **non-monotone**: adding the first rule's facts can *block* a `NOT EXISTS` in
  the second, so composition is not "append". An absence matters.
- **aggregates, subqueries, property paths** — not decomposable in general (a `COUNT` over a group
  does not factor through a head substitution).
- **unrelated data** — the second rule also fires on facts that have nothing to do with the first
  (`bench_translation_compile.py` found this: the `soldier→hasWeapon→armed` chain also armed a node
  that merely *had* a weapon). Composing requires **scoping to the origin** — provenance, not syntax.

## 3. The fragment: conjunctive queries (Datalog-shaped)

Restrict a translation to a **conjunctive query**: a body of triple patterns (a join, with filters),
and a **head** whose variables are all bound by the body ("safety"). In that fragment composition is
**syntactic and sound** — it is exactly **unification plus a join** — and the two hard cases dissolve:

- *unrelated data* → the composite carries the first rule's body as a **premise**, so it fires only
  where the chain's premise holds;
- *expressiveness* → there is nothing in the fragment that resists a join.

This is the language the project's rules already half-live in: a judge, a proposer and a translation
are all "a pattern `B` derives a head `H`".

**The fragment is a ladder**, and each rung is named, so a rule says how far it strays — and a feature
that needs a composition can **require** a rung:

| tier | adds | composes? |
|---|---|---|
| **F0** conjunctive | joins, filters, `BIND` | **yes** — unification + join |
| **F1** + `UNION`, a finite path, a positive `EXISTS` | a disjunction / semi-join | **yes** |
| **F2** + stratified `NOT EXISTS` / `MINUS` | negation over a lower stratum | **yes**, within a stratum |
| **F3** aggregates (`COUNT`, `GROUP BY`) | a leaf; a count does not factor | no |
| **F4** `OPTIONAL`, subquery, `SERVICE`, `LIMIT`, an open path | — | no |

Naming the rung — never banning the rest — is the whole move: the author keeps writing SPARQL, and the
engine **measures** the fragment instead of hoping for it.

## 4. The classification is a lint, not an engine feature

Whether a rule is composable is **mechanical**, and it belongs where [`readsets.md`](readsets.md)
already lives: a static walk over the query algebra. Composable iff the rule stays in **F0–F2**, and
**every head variable is bound by the body**. The engine marks each rule with its tier, exactly as it
already computes a read set. So the honest failure — *"this one does not compose, it stays a chain"* —
is a **lint**, and the rest is convention, not a new feature (D16).

**Built.** `engine/loopingrules/fragments.py` classifies a query (or a `lr:where` plus its
considerations); `Engine.fragments()` reports a tier per rule; and `lint_fragments` warns when a
**translation** — the compile's customer — is outside F0–F2. `bench_fragments.py --check` checks the
classifier against a hand-labelled query per tier, then **assesses the shipped rules**.

**Assessed (2026-12-29).** The 23 rules in the examples: **20 in F0–F2** (composable) and **3 in F3**
— the three aggregate judges (`tn:turns`, `gm:wins`, `gd:degree`), *leaves* exactly as the ladder
says. **Nothing is F4.** So the rules the assistant writes are already inside the composable fragment
except the counts — and no example ships a translation yet, so `lint_fragments` is silent.

## 5. What to borrow, and from where

Composition of rules is a solved problem in several neighbouring fields; take the parts, not the
whole.

- **A small rule IR.** Compilers compose on a tiny **IR**, never on the surface language. So *lower*
  a translation into a **conjunctive-query IR** — a pattern graph and a head — and define composition
  on that. SPARQL stays the **authoring surface and the model contract**; the IR is the
  **composition substrate** (internal, behind `store.py`'s seam — not a new interchange format,
  [`waists.md`](waists.md) §14).
- **Datalog.** The composable fragment *is* Datalog's front end. Borrow: **rule composition**
  (unfolding), **semi-naive evaluation** (incremental — the same idea as read sets, D33), **magic
  sets** (demand transformation: specialize to exactly the queries the traces show),
  **stratified negation** (the `NOT EXISTS` case — composable *only within a stratum*). And the whole
  closure (the all-pairs macros) **is** a Datalog evaluation.
- **Partial evaluation / supercompilation.** The compile step *is* this: specialize the pipeline to
  the shapes the traces show. Magic sets are the grown-up form of the hand-rolled evaluator the probe
  uses.
- **Def-use / reaching definitions.** The **seeding** — "only facts descending from the start" — is a
  **dataflow** question, which compilers answer with def-use chains. It is the machinery behind a
  *sound* composition and the *seeded* differential test.
- **Term rewriting — overlap / critical pairs.** Two rules compose where their terms **overlap**, and
  **confluence** says when the composite is order-independent — the phase-ordering question again.
- **E-graphs / equality saturation.** The alternative to enumerating chains: saturate all rewrites in
  an **e-graph** and **extract the cheapest**. Order-independent by construction, and the closure
  falls out — at the cost of the e-graph's size.
- **Precedents to read before building:** **Soufflé** (Datalog → a fast core; semi-naive; explain/
  provenance), **Scallop** and **ProvSQL** (Datalog *with* provenance semi-rings — exactly the
  seeding above), **RETE** (incremental rule matching; the *technique*, not the expert-system trap).

## 6. The principle: an algebra, or it does not compose

This is the same demand [`waists.md`](waists.md) §4 already makes of a waist: for a result to be
**determinate**, the thing being composed must have an **algebra** — a merge law that is idempotent
and absorbing. A translation that is to compose must live in a fragment that **has** a composition
law; the rest do not compose, and pretending they do is the confident-wrong bug. So "a different
language" means **a less expressive one, chosen for its algebra** — not a prettier syntax.

## 7. Where it plugs in, and what is built

The compile ([`translations.md`](translations.md) §9) is the customer. Today:

- **Built (toy):** `bench_translation_compile.py` is a hand-rolled **partial evaluator over a
  pattern→pattern fragment** — it composes by unification and verifies by a **seeded** differential
  test. It shows the mechanism; it does **not** enforce the fragment.
- **Built (engine):** `lr:Translation` is a full CONSTRUCT (a **superset** of the fragment). Nothing
  classifies a translation as composable yet.
- **Designed here:** the fragment, the IR, the classification lint, and the borrowings above.

## 8. Recommendation

Do **not** invent a surface language. Lower the conjunctive fragment of translations into a small
**rule IR** and compose *there*; borrow **Datalog** (composition, semi-naive, magic sets, stratified
negation) and **def-use** (scoping); classify the escapes as **non-composable** (a lint) so the honest
outcome is "this one stays a chain". Keep the IR **internal**. This is a bigger design than a slice —
and it is the same fork [`algorithm_tools.md`](algorithm_tools.md) §9 already named: *a Python
reference now, our own safe DSL later*. Until a measured wall (a hot compile, or a runtime search cost
outrunning the saving, [`waists.md`](waists.md) §16) demands it, the compile stays a **bench**.

## 9. Open

1. **The IR's shape.** A pattern graph + a head is the proposal; whether to keep filters as a
   conjunct, and how to carry provenance (a semi-ring vs def-use marks), is open.
2. **The fragment boundary.** Where exactly `NOT EXISTS` stops being composable — a declared stratum,
   or a flat refusal — and whether `UNION` is worth admitting (it composes, as a disjunction).
3. **Composition vs saturation.** Explicit rule composition + cheapest-path, or an **e-graph** that
   saturates and extracts. The first is cheaper to build and inspectable; the second is
   order-independent and computes the closure for free.
4. **Provenance depth.** The seeding needs *some* lineage; the project refused per-triple provenance
   at runtime ([`translations.md`](translations.md) §4). The compromise is that only the **offline
   verifier** tracks it — confirm that is enough for a sound composition.
5. **The non-composable remainder.** Left as runtime chains, is the fallback's bounded search
   (recency, N) enough, or do those need their own treatment?
