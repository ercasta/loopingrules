# Authoring a pack from prose: the sectioned front door

> **Design note** — discussion, not a decision. Started 2026-12-29, out of the knowledge-acquisition
> conversation. **The first slice is built** (§7): `engine/loopingrules/authordoc.py` + the registry
> meta-pack `examples/authoring` — a document parses into sections, the **Terms** section compiles by an
> explicit table, the emit loads, and both verifiers run (form: shapes + author-lints; meaning: a
> validation corpus), with an unknown heading or an unresolved line an ask (`lr:Clarify`). **The semantic
> parse is built too** (§4): a sentence parses to a **shape** drawn from the packs that exist
> (`authordoc.interpret`), carries its **evidence** (the shape, the cues, the terms, the unfilled
> ports), and lowers to the packs' own terms — a gap or a genuine ambiguity is an ask; the probe is
> `bench_authoring_parse.py`. Open: the richer **compose** (templates, roles bound), and the remaining
> sections (*Judges*, *Operations*, *Values*); the sections below record what each piece depends on.

*Read it with [`domino.md`](domino.md) (judges, action proposers, operations — the shapes a pack is
made of), [`slm.md`](slm.md) §1/§4 (English → packs, and what authoring and runtime input share),
[`waists.md`](waists.md) §14–16 (the pack signature; *reference, don't copy*), and
[`vocabulary_learning.md`](vocabulary_learning.md) (the runtime NL converter `nl.py`, and the lexicon
as knowledge the tick never reads).*

## 1. What we settled

- An author writes a **markdown document with a small, predefined set of sections** — *Terms,
  Dimensions, Judges, Action proposers, Operations, Values*. The **heading is the target**; the
  **sentences inside are free** and are matched against the structures *of that kind*. **Roles and
  bindings** (a recipe's or hub's role bindings, [`patterns.md`](patterns.md) §4) live **under Terms**
  for now. **Examples** are a **separate phase *after* authoring** — they feed the learner, not the pack
  — so they are not this feature.
- One claim keeps it honest: **the packs are the grammar.** The sentences are matched against the
  packs that already exist, never against a bespoke authoring grammar. The sections are a *table of
  contents over the element kinds the engine already knows* (`definitions.py`).
- More precisely it is a **semantic grammar** — the classical idea (Burton, Brown and de Kleer, 1976):
  its rules are **shapes (semantic)** — arrangements of **roles** — not word order or parts of speech, so
  a sentence is *admissible* iff it **parses to a shape**. Three outcomes: **one** shape → propose it;
  **several** → an **ask** (which meaning); **none** → an ask (a new shape) or a refusal. The shapes,
  being data, grow by **extraction** (*extract, don't invent*, [`grounding.md`](grounding.md) §5). Two
  grammars run in sequence: *sentence → shape* (the semantic grammar) and *shape → triples* (the RDF /
  SHACL grammar, D23).
- **No general NLP library.** The semantics are the **shapes** (data in the packs, interpreted by the
  engine), so the parse needs no syntax tree, no part-of-speech tagger and no sense inventory (WordNet):
  a **lexicon** resolves the words (spans → terms — the one `nl.py` already uses), a small authored
  **cue table** maps verbs and prepositions to **relation / role kinds**, segmentation is by heading and
  line, and the rest is trivial normalization. The only residual is **morphology** (plurals, tenses) — a
  lexicon entry mined from corrections, or a tiny suffix rule — and only if a measured residual demands
  it ([`vocabulary_learning.md`](vocabulary_learning.md)). WordNet is *not* this parse; it belongs to
  the separate **bootstrap** of circles and axes ([`waists.md`](waists.md) §16).
- **Two authoring paths, and the parse is the entry to only one.** The semantic parse matches a sentence
  to a shape that **already exists** — an **inner-circle** shape (a *lowering*: the concept expressed in
  inner terms) or one defined **earlier in this pack**. That is the common case, because people author by
  leveraging inner concepts. When no such shape exists — an **in-pack transformation** among the pack's
  own new concepts — the parse is *not* the first step: the author **defines** the shape first. So the
  parse is a **reuse engine, not an invention engine** ([`grounding.md`](grounding.md) §4). The novel
  path splits in two: a **novel composition** (a new shape built from **known fragments** — the pieces
  still parse, only the assembly is new, [`policy_engine.md`](policy_engine.md) §1.3) and a **novel atom**
  (a new term, coordinate or relation kind — the **vocabulary floor**, authored outright). The set the
  parse draws on is **inner shapes ∪ this pack's shapes defined so far**, so **order matters** (define
  before use) and growth is a **cycle**: a defined shape joins the set every later sentence parses
  against. The **heading still applies** to novel content — it names the **kind** (a new judge, a new
  term) even when no shape matches — so the section gives the *kind* and the define path gives the
  *shape*.
- The assistant is **in-engine as data** (D16): a pack of judges and action proposers over a sheet
  that holds the author's sentences, plus a **thin driver tool** for entry, similarity scoring and the
  file emit. The engine stays a runtime; the assistant is a model you load. It is a first customer of
  the judge / action-proposer / operation split in [`domino.md`](domino.md).
- Runtime NL input (`nl.py`) and authoring are **one loop, two targets**: a **fact** → the sheet,
  verified by shapes; a **definition** → a pack, verified by shapes **plus author-lints**. The trust
  boundary (D9/D37) is not merged — it is the target that decides the verifier and the commit path.
- The matching tool has **two modes**: **fill** (the runtime path: closed slot-filling against a shape)
  and the **semantic parse** (authoring: the sentence → the shape(s) it conforms to, then the ports
  filled). Every parse is a *proposal with a score and its evidence*; ambiguity or a weak parse becomes
  an **ask**, never a pick.
- **Roles, not the agents that play them.** The *engine and its tools* may not invent — they reuse,
  match and propose, and where a decision is theirs they **ask**. The *author* — a person **or a
  model** — **may invent** (a new atom, a term, a coordinate, a judgement, a value): that is what
  authoring is, so an LLM in the author's seat is entitled to invent as a person is. The ask is the
  engine **deferring to the author**, not guessing, and it is *not* itself the check. The check is the
  **verifier** (form by shapes + lints, meaning by a corpus) plus the **ratify gate** — the ordinary
  "generate, then check the output" discipline for LLM work.
- The **front door is one artifact** — the sectioned markdown — and the pipeline is one, so *who reads
  and who answers does not change the format or the flow*: a person and a model produce the same file.
  The only place authorship is *whose* rather than *what* is the **value content**, which belongs to the
  user and is ratified at the gate ([`grounding.md`](grounding.md) §5, *share the language, not the
  values*).

## 2. The registry is two layers, and they live in two places

- **Section kinds (the authoring language)** — the closed list of headings, each declaring: its
  **element kind** (`lr:Judge`, …), its **target layer** (sheet or pack), its **verifier**, and its
  matcher **mode**. Shared by every domain → a small, stable **shared library meta-pack** (`authoring`),
  added to the starter set beside `core`, `time`, `money`, `reasons`
  ([`grounding.md`](grounding.md) §5).
- **Target declarations (what a class accepts)** — the existing `lr:InputGoal` (`lr:slot`, `lr:about`).
  Domain-specific → live **with the domain pack that owns the class**, as `nl.py` already reads them.
- The two are one concept: **a section is an `lr:InputGoal` whose target is a pack instead of the
  sheet.** `lr:InputGoal` is generalized, not replaced.
- A **domain-specific section** is the domain pack's own line; it promotes to the shared meta-pack only
  on a **second consumer** (*extract, don't invent*, [`grounding.md`](grounding.md) §5).
- Mechanics: **reference and pin, never copy** ([`waists.md`](waists.md) §15), and keep the registry
  **outside the query graphs** (like `lexicon.ttl`, [`vocabulary_learning.md`](vocabulary_learning.md)
  §5) — a lint asserts no runtime rule reads it.

**What each section compiles to.** The "matches against" column is the *shape (semantic)* it reuses:

| section | compiles to | matches against |
|---|---|---|
| Terms (incl. roles / bindings) | vocabulary: `a rdfs:Class`, `rdfs:subClassOf`, a predicate, a role binding | existing terms / hubs |
| Dimensions | a **coordinate**: name, values (D57), merge law ([`waists.md`](waists.md) §5) | existing dimensions |
| Judges | an `lr:Judge` (reads → writes a fact) | existing forms / judges |
| Action proposers | an `lr:ActionProposer` (listensTo, considerations, combine, insert/delete) | existing proposers / change fragments |
| Operations | an `lr:Operation` (inputs + opaque effect) | existing tool-call shapes |
| Values | **not** a rule: the **slot** ships in the pack, the **answer** as an **overridable default prior** (personal → a values layer, or a runtime ask) | — |

The **Values** row is where **personalization** lives: the default is not a throwaway — it is the *prior*
a user or project owns, and the learner's job is the *deviation* from it ([`grounding.md`](grounding.md)
§5, *defaults-as-priors, learn the deviation*; *share the language, not the values*).

## 3. The reference system: general, not just the engine *(input to the packaging work)*

The reference/pin system must cover **packs made by other people**, not only the engine. That is not a
bigger job — it is the job that makes the small case disappear.

**Providers are uniform.** The engine, the tool, and every pack *provide names*; a pack *requires
names*. The engine's element kinds are just names the engine provides. So there is no special "engine
dependency" at all: it is a `requires` like any other. This is the move that pays for itself
([`hubs.md`](hubs.md), [`waists.md`](waists.md) §14).

**Two granularities — the world's *manifest* and *lock*, which we already half-have.** Pip, Cargo and
`pyproject.toml` split intent from materialisation, and we should do the same:

- **manifest (intent)** — a pack *requires a name* (a coordinate, an element kind, a role), optionally
  with a version constraint. This is the **pack signature** ([`waists.md`](waists.md) §14).
- **lock (materialisation)** — records *which* provider (pack at a version, pinned by **content hash**)
  satisfied each name, so a run replays exactly. Deterministic replay (D52) needs the version, so a
  lock is **not optional** — dependencies are part of "version".

**Why this is easy here, where real package managers are hard.** `additive, never amend` is a **rule**
in this project ([`patterns.md`](patterns.md) §5, D49), not the social promise semver is elsewhere. If a
newer version only *adds* names and never redefines one, then a newer provider is a **superset**, and
resolution is **monotone**: take the newest provider that still provides every required name. There is
no version-range solver, no backtracking, no diamond. A missing or redefined name is *refused with a
precise report*, never solved by search.

**Adopt from the world:** identity and monotone version numbers; content hashes; a lockfile; a local
content-addressed cache (offline, local-first — D9/D10); per-user trust (D37); and **one installed
version per pack** (the Cargo/Go rule — no nesting, because two versions of a pack are two
vocabularies, which is the opposite of a *shared* one).

**Skip from the world:** version *ranges* and SAT resolvers as the run's mechanism (a range may
*suggest* an upgrade; the lock decides the run), and vendoring — which is exactly today's copy-paste
layers ([`waists.md`](waists.md) §15).

