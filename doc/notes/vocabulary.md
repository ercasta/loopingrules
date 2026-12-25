# The vocabulary map — a model analysis

> **Design note** — proposed.

*Design note, 2026-12-12. Not built — a planned step, not a sheet artifact. Related: D54
([`derivations.md`](derivations.md)), [`patterns.md`](patterns.md) §2/§3/§6, [`slm.md`](slm.md)
§2–3, [`orchestration.md`](orchestration.md) §5.*

The question: can we have a *map* of the vocabulary — "review" and "security" standing to
"assessment" and "hardening" — that is either **extracted from the rules**, or used as a
**first step in designing rules** for a domain?

The answer is yes, but not as knowledge. **This is a computed analysis — an instrument — never
data in the sheet.** That single decision removes every trap a vocabulary-as-ontology would
bring (the SKOS traps, [`patterns.md`](patterns.md) §3: a third source of truth, entailment,
drifting into the matching subsumption or the value seam). The map is derived at load, used by
tools, and **no rule ever reads it**. It is the one place the system looks at its own
definitions as a graph; it is a *view* in D54's sense, applied to the model rather than the
sheet.

## 1. The model graph

Nodes: **terms** (types, predicates) and **definitions** (operations, derivations, controllers,
shapes, proposers/experts). Edges, every one of them already parseable:

