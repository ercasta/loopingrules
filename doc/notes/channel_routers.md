# Channel routers: machines, channels, and the shapes that flow

> **Tentative design note — for discussion, not a decision.** Nothing here is built, and it may change or
> be dropped. It states the architecture as it was put to me (2027-01-01) and what it would take to make
> it run; the **open questions at the end are the discussion**. Read with [`nl_machines.md`](nl_machines.md)
> (the fuller design: statements, the compiled map, the controlled form, the floor — its §2a already
> sketches this picture), with D25 (the channels, built) and with [`assemble.md`](assemble.md) §8 (the
> mid-run build) and [`circuit.md`](circuit.md) (the components).

## 1. The claim

- **the system is a set of machines that communicate over channels, and what flows in a channel is a
  shape**;
- **at the receiving end of every channel there is a router.** It processes the shape and does one of two
  things: it **delivers** the shape to the machine at that channel, or it **interprets** it to **spawn a
  new machine**;
- **a spawned machine is usually spawned at that channel**, so the channel becomes its **input** — though
  not always: some machines need **several inputs**, and then the spawn binds more than one channel;
- **the descriptions of the machines to build are in packs.**

## 2. What it maps to in what exists

| the picture | today |
|---|---|
| a **shape** | a **message** (D25): its own new nodes — a *request*, never a fact. Its human face is `lr:text`; a sentence becomes one through the existing bridge (sentence → shape → triples, D23) |
| a **channel** | `lr:channel` with a port term. D25 built **two** — `lr:in` (the outside speaks) and `lr:out` (the model answers) — a message is a resource on a channel, and `channels.py` reads them |
| the **receiving router** | **new.** Routing today is one global function (`router.py`: vocabulary-first — a small fixed routing vocabulary decides the verb, a context's surface vocabulary decides the context, a shared word asks). The architecture wants it **per channel**, and as a **component** |
| **deliver** | **built** in substance: the model's operations and judges consume `lr:in` messages and insert `lr:out` messages (D25, `channels.py`) |
| **interpret to spawn** | **half.** The assembler is a **tool** (`assemble.py` → `lr assemble` → `assembled.ttl`), and the *mid-run* activation is built as a shape (`assemble.md` §8: a judge diagnoses, an override move fires, a **journalled state write** commits; data-only, so no model edit and no version change). Missing: a **machine description** rich enough to instantiate, and the **wiring** |
| **descriptions in packs** | **half.** The `asm:` vocabulary carries a description (examples, coordinates, the voice `says`) and the **landings** are the pack's (`assemble.py`, `examples/game-assembly`). A *machine* description — its components **and its channels** — is more than that today |

## 3. What it changes

1. **the ladder collapses to deliver | spawn | ask.** The shape arrives at the channel it belongs to, so
   the receiving router is a two-way switch. "Which machine is this for?" is a **sending** decision (which
   channel to put the shape on) — the half `router.py` already does — and the ask is when a channel can
   neither deliver nor spawn. **One rule for both levels**: post a shape to the channel whose **vocabulary**
   matches it (a person's sentence is simply the case where the *boundary* does that).
2. **the destination is the channel** — so a channel is not only a wire but a *place*: the machine at it
   *is* the machine the shape is for.
3. **"several inputs" is the ask.** The other inputs are obtained by **posting a request on the missing
   channel** (a post may only add, so it asks and never edits), answered by whatever machine sits there,
   with `lr:replyTo` linking the answer to the request. The spawn's wiring and the ask protocol are the
   **same mechanism** (the ask waist, `ask.md`; the recipe's `rc:asks` at step level).
4. **a spawn is an effect, not a decision** — a journalled state write (the mid-run activation) — and
   **only the engine builds**: D25's posting rules mean a message can ask for a build but never perform one.
5. **the floor still bounds it.** A shape whose vocabulary is all **floor** is **computed** (a leaf:
   derived, or a call) and *nothing is spawned*; a shape carrying a higher pack's term **spawns**; each
   step's vocabulary is **strictly lower**, so the recursion terminates and a description that does not
   descend can be refused at load (`nl_machines.md` §5a/§4a).

## 4. What is missing (to make it run)

1. **a description as a machine** — its components **and** its channels and arity, not only its
   requirements;
2. **the receiving router as a component** — deliver or spawn, decided by the **compiled map** that pairs a
   shape's vocabulary with the descriptions (`nl_machines.md` §4: the offline compile, D60's pattern);
3. **the spawn's wiring** — bind the spawning channel, and **ask** on the others;
4. **`lr:channel` generalised** beyond D25's closed `in` / `out` pair to a **channel per port term**, with
   `in` / `out` kept as the **edge**;
5. and the two from the fuller design: the **map** (with its weights) and the **floor's corpus in words**.

## 5. Open questions — the discussion

1. **Is the router a component *kind*** (like a judge, a move, a call — one driver per place), or a
   *property of a channel* (a channel declares its router)? My preference: a kind, because then a router is
   switchable (`lr:enabled`), assemble-able, and traceable like everything else.
2. **How much does a description say?** Its components (by reference into the packs), its channels (by
   *term*), its arity, and its configuration values — or a thinner sketch plus the landings' work? The
   fuller design says a landing writes **data**, never a component: does that survive when the description
   must also say the **channels**?
3. **Who does the sending routing?** The producer (a machine posts to a named channel), the boundary (a
   person's sentence), or a router at each *outlet* (the mirror of the receiving router)? My preference:
   one rule — post to the channel whose vocabulary matches — so no `forward` outcome is needed.
4. **When a machine's input is missing**, is it simply **not enabled** (it does not fire), or does it post
   its request and wait (a **call**-like synchronization point)? My preference: the request is posted when
   the spawn happens, so the input is on its way and the machine is enabled when its channels carry shapes
   — no blocking, no new state.
5. **Does a shape ever need to *move*** to another channel (a `forward` outcome)? If the sending rule is
   right, no — and that keeps the receiving router a two-way switch. Worth deciding explicitly.
6. **The spawn's authority**: confirmed that the **engine** builds (journalled, undoable) while the
   *poster* only asks (D25)? And does a spawn that would write **code** still need the user's approval
   (D59 / D37)?

## 6. What would test it (the smallest probe)

Three tiny machines, on the existing engine, triples as data: **M1** holds a channel; a shape arrives that
M1 cannot take, so its **router spawns M2 at that channel**; **M2 needs a second input**, so it **posts a
request** on the other channel, **M3** answers (`lr:replyTo` ties them), and M2 then **delivers**; plus the
**floor** case (a shape computed, nothing spawned) and the **swapped pack** case (the same shape, another
pack's description, M1 untouched). That is this architecture made checkable in one probe — and it is where
I would start, once the questions above are settled.

## 7. Status

**Tentative — for discussion.** Not a decision, nothing built. The fuller design is
[`nl_machines.md`](nl_machines.md) (statements, the compiled map, the controlled form, the call, the floor);
D25 built the channels; [`assemble.md`](assemble.md) and [`circuit.md`](circuit.md) hold the surrounding
decisions.
