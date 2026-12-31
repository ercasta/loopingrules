# Machines building machines — a checkpoint

*Written 2026-12-31 (Antonio), audited against the built system the same day: each claim below is marked
**Built** (it is in the code), **Half** (one side built, the other still a slice), **Planned** (design
only, nothing in the system yet), or **Claim** (a design position, not a testable property). Evidence
names the module, pack or probe. The audit changed one wording (bullet 8) and flagged one name collision
(bullet 3, now resolved).*

Let's recap, also to check what's true and what's not in the system.

1. **"The system is an engine / substrate that allows declaring "machines", via native substrate
   operations, or external tools."**
   → **Built.** The substrate is triples + the one tick (derive → compete → check → apply). A machine is
   declared as model data: `lr:Judge`, `lr:ActionProposer`, `lr:Operation`
   ([`domino.md`](domino.md)), or a `rl:Rule` `when / then` pair ([`rule_triples.md`](rule_triples.md)) —
   the *native* operations. The *external* form is a **tool** (D59): `lr:algorithm "file.py#name"`
   ([`judges.py`](../../engine/loopingrules/judges.py), [`algorithm_tools.md`](algorithm_tools.md)) or an
   `lr:ShellCall`. So "native operations **or** external tools" is exactly the two shapes built.

2. **"The "machines" are declared in packs."**
   → **Built, as a convention.** There is **no class for "machine"** — it is a name we lay over a pack's
   parts, and nothing dispatches on it ([`assemble.md`](assemble.md) §9). A pack is `lr:Package`
   ([`package.py`](../../engine/loopingrules/package.py)); a machine *is* its judges + proposers +
   operations + rules.

3. **"There will be a set of "core packs", shipped together with the engine."**
   → **Planned — and the name is settled.** Nothing is "shipped with the engine" today: the **library
   packs** (`lr:library true`) live under `examples/` (`turn`, `grid`, `game`, `requests`, `boolean`,
   `assembly`, `game-assembly`) and are *copied* into an app, not distributed with the engine. The word
   **bootstrap** had three senses; each now has its own name — **`bootstrap/`** is the **theme base** (the
   `boot:Node` circles: a one-time offline bridge, nothing at run time), the **pack series** is the
   `boolean`-then-lists-and-planning series, and the shipped packs are the **library packs** (the existing
   term, D31). "Core packs" is dropped.

4. **"Many packs define new machines by leveraging lower level packs / machines."**
   → **Built.** The **signature** `lr:requires` / `lr:provides` ([`waists.md`](waists.md) §14). The apps
   reuse `turn` / `grid` / `game` / `requests` / `boolean` **byte for byte** and add only their board and
   rule; the assembler packs now sit on top of them.

5. **"The prompt is actually: instructions to assemble and configure these machines, and either run them,
   or analyze them, etc."**
   → **Built in design, split across verbs.** [`assembly.md`](assembly.md) §2 names the four verbs —
   **run** (the tick), **assemble** (`lr assemble`), **analyze** (`Engine.search`), **query** (a request
   answered on the sheet). They exist and share one vocabulary; what is *not* built is a single "prompt"
   entry point that chooses among them.

6. **"The prompt is usually processed by a "peculiar" pack: the assembler. The assembler can read the
   other packs (they are just data) to "discover" machines that are loaded in the system, and create
   "assemblies" of them, according to the prompt. Examples in the prompt serve as a guide to this
   "assembler" pack, because after assembling a machine, it can "test it" vs examples."**
   → **Built.** `examples/assembly` (the generic mechanism) + `examples/game-assembly` (the domain's words
   and landings); [`assemble.py`](../../engine/loopingrules/assemble.py) reads the packs as data
   (`inventory` reads the signatures; `landings_in` their `rl:Rule`s); and a description's **examples**
   (`asm:given` / `asm:expects`) are run against the assembled machine (`check_examples`;
   `bench_assemble_examples.py`, green). It *discovers names and landings*, not whole machines — the
   machinery is "a machine about machines" ([`assemble.md`](assemble.md) §2).

