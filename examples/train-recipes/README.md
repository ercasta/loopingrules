# train-recipes

The train-trip planner, rebuilt as **recipes over a common vocabulary**. Most of what it does is
*not* train-specific: the questions, closing a question and choosing the best option are the same
moves any domain makes. They live in a **library pack**, [`layers/core`](layers/core), and the project
adds only the **train nouns** and the one lookup.

See [`doc/patterns.md`](../doc/patterns.md) §4 (recipes as data over roles) and
[`doc/slm.md`](../doc/slm.md) §3 (recipes first, learned rules later).

```bash
lr serve examples/train-recipes     # starts with autopilot listening
```

1. In the add row, leave the subject empty and add `a train:TripWanted`.
2. A trip appears with three questions. Add `train:from`, `train:to` and `train:date`.
3. The search asks for approval the first time (or trust the command), and trains appear.
4. The recipe **take the first train by departure** selects the earliest one, and `train:chosen` is
   set. (Manual choice comes later.)

## What is common, and what is train's own

| | |
|---|---|
| **`layers/core`** (the common vocabulary) | `cr:ask` — open a question for a property a class asks about (`?class cr:asks ?q ; cr:property ?p ; cr:text "…"`); `cr:close` — close it when the property is filled; `cr:select` — the best option (least `cr:order`) of a declared kind, a **recipe** (`?sel a cr:Selection ; cr:about ?subjClass ; cr:option ?optClass ; cr:of ?link ; cr:order ?key`); `cr:askElicit` / `cr:answerElicit` — a condition implies a preference, the mapping declared as data; `cr:request` — mark a thing ready for its lookup (occasion + every `cr:needs` present); `cr:stale` — discard results whose recorded inputs no longer match the thing |
| **the project** | `train:Trip`, `train:Train`, `train:Station`; the questions as data (`train:Trip cr:asks …`); the recipe as data (`train:firstTrain a cr:Selection`); the elicitation as data (`train:byAppointment cr:when train:reason ; cr:match pur:Appointment ; cr:preference train:riskAversion ; cr:value "high"`); `train:plan`; `train:search` (the timetable tool); the **lookup declaration** (`train:searchTrain a cr:Lookup …` — the *command* stays the project's, the tool boundary); `train:adoptSelection` — what *selected* means here (`cr:selected` → `train:chosen`); `train:wait` |

The project writes **no** operation for asking, closing or choosing. It **declares data** and
**consumes** the result: `cr:select` writes `?subject cr:selected ?option`, and one train operation
turns that into `train:chosen`. That is the split the design is after — the vocabulary is shared, the
nouns are local.

## Not yet

- A re-search does not re-run the recipe yet (`cr:resolved` is not reset), and the recipe does not
  yet consider only *current* results: selecting again after the trip changes is a later slice.
- The lookup's *command* stays the project's — core owns the protocol (when it is ready, which
  results are stale), not the call (the tool boundary).
- Ties in the order key pick more than one option; a tie-break belongs to the recipe (data).
