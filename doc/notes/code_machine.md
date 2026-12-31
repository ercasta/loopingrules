# The code machine: Python as a value pipeline, and assembling it

> **Design note** — a plan, not a decision. Raised 2026-12-31, out of "the tower". **Built
> (2026-12-31): rungs 1–2** — the `py` pack (`examples/py`: the code vocabulary, `pyast` and
> `sympy_eq` as **pure tools**) and a code machine that **lowers, computes, and catches a lie**:
> values in → value out through the **unchanged** `math` machine, and a wrong function fails its
> example (`engine/benchmarks/bench_py_pack.py --check`, green; `engine/tests/test_py_pack.py`).
> **And a loop is not a refusal:** a loop the lowering can express is a **`math:Fold`** with an
> algebra (`add` / `mul` / `max` / `min`) — one idiom, several algebras — evaluated numerically or
> compared symbolically (`examples/math` vocabulary + `math_eval` + `pyast`; `test_math_pack.py`).
> **And the M+N test** (`engine/benchmarks/bench_code_mn.py --check`, green): **one** `math` machine,
> domain-free and unchanged; a **Python** function and a **board game** each contribute **one thin
> landing** and compute the **same accrual rule** on the same coordinate — and a **baked** landing
> (a result written as data) is shown to fail the second input ("land a formula, not a number"). The
> **printer** (rung 3, `bench_printer.py --check`) is **built**: a machine prints back to a Python
> function that **runs** the same (equivalent, never the same bytes) and is a **normal form**
> (print∘lower is a fixed point); a change survives the round-trip — the printer neither invents nor
> launders meaning. **Next:** composing with architecture (rung 5), then **agency** (the mid-run
> activation).

*The questions: (1) is a piece of Python a **value-producing machine**, whose statements are steps in a
data/control-flow pipeline? (2) can the assembler's **symbolic execution** and **example checking**
build it? (3) can an **assembler generate** that machine, and mechanically turn it back into code?
(4) does it **compose** with packs like `math` and software architecture? (5) can we assemble **one
accrual rule in a board game and in Python** without M×N — with **contextual assembling** and packs
that provide their own **assembling support**, so the assembler need not be omniscient?*

Read it with [`code_manipulation.md`](code_manipulation.md) (the funnel, `pyast`, `sympy_eq`, the
accrual example), [`waists.md`](waists.md) §3–§4 (a facet is a port; a shape is an arrangement) and
§14–§16 (a pack's signature; contextual lowering), [`assembly.md`](assembly.md) §2/§5/§7/§8 (the three
faces; the machinery; composition; the composition as a machine), [`assemble.md`](assemble.md) (the
landings, the three grades, the examples, the glue), [`rule_triples.md`](rule_triples.md) (a rule is
`when / then` code), [`effects_scaling.md`](effects_scaling.md) (the flow), and
[`algorithm_tools.md`](algorithm_tools.md) (a tool).

## 1. A function is a value-producing machine — to the extent it *lowers*

**Yes, and it is already the shape.** `pyast` lowers a function to a machine: statements as steps
(`py:Assign`, `py:Return`, `py:Call`, ordered by `py:index`) and **values** as `math:` expressions
(`math:op` / `math:left` / `math:right` / `math:const`), with `py:Name` / `py:Attribute` as leaves. The
name-resolution step ("symbolic execution", `code_manipulation.md` step 2) points each `py:Name` at the
last `Assign` before it — a **def-use DAG**, the data flow. So a statement *is* a step that consumes and
produces values, `math:Cond` is a branch, `math:Fold` a bounded fold, `py:calls` a link to a sub-machine
(a helper, inlined into the same scope). That is a value pipeline.

**The honest caveat is the boundary — and a loop is *not* the boundary.** A *program* is not a
pipeline: mutation, recursion, objects, exceptions, I/O, side effects are **not** the composable
fragment. But "it is a loop" does not put a construct outside the fragment: a loop is **analysable
exactly to the extent it lowers to an idiom with an algebra**. A bounded fold over `range` becomes one
`math:Fold` whose `math:op` is `add` / `mul` / `max` / `min` — a sum, a product, a largest, a smallest
— so the evaluator computes it on values and `sympy_eq` compares it symbolically; the loop variable is
a named leaf (`math:Var`). What has **no idiom yet** — a mutation, a data-dependent trip count, a
recurrence — stays a `py:Unsupported` node with its kind, and there the honest answer is *"can't check
this yet"*, never a wrong one. So the claim is not "Python is a machine"; it is **"the value-computing
core of a function is a machine, and what has no idiom is refused — or delegated to a tool"**
(`code_manipulation.md` §"A funnel may say doesn't fit"; `assembly.md` §5, the tool is the Turing seam).

