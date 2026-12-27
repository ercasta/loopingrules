# The vocabulary delta — does knowledge-as-data scale?

> **Design note** — discussion, not a decision.

*Started 2026-12-27. The experiment that puts a number on the goal: "knowledge as data" claims
**generality** — a new goal or domain needs only *knowledge*, not code (`code_manipulation.md` §50,
the hourglass test). This note specs the measurement. It is the same quantity as
[`effects_scaling.md`](effects_scaling.md) axis D (library/transfer), and it feeds the
**coverage instrument** ([`vocabulary.md`](vocabulary.md) §2–3) and the **paired twin**
([`expert_cooperation.md`](expert_cooperation.md) §8).*

## 1. The claim, and the number that tests it

The claim is an **accounting identity** ([`patterns.md`](patterns.md) §6): a second goal over the
*same code* should cost a small, **shared** delta (`k + m`), not a fresh vocabulary (`k · m`). The
number that tests it is the **vocabulary delta** — and the reading is its **slope across goals and
domains**:

```
|V(A ∪ B)|  ≪  |V(A)| + |V(B)|        →  knowledge-as-data scales (the hub bet holds)
|V(A ∪ B)|  ≈  |V(A)| + |V(B)|        →  each goal/domain is bespoke (the bet fails)
```

## 2. What counts as a concept (the unit)

A **rented relation** — a *declared term*: a class, a predicate, a role, an effect — **not a word**.
- Terms are **authored, not learned** (P8) and **task-scoped**; the corpus can only offer
  *candidates*. (A unique-word count is the wrong unit: it follows Heaps' law — no stable target —
  and it counts the object language, not the tool's atoms.)
- The **code-side** vocabulary is **enumerable**, not estimable: Python's AST node kinds and the
  repo's `py:` / `math:` relations are a *closed* set. **Count it; don't guess it.**
- The **domain-side** vocabulary is the **delta** — the thing the experiment is really measuring.

## 3. The two axes

| axis | A | B | what is new |
|---|---|---|---|
| **1 — second goal, same code** | `accrual-check` (goal: *conformance*) | the **call-level architecture** goal — "the domain layer reaches persistence only through the repository" (`code_manipulation.md` step 1) | *only the goal* |
| **2 — second domain, same goal shape** | `accrual-check` | `purchase` (`hub:overBudget`; the **bridge** task, `hubs.md` §8) | *only the domain* |

Axis 1 is the **cleanest** (fixed code, new goal) and is recommended first; axis 2 then tests the
domain delta and the hub sharing.

## 4. What to count (four buckets)

For each new goal/domain, count:

| bucket | where it lives | what it stands for |
|---|---|---|
| **code-side atoms** | `py:`, `math:` terms used | the *shared* code vocabulary → expect **≈ 0 new** |
| **domain-side atoms** | the domain's `chk:` / domain terms | the **delta** — the per-domain knowledge |
| **stages / operations** | the funnel stages (§41, §50) | "a new goal needs only *goal knowledge*, no new stages" |
| **mappings** | authored links (`chk:maps`, `chk:codeName`) | where **brittleness concentrates** (§63) |

## 5. The report

One small table per axis, and the slope:

```
axis 2 (second domain):           new   reused
  code-side atoms                   0       32
  domain-side atoms                 7       11
  stages                            1        6
  mappings                          3        5
  => |V(A ∪ B)| = 51   vs   |V(A)| + |V(B)| = 74   (k+m holds)
```

**Instrument.** A small script — `bench_vocabulary_delta.py` — that parses each example's `*.ttl` for
**distinct predicate/class IRIs** (and the mappings), classifies each as *code-side* vs
*domain-side*, and prints the *new* vs *reused* split and the slope. No learning; pure counting of
declared data. (It extends the **vocabulary map** instrument, `vocabulary.md` §2: coverage, liveness.)

## 6. Falsifiers

- the second goal needs a **fresh stage set** (not one new stage) → the funnel does **not**
  generalize (the hourglass test fails);
- the second domain needs a **fresh code-side vocabulary** → the hub bet fails;
- the delta is **not small / not shared** (the `k·m` slope) → knowledge-as-data is bespoke per
  goal, and the *authoring* cost is the wall.

## 7. What the result decides

| if the delta is | then |
|---|---|
| small and shared (`k+m`) | **proceed** — the tool generalizes; scale the library and the packs |
| a fresh stage set | the **funnel** is the problem — improve the generic stages (`code_manipulation.md` step 2) |
| a fresh code vocabulary | the **hub** is the problem — the code-side terms aren't shared |
| large and bespoke (`k·m`) | **the goal is bounded** — say so, and scope the tool to the domains it earns |

## 8. On-ramp

1. `code_manipulation.md` **step 1** (the second goal over `accrual-check`'s code) — the cleanest delta.
2. **`purchase`'s bridge** (`hubs.md` §8) — the second domain, and the "road must have the same shape" wall.
3. Then the **effects** delta (`effects_scaling.md` axis D): do the *effect* terms transfer too?

## 9. Open

- **What "reused" means precisely** — the same IRI, a bound *role* (D56), or a *synonym*? The count
  depends on it.
- **The stage granularity** — when is a stage "the same" across goals?
- **The mapping's rent** — a mapping is authored per goal/domain; is *that* the real cost, more than
  the atoms?

## 10. Result (2026-12-27) — the instrument, run

`bench_vocabulary_delta.py --check` — it counts a pack's declared terms (predicates, object IRIs, and
the `py:`/`math:` names *inside* a rule's query text, which are not triples until it runs) and buckets
them **code-side / domain-side / shared**. Built because
[`effects_scaling.md`](effects_scaling.md) §7 axis D came back `k · m` — to price *which* vocabulary
crosses a boundary.

| axis | `\|V(A)\|` | `\|V(B)\|` | `\|V(A∪B)\|` | sum | reading |
|---|---|---|---|---|---|
| **1** second goal, same code (`accrual-check` vs the day-count effects goal) | 93 | 27 | 99 | 120 | **k+m** — reuses 16 code terms, adds 6 (its own `effx:`) |
| **2** second domain (`accrual-check` vs `purchase`) | 93 | 147 | 218 | 240 | the delta is 52% — 36 bespoke domain terms **+** an 89-term shared framework (`core`) |

So the **hourglass test passes for a second goal** over the same code (the `py:`/`math:` vocabulary
is *shared*, not re-minted) and the second *domain* is its own vocabulary — expected, since knowledge
lives in the domain. The sharper number is `effects_scaling.md` axis D: the *words* cross shapes
(the hub's roles), the **rule does not** — an operation is bound to the join shape it reads. That is
the same wall [`hubs.md`](hubs.md) §5 named, now measured two ways.

**What the result decides (§7):** a new *goal* over the same code is cheap (k+m); a new *domain*
shares only what its *shape* shares. Scoping the tool to the domains it earns, and treating the
shape (not just the word) as the unit that must be shared, is the honest read. (Open 1 bites here:
"the same IRI" is the wrong unit — a *role* and a *shape* are.)