**The concrete engine ask.** Today `lr:extends` is *title-only* (a bump cannot be pinned) — the gap
[`grounding.md`](grounding.md) §5 and [`waists.md`](waists.md) §15 already name. Make it carry a
version constraint and resolve to a content-pinned lock: that one change is the whole reference system
the rest of this note depends on.

**The residue no scheme removes.** A pack's *behaviour* can change without renaming a term, and terms
can be retired. The additive rule plus human review on a bump (which D49 already forces for trained
weights) is the answer; names and hashes make the change **checkable**, not automatic.

## 4. The pipeline

1. The author writes free short sentences under the markdown sections.
2. The driver splits and normalizes into (section, sentence) pairs.
3. The **router** classifies each target — a fact, a definition, or an ask — the section heading being
   the default target.
4. The **matcher** (a **semantic parse**) proposes the **shape(s)** the sentence conforms to, each with a
   score and its evidence (the shape, the anchoring cues, the unfilled ports).
5. No shape fits → the outcome is a **definition**, not merely an ask: the engine **asks**, and the
   answer is a new shape (composed from the fragment library, or a new atom) that then joins the set
   later sentences parse against. Unresolved or ambiguous slots become an ask; an unknown heading is an
   ask; a sentence in the wrong section is a suggestion.
6. Chosen matches are **composed** — templates selected and slot-filled, roles bound.
7. The **emit operation** writes the pack; the **verifier** runs (shapes for facts; shapes +
   author-lints for definitions).