7. **"A prompt in natural language can be mapped with a simple "semantic parsing" algorithm to "incomplete
   requirements", that "guide" the assembler. I.e. the prompt does not fully describe the machines that
   need to be dynamically assembled."**
   → **Built.** The bridge (`mapping.py`) + the shared matcher (`semantic.py`) lower a sentence onto a
   **shape**, i.e. onto a description — the *incomplete requirement*
   ([`nl_mapping.md`](nl_mapping.md), [`pack_authoring.md`](pack_authoring.md)). `bench_prompt.py` runs
   prompt → description → machine end to end; a gap is the honest **ask**, never a guessed fill.
   "Lexicon-first, no embeddings" is the claim under test.

8. **"Most of the system is thus "just data on the sheet", not code."**
   → **Built — with one wording fix.** The *machine's content* is data, but it lives in **two** places:
   the machine's **rules** are **model data** (`*.ttl` → definitions, loaded once), and the **state** is on
   the **sheet**. So the honest sentence is: *the machine's content is data (**model + state**); only the
   **engine** and the **tools** are code* — a deliberately small, fixed part (D9/D16). (This is the very
   point we just made concrete: the assembler writes **data only**, never a definition, so assembling a
   machine does not change the model or its version — [`assemble.md`](assemble.md) §8.)

9. **"Some "machines" are "adapters": they are dynamically configured by the assembler to make
   "incompatible" machines work together, by providing "translations" of the "shapes". The assembler can
   "search" for the "right" adapter configuration as it can read the outputs and the inputs of the various
   machines."**
   → **Built (first slice).** The **glue** is built: where two shapes differ, the assembler inserts a
   **reading** — a path in the fixed **edit alphabet** (`asm:swap` / `asm:collapse` / `asm:interpose`) —
   found by a **bounded closure** over the declared edits, and it reads the packs' inputs/outputs to do it
   (`assemble.glue` / `edits_of`; `bench_assemble_glue.py`, green; [`shape_surface.md`](shape_surface.md),
   D61). And **adapt** decides the reading's **home** (`assemble.adapt` / `readings_pack`;
   `bench_assemble_adapt.py`, green): **local** by default, **lifted** to a shared **readings pack** (the
   adapter as a machine both sides name) only by the two triggers — **siblings** or a **second consumer** —
   and the **ask** when none is installed. What remains is a *search* among several candidate readings
   (today the closure returns the first complete path, not the cheapest over all).

10. **"The assembler, in a future version, might have a "debug" or "symbolic analysis" of the machine to
    help drive the "search for the right machine" using feedback from the examples."**
    → **Half.** The **debug** is built: a diagnostic machine of **judges** that reads the assembled
    machine's *work* on the sheet and derives, backwards, the missing expectation, the residual
    coordinate, and what was reached (`assemble.diagnostics`; `bench_assemble_diagnose.py`, green;
    [`assemble.md`](assemble.md) §6). The **feedback loop** is not: an example is a **check** today, not
    yet the signal that *drives* a search over variants (the handoff names it the objective a variation
    search will score against).

11. **"The underlying mechanism by which computation proceeds is judges and action proposers. They allow
    to implement "hard" workflows, but also "soft" / "learned" (when judges / action proposers are learned
    and have weights)."**
    → **Built, with "learned" partial.** Moves are **action proposers** that compete: highest bucket above
    its threshold, best score within ([`domino.md`](domino.md)). Scores are **data**: a consideration's
    `lr:weight` and `lr:value` ([`actions.py`](../../engine/loopingrules/actions.py)), so a proposer can be
    **hard** (a boolean condition) or **soft** (a weighted sum). "Learned" is only half: weights are
    *fittable* and there is a **miner** (`bench_miner`, `bench_fit`), but the learned rescorer net (D49)
    was **retired** — a learned judge/proposer is a probe, not a shipped mechanism.

