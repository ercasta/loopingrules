# purchase

A **second app** over the common vocabulary ([`layers/core`](layers/core)) — and the point is
that `core` is copied here **unchanged** from [`train-recipes`](../train-recipes). Its shape is
different, so it is the test of whether the vocabulary is genuinely shared or only fits one app
(the *second-app rule*, [`grounding.md`](../../doc/notes/grounding.md) §5).

A purchase request: **ask** (item / quantity / needed-by) → a **quote lookup** (a different
command shape: `suppliers.py`) → **choose** (fastest by lead time, or cheapest by total when a
budget is set — the same `cr:pickBest` recipe, branched by roles) → **ask for approval** → a
second model, [`layers/approver`](layers/approver), **answers** it (yes within budget; over
budget it waits for a human) → **issue the order**.

```bash
lr serve examples/purchase     # starts with autopilot listening
```

1. Add `a buy:Wanted` in the add row.
2. A request appears with three questions. Add `buy:item` (e.g. `buy:Laptop`), `buy:quantity`,
   `buy:neededBy`.
3. The quote lookup asks for approval the first time (or trust the command), and three quotes
   appear.
4. The recipe chooses the fastest (or, with a `buy:budget`, the cheapest); then the approver
   answers the approval, and `buy:ordered` is set.
5. Set a `buy:budget` too small for any quote and the approval stays **Pending** — add
   `req:answer true` (and `lr:status lr:Done`) to the frame to approve by hand.

## What is shared, and what is the app's own

| | |
|---|---|
| **`layers/core`** (reused unchanged) | ask/close, elicit, the lookup protocol (`cr:request`/`cr:stale`), the recipe program (`cr:pickBest`, `cr:Branch`, `cr:Call`), and core's own `cr:automatic` controller (the project lists only its own ops) |
| **`layers/approver`** (a second model) | one operation that answers `buy:Approval` |
| **the app** | `buy:` nouns; the questions as data; the recipe as a **use** (`buy:Request cr:use buy:reqRecipe`, binding `rc:leadDays`/`rc:total`/`rc:budget`/…); the quote lookup declaration + its command (`suppliers.py`); `buy:plan`, `buy:quote`, `buy:requestApproval`, `buy:issue`; `buy:wait` |

The app writes **no** operation for asking, closing, choosing or branching. What it *does* add
that train didn't have: an **approval** — a decision it can't make alone, so it asks, and a
**separate model** answers (or the human does, when the approver declines to).

## Findings (the probe)

Recorded in [`doc/handoff.md`](../../doc/handoff.md); the honest read is on the vocabulary, not this app:

- `cr:pickBest` fit unchanged — its branch (`rc:constraint` present → order by `rc:cost`) is
  exactly "a budget changes what *best* means".
- **`cr:Branch`'s condition is property-existence, not a comparison.** "over budget" (`total >
  budget`) is *not* a branch condition; the app asks for approval unconditionally and the
  *approver* makes the comparison. A condition comparing two values needs a project operation (or
  a guard), not the recipe language.
- **Approval / a second decision-maker is not in `core`.** It is the request/answer protocol
  ([`layers/requests`](layers/requests)) plus two project operations and a second pack. That may
  be right (the protocol is the shared part); it is worth naming.
