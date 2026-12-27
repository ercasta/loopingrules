# F2 · Decisions are scored, not allowed

> Force 2 of [the matrix](forces.md). The house rule applies: the block below is a real run.

## The force

Every mature rule engine you can borrow answers **may / may-not**: *is this request authorised?*
Authorization engines (OPA/Rego, XACML, Cedar) are built for that. But the question here is not
permission — it is **which**, and **how much**: among several things you *may* do, which is
*preferred*? A boolean engine has no word for "prefer A over B, slightly." Its rules either fire or
they don't, and the moment two fire you are into ad-hoc conflict resolution.

## Why the obvious fix fails

Encode decisions as boolean rules. It is crisp and it dead-ends: to express a preference you add
another rule, and a priority on the rule, and a conflict resolver — and now the policy is a pile of
`deny-overrides` and salience numbers that nobody can read, tune, or learn. The conflict resolution
becomes the real policy, and it is opaque. (This is the *permission → preference* gap the whole
project lives in — [`policy_engine.md`](https://github.com/ercasta/loopingrules/blob/main/doc/notes/policy_engine.md) §1.6.)

## What we do

**A decision is a *scored* choice over candidates.** The engine owns exactly three things — *support*,
*hard filters* and *commit* — and the policy **only scores** (D49's *rescore-only*, stated positively:
P1). So:

- every candidate carries a **score**, and the winner is the argmax — a preference, not a permit;
- **stopping is scored too**: the no-op must *strictly* beat the alternatives to win (D21), so "done"
  is a preference decision, not a shape inference;
- scoring is **two-level** (D34): rank the *operations* by the state, then score *within* the winner's
  applications; and it reads **only the current state**, effects only for the winner (D36).

## Evidence — scores, and a scored stop

Run a project to rest (`two-jobs`, in a copy):

```
tick   1  grant the machine                  score    7/0     ?frame=job:aFrame
tick   2  work, then release the machine     score    2/0     ?job=job:A
tick   3  grant the machine                  score    7/0     ?frame=job:bFrame
tick   4  work, then release the machine     score    2/0     ?job=job:B
? stopped after 4 ticks — wait won (score 0.5)
```

*(Spacing tightened; the console re-encodes a tick mark and an em-dash as `?`/`—`. The `score` column
is the operation score; `lr apps` shows the same numbers per application — operation score, and score
within the operation.)*

Two things are the whole of F2. Each tick's winner is the **argmax of a score** (`7` beats `2`), not a
rule that fired. And the run *stops* because `wait` — a no-op at score **`0.5`** — won: a scored
candidate, deliberately preferred over doing more (D21). There is no "the policy is finished" flag
anywhere; there is a score that beat the rest.

## Read the code

| stop | what to check |
|---|---|
| [`engine.py`](https://github.com/ercasta/loopingrules/blob/main/engine/loopingrules/engine.py) `_Tick.score()` (~113) / `op_scores()` (~128) | The scoring: an operation score from the state, then a candidate score within the operation. This is the *soft algebra* in action. |
| `engine.py` `choose()` (~56) | The semantics: best operation, then best application — preference, made small. |
| [`controllers.py`](https://github.com/ercasta/loopingrules/blob/main/engine/loopingrules/controllers.py) | The (data-declared) scorers; a controller **only** reweights, it never adds or drops a candidate by identity (D49). |
| the stop operation (D21) | The no-op that must strictly win — read it next to `choose`'s tie-break to see *why* stopping cannot be inferred from the policy's shape. |

The question to hold: *where could a preference become a hidden filter?* The design's answer is the
split — a *proposer* owns what is possible, a *scorer* owns what is preferred, and a veto is a
*filter*, not one more consideration.

## Audit

| question | finding |
|---|---|
| **hardcoded** | `two-jobs` is a **probe**, not a product (its controllers are stand-ins). The four operations live in [`bench_flat_coding.py`](https://github.com/ercasta/loopingrules/blob/main/engine/benchmarks/bench_flat_coding.py) for the cost probe. |
| **actually working** | `test_d34.py`, `test_d36.py`, `test_d20.py`; the run above. See [state of the machine](state-of-the-machine.md). |
| **can scale** | Two-level scoring (`O(operations) + O(the winner's candidates)`) — the subject of **[F3](pilot-binding-combinatorics.md)**. |
| **cannot currently** | **Negotiation (Phase 2) is unsolved** — *which* pending thing to serve, and how conflicting intentions are weighed, is the load-bearing open point (`orchestration.md` §9). `two-jobs` is exactly that probe, and it stops rather than arbitrating. |

## References

- **Permission vs preference engines** — OPA/Rego, XACML, Cedar: the decision/enforcement split, and
  *combining algorithms* (deny-overrides, first-applicable) ≈ veto / prune-by-ordering. What they lack
  is the graded preference and the Markov loop.
- **Defeasible / preference logic** — ordered disjunction, asprin, defeasible superiority ("A beats
  B"): a total, non-deadlocking arbitration, and a natural home for *relative* relationships.
- **Utility AI** — score each candidate over named reusable *considerations*, pick the max: the
  closest runtime analogue, and the shape of the soft algebra
  ([`policy_engine.md`](https://github.com/ercasta/loopingrules/blob/main/doc/notes/policy_engine.md) §1.7).

## Next

Scoring *which* above *how much*, cheaply and at scale, is only half the story — the other half is
that the space of candidates is enormous. [**F3 · The combinatorics of `operation × bindings` →**](pilot-binding-combinatorics.md)
