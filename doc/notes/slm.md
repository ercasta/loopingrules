# Small language models: knowledge acquisition and natural-language input

> **Design note** — discussion, not a decision.

*Design, not a decision (2026-12-07). Nothing here is built. Read with [`agent_net.md`](agent_net.md)
(the shape of agents and the learning story), [`grounding.md`](grounding.md) (the knowledge-acquisition
side), [`patterns.md`](patterns.md) (ask-don't-guess, reuse-don't-invent) and [`intent.md`](intent.md)
(the target for a prompt that *steers*); decisions D25, D29, D35, D37, D39, D42, D49, D50.*

A language model is useful here for one reason: **the targets are small, formal and checkable.** A
pack is Turtle the engine loads, validates and lints; user input is SPO the shapes already constrain.
So the model is a **constrained generator with a verifier**, never an oracle — which is what makes a
*small* model viable, and why both uses below are the same shape: **the schema is the grammar, the
engine is the verifier, the user gates.**

Two places a small model fits:

1. **Knowledge acquisition** — plain-English business rules → a pack. Attacks the expert-system
   *knowledge-acquisition bottleneck*.
2. **Runtime input** — natural language → SPO in the editor.

---

## 1. Knowledge acquisition: English business rules → packs

### Why this is the favorable case

- **Business rules are already (situation, action) pairs.** *"If the order exceeds the credit limit,
  hold the shipment."* *"An invoice unpaid after 30 days accrues interest."* That is the blackboard's
  native decomposition (the M+N bet of [`patterns.md`](patterns.md) §1) — the translator does not
  invent the factoring, it *classifies* each rule: condition → a **derivation** (mechanical), a
  **guard**, or a **shape**; action → an **operation**; priorities → **controllers**; nouns →
  **vocabulary**.
- **The target is verifiable.** A pack is Turtle the engine loads, validates (`lr check`, SHACL) and
  lints (`--json` findings). The model need not be *right*; it must be **repairable**, and the engine
  returns precise, structured errors.
- **The repair loop already exists.** D29's Claude-Code hook — *exit code 2 sends the report back to
  the agent, so it fixes the model before stopping* — is designed for exactly this.

### Architecture

Position the model as an **authoring proposer, not an oracle**:

```
English rules ──SLM──► draft pack (Turtle) ──► lr check + lints + preview
        ▲                                              │
        └────────── structured findings ◄──────────────┘   (repair loop)
```

A **generate → check → repair** loop, with the human ratifying in the UI under **live preview**
(D39). This is the stepping/DAgger shape (D50) applied to authoring.

### The two make-or-break disciplines (both already named)

1. **Ask, don't guess.** Business prose is ambiguous and incomplete — *that is the bottleneck*. The
   catastrophic failure is a pack that **loads and checks but means the wrong thing**, because the
   model silently resolved an ambiguity (the *silent pick* / *hidden state* antipattern). So the model
   must emit **`lr:Clarify`** requests wherever the English is underdetermined, never pick a reading.
   This is the real cure for the bottleneck, and the clarifications become supervised data.
2. **Reuse, don't invent.** Map nouns to the existing vocabulary (retrieval over `knowledge.ttl` and
   the foundational packs) and propose the **minimal new atoms, each flagged** for ratification —
   never a bespoke ontology up front (the CYC trap, `grounding.md` §5). MDL is the objective: reuse
   pays rent; a new term must earn its place.

### Small model, specifically

