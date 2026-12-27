# F3 · The combinatorics of `operation × bindings`

> **The pilot chapter.** This is the template applied end to end to one force: *the force → why the
> obvious fix fails → what we do → **read the code** → audit → references*. Every number below is a
> real run of [`engine/benchmarks/bench_flat_coding.py`](https://github.com/ercasta/loopingrules/blob/main/engine/benchmarks/bench_flat_coding.py),
> pasted verbatim. That is the house rule: a claim with no run behind it is an opinion.

## The force

A decision here is never "which operation" — it is **which application of which operation**. An
operation that touches *two* things (move `A` into module `B`, relink a call to a function, order
`A` before `B`) does not have one candidate; it has one candidate per **pair**. The action space is
the set of `(operation × bindings)`, and the relational operations make it **quadratic** in the
number of entities.

That is the whole difficulty. Nothing about the *rules* is hard; there are four of them. It is the
*space they unfold into* that is large — and it is large on every single tick, because a decision
must be made now.

## Why the obvious fix fails

The obvious engine scores **every** candidate with one scorer and takes the max. It is honest and it
is ruinous: the cost is `O(support)`, and the support grows like the square of the code.

Run the probe. It builds a synthetic code graph shaped like what `pyast` emits — modules (two file
roles), functions, parameters, constants, names, call sites — and four editing operations, then
enumerates the real engine's support:

```
Rung 1: the flat (operation x binding) action space of a coding task.

scaling functions (by funcs)
  M   F  funcs  support  setConst    rename  relinkCa  moveSymb  flat ms  pick ms       x
  1   4      4      252       112        96        32        12    613.0      1.8    341x
  1   8      8      568       224       192       128        24   1266.7      1.8    686x
  1  16     16     1392       448       384       512        48   3126.6      2.4   1308x
  1  32     32     3808       896       768      2048        96   8638.7      2.7   3191x
  growth (log-log slope; 1 linear, 2 quadratic):
    support    1.30
                                     1.00      1.00      2.00      1.00
    flat ms    1.28      pick ms  0.21

scaling modules (by funcs)
  M   F  funcs  support  setConst    rename  relinkCa  moveSymb  flat ms  pick ms       x
  1   4      4      252       112        96        32        12    561.8      1.7    339x
  2   4      8      528       224       192        64        48   1200.9      1.9    624x
  4   4     16     1152       448       384       128       192   2574.8      3.2    812x
  8   4     32     2688       896       768       256       768   5948.8      8.0    748x
 16   4     64     6912      1792      1536       512      3072  15353.7     28.9    531x
  growth (log-log slope; 1 linear, 2 quadratic):
    support    1.19
                                     1.00      1.00      1.00      2.00
    flat ms    1.19      pick ms  1.03

verdict: at 32 functions the flat support is 3808 applications; enumerating + scoring all takes 8639 ms, the lazy pick 2.7 ms (3191x).
Flat scoring is O(support); the lazy pick is O(operations + the winner's candidates).
```

Two readings of the same table:

- **The slope of `2.00`** is the quadratic term, and it moves: scaling *functions* makes `relinkCall`
  quadratic (a call × the functions in its module); scaling *modules* makes `moveSymbol` quadratic (a
  symbol × the modules). The combinatorics are not incidental — they are the *bindings*.
- **The ratio `×`** is the point. Scoring all of it costs ~10³–10⁴× the lazy path that finds the
  *same winner*. Flat is not "a bit slower"; it is a different asymptote.

## What we do

The engine never materialises the support to *decide*. It uses the **argmax, not the score vector**,
on three levers (`doc/notes/policy_engine.md` §1.8):

1. **Two-level scoring (D34).** Score *operations* cheaply from the state and **order** them; score
   *candidates* only **within the leading operation**. Cost drops from `O(all candidates)` to
   `O(operations) + O(the winner's candidates)`.
2. **Lazy expansion + early stop.** Walk the operation order and **generate/validate candidates
   lazily**, stopping at the first valid winner — never spawning every binding.
3. **The bound requirement (load-bearing).** Early stop is *exact* **because** the policy is
   two-level by design. For a flat candidate-level score it would be sound only with an *admissible
   upper bound* (branch-and-bound). Soft truncation is unsound — the winner may be below the cut — so
   "aggressive pruning" must be a bound, never top-k by a proxy.

Support is always **complete** (every operation that could win is proposed — a lint); what is lazy is
the *expansion*, not the *support*.

## Read the code

Read in this order; the contrast is the lesson.

| stop | what to check |
|---|---|
| [`engine.py`](https://github.com/ercasta/loopingrules/blob/main/engine/loopingrules/engine.py) `applications()` (line ~578) | The **flat path**: it matches *every* operation and validates *every* application. This is the `O(support)` cost the table measures — read it to feel how honest and how hopeless it is. |
| `engine.py` `pick()` / `_pick()` (lines ~769, ~781) | The **lazy path**. It ranks operations, then, per operation, scores candidates in order and `_build`s/`check`s them, returning the **first valid winner**. Confirm it never enumerates the winner's siblings. |
| `engine.py` `_ranked_operations()` (line ~758) | The operation order (D34): with no expert pool, a flat ranking by operation score, ties by IRI. This is the "cheap, state-only" upper level. |
| `engine.py` `choose()` (line ~56) | The pick among valid applications — best operation, then best application. Small, and worth reading as the *semantics* the two levels implement. |
| [`bench_flat_coding.py`](https://github.com/ercasta/loopingrules/blob/main/engine/benchmarks/bench_flat_coding.py) `expected()` | The **closed form** the engine must reproduce: one application per `(site × argument)`. `--check` is the regression target. |

The question to hold while reading `_pick`: *where does the soundness of "stop at the first valid
winner" come from?* The answer is the two-level design — a fact about the policy's shape, not the
loop. Change the policy to a flat candidate-level score and the loop becomes wrong (D34's bound).

## Audit

| question | finding |
|---|---|
| **hardcoded** | The probe's four operations and its value/name pools (`VALUES`, `NEW_NAMES` in `bench_flat_coding.py`) are **stand-ins**; the real substrate is `accrual-check`. `FILTER(?c = 360 \|\| 365 \|\| 366)` in the effect benches is an authored constraint (by design, P11). No `TODO`/`FIXME` markers in the engine. |
| **actually working** | `bench_flat_coding.py --check` (engine == closed form) passes; `test_lazy_pick.py`, `test_d34.py`, `test_d36.py`. See [`state-of-the-machine.md`](state-of-the-machine.md). |
| **can scale** | Two-level + lazy: `O(operations + the winner's candidates)` vs flat `O(support)`. Measured: slope 2.00 on the relational ops; 3191× at 32 functions. |
| **cannot currently** | **RETE/DBSP incremental matching is not built** — a tick recomputes affected matches, but there is no across-tick incremental matcher (`policy_engine.md` §6 ceiling 4). And the early-stop bound is sound *only* because the score is two-level; a flat scorer would need branch-and-bound. |

## References

- **Branch-and-bound / admissible bounds** — the reason a lazy walk can be exact.
- **RETE** (Forgy, 1982), **DBSP** — incremental matching, the across-tick attack, named in
  `patterns.md` §6 as ceiling 4.
- **The ceilings, computed** — `patterns.md` §6: *Generative efficiency* `G ≈ L·log₂ b / D` and the
  M+N accounting identity, of which D34's "don't compute cross products" is the arithmetic.
- **Two-level scoring** — D34 (rank operations, then the winner's applications); D36 (choosing reads
  the current state; effects only for the winner).

## Next

This force explains *cost*. The *other* half — why a large space is also **hard to calibrate**, and
what buys that back — is the subject of rungs 2 and 3: **scoping buys calibration** (rung 2,
`0.50 → 1.00`) and **staging buys tractability** (rung 3, `2688 → 343`). The link between them — that
a marker is the one object that does both — is force **F5**.