| definition | reads | writes / constrains |
|---|---|---|
| operation | its `lr:where`, guards, and step `where`s (D33's `reads`) | its `lr:delete` / `lr:insert` template predicates |
| derivation | `readsets` over `lr:query` | its template predicates (`Derivation.predicates`) |
| shape | — | the terms along its `sh:path`s |
| controller | its query's predicates | — |
| proposer / expert | trigger, `lr:reads` / `lr:owns` | the operations it owns |

Plus the **domain**: the terms actually declared and used in knowledge and the sheet. Nothing
is authored and nothing is stored — it is the same parsing `readsets.py`, `derivations.py` and
`lint.py` already do, assembled once.

## 2. The checks it yields

| check | what it computes | the honest nuance |
|---|---|---|
| **coverage** — *a domain term no rule touches* | (terms used in knowledge/sheet) minus (terms read or written by any definition) | split it: **untouched**, **holes** (read, never written), **sinks** (written, never read) |
| **liveness** — *unreachable / dead* | a definition that can never fire, or a concept no goal can reach | a term produced only by a **tool** (D42) or a **human edit** is not dead — it needs a suppression, like `lr:manualOnly` |
| **loops** | cycles in the produces/requires graph | a cycle is a **hint, not an error**: the architect's own `check → resolve → clearResolved → settle` is a productive cycle. The real test is a **state recurrence** (`orchestration.md` §5) — is there a measure that strictly decreases, or does the state repeat? |
| **counterparts** | a form with no `rev:reaction`; a lens predicate with no consumer | catches the *shape* of the pack bug found in the twenty-third session |
| **synonyms** | two terms with identical read/write usage | the coined-duplicate drift the fifteenth-session taxonomy review found (`train:automatic` re-listing `core`'s identities) |

## 3. The same artifact is the acquisition step

These checks are exactly the **acceptance criteria** a generate → check → repair loop needs
([`slm.md`](slm.md) §2–3), so the lint and the acquisition assistant share one structure:

- the **generator** proposes operations to close a coverage gap — an untouched domain term —
  drawing on the **patterns** ([`patterns.md`](patterns.md) §2: assess, remediate, gate,
  elicit, lookup, select) and on *existing vocabulary from other packs* (**reuse, don't
  invent**);
- the **checks** score the proposal: no untouched term, no dead rule, no recurrence, no
  synonym, no missing counterpart;
- **repair** iterates.

So the model graph is the **state the algorithm moves in** and the **gradient it climbs** —
"review = assess + remediate" is a candidate *pattern binding* (the [`core`](../../examples/train-recipes/layers/core)
`cr:RecipeUse` idea, one level up), and `rev:Security` is a criterion set inside it. This is
the "generated knowledge" idea already used (`gen_geometry.py`, `gen_method.py`), with the
model graph as the verifier instead of a hand-written check.

## 4. It unifies lint work already queued

Most of these exist scattered, waiting for this frame: the D49 `lr:manualOnly` coverage lint;
the experts **coverage lint** (open, [`experts.md`](experts.md) §7); the "who reads what"
**demand report** (D54 §6); **loop detection** as a warning (`handoff.md` §6); the
per-controller levels in `benchmarks/survey_controllers.py`. One graph, several reports.

## 5. Where it lives

A computed pass — `engine/loopingrules/vocabulary.py`, or a section of `lint.py` — surfaced by
`lr check` (findings and exit codes 0/1/2, the mechanism already there) and by an API endpoint
for the UI (highlight untouched concepts in the Graph tab). **Never in the sheet, never read by
a rule.** Like every lint here it **hints, does not block**, with a suppression list for the
legitimate exceptions (tools, human-only, documentation predicates such as `rdfs:label`).

## 6. The dynamic extension — enabling and reachability

The graph above is *static* (what reads and writes what). Give it **direction** — an edge
`A → B` when an operation *writes* a place the next operation *reads* — and the model becomes a
transition system whose "control flow" is implicit. That is the exact frame for "compute all the
possible paths the update loop enables", against a hand-written control-flow program:

- **The model is a (guarded, coloured) Petri net.** Places = the predicates/types the operations
  read (`readsets`); transitions = operations, firing when their input places are marked (the
  `WHERE`, joins and `FILTER`s included); the marking = the sheet. The incidence structure is the
  read set **plus** the write set (from the `INSERT`/`DELETE` templates) — both already
  computable.
- **Level 0 — the enabling graph** (static, small, always computable): the control-flow
  *skeleton*. **SCCs** = potential loops (the architect's `check → resolve → select` is one — a
  *hint*; the real test is a strictly decreasing measure, §2 and [`orchestration.md`](orchestration.md)
  §5); **reachable from the seed** = which operations can ever fire (**dead rules** are the
  unreachable ones); **sinks** = deadlocks. The vocabulary checks, made dynamic.
- **Level 1 — the reachability graph** (dynamic, exact, exponential): BFS from a sheet applying
  every application (`Engine.applications()` *is* the transition enumerator) — the exact set of
  interleavings. Abstract to stay tractable: mask minted names (symmetry), predicate
  abstraction, bounded depth.
- **Level 2 — with the net** the transitions are weighted → a Markov decision process, i.e. a
  **distribution** over paths (the support `learn_recovery` fits).

**What it buys:** termination/loops (the open item), liveness/dead rules (coverage), deadlocks,
goal reachability (a plan search), test generation, and — the direct answer to "vs hardcoding" —
**extracting the equivalent script**: when the state is small, the reachability graph *projects*
onto a control-flow graph, so you can write down the script the model is equivalent to, or
compare them. Where it is large, that size **is** the expressiveness a fixed script cannot have
(the call-graph lemma, [`expert_cooperation.md`](expert_cooperation.md) §8); a **recipe**
([`patterns.md`](patterns.md) §4) is the middle — one chosen path *over* the net.

**Honest limits:** the enabling graph **over-approximates** (a write *can* enable a read, not
must), and guards/joins make it a *coloured* net — a skeleton, not the truth; exactness lives in
the reachability graph, which explodes, so the durable artifacts are the structural
(SCC/reachability) and the bounded/abstracted ones.

**First slice:** add **writes** to this pass and build the enabling graph; report **SCCs**,
**unreachable operations** and **sinks** — one reachability analysis for three of the queued
lints. Then a **bounded reachability** on `architect` from its seed (which shows the
`check → resolve → clearResolved` cycle shrinking a measure).

## 7. Open questions

1. **Loops:** what is the decreasing measure, and how does it meet the state-recurrence memory
   ([`orchestration.md`](orchestration.md) §5) — reuse the journal hashes, or a lighter graph
   test?
2. **Suppression vocabulary:** how an author marks a term as deliberately untouched (a tool's
   output, a human affordance).
3. **The domain set:** which predicates count — exclude `lr:*`, `sh:*`, `rdfs:*`; and is a
   "concept" a type with its property cluster, or a bare term?
4. **Objective vs constraint:** should the acquisition loop treat coverage as a hard filter or
   a score (the filters-vs-scores split of D49)?
5. **Granularity:** term-level (cheap, noisy) or concept-level (needs a grouping — the part
   that is genuinely design, and the part a tool should *propose* and check, not invent).
