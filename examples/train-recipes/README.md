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
4. The recipe **pick the best train by departure, then commit it** (`cr:pickBest`, called through
   the trip's use) selects the earliest one, and `train:chosen` is set. (Manual choice comes
   later.)

## What is common, and what is train's own

| | |
|---|---|
| **`layers/core`** (the common vocabulary) | `cr:ask` — open a question for a property a class asks about (`?class cr:asks ?q ; cr:property ?p ; cr:text "…"`); `cr:close` — close it when the property is filled; `cr:askElicit` / `cr:answerElicit` — a condition implies a preference, the mapping declared as data; `cr:request` — mark a thing ready for its lookup (occasion + every `cr:needs` present); `cr:stale` — discard results whose recorded inputs no longer match the thing; **the recipe program** (`cr:Recipe`, `cr:begin` + `cr:stepSelect`/`cr:stepAdopt`/`cr:stepThen`/`cr:stepElse`/`cr:stepCall`, `cr:Branch`/`cr:Call`/`cr:finishCall`, `cr:finish`) and the domain-free recipe `cr:pickBest`; a default-priority convention (`lr:defaultScore` on an operation + the `cr:automatic` controller that runs them); `cr:select` — an earlier one-shot selection, kept |
| **the project** | `train:Trip`, `train:Train`, `train:Station`; the questions as data (`train:Trip cr:asks …`); **the recipe as a use** (`train:Trip cr:use train:tripRecipe ; cr:recipe cr:pickBest`, binding the `rc:` roles — `rc:option train:Train`, `rc:order train:departs`, `rc:commit train:chosen`, …; the branch's `rc:constraint`/`rc:cost` are left unbound, so it orders by departure); the elicitation as data (`train:byAppointment cr:when train:reason ; cr:match pur:Appointment ; cr:preference train:riskAversion ; cr:value "high"`); `train:plan`; `train:search` (the timetable tool); the **lookup declaration** (`train:searchTrain a cr:Lookup …` — the *command* stays the project's, the tool boundary); `train:wait` |

The project writes **no** operation for asking, closing, choosing or committing. It **declares
data** — a use that binds the recipe's roles — and **consumes** the result: the recipe's steps write
`?subject cr:selected ?option` then `?subject ?commit ?option` (here `train:chosen`). That is the
split the design is after — the vocabulary is shared, the nouns are local, and the recipe is
domain-free (a second use drives it over another vocabulary unchanged).

## Not yet

- A re-search re-runs the recipe on the *current* results (the selection's `cr:via` leaves out stale
  options); stale trains still linger in the sheet unless **tidy up automatically** is on.
- The lookup's *command* stays the project's — core owns the protocol (when it is ready, which
  results are stale), not the call (the tool boundary).
- Ties in the order key pick **more than one** option (the engine merges the tied solutions), which
  then breaks a `maxCount 1` commit. So the recipe's cost branch (`cr:when rc:constraint` →
  `rc:cost`) is left unbound here: a line's services all share a price. A recipe-level **tie-break**
  is the open fix.
