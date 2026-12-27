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