## 2. The assembler's symbolic execution and example check are the tool

**Yes — and it is a reuse, not a new capability.** The two halves the question names are already the
assembler's:

- **symbolic execution** = the funnel's *resolve names* / *inline helpers* (`code_manipulation.md` steps
  2–3): the straight-line symbolic execution that turns the code into a def-use DAG and pulls a helper
  in. This is what *builds* the machine from the code.
- **example checking** = the assembler's **`asm:Example`** (`given` facts, `expects` after the machine
  runs to rest; `assemble.check_examples`). This is the **meaning** half: an instance is where a
  connection that merely *connects* — but lies — becomes visible. For code, an example is *input values
  → an expected value*, and the machine is run on it. It is the **objective** a variation search scores
  against (`assemble.md` §3.5, §6).

And the **glue** (`assemble.md` §3.3, the edit alphabet) is the code↔spec adaptation: the code's leaves
(`py:Name`/`py:Attribute`) and the spec's leaves (`math:var`) are two *shapes*, and the mapping step
(`chk:maps`) is a **reading** — found by the bounded closure, confirmed on a sample. So the assembler
does not need a new "code" mode: it needs the code *lowered* (a tool) and the mapping *declared as a
reading* (data).

## 3. Generate the machine, and print it back

- **Forward (code → machine): `pyast` (built).** A pack declares it `lr:Tool ; lr:pure true` (a parser
  reads only its file), so a search may run it — exactly the `math` pack's pattern.
- **Backward (machine → code): partial, and the missing piece.** Today the way back is a **change
  request**: `py:ReplaceConstant`, `py:UnwrapCall` (`code_manipulation.md` step 8; `waists.md` §14) name
  a *node* and a *line* (provenance), and a tool (libcst/rope) applies it behind approval. What is
  missing is a **printer**: a tool that renders a whole `math:`+`py:` machine back to a function — the
  exact inverse of `pyast`.
- **The round-trip is the falsifier, and it is lossy.** Code → machine → code returns a *normal form*,
  not the same bytes (the waist drops float vs `Decimal`, formatting, comments). So the check is
  `sympy_eq` / the examples on the *printed* code, and the honest claim is "an equivalent function",
  never "the same file". And *generation* is the reverse use: an **accrual spec → a `math:` expression →
  a printed Python function** — the assembler as a code *generator*, not only a checker.

## 4. It composes with `math`, architecture, …

**Yes, by place-sharing on the `py:` / `math:` coordinates** (`assembly.md` §7: composition is the
shared predicate; composition is *place-sharing*, §5):

- a **`py` pack** owns the code-machine vocabulary (statements, `py:Name`, `py:Call`, `py:inFile`,
  `py:calls`) and the **`pyast` tool** — the code floor;
- the **`math` pack** owns the value vocabulary — the *same* `math:` expressions the code lowers to, and
  the evaluator (built, `examples/math`);
- an **architecture** pack reads a *different waist* over the same `py:` facts (modules, imports, calls —
  a depends-on graph); the conformance goal reads the `math:` expressions; concept-tracing follows the
  mappings through calls (`code_manipulation.md` §"the hourglass recurs"). Each is a goal with its own
  waist, and they share the lower elements (`py:` declarations, `math:` expressions).

**The caveat the notes already carry:** the waist *loses* what a goal doesn't need — so a second goal
over the same code must reuse the stages **unchanged** or fork them (`code_manipulation.md` §"waists are
found, not designed"). A shared element must mean the same in every goal that uses it (`math:div` is
exact everywhere; a float-sensitive goal uses `py:floatDiv`, not a reinterpretation).

## 5. One accrual rule, a board game and Python, no M×N — contextual assembly, pack landings

**The shared coordinate is the `math:` expression.** An accrual is `principal · rate · days / basis`
wherever it appears; a board game that scores a move by "rate × days" lowers onto the **same** `math:`
machine; a Python `accrued_interest` lowers onto it too. So there is **one** math machine and each
domain contributes a **thin landing**, not a machine:

