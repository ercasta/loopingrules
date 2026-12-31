# assembly — the assembler, as a pack

The **assembler** (doc/notes/[assemble.md](../../doc/notes/assemble.md)): it turns a **description** — a
machine's requirements, filled in — into a machine's **rules**. It is a *tool*, not an engine feature:
no new class, no load-time pass. An app **references** this pack and a **domain** pack (e.g.
[`game-assembly`](../game-assembly)) and ships only a description; `lr assemble` lands the rules.

```bash
lr assemble my-app        # reads my-app/assemble.ttl, writes my-app/assembled.ttl
```

## It is generic

This pack is the **mechanism**, and it names no domain — that is what lets it work with **any** thin
pack and lets packs compose **across** domains (the same boundary as `gen_board`: the generic *points*,
the domain *provides*). It ships:

- the **example check**: `asm:Example`, `asm:given`, `asm:expects` — a description carries **instances**,
  and the assembler runs the assembled machine on them and reports (a scratch copy, never the project);
- the **debug**: `asm:Coordinate`, `asm:Expectation`, `asm:missing`, `asm:unfilled`, `asm:reached` — a
  machine of judges that diagnoses, backwards, what a machine did on the sheet;
- the **voice mechanism**: `asm:says`, `asm:value`, `asm:word`, `asm:number` and the number words — how a
  *surface* is declared as **data**, so a prompt is lowered onto a description with no table in code;
- the **glue's edit alphabet**: `asm:swap` / `asm:collapse` / `asm:interpose` with `asm:cost` /
  `asm:fidelity` — the fixed primitives a **reading** is built from (a `vocab:refines` edge is a swap, an
  `lr:Translation` tagged `asm:edit` a collapse or an interpose), so the glue's cost is data, not code.

The **domain's** words (a board, a move, a falling value) and the **landings** live in the domain pack,
e.g. [`game-assembly`](../game-assembly). Install both under `layers/`.

**It is transparent to tools.** A landing is a `when / then` rule; the rule language has no arithmetic,
so a piece that must *compute* — enumerate cells, count — is a **tool**, and a **tool belongs to the
domain pack that owns it**. The board's `gen_board` ships in [`grid`](../grid), run out of band (an
export carries no code, D9). The assembler names no tool; the caller runs it.

## A description is not a machine

A description names the machine's requirements; **nothing runs from it**. Only after the landings fire
(in a domain pack such as `game-assembly`) does the description become a machine. A landing that does
not apply stays **silent**; the honest **ask** is when **no** landing fires — the description left a
requirement unstated — and then nothing is written.
