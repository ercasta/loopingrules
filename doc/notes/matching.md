# Matching: resolving words to shapes, with a cost

> **Design note** — partly built: the matcher and the probe, and the **bridge** that feeds a loaded
> model to it ([`nl_mapping.md`](nl_mapping.md)). Discussion, not a decision.

*Design note, 2026-12-29, out of the pack-authoring / NL-ingestion conversation
([`pack_authoring.md`](pack_authoring.md), [`ask.md`](ask.md) §4). It answers one question — **how does a
sentence find the shape it means, if the match is not an embedding?** — and it is the vocabulary the
probe uses. Read it with [`hubs.md`](hubs.md) §1 (resolve to a role, not a word),
[`waists.md`](waists.md) §3–§4 (a facet is a port; a shape is an arrangement of ports),
[`reuse.md`](reuse.md) §1/§6/§7/§9 (lower / higher / within; shared coordinates, not bridges),
[`grounding.md`](grounding.md) §4 (over-lowering is false),
[`vocabulary_learning.md`](vocabulary_learning.md) (the lexicon), and
[`policy_engine.md`](policy_engine.md) §1.18 (a lens, and the refuse). The probe is
`engine/benchmarks/bench_authoring.py`.*

## 1. The question, and why it is not cosine similarity

An embedding matches by **cosine similarity**: near vectors are near meanings. We cannot use it. It is
fuzzy in exactly the dimension we must keep exact (which term, which role); it wants a pretrained model
we would rather not ship; and it cannot say *why* it matched. So the match must be **structural and
explained**: at the end we know the shape, the words that filled each port, and the cost.

Two consequences shape everything below. Make the lexicon **closed**, so the only fuzz left is
structure. And where structure does not line up exactly, speak of a **cost**, never a **distance**:
lowering is lossy and one-way, so the relation has no metric — no symmetry, no triangle inequality.

## 2. The closed vocabulary

- **Live editing — autocomplete.** In the sheet the input is drawn *from* the vocabulary, so the words
  are known by construction. (Soft: a person can still type free text and ignore the completion. It
  raises the hit rate; it does not guarantee the closed world.)
- **Batch (markdown) — substring + the lexicon.** `nl.py`'s existing normalized-substring test
  (`norm(surface) in sentence`) plus the **synonym dictionary**, which is the lexicon we already have:
  `rdfs:label` / `skos:prefLabel` / `skos:altLabel` ([`vocabulary_learning.md`](vocabulary_learning.md)
  §5). Two rules come with it, or the substring test regresses: **maximal munch** (the longest span
  wins, so `RDS PostgreSQL` does not also leave `PostgreSQL`) and **longest-cue-wins** (so
  `doesn't need` suppresses the `need` inside it). Both are lexical; no parser is implied.
- **The residue, measured not guessed.** An unknown *content* word is currently *nothing* — it makes
  no term and no ask. It should be **reported**: the **unknown-word rate** is the coverage debt, and a
  *clear* line that used an unknown word is a red flag — the parse succeeded by ignoring a word it
  should not have.
- **Morphology is deferred.** Plurals and tenses are the one residual: a lexicon entry mined from
  corrections, or a tiny suffix rule, but only if a measured residual demands it
  ([`vocabulary_learning.md`](vocabulary_learning.md)).

So "only accept vocabulary words" is not a new matcher. It is autocomplete to *raise* the hit rate, the
lexicon as the synonym dictionary for batch, and the unknown-word rate as the honest number.

## 3. What a type is: a coordinate

A port's **type** is not a class label but a **set of constraints over waists** — a **coordinate**
([`reuse.md`](reuse.md) §1) or a bundle of them. A term satisfies the type iff its projection onto
those axes meets the constraints; a **shape** is an arrangement of such ports
([`waists.md`](waists.md) §3–§4). A class is the degenerate case: one constraint, *"is it a member?"*.

Four things fall out:

- **The blessing, made literal.** The waists *are* the dimensions; a type is a sub-cube of them, so
  accidental collisions vanish *because* every type constrains several axes. The typing **is** the
  dimensionality — which is why a small amount of structure discriminates so much.
- **Subsumption is derived.** `dwarf ⊑ man` is constraint containment (`dwarf = man ∧ short`), not a
  separate `rdfs:subClassOf` line. It is **one-way** — the candidate's constraints contain the port's
  — which is exactly why a sub-type fills a port at a small, *reported* cost, and why it is not a
  licence to widen silently.
- **The hub role is the degenerate case.** `hub:budget` is a type with one constraint, the `budget`
  coordinate on this class ([`hubs.md`](hubs.md) §3). Types generalise roles; nothing is thrown away.
