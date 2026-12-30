# Part VI — Reading the world

So far the machine speaks only in triples. This part is about the seam between those triples and the
words a person uses — and the deeper problem underneath it: how one abstract idea can be stated once and
then read by many different vocabularies without ever being written out for each.

---

## 1 · Words to a shape

Type a sentence at the machine — "give this to Ada", "keep it under four thousand" — and it does not
parse the sentence in general. It resolves the sentence against **the packs that are already loaded**. The
words a pack defines, through its labels and its synonyms, are the whole vocabulary the sentence can land
on; and what each pack declares it will *accept* as input is the set of slots a sentence may fill.

So the sentence is matched to a small arrangement of roles — a shape — and only then turned into triples.
The same two steps serve everything: a sentence to a shape, a shape to triples. A word the machine does
not know is not guessed at; a span that could mean two different things is not silently picked.

How well does this work without any learned model? On a real test set, a **rules-and-lexicon** converter
— no language model at all — lands the intended shape on the first try every time, where a control scores
zero. Its residual failures are not a lack of capacity; they are *vocabulary* — a word the pack simply has
not learned yet — and that points straight at the way the machine grows (Part VII).

!!! note "Where the story stops"
    This is not understanding. It is resolving surface forms against a known list of terms, in the pack's
    own vocabulary. A sentence about something the packs do not mention resolves to nothing, and the
    honest outcome is that nothing happens — not a confident guess.

---

## 2 · One sentence, many domains

Here is the problem that shaping forces. A concept like a **budget** does not belong to any one domain:
a design has a budget, a trip has a budget, a purchase request has a budget. Left in each domain, every
rule that uses "budget" has to be written again for each — and the number of rules grows as the product
of domains and concepts.

The machine's answer is a **hub**: a small shared pack that names the recurring concept as a **role**, and
carries rules that mention only roles, never a domain's own word. A domain then **binds** the role to its
own predicate, in one line of knowledge. The rule never changes.

The proof is small and complete. One rule — "a thing whose measured cost exceeds its budget" — lives in
a hub. One domain binds its two words to the roles, and the rule runs over it. Then the *same,
byte-identical* hub is pointed at a second domain by changing only that one binding line, and the rule
runs there too. The rule's text names no domain word. One rule, two domains, one line each.

There is a real wall here, and the machine names it rather than hiding it: **the road must have the same
shape.** A role binds a *word*, but a rule also fixes the *arrangement* it reads that word in — budget and
cost on the same node, say. Sharing the word is not enough if the sentence about it differs. When two
domains arrange the same concept differently, the machine needs a **bridge** — a small rule that puts the
concept where the shared rule expects it — and building that bridge is real work, not a free rebinding.

!!! note "Where the story stops"
    A hub is shared *vocabulary*, never shared *values*: it ships the word "budget" and, at most, a
    default. The number is always the domain's. And a hub that no second domain binds is pure waste —
    description length that pays no rent — so the machine's rule is to add a role only when a second
    domain actually needs it.

---

## 3 · Reading one shape as another

Sometimes a rule needs a fact that would be *obvious* to a person but is nowhere stated. A question asks
which cell is most central; the machine has a fact about how many lines pass through each cell, but
nothing that says "central". It knows the grid's geometry and not the word.

For this the machine has **translations**: a small rule that reads one shape as another. The translator
here reads "a cell with this many lines through it" as "a cell with this centrality" — one line. With the
translator off, the question is unanswerable and the step simply stalls. With it on, the answer comes
back — the centre cell, four lines — and the fact `(that cell, centrality, 4)` is **never** written
anywhere: not on the board, not in the derived layer. The translation is a *reading*, used only in the
moment it is needed, and dropped.

This is the machine's version of analogy, and it is kept deliberately quiet:

- It runs **only when the ordinary step would stall** — never while an exact computation can proceed.
- It is **never merged** into the state; only the one winning move is committed, never the reading it
  leaned on.
- It is **bounded** — a chain of at most a few translations, in a fixed order — and the chain that led to
  a decision is recorded as that decision's explanation.
- A chain that is used often can be **compiled offline** into a single shortcut, which the machine then
  *looks up* instead of walking. But a shortcut is only ever built ahead of time, checked against the long
  chain it replaces. A tick never invents a new reading; the honest outcome when nothing can reach is to
  stall and ask.

!!! note "Where the story stops"
    "Analogy" usually means seeing a *deep* resemblance. This is a bounded, cost-checked relabelling of
    one shape into another, in a graph the machine already has — closer to a macro than to insight. Its
    power is exactly its narrowness: because a reading is never merged, an approximate one cannot poison
    the state.

---

## 4 · When to raise a hand

The machine's most disciplined habit is what it does when it *cannot* proceed: it **asks**. Where a person
might guess, or refuse outright, the machine raises a hand — and the hand is, itself, made of triples.

A question is a **request** placed on the board: what is wanted, over what, marked open. A small judge
notices that a request is open; a move whose job is to answer it wins and writes the answer down — as a
real, durable fact, not a derived one, because an answer is something *acquired* and it must survive.
Then the request closes and the answer is announced.

The order of a gap being filled is always the same ladder: **specified → default → ask → stop.** If the
value is there, use it. If it is conventionally filled, use the default. If it is a real choice, ask. And
there is always a floor — a stop — so the ladder can never deadlock. The reason for an ask is not
free-text: it *is* the structure — the thing that could not be decided, and the values that survived.

This is the same discipline at every seam. An ambiguity in a sentence becomes a question, not a silent
pick. A rule the machine might propose that would need a brand-new concept becomes a question, not an
invented term. The machine is allowed to grow only in the direction of *asking*, never of guessing.

!!! note "Where the story stops"
    An "ask" in a headless run is not a person being interrupted; it can be a tool, a file, or nothing —
    a request that simply stays open, and the run rests until something answers. And the ladder is a
    *convention* the model author keeps, not a built-in behaviour. The engine only provides the shape of a
    request and the rule that an unanswered one wins.

---

*Next: how the machine grows what it was not given.*
