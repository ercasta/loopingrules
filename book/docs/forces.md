# The forces — a spreadsheet of the *why*

The book's unit is **a force the design tames**, not a feature or a file. Each row is a chapter:
the ceiling it fights, the naive thing that fails, the pattern that tames it, the decision that
chose it, **where to read the code**, the honest **audit**, and the lineage.

The **pilot** — the template applied end to end — is [F3](pilot-binding-combinatorics.md).
The generated audit half is [`state-of-the-machine.md`](state-of-the-machine.md).

| # | Force (the ceiling) | The naive thing | The pattern | Decision | Read the code | Audit → refs |
|---|---|---|---|---|---|---|
| **F1** [→](f1-markov.md) | Reasoning that depends on anything not in the state | Keep the policy's memory in code, in a mutable controller | *Everything you condition on is a triple* ([patterns §2](https://github.com/ercasta/loopingrules/blob/main/doc/notes/patterns.md)) | D17, D33, D52 | `engine.py` `_journaled` / `record_decision`; `project.py` `read_journal` / `sheet_at` | **works** `test_journal` · **scales** append-only + snapshot per 100 · **cannot** a verbose log ← MDP; event sourcing |
| **F2** [→](f2-scored-decisions.md) | Engines that answer *may / may-not* where you need *which, and how much* | Boolean rules; deny-overrides | *Split support from score*; an engine that **only scores** | D5, D34, D36, D49 | `engine.py` `_Tick` → `score` | **works** · **cannot** negotiation (Phase 2) ← OPA/XACML/Cedar; Utility AI |
| **F3** [→](pilot-binding-combinatorics.md) | The action space is `operation × bindings`; relational ops are `N²` | Score *every* `(operation × binding)` with one scorer | *Two-level scoring* + *prune by ordering, not truncation* | D34, D36, D30 | `engine.py` `applications` (flat) vs `pick`/`_pick`/`_ranked_operations`/`choose` | **works** `--check` · **scales** slope `2.00`, `3191×` · **cannot** RETE/DBSP ← branch-and-bound; RETE |
| **F4** | A variable predicate reads *everything* (the read-set `ALL`) | Generic rules that join on a free predicate | *Bound the universe* — a role/dimension declares its members | D33, D55, **D57** | `readsets.py` `reads` | **works** (D55) · **cannot** D57 is *proposed* (handoff) ← query containment; Datalog key-pruning |
| **F5** | Two things that write one dimension cannot be tuned independently | One flat scorer; global weights | *Scope what you tune independently*; *one slot, two tiers*; *share the language, not the values* | D34, D49, **P10** | `engine.py` `_Tick.op_scores` | **works** `0.50 → 1.00` (r2), `2688 → 343` (r3) · **cannot** interference not yet a *number* ← parameter coupling |
| **F6** | No rule reaches a kind the atoms lack (Fodor's floor) | Invent an upper ontology | *Extract, don't invent*; *a term must pay rent* | D55, D56 | `lint.py`; the vocabulary map ([vocabulary.md](https://github.com/ercasta/loopingrules/blob/main/doc/notes/vocabulary.md)) | **works** (authored by policy) · **cannot** vocabulary *learning* applied ← Fodor; MDL; DreamCoder; CYC |
| **F7** | Query containment is undecidable → compositions can't be canonicalized in general | Try to normalise and compare queries | *Authored* canonicalisation, only for recurring composites | (Open 1, [policy_engine §4](https://github.com/ercasta/loopingrules/blob/main/doc/notes/policy_engine.md)) | `lint.py` | **works** (authored composite names) · **cannot** a *general* canonical form ← Chandra–Merlin |
| **F8** | An unbounded composition space over-fits | Grow structure to fit the traces | *A term must pay rent*; *extract* on the **second** domain | D49, D55, D56 | derivations (`_derive`) | **works** (two-domain proxy) · **cannot** the computed MDL optimum ← Rissanen; MDL |
| **F9** | `N` rules give `2^N` interacting subsets; a global invariant no op owns | Hope local rules compose | Filters / vetoes + arbitration; **judges** | D36 | `validation.py` `blocking`; controller vetoes | **cannot** — *semantic interaction* is the load-bearing open question ← feature interaction (Zave) |
| **F10** | The world lives outside the sheet; the coupling "does not factor away" | Mirror everything eagerly | *Project, don't convert*; *facts on demand*; *don't mirror — make the agent look* | D38, D42, D43, D54 | `engine.py` `tool_phase` / `_run_call`; `tools/` (`pyast`, `shell`) | **works** (accrual-check) · **scales** `~0.9 s`/spawn · **cannot** a language server (D7 async) ← active feature acquisition |
| **F11** | Shared concepts recur across domains; per-domain copies don't compose | Define the concept in each domain, or invent one | *A hub is a shared vocabulary*; a rule names a **role**, a domain **binds** it once | D56, D28 | `examples/hub`; package layering | **works** (first slice) · **cannot** the binding is still a variable predicate (D57); install/disable a layer ← SKOS; "the road must have the same shape" |
| **F12** | Rules that are *code* can't be shared, pinned, replayed | Bake the policy into code | *Models and controllers are pure data*; *wrap, don't amend*; *bias is data, capability is code* | D9, D49 | `project.py` (authored files); proposers/rescorers | **works** `test_security` · **cannot** proposer code is not sandboxed (D37); proposals not journaled ← homoiconicity; policy-as-data |
| **F13** | A program's effects are *total* on a machine; a **plan's** are *partial* on a world | Treat a plan as a program | *Don't mirror*; precondition + refused step + recovery ladder | ([policy_engine §1.12–1.13](https://github.com/ercasta/loopingrules/blob/main/doc/notes/policy_engine.md)) | `engine.py` `resolve` (D10 approval) | **design only** (fresh) · **cannot** nothing beyond the benches ← planning vs execution; Zave *DFC* |

## How to use this

- **Start** with [how a decision is made](the-decision.md) — the five roles; this matrix is written in
  their language.
- **To recap or onboard**: read F1→F3 (what the machine *is*), then F4–F13 for the *why*. The pilot
  (F3) shows the full depth a finished chapter has.
- **To review the implementation**: the *Read the code* column is your reading path; the *Audit* column
  is the finding, and [`state-of-the-machine.md`](state-of-the-machine.md) is the re-runnable half.
- **To keep it honest**: the atoms (pattern, decision, antipattern) are **single-sourced** in
  `patterns.md` / `adr/` / `notes/` — this table links them. If a cell can't link a rationale and a
  measurement, it is a **hypothesis**, and should say so.
