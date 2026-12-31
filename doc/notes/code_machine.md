# The code machine: Python as a value pipeline, and assembling it

> **Design note** — a plan for the next session, not a decision. Raised 2026-12-31, out of "the tower".
> The questions are the user's; the answers are a first pass, grounded in what exists.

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
produces values, `math:Cond` is a branch, `math:Sum` a bounded fold, `py:calls` a link to a sub-machine
(a helper, inlined into the same scope). That is a value pipeline.

**The honest caveat is the boundary.** A *program* is not a pipeline: mutation in a loop, recursion,
objects, exceptions, I/O, side effects are **not** the composable fragment. `pyast` already emits
`py:Unsupported` for them (`if`/loops beyond a simple fold, comprehensions), and the honest answer is
*"can't check this yet"*, never a wrong one. So the claim is not "Python is a machine"; it is **"the
value-computing core of a function is a machine, and the rest is refused — or delegated to a tool"**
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

## The pieces that exist, and the gaps

| piece | state |
|---|---|
| `pyast` (code → `py:` + `math:` machine, statements + expressions + calls) | **built** |
| `sympy_eq` (compare two `math:` expressions) | **built** |
| the effects funnel (`effx:` dimensions over a real `loans.py`, `bench_frame_growth`) | **built** (probes) |
| the rule language (`when / then` judge **and** move), the tools seam (`lr:Tool ; lr:pure`), the assembler (landings, glue, adapt, configure, examples) | **built** |
| the `math` pack (the value vocabulary + a pure evaluator tool) | **built** (`examples/math`) |
| `pyfacts` (module-level declarations: classes, functions, imports, calls) | **not built** (a tool the architecture waist needs) |
| a **`py` pack** (the code-machine vocabulary + `pyast` as a pure tool, signature) | **not built** |
| the **printer** (a `math:`+`py:` machine → a Python function) | **not built** (the round-trip's missing half) |
| the **contextual landing** (a pack maps *its* material onto the `math:` coordinate) | **design only** |

## The investigation (next session) — a small ladder, each rung a falsifier

1. **The `py` pack.** Declare the code-machine vocabulary as a pack; declare `pyast` (and a small
   `pyfacts`) as `lr:Tool ; lr:pure true`, reusing the `math` pack's pattern. *Falsifier:* the code
   machine does not load/run as data.
2. **A code machine, assembled.** Lower a real function (an accrual `loans.py`, `bench_frame_growth`'s
   code) into a machine, and **check it on examples**: values in → the expected value out
   (`asm:Example`). *Falsifier:* a lie survives the example (a connection that connects but is wrong).
3. **The printer (the round-trip).** Print the machine back to a Python function; check the printed
   function equals the original *through the funnel* (`sympy_eq` / the examples), not byte for byte.
   *Falsifier:* the round-trip is not a normal form (two machines with the same meaning print
   differently *and* differ when run).
4. **Contextual assembly, M+N.** Assemble **one** accrual machine from **two descriptions** — a board
   game's scoring rule and a Python function — each with its own **landing**, and reuse the `math`
   machine **unchanged**. Add a third. *Falsifier:* a domain forks the machine (→ M×N).
5. **Compose with architecture.** A second goal over the same `py:` facts (a depends-on graph) reuses
   the load stage unchanged. *Falsifier:* the architecture waist forks the code funnel.

The line to hold, throughout: **the value is the shared machine; the control and the semantics are the
domain's; the landing is the pack's; and the assembler is generic because it is not omniscient.**
