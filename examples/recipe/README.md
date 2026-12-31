# recipe — an authored sequence with ifs, as data

A core **library pack**: the vocabulary of a **recipe** — an authored sequence of operations, with
"ifs" — plus the **interpreter** that runs it. It is the machine behind *"a skill or a prompt hands over
the sequence, and the engine runs it"* ([`recipe.md`](../../doc/notes/recipe.md)). The interpreter is a
**machine** — ordinary operations over the current step, no code in the loop — so a **workflow** is an
**assembly**: a recipe + its role bindings + the skills it calls.

## What it provides

- the words of a recipe — **`rc:Recipe`**, **`rc:Step`**, **`rc:Role`**, **`rc:Use`**, and the step words
  **`rc:first`** / **`rc:next`** (sequence), **`rc:asks`** (an ask), **`rc:when`** / **`rc:then`** /
  **`rc:else`** (a branch), the cursor **`rc:at`** and **`rc:done`**;
- the **interpreter** — six operations (`rc:start` / `rc:ask` / `rc:advance` / `rc:branchThen` /
  `rc:branchElse` / `rc:finish`): start a use, post one **request** per ask step, advance when it is
  answered, branch on a **fact**, finish. It names no domain.

## A recipe, as data

```turtle
rc:grade a rc:Recipe ; rc:first rc:g1 .
rc:g1 a rc:Step ; rc:asks rc:probe ; rc:next rc:g2 .
rc:g2 a rc:Step ; rc:when rc:flag ; rc:then rc:g3 ; rc:else rc:g4 .   # the if
rc:g3 a rc:Step ; rc:asks rc:onThen .
rc:g4 a rc:Step ; rc:asks rc:onElse .
```

A **use** binds the roles and gives a subject; the engine runs it, one step per tick:

```turtle
ex:u1 a rc:Use ; rc:recipe rc:grade ; rc:subject ex:job ;
  rc:probe ex:Grade ; rc:flag ex:isBig ; rc:onThen ex:Yes ; rc:onElse ex:No .
```

## The boundary: a machine for the control, a tool for the fuzzy "if"

The sequence and the branches are **deterministic rules**: the interpreter posts a request, a domain
handler answers, the cursor advances. An "if" is a **fact** — *"is the amount over 5?"* is
`?subject ex:amount ?n . FILTER(?n > 5)` in a handler, which writes `ex:isBig`. A **fuzzy** condition
(*"does the email sound angry?"*) is **not** a rule: a **tool** (an LLM classifier) turns it into a fact,
and the branch hangs on the fact. So the non-determinism is confined to the tools, and the workflow stays
auditable and replayable.

## Why the roles are the seam

The recipe names **roles** (`rc:probe`, `rc:flag`), never a domain's words. The **use** binds them — by a
triple *whose predicate is the role* ([`patterns.md`](../../doc/notes/patterns.md) §4). So the **same**
recipe, bound differently, is a **different workflow**: bind `rc:flag ex:isBig` and it takes the "then"
arm; bind `rc:flag ex:isSmall` and it takes the "else". That is M+N: the skills are authored once, the
workflow is a *binding* — and a role binding is a **cost-0 reading**
([`assemble.md`](../../doc/notes/assemble.md) §3.3), so the **assembler** binds it.

## What is deferred

`repeat` / `until` (a loop waits on the loop-breaker, [`orchestration.md`](../../doc/notes/orchestration.md)
§5); a **subgoal** (a step that calls another recipe as a child run); the lints; and driver fairness.
