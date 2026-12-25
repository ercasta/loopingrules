# architect

A small **architecture designer**: a project's requirements pick components from a **catalog**,
and the model finds a design that fits. The point is not the catalog — it's that a requirement is
*data*, so adding one is a line, not a rewrite; and that the design's *drift* is reported, not
silently repaired.

- `knowledge.ttl`: the catalog (D28). Capabilities and the components that provide them. Each
  component declares a value on each **dimension** — a hard constraint: `ar:hosting`
  (`OnPrem` / `Cloud` / `Any`) and `ar:license` (`OpenSource` / `Commercial` / `Any`) — a
  **licence cost**, and possibly a **dependency** (`ar:dependsOn`) on other capabilities the
  design must then also provide. Read-only; shared.
- `sheet.ttl`: the projects. `ar:proj` runs **on-premises** with a small budget; `ar:proj2` hasn't
  said where it runs.
- `model.ttl`: the shapes and the operations — `select` a compatible component for a stated
  capability, `waive` a constraint nothing fits, `defaultDimension` for an unstated one, and a
  **sanity check** with two repairs.
- `controllers.ttl`: the preferences — cheaper components first, open source (a second
  dimension), mature components, each off by default unless noted (a within-operation
  controller, D34).
- `derivations.ttl`: the estimate, "settled", and the **unmet needs** (D38).
- `layers/hub`: a shared **hub** pack ([`examples/hub`](../hub)) — its generic *over budget* rule
  runs here unchanged; `knowledge.ttl` binds its roles to architect's words
  (`ar:Design hub:budget ar:budget ; hub:cost ar:totalCost`). Over budget is not architect's code.

```bash
lr run examples/architect
lr check examples/architect     # exits 1: the findings below
```

## What it shows

1. **A hard constraint is a dimension, not a check.** `select` only matches a component whose
   *every* dimension matches the design's (a join over `ar:Dimension`), so an on-prem project
   can never pick a cloud one — and adding a *second* dimension (`ar:license`) is a line in
   `knowledge.ttl`, no operation changed. A hand-written designer would edit every decision
   that names a dimension.
2. **A soft preference is a controller.** Among the compatibles, `cheap` ranks by cost.
3. **A dependency cascades.** The gateway depends on **observability** and **secret management**, so
   choosing it creates two *new* needs the project never stated.
4. **Repair, off track and back on.** Content delivery is cloud-only (and commercial): `waive`
   relaxes the *dimension it breaks* and records *why* — an `ar:Waiver` naming the capability
   **and** the dimension; `select` then fills it. The trajectory recovers. Relaxing hosting does
   **not** silently relax licensing: a second, separate waiver is needed (the interaction a
   single flag could not express).
5. **Clarify.** A project with no `ar:hosting` is defaulted to `ar:Any`, and told
   (`specified → default → ask → stop`, [`patterns.md`](../../doc/notes/patterns.md) §4).

## No truth maintenance — and the sanity check

The system keeps no store of "what is stale". There is no truth-maintenance layer. Instead:

- **Drift is a derivation.** `ar:unmet` (a need with nothing providing it) and `ar:settled` are
  *views*, recomputed from the state, never stored — so nothing has to be kept up to date.
- **The sanity check is an operation, gated.** `ar:check` runs only once the design has **settled**
  ("after a few changes"), and only for a need that isn't already reported. It *reports*: it writes
  an **`lr:Finding`** on the sheet. It fixes nothing.
- **Findings trigger repairs.** `ar:resolve` fires on a finding whose need a component can provide,
  and chooses one. `ar:clearResolved` retracts the finding *explicitly*, once its need is met.
- **A need nothing provides stays a finding.** Secret management has no component: the finding
  survives, and `lr check` fails — a human is asked, not surprised.

So a violation is *on the sheet*, and the repair is an *operation an author wrote*, triggered by it —
never a hidden invalidation. A sanity check performed by a **regular tool** would slot in the same
place: the tool runs (D42), its output lands as triples, and the same repairs fire.

## The point: requirements are cheap

To add a requirement you add a line to `sheet.ttl` (`ar:capability ar:NewThing`). To make it
satisfiable you add a component to `knowledge.ttl`. Neither touches the operations, the controllers
or the shapes — contrast a hand-written designer, where "support another hosting policy" edits every
decision that names one. That difference is the M+N bet
([`expert_cooperation.md`](../../doc/notes/expert_cooperation.md) §8).

## Next

- **Substitute**: a design that no longer fits (a new budget, a new constraint) is repaired in place.
- **A real ask**: when even the default is wrong, a request the user answers (not just a default).
- **The check as a tool**: the costly check (a real compatibility source) runs only on the occasion,
  its output written on the sheet.
- **Elicited risk**: cost is derived; "how risky is this choice" is a judgement — an ask.

## Reviews on top: `layers/review`

The `review` pack answers **architecture-review questions** — "is this enterprise-grade?",
"what fails under load?", "make me a prototype" — as data. A question is a `rev:Review`
naming a `rev:Lens` (**the content of the question**: what it requires, the risk kinds it
cares about, what it would drop). A derivation emits a **`rev:Premise` observation** — a typed
node the readers match by *shape*, never by predicate — and one operation per **reaction**
(files a finding, judges a risk, applies a command) consumes it; the one judgement (your risk
appetite) is **asked**, not guessed. Observing is split from reacting, so the reader is blind
to the form and to the source (a view today, a tool or a person later).

The sample the pack is measured against grew from five questions to **twelve**, to test what
each next question costs: four reuse a form (a lens line, no code), a new risk *kind* of a
known shape is a knowledge line, a new *shape* is one derivation, and a genuinely new *form*
is one derivation and one `rev:reaction` line — and no operation. See the classification in
[`architecture_pack_questions.md`](../../doc/notes/architecture_pack_questions.md),
[`layers/review/README.md`](layers/review/README.md), and `engine/tests/test_arch_review.py`.

## Asking in words

The sheet has a small **words** row (💬, above the add row): **select a thing, type a
sentence** (**w** jumps there), and it becomes triples about it — shown for you to confirm, as
one undoable, shape-checked edit. The **Graph** tab has the same row for the selected node.

```text
must run on-prem, budget 3, and we need auth and storage   ->  the Design's triples
is it enterprise ready?                                    ->  a Review, lens Enterprise
```

It uses the model's **shapes** plus two small files: **`lexicon.ttl`** (what a term may be
called — `rdfs:label` and `skos:altLabel`, seeded with synonyms) and **`nl.ttl`** (the
**input-goal registry**: what a user may *state* — a Design's `capability`/`hosting`/`budget`;
a Review *about* a design, with a `lens`). Declaring the goals is what keeps it from filling
things the engine writes (`ar:selected`, `ar:waived`).

No model is trained: it is rules and matching (`loopingrules/nl.py`), and the shapes check the
result. What the converter proposed and what you kept is recorded per user — the raw material
for learning the vocabulary from usage ([`vocabulary_learning.md`](../../doc/notes/vocabulary_learning.md)).
Tests: `engine/tests/test_nl.py`.
