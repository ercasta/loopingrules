# Recipe: an authored sequence with ifs, as data — the interpreter is a machine

> **Design note** — **built (2026-12-31).** The `recipe` pack: `examples/recipe` (the vocabulary and the
> interpreter's six operations), `engine/benchmarks/bench_recipe.py --check`, and
> `engine/tests/test_recipe.py` (10). Reads with [`orchestration.md`](orchestration.md) (the frame), and
> [`patterns.md`](patterns.md) §4 (the recipe as a program) — this note is that design, rebuilt on the
> current engine.

*Added 2026-12-31. The question it answers: **if a skill or a prompt hands over the sequence of
operations, with some "ifs", can the engine run it?** The answer is yes, and the mechanism is not new —
it is the request/frame protocol ([`orchestration.md`](orchestration.md)) plus a small interpreter. What
changed is only that the interpreter is now a **machine**, on the current engine.*

## 1. The claim

Three things, nested, and only the middle one is new:

| thing | kind | assembled per use? |
|---|---|---|
| the **recipe language** — the vocabulary a program is written in | a **pack** (data) | no — generic, installed |
| the **interpreter** — the operations that read a program and advance it | a **machine** (a pack) | no — installed once; *assemblable* ([`assembly.md`](assembly.md) §8) |
| a **workflow** — a recipe + its role bindings + the skills it uses | an **assembly** (a description) | **yes** — this is what the assembler builds |

So the sequence is **data** (a recipe), the "ifs" are **data** (a role-bound condition), the control is the
engine's **tick**, and the interpreter is a **machine like any other** — not code in the loop.

## 2. The one law: the next step is chosen, not entailed

[`orchestration.md`](orchestration.md) §1: *"an orchestration is a computation whose next step is chosen
by the controllers, not entailed by a program."* So an authored sequence does not become a program
counter in Python; it becomes **state**: the current step is a **frame** — a request — and the
interpreter's operation fires only while that frame is open, then it advances. The program counter *is*
sheet state, so interruption falls out for free (`orchestration.md` §2).

Interpret, don't compile ([`patterns.md`](patterns.md) §4): the program counter is a request, an
instruction kind is an operation's **precondition**, and the pack's operations *are* the interpreter.

## 3. The vocabulary (`examples/recipe/vocabulary.ttl`)

- **`rc:Recipe`** — a named, domain-free chain of steps.
- **`rc:Step`** — one instruction: an **ask** (`rc:asks ?role`) or a **branch** (`rc:when ?role` with
  `rc:then` / `rc:else`). `rc:next` is the default successor.
- **`rc:Role`** — a name a recipe uses but does not mean. A use binds it by a triple *whose predicate is
  the role* (`?use rc:probe ex:Grade`) — [`patterns.md`](patterns.md) §4's "a role is bound by a triple
  whose predicate *is* the role".
- **`rc:Use`** — a recipe in a domain: `rc:recipe`, `rc:subject`, the cursor `rc:at`, and `rc:done`.
- places the interpreter writes: `rc:at` (the cursor), `rc:done`, and one `req:Request` per ask.

## 4. The interpreter (six operations)

The interpreter is deliberately tiny; everything domain-specific is a **role binding** or a **handler**.

0. **`rc:start`** — a use with a recipe and no cursor begins at the recipe's `rc:first` step.
1. **`rc:ask`** — the current step asks a role, and the use has no request for it yet:
   post `[] a req:Request ; req:wants <the bound interface> ; req:over ?subject ; req:caller ?use ;
   rc:step ?step ; lr:status lr:Pending`. One request per step, per use (gated on `FILTER NOT EXISTS
   { ?req rc:step ?step ; req:caller ?use }`).
2. **`rc:advance`** — the step's request is `lr:Done` and the step has a `rc:next`: move `rc:at`.
3. **`rc:branchThen`** — the current step is a branch: move `rc:at` to `rc:then` when the **subject has
   the predicate the role binds**.
4. **`rc:branchElse`** — the same, when the subject does **not** have the predicate (`FILTER NOT EXISTS`).
5. **`rc:finish`** — the step's request is `lr:Done` and the step has no `rc:next` and no `rc:when`:
   set `rc:done true`, drop the cursor.

**The order is found, not written.** `rc:ask` needs a request to be absent; a handler needs it `Pending`;
`req:close` (the shipped `requests` pack) needs an answer; `rc:advance` needs `lr:Done`. Each operation's
precondition gates it, so the tick sequences them — no schedule is authored.

## 5. The branch, and why an "if" must be a fact

A branch's condition is `rc:when ?role`, and the role binds to a **predicate**; the arm is chosen by
whether the subject *has* that predicate. That is deliberate:

> **An "if" in a workflow is a fact, never free text.**

- *"if the customer is a VIP"* — a fact; the branch reads it directly.
- *"if the email sounds angry"* — **not** a rule condition: a **tool** (an LLM classifier) writes
  `?email tone angry`, and the branch hangs on that fact.

So the LLM's role in a workflow is exactly **to turn a fuzzy condition into a fact**; the sequence and
the branches stay deterministic rules — journaled (D52), replayable, auditable. The non-determinism is
**confined to the tools**, which is what makes the whole thing checkable.

## 6. The bar (falsifiers)

- **The interpreter is not data.** The advance is code, not an operation — a new step kind would force an
  engine edit.
- **The order is not found.** The steps fire out of order, or a step is skipped/retried with no request.
- **The branch lies.** It takes the wrong arm for a fact the subject has (or lacks).
- **The role binding is not the seam.** The *same* recipe cannot run a second use by rebinding roles, or
  a role is hard-coded to a domain name.
- **An answer is a value only.** A handler cannot leave a **fact** on the subject for a later branch to
  read (the "answer may be a recipe / a fact" recursion, deferred below).

## 7. What is deferred

- **`repeat` / `until`** — a loop waits on the loop-breaker ([`orchestration.md`](orchestration.md) §5);
  a back-edge that does not converge otherwise spins the autopilot.
- **Subgoal** (`cr:Call`): a step that invokes another recipe as a child run. The frame chain permits it
  (the retired probe built it); v1 stops at sequence + branch.
- **Lints** (an unbound role, an instruction with no kind, a branch with no arm) and **"the answer may be
  a recipe"** ([`patterns.md`](patterns.md) §4).
- **Driver fairness** — which pending frame is served ([`orchestration.md`](orchestration.md) §9, Phase 2).

## 8. The assembler, not code

A role binding is a **cost-0 reading** — `assemble.glue`'s own degenerate case — so the assembler's
`glue` / `adapt` / `configure` / `check` apply to a workflow exactly as to any other description: it binds
the roles (the cost-0 glue), lands the skills, and checks the description's **examples**. And because the
interpreter's operations are ordinary rules, the interpreter itself is a machine the assembler *could*
build ([`assembly.md`](assembly.md) §8: *"a machine can assemble machines"*). So the sequence is authored
once as a recipe, and a **workflow is an assembly**.
