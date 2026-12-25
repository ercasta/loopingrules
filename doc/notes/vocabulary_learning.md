# Learning the vocabulary from usage

> **Design note** — partly implemented (the converter and the record ship; the learner is a prototype).

*Design note, 2026-12-12. **Partly built:** the runtime converter (`engine/loopingrules/nl.py`,
with a pack `lexicon.ttl` and `nl.ttl` input-goal registry), the input record
(`activity.input_record`), the learner prototype (`engine/benchmarks/learn_vocabulary.py`), and
the sheet's words row (select a thing, type a sentence). Related: [`vocabulary.md`](vocabulary.md)
(the checks), [`slm.md`](slm.md) §2–3 (corrections are labels), the activity log (D49/D52), and
the runtime benchmark `engine/benchmarks/bench_nl_input.py`.*

The question: can we collect **vocabulary and sentences** from real usage to improve the model
of a given pack — automatically, without a pretrained model?

The evidence says yes, and says what the loop must guard against.
`benchmarks/bench_nl_input.py` shows that a **rules + lexicon** converter (no learned model)
clears the hand-written real set, and that its residual is **vocabulary** (e.g. `file store` →
`ar:Storage`) plus a couple of **normalizations** (word-numbers; a hosting-word collision),
not capacity. It also shows the failure mode of growing a lexicon naively: adding `logging`
silently **shadowed** the capability label `audit logging`. So the loop is not "collect and
append" — it is **propose → check → repair** (the [`slm.md`](slm.md) shape), with the checks
of [`vocabulary.md`](vocabulary.md) as the verifier.

## 1. What to collect (per user, beside trust)

One record per resolved runtime input, extending the activity log (which already pins the
**model version** and the journal position, D52):

```json
{ "tx": 12, "pack": "architect", "focus": "ar:proj3",
  "nl": "keep it under 4 and use our own hardware, we need a file store",
  "proposed": [ {"span": "our own hardware", "term": "ar:OnPrem"},
                {"span": "file store", "term": "ar:Storage"} ],
  "kept": [ ["ar:proj3", "ar:hosting", "ar:OnPrem"], ["ar:proj3", "ar:budget", 4], ... ],
  "edits": [ ... ], "verdict": "applied" }
```

The **utterance**, the **focus and pack**, the converter's **proposed spans**, the triples the
user **kept**, and the **edits** between them. The log is local and per-user; exporting a
learned lexicon is a deliberate act (like `.lr.zip`).

## 2. What to learn — two things, never structure

- **Vocabulary** — a span → term mapping becomes a candidate `skos:altLabel` (data). It improves
  the runtime converter *and* `suggest.py`, so the sheet's completion benefits too.
- **Structural gaps** — an utterance that only resolved after a manual edit, with no span to
  learn, is a *pattern* gap (a number word, a phrasing) → flagged for an authored rule, not
  learned. Structure is authored and checked, never inferred silently.

## 3. The alignment — the crux

Given a sentence and the terms in the kept triples, which span maps to which term?

1. **Accepted as proposed** — the converter's own span→term map *is* the label. Highest
   confidence, zero extra cost: the matcher already knows why it matched.
2. **Corrected** — the span that produced the wrong term now maps to the term the user chose:
   a **positive** for the new pair and a **negative** for the old (the disagreement signal,
   `agent_net` §7).
3. **Manual only** (the converter matched nothing and the user built the triples by hand) — no
   alignment is known; align by similarity between sentence spans and the term's labels/
   synonyms (the lexical/fuzzy step of the benchmark). Lower confidence; propose cautiously or
   leave for the author.

Aggregate: `(span, term, pack) → count`, and the confusion `span → {term: count}`. A candidate
is proposed when it is **frequent** (≥ k) and **dominant** (one term wins). A span that resolves
to **two** terms across entries is not a label — it is an **ambiguity**, and the right output
is a **clarification request** ("did you mean the Security lens or secret management?"), the
`rev:Clarify` idiom.

## 4. Checks before applying (reuse the model graph)

A candidate is a **proposal**; the [`vocabulary.md`](vocabulary.md) analysis verifies it:

- **collision** — the span equals or contains another term's label or altLabel (the `logging`
  ⊆ `audit logging` case). Reject or demote.
- **ambiguity** — the span already maps to another term. Route to *ask*, not to a label.
- **support / dominance** — frequency and agreement (below the floor: keep collecting).
- **genericity** — the span is a stopword or a bare article ("the", "it"); reject.
- **orphan / coverage** — the term exists; and the candidate closes a coverage gap.

The output is **candidate `altLabel` lines + a check report**, unapplied — reviewed like `lr
check` findings or a trust approval. Nothing writes to the pack without the author.

## 5. Tiers, gate, sharing

- **Tier 1, explicit:** a per-pack `lexicon.ttl` — versioned, shareable, lintable:

  ```turtle
  # lexicon.ttl (pack: architect) -- surface forms a matcher may resolve to a canonical term.
  # Never read by the engine; outside the query graphs (patterns.md §3).
  ar:Storage skos:altLabel "file store", "data store", "somewhere to put the data" .
  ar:OnPrem  skos:altLabel "our own hardware", "hosted by us" .
  ```

  Seeded from labels + a small authored set (what the benchmark uses), grown from usage,
  pinned like the model.
- **Tier 2, learned (optional):** an embedder/weights fit later, with the explicit lexicon as
  teacher and anchor (`slm.md` §3). The benchmark says this is **not needed** for runtime —
  keep it out until a measured residual demands it.
- **Gate:** the author accepts proposals per pack; the accepted ones join `lexicon.ttl`.

## 6. Two payoffs beyond the lexicon

- The collected **sentences are the honest held-out corpus** — fixing the benchmark's caveat
  that its OOD sets were self-authored.
- So a **lexicon change is a regression**: re-run `bench_nl_input.py` on the grown lexicon and
  the collected sentences, and watch coverage, collisions and the ask-rate move.

## 7. Where it lives

- The activity record gains `nl`, `proposed`, `focus` (step 1).
- `engine/benchmarks/learn_vocabulary.py` (or `lr vocab learn`) reads the log, aligns, and
  **emits proposals + a check report** (step 2) — the piece below.
- `lexicon.ttl` per pack, loaded by the converter and by `suggest.py`.
- The `bench_nl_input.py` run becomes the regression target (step 4).

## 8. First slice

1. Add `nl` + `proposed` + `focus` to the activity record (and nothing else changes).
2. **The learner:** read the log → align spans to terms (§3) → aggregate → **emit candidate
   `altLabel` lines and the check report** (§4), unapplied.
3. A per-pack `lexicon.ttl` that `suggest.py` and the converter load.
4. Re-run `bench_nl_input.py` on the grown lexicon + the collected sentences.

## 9. Open questions

1. **Thresholds** — how many observations before a proposal (and does it differ per slot: a
   capability vs a lens)?
2. **Synonym vs structural** — the honest boundary between "add a word" and "add a rule"; can
   the check tell them apart, or does the author?
3. **Ambiguity → ask** — is the clarification a first-class output of the learner (a standoff
   the next session asks about)?
4. **Cross-pack sharing** — when a lexicon is shared, how are its terms version-pinned to the
   model (the `lr:extends` gap)?
5. **Cold start** — the same seed the benchmark uses (labels + a small authored set), or a
   bootstrap from the pack's existing text (`rdfs:label`, `sh:description`)?
