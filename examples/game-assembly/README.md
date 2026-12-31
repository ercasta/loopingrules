# game-assembly — the game domain's assembly pack

The **domain** half of the assembler (doc/notes/[assemble.md](../../doc/notes/assemble.md)): the
game's **description vocabulary**, the **fixed rule** its data drives, and the **landings**. The
assembler itself ([`assembly`](../assembly)) is generic and names no domain; a *domain* pack like this
one ships its own words, rule and landings, so the two compose and the assembler works with **any** thin
pack.

Install both packs under `layers/`, then an app ships only a *description* and `lr assemble` lands the
machine's **data**:

```bash
lr assemble my-app        # reads my-app/assemble.ttl, writes my-app/assembled.ttl
```

## What it provides

- the **description vocabulary** (`vocabulary.ttl`): the words `asm:board`, `asm:move`, `asm:cols`,
  `asm:rows`, `asm:length`, `asm:falls`, the shape `asm:GameDescription` a description conforms to,
  and the game's **voice** — the surfaces a prompt is lowered onto (`asm:says`);
- the **fixed rule** the data drives (`machine.ttl`): the `gm:playable` judge. It reads the value a
  landing writes (`asm:falls`), so **one** rule serves every "place" game — whether pieces fall is the
  description's value, not a second rule;
- the **landings** (`landings.ttl`): `when / then` rules that match a requirement and write **data** —
  **select** (`asm:landsPlaceOnEmpty`) and **bind** (`asm:landsPlace`). A landing writes a *value* and a
  marker, **never a rule**: so an assembled machine adds **no definition**, the model is unchanged, and
  assembly is a journaled *state* write.
- the coordinate the `game` pack requires and no pack can guess, **`gm:playable`** — this pack provides
  it (the fixed rule), so an app that installs it ships no hand-written judge.

**It is transparent to tools.** A landing is a `when / then` rule; the rule language has no arithmetic,
so a piece that must *compute* — enumerate cells, count — is a **tool**, and a **tool belongs to the
domain pack that owns it**. The board's `gen_board` ships in [`grid`](../grid), run out of band (an
export carries no code, D9). The assembler names no tool; the caller runs it.

## What it requires

The words its landed pieces read: `gd:Board`, `gd:Cell`, `gd:Line` (the `grid` pack), `gm:Game` (the
`game` pack), and the assembler's generic mechanism — `asm:says` (the voice), `asm:Example` (the check)
and `asm:Coordinate` (the debug) — from [`assembly`](../assembly).

## A description is not a machine

A description names the board and the move; **nothing runs from it**. Only after the landings fire does
the description become a machine. A landing that does not apply stays **silent**; the honest **ask** is
when **no** landing fires — the description left a requirement unstated — and then nothing is written.

```turtle
@prefix asm: <https://loopingrules.org/assembly#> .

asm:myGame a asm:GameDescription ; asm:board asm:geometry ; asm:move asm:place .
asm:geometry asm:cols 7 ; asm:rows 6 ; asm:length 4 .
asm:place a asm:Place ; asm:falls true .
```

`lr assemble` matches `asm:landsPlace` (the move is an `asm:Place` with a value), copies `asm:falls`
onto the board, and lands the `gm:playable` judge. Omit `asm:falls` and the landing stays silent: an
ask, not a guessed default.