12. **"judges and action proposers can also be implemented "as machines", and "weights" can also be
    represented by data / tables: in this case of course they have a different implementation form, but
    they have the benefit of being assemblable (and this is what e.g. allows the prompt to "activate" or
    deactivate a judge or changing its "preferences" at runtime)."**
    → **Half, and now the direction (2027-01-01).** Weights as data: **built** (`lr:value` / `lr:weight`)
    — a change of preference is an edit to a triple. **The target, as the user stated it: a judge and an
    action proposer become *regular machines*, assemblable by the assembler — a judge *materialises an
    output* (a component that reads places and writes its output place), and an action proposer is
    *physically attached* to a judge (a wire from the judge's output place into the proposer).** That is
    what makes a machine *fully composable*: its components are machines too, so the assembler can place
    them and lay the wire, and a preference or a switch on one is data like any other — the prompt's
    "activate / deactivate a judge at runtime". **What is missing today:** the two are
    **engine-dispatched kinds** — a judge's interface is *derived* from its query text (never
    *declared*), the attachment is by *name* (`lr:listensTo`), there is no switch (only a translation has
    `lr:enabled`), and the assembler lands a judge only as **fixed pack model** plus values. So the
    first slice is a **component** vocabulary: a declared interface (`lr:reads` / `lr:derives`, as the
    algorithm form already has), a declared **attachment** (the place, not the name), and a declared
    **switch** — with the shipping apps playing identically when nothing is declared (the tower's
    verification).

13. **"The system as a whole might explain how LLMs "work", and also how humans can e.g. read the rules of
    a game and immediately play it: it's not that their neurons are immediately rewired, it's that they
    have an equivalent of the "assembler" in neurons, and everything else is mostly "data"."**
    → **Claim (a design position, not testable in the code).** It is the LLM parallel of
    [`assembly.md`](assembly.md) §10: assembly is done by *data*, not rewiring. Consistent with the design;
    it is a hypothesis about minds, not a property the engine can be checked for.

14. **"a simplified version of the system might entirely drop SPARQL / "judges" and replace all of them
    with machines. It might even drop RDF as a substrate, as the power of the system comes not from
    adopting SPARQL / RDF but from its design."**
    → **Planned (direction partly built).** The direction is real and partly taken: `rules.py` runs
    `when / then` rules with **no SPARQL** (the landings use it today), and
    [`rule_triples.md`](rule_triples.md) drops SPARQL entirely for *rules*. But the tick's own judges are
    still `lr:query` (SPARQL), and RDF is still the one substrate. So: a SPARQL-free *rule surface* is
    built; a SPARQL-free *engine* is not; dropping RDF is a hypothesis, not a step taken.

## What the audit found

- **What is still ahead of the system**: **activating/deactivating a judge or proposer** at runtime (12)
  and **examples driving the search** (10) — both queued — plus a *search* among several candidate readings
  (9: the closure returns the first complete path, not the cheapest over all). Everything else in the recap
  is **true as built**.
- **One wording fix** (8): say *model + state*, not "on the sheet" — the machine's rules are model data;
  the state is on the sheet.
- **One name collision, now resolved** (3): the word "bootstrap" had three senses, so each got a distinct
  name — **`bootstrap/`** = the **theme base** (the circles), the **pack series** (was "the pack
  bootstrap"), and the **library packs** (the shipped packs, `lr:library true`; "core packs" is dropped).
  Applied across `handoff.md`, `boolean.md`, `games.md`, `subsumption.md`, `rule_triples.md`.

Read it with [`assemble.md`](assemble.md) (the spine: the six steps, the data-only machine),
[`assembly.md`](assembly.md) (the tower, the three faces, the four verbs),
[`domino.md`](domino.md) (judges and action proposers), [`rule_triples.md`](rule_triples.md) (rules as
data), and [`pack_authoring.md`](pack_authoring.md) (sentence → shape → triples).
