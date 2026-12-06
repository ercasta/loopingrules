# train-trip

Plan a train trip through the sheet, with a made-up timetable (`trains.py`). See `doc/train_planner.md`.

```bash
lr serve examples/train-trip     # starts with autopilot listening
```

1. In the add row, leave the subject empty and add `a train:TripWanted`.
2. A trip appears with three questions. Add `train:from`, `train:to` and `train:date` to the trip.
3. The search asks for approval the first time (or trust the command), and trains appear.
4. Select a train, press `/`, apply **choose this train**.

**list trains** (on the trip) and **show train** (on a selected train) answer in the Messages tab.

## Choosing, not just being told

The trip can also carry the terms you are choosing under — `train:budget` and `train:arriveBy`
(when it must arrive) — and the operations after a search **compete**: *book* a train, or **search
again on other terms**:

- **also allow a change** (`train:maxChanges 1`) re-searches, adding a cheaper, slower, less
  reliable one-change alternative for each train;
- **raise the budget by 20** loosens `train:budget`.

## Why the trip is taken

Point the trip at a **reason** from another domain — `train:reason pur:Appointment` (something to
be on time for), `pur:Holiday` (a holiday with luggage), `pur:Commute` — and the net **asks** for
the preference the reason implies, and an answerer replies, writing `train:riskAversion` or
`train:preferFewChanges`. The train model never says what a reason is: it reads the reason's own
attributes (`pur:timeSensitive`, `pur:bulky`). It is an ask/answer between operations, not a
derivation: see "Eliciting the why" in `doc/agent_net.md`. The reasons come from the
`travel-reasons` pack (installed in `layers/`); add one there to extend the taxonomy.

After changing the trip nothing is searched again: select the trip and add `a train:SearchWanted`
(or use **also allow a change**). Outdated trains stay until you apply **discard outdated trains**,
or switch on the "tidy up automatically" controller. A chosen train can be discarded only after
you withdraw the choice.