Constrained output into a formal language with a verifier is *the* favorable SLM task — the verifier
closes the loop, so a small local model + repair can match a large model one-shot, and **business
rules stay on the machine** (trust is the user's, D9/D10). Close the gap with retrieval over the
vocabulary, the repo's own packs as **few-shot exemplars** (`train-trip`, `folder-scan`, `tutorial`),
and a strict Turtle output grammar.

### What it does not solve — and one thing it adds

- It attacks the **authoring-cost** half of the bottleneck and partly the **elicitation** half
  (people *can* dump messy prose — that is what policy documents are). You still need a **validation
  corpus** to check *meaning*, not just form: the `accrual-check` pattern (a definition + a test that
  catches the wrong formula, D44) or the recorded decisions of D49.
- It does not solve **semantic interaction** (`patterns.md` §3.2). But the blackboard **adds**
  something: encode two English rules, simulate, and the engine *detects* the conflict. The tool
  becomes a **consistency checker for the English rule set**.

### Staged path

1. SLM → draft pack, offline, repaired against `lr check`/lints.
2. Human ratifies in the UI, answering the `lr:Clarify` gaps (live preview, D39).
3. Validate against examples/decisions (D44 / D49).
4. Freeze the pack — pinned to a model version (D49); the rest is the ordinary engine.

---

## 2. Runtime input: natural language → SPO

Easier than authoring, because the schema is already in the building: SHACL shapes constrain the
predicates (per class) and the objects (`sh:in`, `sh:class`, `sh:datatype`, `sh:pattern`), and the
repo already exposes that as the suggestion API and validates before sending. So this is **constrained
slot-filling against a known grammar**, not open translation. The model makes the *fuzzy* choices; the
shapes make the *hard* constraints.

**Steering intent has its own target.** A prompt that *pushes* the computation — *"prefer the
fastest"*, *"avoid a change"* — is neither a fact nor a command; it is a **want**, and its slot is
`lp:Want` ([`intent.md`](intent.md) §9). Under that design a prompt is a triple the fixed scorer
reads, so steering is **data** (safe, additive, undoable, and itself a label) rather than a controller
edit — which is exactly why `lp:Want` is the right runtime-input target for it.

### The algorithm

1. **Route the intent.** Classify the utterance: a triple, a **command** (→ `lr:in`), an **operation
   application** (→ operation + `lr:params`), a **query** (→ the SPARQL box), or a **question** (→ the
   model channel). Different targets, so route before generating.
2. **Retrieve the vocabulary (entity linking).** Candidate resources from sheet + knowledge by
   `rdfs:label` and semantic similarity — high recall, cheap. **Use the current selection and filter
   as context**: the selected thing gives the subject and narrows the type, as `/` does.
3. **Pick the predicate from the shapes.** Given the subject's class, the allowed predicates are a
   small known set (the shape's properties, `sh:description`-documented) — classification over that
   set, not generation.
4. **Synthesize the object, typed by the shape.** `sh:in` → closed set; `sh:class` → link an instance
   or mint a new one and recurse to fill its required props; `sh:datatype`/`sh:pattern` → extract and
   normalize a literal. The repo already checks datatype/pattern before sending.
5. **Validate, then present top-k.** Run candidates through the shape check (paste preview /
   `new_violations`), show the delta, offer ranked options. **Never auto-commit** — the user is the
   final verifier.
6. **Render deterministically.** The load-bearing point: **the model emits slots (JSON), not raw
   Turtle**, and a small renderer emits the SPO. Constrained decoding makes malformed output
   structurally impossible, and lets a small model compete.

For **commands/operations**: identify the operation from its label + selection, entity-link its
parameters, let the engine match and preview applications. For **recipes**: the target is the recipe
language ([`patterns.md`](patterns.md) §4) instead of a triple.

### Which class of models

Not one model — a small pipeline, each part cheap and local:

| Role | Class | Notes |
|---|---|---|
| Vocabulary retrieval | **bi-encoder sentence embedder** (~100–300M), distilled, **multilingual** | embed labels + descriptions, cosine top-k |
| Rerank candidates | **small cross-encoder** (~50–200M) | reorders top-k; big precision gain |
| Slot-fill + literal extraction | **1–3B instruction decoder** with **grammar-constrained decoding** (GBNF / JSON-schema), *or* a **T5-class encoder-decoder** | the only generative step; constrained to the schema |
| Intent routing | **small encoder classifier** | closed label set; often beats the generative model |
| Per-project adaptation | **LoRA / SFT on corrections** | one base + a tiny adapter per project (the shapes differ per project) |

The key choice is **constrained decoding with the schema as the decoder's grammar** — the same
"shapes are the grammar" idea as the recipe language ([`patterns.md`](patterns.md) §4), applied here
to the editor.

### The data flywheel

Every accept / edit / reject is a `(utterance, SPO)` pair — a label. That is D50's DAgger shape and
D49's activity-log discipline, pointed at input instead of autonomy. Target a **per-project LoRA** on
a shared base, pinned to the model version like the rescorers. This is where "learn from use" is
unambiguously worth it: the schema is fixed and the labels are free.

### Practicalities and the must-dos

- **Local + quantized.** Sheets and rules are sensitive; keep them on the machine.
- **Latency staging:** instant (retrieval/autocomplete as you type) → on Enter (slot-fill) → confirm.
- **Ambiguity → candidates, not a guess.** Homonyms (which *order*?) are the hard part of entity
  linking; present ranked options and let the selection disambiguate (*silent pick* is the failure).
- **Keep the query mode separate.** NL→SPARQL is harder; make it a distinct, opt-in mode.

---

## 3. From recipes to learned rules (acquire, then consolidate)

The model jumpstarts the **explicit** form: recipes. What follows is the **learned** form — and the
two are not rivals but two stages of one loop. *The beginner follows the instructions; the expert no
longer needs to follow them to know what to do.* The recipe is the instructions, the learned rule is
the expertise, and the recipe stays on the shelf — as the definition, the fallback and the
specification — long after it stops being read step by step.

### The recipe is teacher, anchor and reference

Consolidation is **wake–sleep–dream** ([`agent_net.md`](agent_net.md) §8) with the recipe supplying
the guidance:

- **Teacher (distillation / DAgger).** The recipe is the expert policy; a learned rescorer imitates
  it, and dream tasks (D49 §8) test whether it generalizes.
- **Feature scaffold.** The recipe's roles and criteria *name the relevant features*, so the learned
  weights are over meaningful dimensions — the same trick as D51's named SPARQL features.
- **Branch points = counterfactuals.** A recipe's conditions are where consolidation learns to
  *generalize*: a sharp threshold becomes a graded preference ("defaults-as-priors, learn the
  deviation", [`grounding.md`](grounding.md) §5).
- **Anchor.** The compiled rule is not an undefined gap, because the recipe is its definition
  ([`grounding.md`](grounding.md) §3: a skip is fine iff its macro is defined somewhere).
- **Reference.** The recipe is correct by construction on its own cases — agreement is the
  evaluation, divergence is a signal.

### What it compresses into

Both are MDL ([`patterns.md`](patterns.md) §6), both the *sleep* phase:

- **Soft:** recipes → **learned rescorers** (weights / small rules over the recipe's features) — the
  recipe's *choices* become *preferences*.
- **Structural:** a recipe corpus → **discovered macros / vocabulary terms** (anti-unification,
  RIPPER — `info.md`), promoted back into recipes and vocabulary ([`grounding.md`](grounding.md) §1).
  The recipe's *repeated structure* becomes a *new reusable atom*.

### Recipe as guard, learned rule as preference

The recipe is a **hard structural guard**; the learned rule is a **soft preference** — the
filters-vs-scores split ([`agent_net.md`](agent_net.md) §5) applied to *procedures*. The recipe bounds
the legal orderings; the learned rule scores the user's preference within them. And **keep the
recipe**: it is the spec, the fallback and the explanation (*wrap, don't amend*).

### The caveat that matters

A recipe is **deterministic**, so it is a *sharp* teacher — and a sharp teacher leaves the learned
weights **unidentifiable** (D51's softmax point: every separating direction fits equally). So
consolidation must learn the **deviation from** the recipe, not the recipe. That needs *variation*:
several recipes for similar situations, human corrections, and dream tasks. The recipe supplies the
**skeleton**; the deviations supply the **signal**.

### The loop

```
English ──SLM──► recipes ──run──► traces (wake)
                    ▲                  │
                    │             compress (sleep, MDL / distillation)
                    │                  ▼
              new vocabulary ◄── { weights, macros, terms }
                    ▲
                    └─ the recipe as teacher + reference ─┘
```

The explicit and the learned forms **co-evolve**: recipes generate traces; traces compress into
weights, macros and terms; those become new vocabulary and recipes. It is "extract, don't invent"
run as a *cycle*, with the recipe always present as the definition and the safety net.

**This resolves "there is not much to learn":** the bulk stays the **explicit recipe**
(authored/elicited); the learned part is the **thin deviation** plus the **compression**. The SLM and
the learner are then the two halves of the knowledge-acquisition bottleneck — the SLM attacks
*authoring cost*, the learner attacks *optimization and maintenance*.

## 4. What both share

- **The schema is the grammar.** Shapes bound the output; constrained decoding makes it well-formed by
  construction. The model never emits free text that becomes data.
- **The engine is the verifier; the user gates.** Generate → check → repair (authoring) or
  generate → validate → confirm (input). Neither auto-commits.
- **Learn from corrections.** Each ratify/correct is a label — the DAgger shape (D50) and the activity
  log (D49), pointed at authoring and input.
- **Local.** Business rules and sheets stay on the machine.
- **Ask, don't guess** and **reuse, don't invent** are the two disciplines in both halves.

## 5. Where it plugs in (existing surfaces)

| Surface | Use |
|---|---|
| `/api/suggest` (shapes → predicates/objects) | the retrieval/constraint layer for input |
| the add row, `RowEditor`, `/` narrowing | where NL input lands, pre-filled |
| `lr:in` / `lr:out` (D25) | NL → a **command** message |
| live preview (`/api/model/preview`, D39) | the human ratifies an authored pack |
| `lr check --json` (D29) + the exit-2 hook | the repair signal |
| the activity log (D49) | the validation corpus and the labels |

## 6. Open questions

1. **How far to consolidate, and on what trigger.** Where does a recipe's learned rescorer take over,
   and how are the two kept in sync when the recipe changes (a new recipe version must invalidate the
   compiled rule, D49)?
2. **Validating *meaning*.** What is the minimal corpus that makes "loads and checks" into "means
   what the rules say"? (D44's pattern, generalized.)
3. **Fine-tune vs prompt.** When does a per-project adapter beat retrieval + few-shot + constrained
   decoding?
4. **Evaluation.** An exact-match metric on held-out `(utterance, SPO)` / `(English, pack)` pairs,
   per project.
5. **Enforcing the disciplines.** How to make *ask-don't-guess* and *reuse-don't-invent* structural
   (a lint, a gate) rather than prompt advice.
