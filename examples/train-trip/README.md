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

After changing the trip nothing is searched again: select the trip and add `a train:SearchWanted`.
Outdated trains stay until you apply **discard outdated trains**, or switch on the
"tidy up automatically" controller. A chosen train can be discarded only after you
withdraw the choice.
