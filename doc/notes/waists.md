# Waists: the facet lattice between business and code

> **Design note** — discussion, not a decision.

*Started 2026-12-27, out of the shape-surface and paired-twin work ([`shape_surface.md`](shape_surface.md),
*[`effects_scaling.md`](effects_scaling.md) §7, [`expert_cooperation.md`](expert_cooperation.md) §8)*.
It names the **waist** ([`code_manipulation.md`](code_manipulation.md)) and the **dimension/port**
([`policy_engine.md`](policy_engine.md) §1.13, P6) as one thing — a **lattice of partial domains
("facets")** that both a business concept and code project onto — and draws the consequences. The
next experiment ("define/discover the waists") tests it. Not built.*

## 1. The claim

The waist is **not one domain both sides meet in the middle of**; it is a **lattice of facets** —
partial domains, each representing only a *subset* of reality — and each side (business, code)
**projects the subset it can express**. A meaning is a *tuple of facet values* (a sparse code); a
projection's **support is its signature**.

This is what [`code_manipulation.md`](code_manipulation.md) already says, twice over: *"there is no
single hourglass … a funnel loses information, and which information may be lost depends on the
question"* (three waists over `loans.py`), and *"a shared waist element means the same thing in
every goal … `math:div` is exact division everywhere"*.

## 2. Per-facet comparison — a taxonomy, not a boolean

With supports `S_b`, `S_c`:

| on a facet | both? | verdict |
|---|---|---|
| same value | ✔ ✔ | **agree** |
| different value | ✔ ✔ | **conflict** (the 365 bug: one facet, wrong value) |
| one side only | ✔ or ✘ | **representability gap** → *not* "differs" |

The third row **is** `chk:Unchecked`: the honest third outcome exists because a facet can be
*unrepresentable*. "Forcing input through gives confident wrong answers" = asserting a facet you
don't have.

## 3. Facets = features = ports = signature (the unification)

A facet is the same artifact under five names:

| facet | `policy_engine` §1.13 | P6 | DFC | §1.2 | §1.7 |
|---|---|---|---|---|---|
| the axis | dimension | **port** | signal | free variable | feature input |