8. The author **ratifies** under live preview.

## 5. Implementation register

### Ours
1. **Section declarations as data** — generalize `lr:InputGoal` to carry `lr:kind`, `lr:target`,
   `lr:verifier`, `lr:mode`, and heading aliases.
2. **The shared `authoring` meta-pack** — the common section kinds and the named tool roles; kept
   outside the query graphs.
3. **The router** — sentence/heading → fact | definition | ask; extends the `nl.py` front end.
4. **The matcher, two modes** — *fill* (reuse `nl.py`) and the **semantic parse** (sentence → shape(s),
   then fill ports), each returning a score **and its evidence**.
5. **The ask policy and the answerer slot** — unresolved/ambiguous → `lr:Clarify`; unknown heading →
   ask; wrong-section → suggestion; everything under *Values* → always an ask (the engine deferring to
   the author, [`grounding.md`](grounding.md) §3). The **answerer is whoever plays the author** — person
   or model; the ask records *that* the decision was the author's, and it does not constrain who.
6. **The author-lints (the second verifier)** — the schema subset (D23), section/kind resolution,
   wrong-section detection, a forward-reference warning, and the signature/rent lints
   (required-but-undeclared, declared-but-unused).
7. **The driver tool** — parse the markdown, route, match, show proposals and asks, emit Turtle on
   ratification; one loop that runs two verifiers.