- **The join lint and the shape wall are one test.** A join is legal iff the two ports' constraints are
  *consistent on the shared coordinates* ([`waists.md`](waists.md) §3, "a mismatched join is a lint").
  A "type mismatch" is a constraint conflict.

## 4. Two collapses, and only one is cheap

The collapse is the interesting half, and it splits in two.

**Intra-waist — the composite facet** ([`waists.md`](waists.md) §4). `man ∧ short` → *dwarf*,
`sorted ∧ reversed` → *reverse sort*: a shape *lifted to a name*, in the same coordinates. This is
[`reuse.md`](reuse.md) §1's **within** / **higher** / **lower**, and it is safe and authored — a name
is just a named shape.

**Cross-waist — the bridge** (`man with gun` → *soldier*). This maps a region of one coordinate system
onto a value in another, and the design's whole bet ([`reuse.md`](reuse.md) §9, the CYC contrast) is
that **this project does not do bridges**: CYC shared the ontology and paid pairwise; here we share the
reasoning and pay **search over shared coordinates**. The test is the word **"analogous"**: a collapse
is a **projection** when the two waists *share* a coordinate — project both onto it and relate there —
and a **bridge** when they do not. And [`reuse.md`](reuse.md) §7 already says the rest, *any carve is a
coordinate*: *recognition* and *families* are coordinates we **chose**, so "is a soldier" can be an
authored coordinate rather than a map between two taxonomies.

If a waist truly must map to a waist, it is an authored **lens**
([`policy_engine.md`](policy_engine.md) §1.18): two sides — the coordinate it *provides* (the
lowering) and the *representatives it expands to* (the way back) — **lossy and non-unique** (so it
needs provenance or a least-change policy) and **refusing** the unrepresentable (`chk:Unchecked`). Why
it is hard: *soldier* **adds** facts the pattern never had (rank, allegiance) — asserting a coordinate
you do not have, [`waists.md`](waists.md) §2's confident-wrong, and [`hubs.md`](hubs.md) §7's
"inference the author did not write". So a cross-waist collapse may **propose or ask**, never silently
refill a port.

## 5. The cost, not a distance

An embedding's "distance" is a metric; ours is not, and must not pretend to be. What we have is an
**alignment** plus a **cost**:

| the alignment | the cost |
|---|---|
| assign a term to each port (injective, type-checked) + the cued relation kind | **0** — exact |
| a mentioned term is a **name** for the shape ("a trooper" → `armed`), so it lowers to it | **1** (the unfold depth) |
| unfold a term to its inner terms and fill the ports from them | **+1** per level, **capped** |
| fill a port with a **sub-type** (constraint containment) | small, and **reported** |
| the port cannot be filled | **not a cost** — a **refusal**, `chk:Unchecked` |

The order: exact < within / higher < lower (capped, [`grounding.md`](grounding.md) §4) < cross-waist
lens (highest — past the threshold it is an ask). And the **cap is the point**: over-lowering is
*false*, so the depth is bounded and every step is **evidence**, not a silent edit.

The score has two jobs and no third: **rank** candidates when several alignments exist, and **set the
ask threshold** — a weak parse cannot look strong ([`pack_authoring.md`](pack_authoring.md) principle
8). It never picks.

## 6. The probe (built)

`engine/benchmarks/bench_authoring.py` carries the mechanism and its controls:

- **Closed vocabulary** — the unknown-word rate per corpus; a *clear* line that used an unknown word is
  flagged.
- **The scored alignment** — a candidate carries its **cost** (0 exact, 1 through a **name**), on a
  small corpus where "a trooper" reaches the `armed` shape by lowering *soldier* to `man ∧ gun` — the
  intra-waist composite facet of §4 — at cost 1.
- **The controls** — the existing **rotated cues**; a **rotated names** control (shuffle which name
  lowers to which shape — the parse must collapse); a **mixed-waist** line (all words known, a port
  resolving to the wrong waist — it must stay a **gap**, *not* a candidate); and the **unknown word**
  ("a hunter") reported, not silently dropped.

## 7. Open

1. **The score on a large, messy corpus.** The probe's corpus is authored; the threshold that
   separates "propose" from "ask" is a benchmark, not a discussion
   ([`pack_authoring.md`](pack_authoring.md) §6).
2. **Where a name's definition lives.** A term that names a shape needs its inner `(shape, binding)`
   as data — a definition edge in the pack. Additive ([`patterns.md`](patterns.md) §5); the exact
   form is open.
3. **The read-set cost of lowering.** Unfolding walks definitions, so the parse reads more; keep it
   pruned by the declared universes (D57, [`readsets.md`](readsets.md)).
4. **The round-trip lint** ([`policy_engine.md`](policy_engine.md) Open 21): a pack that provides a
   coordinate but no way back — a name with no definition, or a definition with no name.
5. **Morphology** — deferred, and only on a measured residual.