So **shape = the signature** (§1.2: *"free variables and their declared types … D33/D57; a mismatched
join is a lint"*), the **shape wall (`k·m`) = a signature mismatch**, and **D57 = the declared
universe** of a signature's ports. And **one channel, two readouts**: the **hard** algebra is a
**meet** (compose / absorb, §1.13); the **soft** algebra is a **sum** (Utility AI's curves, §1.7).
That is Open 13 (§1.9) answered by design: the effect interference and the calibration interference
are the *same channel*, two readouts.

## 4. Facet vs shape; why a lattice

**A facet is a *port* — vocabulary + algebra; a shape is an *arrangement* of ports.**

| a facet carries | a shape is |
|---|---|
| a **name** (an IRI) | which ports are **free** |
| a **universe** (its values; D57) | their **declared types** |
| an **algebra** (the meet) | how they **join** (§1.2's signature; a mismatched join is a lint) |

A **composite facet is both**: a named bundle of facets — a shape **lifted to a name**
(`rev-sorted = sorted ∧ reversed` → "reverse sort"; `dwarf = man ∧ short`, §1.13). So "facet" and
"shape" are **levels of one thing**, not two things.

**Why a lattice** — because composition must be **determinate and finite**:

- **idempotent** (`round ∘ round = round`) — a value composed with itself is itself, so *"does this
  span round?"* has **one** answer;
- **absorbing** (`randomized`; a basis's *last-wins*) — some value swallows the rest, so the state
  space **closes**.

Together: a determinate result for a *set* of effects, and a **finite** reachable set — exactly what
the probe measured (dominance closes at 30 states, [`effects_scaling.md`](effects_scaling.md) axis B).
A **group** fails both (`scale` = multiply: neither idempotent nor absorbing) → **infinite** → the
name space explodes (axis E). So the requirement is *lattice-like*; §1.13's "a small lattice meet" is
the clean idealisation. *(Nuance: the **flow** is a fold over the sequence — `sort→reverse ≠
reverse→sort` — so a facet's algebra is a **monoid with absorbing elements**, order-sensitive except
where it absorbs.)*

**Three lattices, not one:** the **value** lattice of a facet (the meet); the **generality** lattice
*over* facets (a facet generalises/specialises -- a super-facet is a role; composites are joins;
**lift-to-name** collapses a level); and the **product** (a state is a tuple of facet values;
interference is two things sharing a coordinate, P6).

**Examples**

| facet | values (universe) | algebra | shape? |
|---|---|---|---|
| `basis` (day-count) | `{360, 365, 366}` | last-wins (absorb) | no — a scalar port |
| `ordering` | `{sorted, reversed, rev-sorted, randomized}` | randomize absorbs (top); `sort∘reverse = rev-sorted` | no |
| `rounding` | `{rounded}` | idempotent | no — a flag |
| `scale` | ℝ | multiply — **a group** | no — and it **explodes** |
| `reverse sort` | `ordering = rev-sorted` | — | **yes** — a composed name |
| hub `budget`/`cost` | a domain's predicates | a role binding | **yes** — "both off one node" (the shape that failed, axis D2) |
| the accrual formula | `principal, rate, days` | a `math:` tree | **yes** — plus `chk:codeName` binding a leaf |

Read the last column: **primitive facets have no shape; the last three are shapes** — two as named
bundles, one as an arrangement.

## 5. What *defining* a facet means (the checklist)

1. **name** — pays rent (a second consumer; [`patterns.md`](patterns.md) §6, *extract, don't invent*).
2. **denotation** — what it *preserves and loses* (`math:div` = exact; a `basis` = which day-count).
3. **type / universe** — **D57**: the finite set its values range over.
4. **algebra** — its **meet** (compose or absorb).
5. **additivity** — slots in without amending others (D55/D56, [`patterns.md`](patterns.md) §5).
6. *(soft)* a **response curve** (§1.7).

## 6. The number of waists is **not arbitrary**

Two levers, and the question usually conflates them:

- **axes (facets)** — how many *independent kinds of meaning* (`basis`, `rounding`, `ordering`…);
- **values (the universe)** — how finely you distinguish *along* an axis.

> a `basis` facet with `{360, 365, 366}` is **one** facet, not three. Nuance is mostly **values +
> naming**, not more axes.

- **few facets** → coarse, easy for *both* sides to hit (broad coverage), *silent* on the rest.
- **many facets** → fine, but each must be **shared** (an unshared facet is a *gap*, not nuance) and
  must carry a **meet** (or the algebra explodes: [`effects_scaling.md`](effects_scaling.md) axes
  B/E). More facets also grow the **inverse** (axis F).
- **approximation = a distribution on a coarse facet** — you can **trade axes for uncertainty**
  (*few facets + a distribution ≈ many facets + a point*).

So the count is the **MDL/rent optimum** — *the coarsest generating set that is faithful enough for
the goals at hand* — bounded by **rent, sharedness, the algebra, and the goal** (it is **per goal**:
the waist vocabulary is a lattice, a goal **selects** a sub-bundle). The failure modes are the two
ends: **too few → confident-wrong**; **too many *unshared* → M·N**. Facets should scale like the
vocabulary — **Θ(M+N)** — and do, *iff shared*:

> **many *shared* facets ≈ M+N; many *unshared* facets ≈ M·N. The sharing is the danger, not the
> number.**

Two escapes from "few vs many": **naming** (lift a recurring sub-structure to a name — §1.3, MDL —
gives fine distinctions *and* coarse sharing) and **value types** (richer universes).

## 7. Defining or discovering?

**Define the facets; discover the candidates.** Terms are authored (P8); the corpus offers
*candidates* ([`vocabulary_delta.md`](vocabulary_delta.md) §2). Sources: the **corpus** (what
recurs), the **residual** (the contrasts the current facets can't explain — "mine the residual",
§1.3), **lift-to-name** (MDL), and a **proposer/LLM** (D37; a human authorizes — *extract, don't
invent*, [`grounding.md`](grounding.md) §5). **The probe's prior:** the *word* transfers, the
*shape* doesn't — so a candidate facet needs a **recurring signature**, not just a recurring word.

## 8. Next (the experiment this names)

1. **Inventory the facets we already have** — the `math:` ops, the `effx:` dimensions (basis,
   ordering, rounding, scale), the hub / recipe roles — each with *denotation / universe / algebra*
   and *which goal selects it*. This shows the **holes**: piecewise (bracket), fold (tiered),
   table (lookup), time (pro-rata) have **no facet**.
2. **The business-shape corpus** ([`expert_cooperation.md`](expert_cooperation.md) §8's next slice)
   as the *discovery instrument*: accrual / bracket / tiered / pro-rata / table, run over the **same
   two funnels**, and read off **which facets each shape needs** (the residual) and whether each is
   **additive or a fork** — *"how far does the lattice stretch before it forks?"*

## 9. Open

- **the structure of the lattice** — are facets hierarchical (sub-facets)? Is *lift-to-name* its
  collapse operator?
- **the distributional readout** — how a facet carries a *distribution* (is that exactly the soft
  algebra?), and whether approximation should be *modelled* (rounding, uncertainty) or *refused*
  (`Unchecked`).
- **is the coupling channel one quantity?** (§1.9 / §1.13, Open 13) — argued yes here; unproven.

## 10. Result (2026-12-27) — the inventory and the corpus, run

*`engine/benchmarks/bench_waists.py --check`, green. It does §8's two steps: reads the facets off the
real files, then runs the business-shape corpus through the *same two funnels* the effects work built
over `loans.py` — the `math:` **conformance** funnel (spec ↔ code, `pyast` + `sympy_eq`) and the
`effx:` **effects** funnel (the flow derives a dimension). The hub / recipe **roles** are the third
facet family (the structural one), inventoried but not a *funnel*.*

### Step 1 — the facets we have (name / universe (D57) / algebra / the goal that selects it)

| family | facet | universe | algebra | goal |
|---|---|---|---|---|
| `math:` | `add sub mul div pow` | the field ℚ (sympy `Rational`) | a term algebra; `simplify(spec-code)` is the readout | conformance |
| `math:` | `neg`, `const`, `var` | a leaf's values; the definition's `math:uses` (finite) | a leaf | conformance |
| `effx:` | `basis` | `{360, 365, 366}` | last-wins (**absorb**) | day-count |
| `effx:` | `rounding` | `{true, ⊥}` | **idempotent** | effects |
| `effx:` | `ordering` | `{sorted, reversed, rev-sorted, randomized}` | randomize **absorbs**; `sort∘reverse = rev-sorted` | ordering |
| `effx:` | `scale` | ℝ\{0} | multiply — **a group**: no bound | scaling |
| `effx:` | `effect / purpose / convention / forEffect` | authored names | the scope / gate | effects |
| `hub:` | `budget`, `cost` | the domain's bound predicate | a **role binding** (predicate → role) | architect / purchase |
| `hub:` | `link`, `spend`, `subject` | the domain's binding | a **shape-bound** role → `k+m+adapters` | the shape-transfer probe |
| `rc:` | `option link order cost constraint commit lookup` | bound by `cr:RecipeUse` | a role binding (late resolution) | the recipe |

Read the goal column: the **conformance** funnel selects the `math:` facets, the **effects** funnel
the `effx:` ones, the **recipe / architecture** goals the role facets. The **holes** — a business
shape with *no* facet — are exactly §8's four: **piecewise** (bracket), **fold** (tiered), **table**
(lookup), **time** (pro-rata).

### Step 2 — the corpus, over the two funnels

| shape | conformance funnel | effects funnel | needed facet | verdict |
|---|---|---|---|---|
| **accrual** `p·rate·days/360` | represents it | `ACT/360` | *(have them all)* | **additive** — the control |
| **bracket** `a if x<t else b` | **Unchecked** (`IfExp`) | none | a cond/piecewise node + a `Piecewise` compare | facet additive, but the **funnel forks** (write + compare) |
| **tiered** a `sum` over periods | **Unchecked** (`For`) | none | a fold/sum node over a **collection** | a **FORK** — a new facet *family* |
| **pro-rata** `amount·days/total` | represents it | none | a **time/interval** facet | additive leaf — **or a gap** |
| **table** `rates[key]` | **Unchecked** (`Subscript`) | none | a lookup node | additive leaf (a new leaf type) |

### The reading — how far the lattice stretches before it forks

- The **scalar** facets (`mul`/`div`/`const`/`basis`) compose **additively**: a new shape that reuses
  them slots in with no amendment (the accrual control, and §3's "one channel, two readouts").
- The **first fork is the fold** (tiered): it reaches for an *iterable*, which the `math:` term
  algebra has no notion of — a whole new facet **family**, not a term. (Note the asymmetry: the
  `effx:` **flow** already *is* a fold over a sequence, so the fold exists on the effects side but not
  as a `math:` **value**.)
- The **second fork is the piecewise** (bracket): a cond node *and* a different compare (`sympy_eq`
  would need `sympy.Piecewise`), i.e. the funnel's *stages* change — the facet is additive, but the
  funnel is not.
- **table** and **time** are **additive leaf** facets — a new leaf type, a new interval axis — *iff* a
  second consumer needs them (rent, [`patterns.md`](patterns.md) §6). Neither pays rent on one shape.
- **The dangerous case is pro-rata.** The conformance funnel *passes* it (the arithmetic is fine) yet
  neither funnel represents *time*: the two shapes the funnels **refuse** (`py:Unsupported` →
  `chk:Unchecked`) are the honest ones; pro-rata is the **representability gap that is not raised**
  (§2's third row) — *"forcing input through gives confident wrong answers."* That is the argument for
  a facet being *declared* (with its universe), not inferred from what happens to parse.

**What it decides.** The waist is the lattice, and the corpus prices its stretch: the scalar facets
are `k+m`; the fold is where a *new family* is needed (a candidate for the next slice — `math:sum`
over a collection, and a `Piecewise` compare); and **time is the facet that must be declared or
refused**, not silently dropped. Next: the **fold** (`math:sum` — built, §11) and **time** (declare
or refuse), then re-run the corpus.

## 11. Result (2026-12-27) — the fold slice, built

*The first fork (§10, **tiered**) is closed. `math:sum` is a **funnel extension**, exactly
[`code_manipulation.md`](code_manipulation.md) step 4's *"simple loops (sums over periods)"* — not a
new engine mechanism.*

| where | the change |
|---|---|
| `tools/pyast.py` | a simple **fold** → one `math:Sum` (`math:index`, `math:from`, `math:to`, `math:term`): `t = 0; for i in range(…): t += term; return t`, or `return sum(term for i in range(…))` |
| `accrual-check/model.ttl` | `chk:textIndex`, `chk:textSum` — write it as `Sum(term, (index, from, to))` |
| `tools/sympy_eq.py` | parse `Sum(body, (i, lo, hi))` → `sympy.Sum(body, (i, lo, hi−1))` (**half-open** bounds, like `range`) |

**The reading changed — the fork was the funnel, not the facet.** `bench_waists.py --check` is green
with **`tiered` "represents it"**: a bounded integer-range fold needs no *collection* facet and no new
facet *family* — four fields on one node suffice. So the fold is **additive after all**; what had to
change was the funnel's *writer* (`chk:textSum`) and *compare* (`sympy_eq`), not the lattice. Two
things make it earn more than representation:

- a sum **compares to its closed form** — sympy folds a constant sum (`Σ_{i<n} body = n·body`), so a
  loop for `Σ rate·amount` over `periods` **conforms** to the definition `periods · rate · amount`; and
  an index-dependent sum checks out too (`Σ i·amount = n(n−1)/2 · amount`);
- a **differing bound differs** (the accumulator over `range(periods + 1)` is reported, not passed).

Covered end to end: `engine/tests/test_pyast.py` (the fold is one `math:Sum`, no `py:Unsupported`) and
`engine/tests/test_accrual_check.py` (a sum over periods **conforms**; a different bound **differs**).

**What is left.** The **piecewise** (bracket) — *built, §12*; **time** (pro-rata) is the open *facet*
question — **declare it or refuse it** (the silent gap, §10); **table** is an additive leaf (a lookup
node) awaiting a second consumer.

## 12. Result (2026-12-27) — the piecewise slice, built

*The second fork (§10, **bracket**) is closed the same way. A conditional is the **funnel extension**
[`code_manipulation.md`](code_manipulation.md) step 4 called for: `pyast` emits a `math:Cond` (a
comparison is a `math:op`), the model writes it (`chk:textCond` → `Piecewise((then, cond), (else,
True))`), and `sympy_eq` compares a `Piecewise`.*

| where | the change |
|---|---|
| `tools/pyast.py` | `a if c else b`, or an if/else that returns → one `math:Cond` (`math:cond`, `math:then`, `math:otherwise`); a comparison (`< <= > >= == !=`) → a `math:op` like the arithmetic ones |
| `accrual-check/model.ttl` | `chk:textBinary` gains the comparisons; `chk:textCond` writes `Piecewise((then, cond), (otherwise, True))` |
| `tools/sympy_eq.py` | parse `Piecewise((value, cond), …)` and the comparisons; guard a boolean formula in `compare` |

**The reading, now complete.** With both forks closed, the corpus is **additive over every shape but
`table`** — and `table` is an additive leaf too, just unbuilt (rent: one consumer). So the lattice
does **not fork over arithmetic + branch + a bounded fold**: the two "forks" §10 named were the
*funnel's* writer + compare, and each closed with **one node**. `bench_waists.py --check` is green
with `bracket` and `tiered` "represents it", plus an end-to-end piecewise check; a branch the
definition does not carry is now **reported** (`chk:Differs`), not hidden behind "can't check".

**What is left: one facet question.** **time** (pro-rata) is the only *facet* hole — the funnels
*pass* it while silently losing the interval (§2's representability gap). **Declare it or refuse it**:
with one consumer the discipline (`extract, don't invent`, [`grounding.md`](grounding.md) §5; rent,
[`patterns.md`](patterns.md) §6) says **refuse** — the funnel should answer `chk:Unchecked` when a
shape reads a period the code does not carry — which wants typed definition variables (a *duration* vs
an *interval*). That, and **`table`** (a lookup leaf) when a second consumer appears. *(The refusal is
built: §13.)*

## 13. Result (2026-12-27) — the time facet, refused

*The last hole (§10, **pro-rata**) is a **facet** question, and the discipline answers it: with one
consumer, do **not** invent the facet (`extract, don't invent`, [`grounding.md`](grounding.md) §5;
rent, [`patterns.md`](patterns.md) §6). The honest form of "declare or refuse" is **refuse**.*

- A definition variable may be **typed**: a *duration* (a number of days — representable) or an
  *interval* (`math:Interval`, a period — **not** representable).
- `accrual-check/model.ttl` gains `chk:refuseInterval`, and `chk:load` is gated on *"no interval
  variable"*: a definition that reads a period gets `chk:Unchecked` — *"the definition reads 'period',
  a period -- a facet the funnel does not represent"* — instead of mapping a plain number to an
  interval.

`bench_waists.py --check` (green) drives the **real** funnel over an interval definition and checks the
refusal; `engine/tests/test_accrual_check.py` covers it. The reading: **the funnel refuses a facet it
does not have, rather than guessing** — §2's representability gap (`chk:Unchecked`) is, at last,
*raised*.

**Where the lattice stands.** The corpus is **additive over every shape**; the two "forks" were the
*funnel* (closed, §11–12); **`table`** is an additive leaf awaiting a second consumer; and **time** is
the one facet the tool does **not** have — *refused*, not invented. So the waist's facet set is *the
coarsest set that is faithful for the goals at hand* (§6): a goal outside it gets an honest
`chk:Unchecked`, never a confident wrong answer.

**Now built (2026-12-31) — the refusal closes.** The one facet the tool lacked, a **period** (an interval,
as against a duration), is a **machine** ([`time.md`](time.md)): a `tm:` vocabulary, two `when / then` rules
(two periods overlap; a period covers an instant) and a pure tool for the aggregate — the **union** of the
periods, overlaps counted once. The refusal was the honest form *while the facet had one consumer*; the
machine is the second, so the facet is built rather than guessed. A **duration** is the machine's *disjoint*
case (periods that do not overlap: the union is their sum), so the old, representable case is **contained**,
not replaced.

## 14. The frame model — sparse records over waists, and a pack's signature

*Added 2026-12-28, out of the knowledge-cost discussion ([`policy_engine.md`](policy_engine.md)
§1.17). A model, not a decision; not built.*

### A frame is a sparse record, and the coordinates are authored

A conformance run produces, for the function `Loan.accrued_interest`: it is a function with
parameters `self` and `days`; its body is `(principal * rate * days) / 365`; its day-count is 365.
And for the business definition `accrual`: it is a definition; its formula is
`(principal * rate * days) / 360`; its day-count is 360.

Each of those is a **frame**. Neither is a row in a fixed table: each fills a few **coordinates**
and leaves the rest empty. The coordinates are the waists — `formula`, `day-count`, `entity-kind`,
… — and the value on one is not a bare number but a small structure: `formula` holds a tree,
`day-count` one of `{360, 365, 366}`. So **a frame is a sparse point over the waists**, and each
value is an instance of that waist's little model.

This is why a coordinate is **authored** and not "found": its name, the values it ranges over, and
the rule for combining two of its values are all written by hand. What is *discovered* is only the
**need** — a goal reaches for something no coordinate holds, and the author then writes it. (The
note's "waists are found, not designed" is misleading shorthand; read it as *"the need is
discovered, the waist is authored"*, cf. §7 "define the facets; discover the candidates".)

### The reuse is the point

The judge `sympy_eq` reads only the `formula` coordinate of each frame; it doesn't care that one
frame is code and the other a spec. So a stage — a judge, an operation, a controller — is written
**once**, against a coordinate, and works on every frame that fills it. You author the coordinates
once, and the next goal is mostly a new **reader** plus a note about which coordinates it reads.

Think of it as an embedding, with three twists: the "space" is the waist lattice, the coordinates
carry **structured** values rather than scalars, and a frame is **sparse**. And — the part an
embedding would hide — each coordinate carries a **merge law** (two day-counts compose to one by
last-wins, not a sum), which is what keeps a merge determinate and the reachable set finite (§4).

### Relational waists — the edges

Some coordinates hold a value that relates **two frames**. In the loans run, `Loan.accrued_interest`
**calls** `_daily_rate`; the task **is-checked-against** the definition; the two formulas
**are-compared**. Each is a coordinate whose value is a *pair* of frames — a relation — and its kind
gives its nature: temporal (before/after), structural (part-of), causal (calls, derived-from). So
the sheet is a graph: nodes are sparse records, edges are typed coordinates.

That is exactly a compiler's IR — statements related by def-use (an operand's definition) and by
control flow (what runs before what) — which is why the comparison is apt. Two differences matter.
A compiler's IR is a **contract** (every front end is rewritten to it, so sharing is guaranteed);
ours is a **library** a goal may extend, so sharing has to be *maintained* and *measured*. And a
compiler's IR is **total** (every construct lowers or errors); ours **refuses** (`chk:Unchecked`)
what it cannot represent — the honest move in an open world.

### A goal is an input too

A goal arrives in many forms, like code, and gets the same treatment — **projected, not converted**.
Already in the vocabulary (`chk:Conformance ; chk:spec acc:accrual`): a native frame. As a sentence
("charge ACT/360"): the lexicon reshapes it to a native frame, **proposed** for confirmation. As
something no coordinate holds ("compliant with regulation X"): give it a coordinate if it recurs, or
**refuse**. In every case the sheet holds the native frame **next to** the goal, linked back, with
the goal kept — the code is kept for the same reasons: to act on it, explain it, and replay it.

### What a pack must declare (its signature)

A pack that introduces a coordinate therefore carries three things: the **coordinate and its model**
(name, values, law); the **projection** into it (a judge or an algorithm tool — *not* an
operation, §1.16); and the operations/judges that read it. Put together, that is the pack's **signature**:
the coordinates it **provides** and the coordinates it **requires**. The shared funnel provides the
low coordinates (`entity`, `formula`); a conformance goal pack requires `formula` and provides
`conformance-result`; a tax pack provides `tax-bracket` and requires `formula`.

With a signature, "does this pack fit?" becomes a **lint**: a required coordinate nobody provides (an
unanswerable request), a provided coordinate nobody requires (no rent — the ontology trap). The trap
to avoid: if **every** pack carried "how to project itself", the share would become M·N (§6). So the
generic stages stay shared, and a pack contributes only the **thin join** between its own words and
the shared coordinates — the mapping, *proposed* rather than baked in when it is uncertain. And a
pack declares only its **delta**: it extends what is already there.

### Result (2026-12-28) — the first pass, run

*`engine/benchmarks/bench_frame_growth.py --check`, green. `--check` is the falsifier.*

- **The inventory.** Ten **unary** coordinates — six `math:` value ops and four `effx:` dimensions
  (each with a merge law) — and **zero** semantic relational ones. The only relations are the source's
  own structural edges (`py:calls`, `py:ref`, `py:body`, …): the *input form*, not a coordinate a goal
  reads.
- **The corpus.** Every shape so far **reuses** a unary coordinate or is **refused**: accrual reuses
  `div/const/basis`; bracket and tiered add one new *leaf* (`math:Cond`, `math:Sum`); table waits on a
  consumer; pro-rata is refused. **No shape has forced a relational kind** — the unary vocabulary plus
  the refusal carries the whole corpus.
- **The fixed ledger (the metric was wrong).** Counting **all** authored knowledge, not just
  coordinates: **4** coordinates (with 4 laws), but the conformance funnel is **~26 operations** — 11
  *writers* (the value language), 4 resolve, 2 map, 1 compare, 5 report, 1 refuse, 1 clean. `bracket`
  and `tiered` grew the **value language** and the **funnel**, not the coordinates. So "reuse" was true
  of *one column*: the M·N risk lives in the **value-kind / funnel** column, and the curve to measure
  is **new lower/higher ops per shape**, not new coordinates.
- **The pressure case.** `round(x/360)` and `round(round(x/360))` are read **identically** by the
  unary vocabulary (`effx:rounding` is idempotent: both `ACT/360 rounded`), but a *relation* tells them
  apart (one round, not nested; two rounds, nested). "Rounded **once, at the end**" needs the relation
  — *pressure*, not yet a forced fork (a finer *value*, a depth, would also separate them).
- **Cross-frame.** `accrual_360` divides by 360 on its own frame; `accrual_via_helper` does not — the
  division is one call away, carried by the `py:calls` edge. A fact *between two frames* needs a
  relation, and the relation is **already the source's own structural edge** — so the relational "kind"
  is *reused from the source graph*, not forced as a new *semantic* coordinate.
- **Semantic contrast (the fork, found).** Two independent frames that disagree on the day-count
  (`a_360` vs `b_365`) are related by a *comparison* the source does not spell: joining them on the
  `basis` coordinate and comparing emits `effx:differs` — a **new relational coordinate**, not a `py:`
  edge. But the *forward* could **flatten** it to a unary summary ("this file has 2 day-counts"); the
  relation is what lets a step act on the **specific** pair. So the relation is **chosen for the
  backward direction** (§1.18), and it is *derived*, not read off the source.
- **The curve.** Over 10 → 1 000 instances the coordinate set is **flat** (the same four dimensions):
  instances do not grow the vocabulary, only goal *types* can.
- **The growth curve (steep, then flat — once the tool stops dropping).** Over an ordered sequence:
  the base *kinds* cost steeply — each a new value kind = a writer + a parse + a compare (Cond 3, Sum
  5, refuse 1, lookup 3) — then **every composition reuses** (`scaled_round`, `cond_of_divides`,
  `negated_div`, `sum_then_div`, `cond_of_sums` add 0). The fold compositions were the one gap:
  `sum_then_div` / `cond_of_sums` emitted `py:Unsupported For`, because `pyast` recognized a fold only
  as a *whole-function* `return total`. **Closed:** `pyast` now emits the fold as a *statement*
  (`total = Σ term`), so the model's name-resolution composes it (`return total / 360`,
  `total if c else …`) — a tool fix, no new kind. The knee is the base-kind set.
- **The act-back (highering), measured.** A finding (`daily_rate differs`) becomes a
  `py:ReplaceConstant` change-request naming the **node**, its **line** (provenance), and the **target
  from the definition** (365 → 360) — one reusable op, keyed on *differs*, not on a shape. Applied and
  re-extracted, the code **conforms**: the loop closes. So the **highering** half is no longer zero —
  and it is *verified*: the abstract finding realizes back to a concrete source edit.

**Reading.** The pass sorts the two directions cleanly. The **forward** never *needs* a relation: it
either *reuses* the unary vocabulary (plus refusal) or *flattens* a relation to a unary summary. The
**backward** does: to act on a *specific* pair — fix *this* frame's day-count, not "some frame's" —
you need the **relational coordinate** (`effx:differs`), and it is *derived* (a comparison across
frames), not read off the source's own edges. So the relational kind is **real and forceable — in the
backward direction**, which is exactly §1.18's claim made a measurement. The relational half of the
model is now **confirmed** (a new coordinate kind appears), with the caveat the corpus makes plain: the
*forward* can always hide a relation behind a unary summary, so whether a relation is *needed* is a
question about the **backward** (agency/provenance), not the forward.

**Growth.** And on the *knowledge* curve: **steep over the base kinds, then flat** — a shape built from
existing kinds (even a *nested fold*) reuses. The one gap the first pass found — a fold that `pyast`
*dropped* (`py:Unsupported For`) — is closed by emitting the fold as a **statement**, so it composes; a
*tool* fix, not a new kind. So the prediction "steep growth before reuse, then a plateau" is
**observed** — and now so is the **highering** half: one act-back op realizes the finding back to a
concrete, provenance-bearing edit, and applying it closes the loop. **Both halves of the curve**
(lowering and highering) are thus measured.

### The act-back across coordinates (2026-12-28) — run

*`bench_frame_growth.py` part 7, green. The falsifier: a second finding carried by the first op, the
second op not firing, or one op not covering the shapes.*

The open question was whether the act-back stays **one** op as findings multiply (it is keyed on
`differs`, so it *should*). The test is a **second, structurally different finding**: finding A is the
**basis** — a wrong *constant* on a division, repaired by `py:ReplaceConstant`; finding B is the
**rounding** — the code rounds (`round(x / 360)`) where the definition does not, the *same trigger*
(`differs`) but a different **coordinate** whose way back is a different **edit kind** (unwrap the
call, not swap a constant).

- The **basis op, run on finding B, fires 0 times** — it keys on `math:div` + `math:const`, not on
  `differs` alone. So a single `differs`-keyed op does **not** carry it.
- A **second op** (the rounding lens) fires: it emits a `py:UnwrapCall` naming the **node** and its
  **line**; applied (unwrap at the named line) and re-extracted, the code **conforms** (rounding gone,
  basis kept). The loop closes again.
- The **same rounding op** fires on three differently-*shaped* programs (a plain round, a **nested**
  round, a round around a **scaled** division) — one op, three shapes.

**Reading — the repair is per coordinate, not per shape.** The act-back is **one op per
coordinate** — the coordinate's own **way back** (the lens's `put`, `policy_engine.md` §1.18 /
Open 21: *"is a lens just a judge one way and an operation the other?"* — the first measurement
says the operation side is real and coordinate-specific) — but it is **keyed on the coordinate, not on
the shape**: the one rounding op covers every shape. So the highering count grows with the
**coordinate set** (`k`: `basis`, `rounding`, …), **not** with the shapes (`k·m`) — the same
`k`-not-`k·m` reading the vocabulary delta found on the lowering side, now confirmed on the
**backward** (agency) side. The note's "it should stay one op" is the **strong** form, and it is
**falsified**: what stays cheap is the *shape-independence*, not the literal count of one.

## 15. The goal matrix and the fork (2026-12-28) — run

*`bench_knowledge_cost.py --check`, green. The falsifier: a reused operation has a different body in
two goals (a silent rewrite); an extending goal does not reuse its base; the corpus does not parse; or
a linked layer does not load like the copied one.*

§14 measured the *kinds*; this makes the **objective** real: over goal **types**, how much authored
knowledge does each need, and does a new goal reuse the front — `policy_engine.md` §1.17 / Open 20.
A **goal type** is a question, and in this project a goal **is** a model, so the count is read off the
**real** model files (operations + triples), not hand-tallied.

**The goal set (what we have actually built).** Six goal types, in three families:

| goal | ops | triples | question | reads |
|---|---|---|---|---|
| `conformance` | 27 | 127 | does the code match the definition? | conformance |
| `architecture` | 6 | 24 | is the layering right? | architecture |
| `effects` | 8 | 32 | what is the effect (basis, rounding)? | basis, rounding |
| `fix-basis` | 9 | 36 | propose the day-count fix | basis |
| `fix-rounding` | 9 | 36 | propose removing a stray round | rounding |
| `contrast` | 9 | 36 | do two frames disagree? | basis |

**The reuse (extends).** A goal *extends* a base when its op-set is a superset. `fix-basis`,
`fix-rounding` and `contrast` each **extend `effects`**: they **reuse its 8 operations unchanged**
(checked body-for-body — no rewrite) and add **+1** op each. So the marginal cost on an existing base
is **one operation**, not a new funnel — the **M+N** shape, measured.

**The curve.** Steep for a new *base* (`conformance` 27, `effects` 8), then **flat** (`+1` per
extending goal). The knee is the **base**; the *fork* is where a new base starts.

**The fork (the honest headline).** The three independently-built bases — `conformance`, `architecture`
and `effects` — share **zero operations** pairwise. The two code-analysis ones don't even share the
*input*: `conformance` reads the AST (`pyast`), `architecture` reads file lists and imports (`ls`/`grep`).
So today the system is **M+N inside a family and M×N across families**: a shared **input** where it
applies (the one `pyast` parse for the effect goals) but **no shared funnel** — each base rewrites
`load → parse → resolve → write` for itself. That is the CYC failure mode *at the base boundary*, and it
is exactly the front the **shape surface / lens** idea (§14, Open 21) would share. The finding is a
*rate*: cheap within a base, forked across bases.

### The whole example corpus — reuse by copy or by reference

**The corpus (`examples/`).** 109 `.ttl` files, **177 operation instances**, only **155 distinct** (by
name + body): **18 duplicated operations** across **11 byte-identical copy groups**. The duplications are
the "shared vocabulary" — the layers `layers/requests` (4 copies: call-protocol, purchase, train-recipes,
two-jobs), `layers/core` (2: purchase, train-recipes), `travel-reasons` (3) and `hub` (2). The
**mechanism** for reuse — `lr:extends` — is used only **5 times** (the rubik chain, folder-scan, the
architect layers). So **cross-app reuse is by copy-paste, not by reference** — M×N, and it will drift:
one edit per copy.

> **2026-12-29 — the corpus moved.** Migrating `call-protocol` to action proposers
> ([`domino.md`](domino.md)) removed its three `lr:Operation`s (now `lr:ActionProposer`s) and its
> `layers/requests/requests.ttl` diverged (the driver was dropped), so the corpus is now **174
> instances / 152 distinct**. `dup_ops` (18) and the reference count (5) are unchanged — a driver is
> not an operation, so `requests.ttl` (shape + controller, no operation) leaving the byte-identical
> group does not move `dup_ops`.

### Intrinsic, or how we built it? (the question that decides the fix)

The copy is **not forced by the engine**. `add_layer` writes byte copies into `layers/<title>/` and
`reload_layers` reads only the local `layers/` (`package.py`, `project.py`) — but the *loader* happily
**shares*: point a project's `layers/requests` at another project's copy with a filesystem **link** and it
loads **identically** (same 23 operations, one physical file). So the duplication is **contingent**: it
comes from the *install step* and from authoring, not from the core. The fix is packaging — a **reference
or pin** of a shared pack — with no change to the engine. That is exactly the gap the handoff names
("*installing/disabling a layer is the real gap*"). The lens/waist step and the pack-reference step are
the same move: **stop copying the shared part.**

**The control.** A bespoke script per question is ~9 lines and **shares nothing** with the next one
(it re-parses and re-walks); our 8-op `effects` base serves 4 goals and a new goal adds 1 op. We are
not fewer lines on day one — we are **flatter** as goals grow, and the crossover is the number of
goals.

**Reading.** The objective is now a measured number, not a claim: **+1 operation** to extend a base,
**+8 / +6 / +27** to start one, **0** shared across the three bases, and **18 of 177** corpus
operations are duplications of a copied layer. Crucially the copy is **contingent** (a link loads
identically), so the fork is a *packaging* gap, not a wall in the core — the meter has located the cost,
and the next experiment is the move that removes it: **reference/pin the shared pack** (and share the
funnel across bases — the lens/waist step), then re-measure whether the copies and the base forks shrink.

## 16. The circles, the bootstrap, and the shortcuts (design discussion — not decided)

*A design conversation (2026-12-28), recorded, not settled. It implies two probes: `bench_bootstrap.py`
(the circles and axes from WordNet) and `bench_rule_shapes.py` (do the rules route, or jump?).*

**The picture — circles, waists, packs.** Knowledge is organized in **circles** (levels; inner =
general/shared, outer = concrete):

- a **circle** is a *level*;
- a **waist** is a *concept at a level* (a coordinate);
- a **pack** is a bundle of concepts + rules living *between* circles — its **signature** says which
  levels it **requires** (inner) and **provides** (outer). "A pack's sweet spot" = *which circle it sits
  in*.

**The rules.** Per circle we author rules that (a) work *within* it; (b) **lower** to an inner circle;
(c) **build upwards** by combining inner waists with outer ones (a join on ports, P6; a composite term,
P11). And **direction is not the discipline**: a lowering is **exact** when the quotient is determined
(a normalizer, never learned) and **judgemental** when coarse (a classification / an *arbitrary
preference* — a choice, so **learnable**). Agency is on the *lossy step*, in either direction (§1.18).

**Waists are structures, not numbers.** A waist is a little model — a **name**, the **values** it ranges
over (structured, not scalars), a **merge law** (last-wins, not a sum), an **algebra**, and a **refusal**
for the unrepresentable. The merge law keeps a merge determinate and the reachable set **finite** (§4).
So **embeddings/lexicons can only *propose*** an axis and placements; the waist is **authored as a
structure** (a lens is authored per pack; a general bidirectional transform cannot be inferred,
§1.18/Open 1).

**The bootstrap.** Seed the circles from outside — ConceptNet (`IsA`, `HasProperty`), WordNet (the is-a
pyramid, antonym axes, *senses* against polysemy), embeddings (graded placements). But the bootstrap is a
**proposer**, not an oracle: every imported circle must earn its place — **rent** (recurrence),
**transfer** (a second corpus), **no low fork** — or it is the CYC trap. And it hands you *hints*, not
structures: lifting a hint into a waist (values + merge law) is itself a judgement.

**Contextual lowering — and why *not* to classify it.** A lowering can be **contextual**: X (waist A)
with context Y (waist B) lowers to L in C, while X with Z (waist D) lowers to E in C. Unfactored this is
combinatorial (`A×B×D…`). The four *mechanisms* — **factor/join** (orthogonal), **dominance** (colliding),
**learn** (a judgement), **author-or-refuse** (exact + contextual + neither) — are real, but **we cannot
reliably classify a rule in advance**, and the world will not fit. So: **do not classify — observe.** The
categories become **lints suggested from traces** (recurrence, shared waists, measured interference), and
the engine stays uniform. **The framework is universal; the rules are specific** — a *library*, not a
contract (§14). The honest cost: if the rules don't factor, the win shrinks to the shared *input* + the
uniform *engine* — a thing to **measure**, not assume.

**Shortcuts vs shared paths.** An expert infers B from A directly (a **shortcut** — learned,
consolidated, specific), but the same result may be reachable by a **shared path** A → C → D → B through
inner waists. The shortcut is (often) a **cache** over the path: the *knowledge* is the path, the shortcut
an optimization. The engine already caches in-run (derived facts kept while their inputs hold, D33); a
learned shortcut is the **cross-run** cache. So: **author the paths; learn the shortcuts; verify** a
shortcut against the path (a disagreement means one is wrong — the most useful signal). An **exact**
shortcut may be learned *only if checked*; a **choiceful** one may be learned freely. "Move rules inward"
= *expand a shortcut into a path*; "not too inner" = stop where the path loses the specific meaning. And
— the correction — **a sweet spot can still carry contextual rules**: the radius fixes *where* a concept
sits, not that its rules are context-free.

**What it changes.** The map is a **computed layout** (by signature + measured reach), not a declared
taxonomy. And the number to watch is the **routing**: do the rules form a chain through a shared *middle*
(a **path**), or does each jump **direct** to an answer (a **shortcut**)? That is the probe below.

### Result (2026-12-28) — the bootstrap and the routing, run

**The bootstrap — `bench_bootstrap.py --check`** (green; needs `nltk` + the WordNet data):

- **The circles.** WordNet's is-a hierarchy — **82 115** noun concepts. Categories **peak at depth 7**
  (18 936), not at the root (1) or the leaves: that peak is the **basic level**, the sweet band depth
  **6–9**. **Reach** (subtree size) is *monotone* — the root reaches **74 373** (everything) — so reach
  alone picks the root and is useless. The **sweet spot is the category-density peak, not the deepest
  reach.**
- **The axes.** **1 834** adjective **antonym** pairs (`big`/`small`, `hot`/`cold`, `fast`/`slow`, …) —
  the waists, for free.
- **The gap.** WordNet gives **circles + axes**, but **not placements**: there is no edge from `truck` to
  `big`. A *noun* on a *quality* axis needs **embeddings/ConceptNet** — a second resource, and the honest
  limit of the bootstrap.

So the picture holds with one correction: **the sweet spot is where *categories* proliferate, not where
reach is highest** — and the two are *opposite* (reach peaks at the root, categories in the middle).

**The routing — `bench_rule_shapes.py --check`** (green): every goal's rules form a **chain** with a
populated **middle** — concepts *written by one rule and read by another* (conformance 8 intermediates,
depth 9; architecture 10, depth 8; effects 4, depth 2). So the rules we have are **paths, not shortcuts**
— a shortcut *could* be expanded into a path, and the chain depth is how far.

### The first domain pack — bugfixing (2026-12-28) — run

*`bench_bugfix.py --check`, green. The bootstrap (`bootstrap/circles.ttl`) is the base; a domain pack
hangs on it.*

Why **bugfixing** and not code smells: linters and tests **report** — they do not **localize against a
specification**, **choose a fix by meaning**, **apply it**, and **verify it**. That whole loop is the
pack. It adds **2** operations on the shared base (the effects model, 8 ops): `proposeFix` (a day-count)
and `proposeUnround` (a stray round) — each keyed on the **coordinate** (meaning), not the shape, so it
transfers. It hangs on seams of the bootstrap:

- *Computing / Data analysis and AI* — read the coordinate;
- *Design and technology / Approaches to design decisions, problem framing and impact* — localize
  (where, and the target from the spec);
- *Design and technology / Evaluative and critiquing processes* — verify.

The loop closes: localize → decide → apply → re-run the funnel → **conforms**. A capability for the
price of 2 ops on a shared base — the M+N shape, on a real goal, and one a reporting tool does not have.