8. **The registry-compatibility lint** — every name a section (and the meta-pack) references resolves
   (§3).
9. **The measurement** — count *matched vs asked*, and run the vocabulary-delta instrument
   (`bench_vocabulary_delta.py`) on the emitted pack.
10. **The proof case** — one fact ("the budget is 4" → sheet) and one definition ("an expense is a
    payment" → pack) through the **same** driver, with the correct verifier each.
11. **The meaning-validation corpus** — the half of the verifier no form-lint replaces: a definition
    plus a test (the `accrual-check` pattern, D44) or recorded decisions (D49). It is what makes the
    author's identity irrelevant, so **form and meaning are checked by the same machinery**. A
    first-class item, not a footnote: "loads and lints clean" is not a guarantee of meaning.

### Dependencies (other agents, not ours)
- The **general reference system** (§3): engine, tool and packs as uniform providers; a manifest
  (requires names) plus a content-pinned **lock**; monotone resolution (no solver). This feature lands
  on it but does not build it. Concrete ask: `lr:extends` gains a version constraint and resolves to a
  lock.
- The **judge / action-proposer / operation** restructure ([`domino.md`](domino.md)) — the assistant is
  a customer of it.
- A small **engine request**: expose the recognized **element-kind set** (§3).
- The **template / fragment library** ([`domino.md`](domino.md)) — the condition and change fragments the
  matcher selects and slot-fills. Not one artifact but **scattered** across the `pyast`/`math:` value
  leaves and the anti-unification menu (`add`, `remove`, `set`, …); the task is **extraction**, and it is
  **shared with the learning agent** (the miner needs the same library), not a blocker.
- The open **lexicon/section pin to the model version** ([`vocabulary_learning.md`](vocabulary_learning.md)
  §9.4) — subsumed by the lock above, once it exists.

### Open
1. **The lock's granularity and format.** Names manifest + content-hash lock is the proposal (§3); what
   is *in* the lock (packs, hashes, trust) and whether it is triples or a sidecar file is open.
2. **One installed version per pack** (no nesting) — proposed; to be ratified with the packaging work.
3. **The evidence contract** for a parse — my proposal: the **shape**, the anchoring **cues**, the
   unfilled **ports**; enough that a weak parse cannot look strong.
4. **Is the parse a pure tool?** The similarity scoring is an algorithm over the graph, so by
   [`patterns.md`](patterns.md) §3.1 it should be a tool with declared reads and triples out, and the
   *policy* (when a parse is good, when to ask) stays data.
5. **Where the router decides** the target when there is no heading — the class of the focus, falling
   back to an intent word.

## 6. Ready to build?

The big points are settled; what remains is one empirical piece and the usual falsifier. The register is
the work list.

**Settled here** — the **semantic grammar** and its three outcomes (§1); the **two authoring paths** —
*lowering / reuse* (the parse is the entry) versus *in-pack / novel* (define first), with the parse a
**reuse engine, not an invention engine** (§1); the **section compile targets** (§2's table); the parse
unit is a **shape (semantic)** (§4); **Roles/Bindings** under *Terms* and **Examples** out (§1); the
**markdown → sheet** representation (an `au:Section` per heading, an `au:Sentence` per line); an
**answered value** as a slot + overridable default prior (§2, table); the **authored / elicited /
learned** sources ([`policy_engine.md`](policy_engine.md) §1.1), so the miner and this assistant are two
sources of one proposal kind; and the fragment library as a **shared extraction**.

**Not settleable by discussion** — the parse's **score and threshold** (a benchmark, `bench_authoring`),
and the **falsifier** below.

**Sequencing.** A first slice is unblocked **now**, independent of the other agents: the **section
parser, one section, the emit, and the two verifiers**, with the shape chosen explicitly rather than
parsed. The **semantic parse** is the crux and is its own slice. The whole stands up once the **reference
system** and the **domino restructure** land.

**What would falsify it.** A section sentence only the author can route — so the heading buys nothing; a
sentence that admits no shape *yet should* (the shape set is too thin); or a pack that passes **both**
verifiers and still means the wrong thing — i.e. the verifier was not mechanical enough.

## 7. The probe, and the first slice's acceptance criteria

**First a probe, not the engine.** `bench_authoring.py --check`, beside the engine like
`bench_nl_input.py` — no new engine layer, so it is **unblocked now**. It tests the one real unknown:
*can a short sentence, under a section, be parsed to a **shape** from an existing pack — with "ask" as the
honest failure mode — without an LLM?*

- **Synthetic first, then a real pack.** Part 1 tests the **mechanism** on a toy shape set. Part 2 runs
  the same parse against the **real review layer** (its shapes are the lens predicates; its lexicon is
  the pack's own `rdfs:label`/`skos:altLabel`). The `.ttl` is read **directly** with rdflib — **no engine
  API** — so a pack port cannot break it, and it **skips** if the files are unavailable.
- **Corpus.** Roughly a dozen hand-labelled `(section, sentence) → expected`, split into **lowering** (→ a
  shape), **ambiguous** (→ an ask), and **none** (→ define).
- **Parser.** Term match (reuse `nl.py`'s lexicon) → the **cue table** (verbs/prepositions → relation
  kinds) → score shapes on (anchors, relation-kind fit, fillable ports); outcome = one / several / none.
- **Reading.** **precision@1** on the lowering lines; the **misparse rate** (a *confident wrong* pick —
  the number that must be ~0); the **ask rate**; and a **shuffled control**, so the parse is not a
  tautology.
- **Falsifier (`--check`).** precision@1 at or above a floor, **no confident misparse**, the control
  collapses, the novel lines yield *none* and the ambiguous lines *several*.

### Result (2026-12-29) — the parse probe, toy **and two real packs** (built)

*`engine/benchmarks/bench_authoring.py --check`, green. Part 1 is a toy shape set (the mechanism); then
**two real packs** — the **review layer** (`Lens` forms) and the **component catalog** (`Component` forms)
— read as Turtle directly (no engine API), so a pack port cannot break them. Each labelled corpus: 6
**lowering**, 2 **ambiguous**, 2 **novel**.*

**On the toy** (four shapes, incl. the polysemy `ar:Redundancy` = Capability *and* Risk): precision@1
**1.00**, **0 confident misparses**, ambiguous → ask, novel → define, control **0.00**.

**On the real pack** (the review layer). Its **signature** declares one line — the shape class (`Lens`);
everything else **derives from the pack**: the shape predicates (`concerns`, `drops`, `premise`,
`requires`), the ports and types (subject `Lens`; object `Capability` / `RiskKind` / a predicate
extension), the lexicon, and the cues (seeded from each predicate's name).

- precision@1 **1.00** (6/6), **0 confident misparses**, control **0.00**. *"PCI-DSS requires encryption"*
  → `requires(PciDss, Encryption)`; *"resilient is worried about a single point of failure"* →
  `concerns(Resilience, SinglePoint)`.
- The compound lines go to an **ask**: *"the minimum viable product drops messaging but requires audit"* →
  `[requires, drops]` — without syntax the objects cannot be attached to the verbs, so it asks (correctly).
- Two honest failures the corpus makes concrete: *"the design needs encryption"* → **none** though the cue
  fires — it is a **design** statement, not a lens line, so it belongs to the other target (the router);
  and *"the review should run weekly"* → **none** → define.

**On the second pack** (the component catalog). Its signature declares `Component`; it derives six shapes
(`provides`, `dependsOn`, `hosting`, `license`, `licenseCost`, `maturity`) and 20 terms. **precision@1
1.00**, **0 confident misparses**, control **0.00**; and the histogram matches the review layer — **75%
clear / 6% gap / 19% collision**. So the mechanism is **not review-specific**: a different family, derived
the same way, reaches the same profile.

**Findings the real packs forced.** (1) ***Which* family needs a declaration.** A first pass derived the
shapes with a "the class with the most predicates" heuristic — and it picked the wrong family (`Component`,
from the project's base knowledge), so every line answered *none*. The **ports and predicates** derive, but
**which family is the authoring target does not**: it is the pack's **signature** (`waists.md` §14), one
line — so a second pack is nearly free (its shapes come from it, plus that line and its cue synonyms). (2)
**The cues need the longest-match rule** the term surfaces use: *"a prototype doesn't need a cdn"* first
parsed to **two** shapes, because `need` (requirement) fired inside `doesn't need` (dropping); matching cues
longest-first — the specific cue suppresses the generic one inside it — fixes it. So **negation is handled by
the lexicon's longest-match rule**, not by a new mechanism. (3) **A term surface can be a cue.** *"Keycloak
is hosted on-premises"* collided because `ar:Cloud`'s altLabel is **"hosted"**, so that word resolves to
`Cloud` *and* cues `hosting` — the same shadowing the pack already warns about for `"logging"`. (4)
**Overlapping labels.** *"RDS PostgreSQL provides…"* collided because `PostgreSQL` is a **substring of**
`RDS PostgreSQL`. Both are **lexicon-hygiene** items — *one term, one distinction* (`patterns.md` §2):
(4) is **handled** by maximal munch (below), while (3) stays a latent clash the lexicon should fix — a
synonym should not be a relational cue.

**The "blessing" measured, with two shallow rules (Part 5).** A candidate is a **(shape, binding)** pair.
Two rules — **maximal munch** (longest span wins: `RDS PostgreSQL` ⊳ `PostgreSQL`) and **conjunction as
plurality** ("and"/"but" means *several lines*, not *which one?*) — reclassify what looked like ambiguity:

| outcome | review layer (27) | component catalog (16) | meaning |
|---|---|---|---|
| **clear** | **74%** | **88%** | one meaning → proposed |
| **plural** | 15% | 6% | several lines meant together → proposed as a set |
| **gap** | 11% | 6% | none → define / route elsewhere |
| **ambiguous** | **0%** | **0%** | a genuine choice → ask |

So after two rules that are *not a parse tree*, **genuine ambiguity is zero** on both packs, and the whole
remaining "ask" is **gaps** (coverage debt), not ambiguity. Every collision counted before was really
**plurality** (a conjunction) or an **overlap** (a lexical rule) — neither is ambiguity. The **toy** keeps
the one genuine case (`ar:Redundancy` polysemy), so the category stays exercised.

*Reading.* The mechanism holds on a toy **and** on two real packs of different families: a short sentence
parses to a **shape** from a **typed lexicon** and a **cue table**, with "ask" as the honest failure and no
confident misparse; and the candidate set is usually one meaning, with genuine ambiguity driven to **zero**
by two rules that are themselves *lexical or semantic*, not syntactic. What it does **not** show: the exact
**ask threshold** on a much larger, messier corpus (these are authored), and the **cue table's coverage** on
phrasings a real author
would use.

**Then the first slice — one section, not the parse.** The document parses into sections, one section
**compiles explicitly** (not by parse — that waits on the probe), the emit and both verifiers run. Use
**Terms** first (the lowest-risk compile); **Judges** is second, once the parse is shown. *Done* means:

1. **Document → sheet** — a markdown file yields `au:Section` / `au:Sentence` nodes; headings are matched
   to the registry (known / aliased / unknown).
2. **Registry as data** — section declarations load from the shared meta-pack; an **unknown heading is an
   ask**, an alias resolves.
3. **One section compiles** — each `Terms` line → its target (reuse an existing term, or propose a new
   one), by an explicit table.
4. **Emit loads** — the result is **Turtle the engine loads** into a pack, blank nodes minted, no engine
   change.
5. **Verifier 1, form** — the pack passes the shape check (D23) and the author-lints (section/kind
   resolution, forward-ref, registry-compat); findings are structured and precise.
6. **Verifier 2, meaning** — a **validation corpus** (one definition + a test, the `accrual-check`
   pattern) catches a deliberately wrong definition. *The falsifier: a pack that loads and lints clean
   but means the wrong thing is caught.*
7. **The ask path** — an unresolved term / unknown heading → an `lr:Clarify` in the authoring sheet whose
   answer resolves it; the ladder ends in **stop**, so it cannot deadlock.
8. **No auto-commit** — nothing reaches a pack without ratification; the draft is previewable; data vs
   definition stays separated.
9. **Determinism** — same document + same packs → the **same emitted pack**, so it replays (D52).
10. **The unification proof** — one **fact** ("the budget is 4" → sheet, shapes) and one **definition**
    ("an expense is a payment" → pack, shapes + lints) through the **same** driver, correct verifier each.
11. **Measurement** — report matched vs asked, the vocabulary delta of the emitted pack, and the lint
    findings.
12. **Non-interference** — a model with no authoring pack loads and runs **byte-identical** to today (the
    `test_actions.py` discipline: the path must not run).