- a pack has **three faces** (`assembly.md` §2): the *machine* (run it), the *assembler* (build one from
  a description), and the *assembly language* (the shapes + how a requirement lands into a piece);
- **the landings are the pack's "assembling support"** (`assemble.md`: `lr assemble` reads landings from
  the project **and its installed packs**). So the generic assembler runs landings and checks examples
  — it is **not omniscient**, because each pack supplies the landing that turns *its* material into a
  `math:` machine. That is the M+N shape, one level up.

**Contextual assembling** is the landing **selected by the context** (the description's terms, the
pack's material), and where the shapes differ, the **glue** finds a reading (`assemble.md` §3.3). The
risk is the one `waists.md` §16 names: unfactored, contextual lowering is `A×B×D…`. The discipline is
**factor/join where orthogonal, else author the landing or refuse** — never a global table, and never a
silent pick (`grounding.md`: *extract, don't invent; ask, don't guess*).

**The falsifier.** Add a *third* domain (say a spreadsheet cell, or a second code function) and count:
if the `math` machine is reused **unchanged** and each domain adds a **landing** (a `when / then` rule
or a tool), the claim holds (**M+N**); if a domain must **fork** the machine or the math pack, it is
**M×N** and the coordinate was wrong. **And two honest divergences** the test must respect: the *value
semantics* differ across domains (money is `Decimal`, parsing float, rounding once — `waists.md` §13:
*declare or refuse*), and the *control flow* differs (when the accrual is recomputed) — the control is
the **domain's** machine, the value is the shared one.

**Built (2026-12-31) — measured, and reframed.** `bench_coordinate.py --check` measures the crack: the
two machines we ship read **one** element two ways — `math_eval` (which *runs*) computes `math:add` /
`math:eq` as **float**, `sympy_eq` (which *proves*) as **exact** — so `0.1 + 0.2 = 0.3` is **false** to
one and **true** to the other. Two things follow, and they are different:

- **The general case is *pluralism*, and it is normal.** Meaning is *relational* — a shape means
  something *for a machine* — not intrinsic; the substrate is uniform **and open** for exactly that
  reason. So different machines giving one shape different meanings is the world, not a defect. A
  domain that needs another semantics uses **another element** (`py:floatDiv`), or **declares a
  reading** where two meanings must meet.
- **The specific case is a *conflict*: a tool misalignment, MARKED for fixing.** Two machines claim the
  **same place** with **contradictory behaviour** — `math:div` cannot be float to one and exact to the
  other. That is not pluralism; it is one machine-role asserting two incompatible implementations, and
  it is a defect (a lint candidate: *two machines, one place, contradictory behaviour*), not a semantics
  to canonicalise.

And "must mean the same everywhere" is a claim we **test on instances** (`asm:Example`; the glue's
sample; `bench_printer`'s "runs the same"), not a shared identity we impose: the coordinate is a
**meeting place**, not a shared semantics — composition is agreement on *where*, plus a declared reading
and a sample that shows the meanings agree *for the purpose*. `test_coordinate.py` pins the measurement.

**The engine provides no meaning (position, 2026-12-31).** The only semantic-free guarantees are
composition (place-sharing) and **determinism** — *"the same machine processing a datum does so
consistently"* (the journal, replay, the observer rule). Different machines never agree on meaning, and
that is the world, not a defect: composition is **syntactic** (a shared *place*), and end-to-end
consistency is achieved by **reusing the same machine at every step** — by identity, not by
unification. So there is no engine feature for "meaning": no *declare-or-refuse*, no *reading between
meanings* as a guarantee. The **sample/example** stays as a mechanism a *user* runs on *their*
instances, never an engine verdict; the **interface** (what a machine reads and writes) stays as an
**aid** to a composer choosing a chain. The concrete residue is a **lint candidate** — *a chain must not
swap a machine mid-datum* — which is exactly what our own `bench_printer` does (it proves with
`sympy_eq` and runs with `math_eval`).

## The pieces that exist, and the gaps

| piece | state |
|---|---|
| `pyast` (code → `py:` + `math:` machine, statements + expressions + calls **+ a loop as a fold**) | **built** |
| `sympy_eq` (compare two formulas, `Sum` / `Product` folds included) | **built** |
| the `math` pack (the value vocabulary — expression, `math:Cond` branch, `math:Fold` idiom — + a pure evaluator) | **built** (`examples/math`) |
| the rule language (`when / then` judge **and** move), the tools seam (`lr:Tool ; lr:pure`), the assembler (landings, glue, adapt, configure, examples) | **built** |
| a **`py` pack** (the code vocabulary + `pyast` / `sympy_eq` as pure tools, signature) | **built** (`examples/py`) |
| a **code machine that computes** — values in → value out through the `math` machine, a lie caught | **built** (`bench_py_pack.py --check`; the resolve/render stage is the probe's, not yet data) |
| the effects funnel (`effx:` over a real `loans.py`, the accrual conformance check) | **retired** with the old path (`d8ea0ea`); the two tools `pyast` / `sympy_eq` survive, and this pack is their home |
| `pyfacts` (module-level declarations: classes, functions, imports, calls) | **not built** (a tool the architecture goal needs) |
| the **printer** (a `math:`+`py:` machine → a Python function) | **built** (`tools/pycode.py`; `py:print`; `bench_printer.py` — a **normal form**, checked by meaning) |
| the **contextual landing** (a pack maps *its* material onto the `math:` coordinate) | **built** (probe: `bench_code_mn.py` — a Python function and a board game, **one landing each**, `math` unchanged) |

**Debt (raised 2026-12-31): the fold is reasoning hidden in a tool.** Two things are baked into code —
the **choice** (`pyast` decides in Python which loop is a fold and which is `py:Unsupported`, so the
idiom repertoire is code) and the **law** (a fold is only correct because its `math:op` is associative
with an identity — `add`→0, `mul`→1 — and that is declared nowhere; `math_eval` / `sympy_eq` simply
trust the tool, so a non-associative operator would give a *wrong* answer, not the honest ask). The
spiritful form is the inverse of both: the loop is **data** — a declared combinator carrying its law —
and the **iteration is the engine's own loop** (a sub-machine of `when / then` rules that fire to rest,
which *is* the tick's fixpoint), so the fold is **analysable** (a judge over the loop variable, a
bounded net) and a second idiom is a line, not a tool. We live with the tool-bound fold for now: it does
not interfere with the assembly thesis (rungs 3–5), and it is the first thing to lift out when a second
idiom appears.

## The investigation — a small ladder, each rung a falsifier

1. **The `py` pack. Done.** The code-machine vocabulary as a pack, with `pyast` / `sympy_eq` as
   `lr:Tool ; lr:pure true`, the `math` pack's pattern. *Falsifier met:* the pack loads and its tools
   run speculatively (`test_py_pack.py`) — and `pyast` now lowers a **loop** to a `math:Fold` (one
   idiom, several algebras) instead of refusing it.
2. **A code machine that computes. Done.** A real function lowers to a machine, and the machine
   **computes**: bind the leaves, resolve the names, and the **unchanged `math` machine** returns the
   value — values in → value out. *Falsifier met:* a **lie is caught** — a `/365` function fails an
   example that expects `/360` (`bench_py_pack.py --check`, Part 4). The **resolve + render** stage is
   the probe's Python for now (the printer's expression half); making it data is rung 3's first half.
3. **The printer (the round-trip). Done.** `pycode` prints the machine back to a Python function; the
   printed function **runs** to the same value and `sympy_eq` agrees, and `print(lower(printed))` is a
   **fixed point** (`bench_printer.py --check`). *Falsifier met:* the printed code is **not** the same
   bytes (a normal form), but two machines with the same meaning **run the same**; a **change survives**
   the round-trip — the printer neither invents nor launders meaning.
4. **Contextual assembly, M+N. Done (two domains).** One accrual machine from **two** descriptions —
   a board game's scoring rule and a Python function — each with its **own landing**, the `math`
   machine reused **unchanged**. *Falsifier met:* the `math` pack is domain-free and untouched, each
   domain is **one** landing, and the two compute the **same rule** (values in → value out). A third
   domain is one more landing (`bench_code_mn.py --check`). The **baked** control (a landing that
   writes the result, not the formula) fails the second input — the antipattern is caught.
5. **Compose with architecture.** A second goal over the same `py:` facts (a depends-on graph) reuses
   the load stage unchanged. *Falsifier:* the architecture goal forks the code funnel.

The line to hold, throughout: **the value is the shared machine; the control and the semantics are the
domain's; the landing is the pack's; and the assembler is generic because it is not omniscient.**
