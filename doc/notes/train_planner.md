# Train trip planner: a draft, written from the author's side

> **Design note** — discussion (a draft).

*Draft of 2026-12-05, for discussion. Nothing here is built. Names (`ask:`, `look:`, `pick:`) are placeholders.*

The aim is a real application that uses a tool, driven entirely through the sheet, and to learn from it what authors need so they rarely write SPARQL or SHACL.

## 1. What the user sees

1. Add a triple with an empty subject: `a train:TripWanted`. A trip appears with three blank cells, each with a grey hint.
2. Fill **from**, **to** and **date** (suggestions of known stations).
3. The search runs (after approval, or a trusted template). Trains appear.
4. Select a train, press `/`, apply **choose this train**.
5. Change the date: the old trains go, a new search runs.

First version: one direct train. No connections, returns or passengers. The timetable is made up and the tool is local.

## 2. What the author writes

### The domain (data and checks)

```turtle
station:MIC a train:Station ; rdfs:label "Milano Centrale" .
station:ROM a train:Station ; rdfs:label "Roma Termini" .

train:TripShape a sh:NodeShape ; sh:targetClass train:Trip ;
  # values only: no sh:minCount, presence is the questions' job
  sh:property [ sh:path train:from ; sh:maxCount 1 ; sh:class train:Station ] ,
              [ sh:path train:to   ; sh:maxCount 1 ; sh:class train:Station ] ,
              [ sh:path train:date ; sh:maxCount 1 ; sh:datatype xsd:date ] .

train:TripWantedShape a sh:NodeShape ; sh:targetClass train:TripWanted ;
  sh:description "plan a trip" .              # what autocomplete should show

train:planTrip a lr:Operation ; rdfs:label "plan a trip" ;
  lr:where  "?o a train:TripWanted ." ;
  lr:delete "?o a train:TripWanted ." ;       # the occasion is used up
  lr:insert "[] a train:Trip ." .
```

**Occasions (decided 2026-12-05).** Something happens because there is an occasion for it, and happening uses it up. **Rule for authors: no operation without a prerequisite.** An operation that can always fire is a permanent candidate every controller must account for. The user creates an occasion by adding the triple (`[] a train:TripWanted`), helped by autocomplete; a shortcut in the operation row may come later. Open questions and wanted searches are occasions too, created once per change so that a consumed one doesn't come back by itself.

Needed for this: an empty subject as "a new thing" in the add row, and class descriptions in the suggestions.

### The questions: three lines each

```turtle
train:askFrom a ask:Question ; ask:of train:Trip ; ask:property train:from ;
  ask:text "Where are you leaving from?" .
train:askTo   a ask:Question ; ask:of train:Trip ; ask:property train:to ;
  ask:text "Where are you going?" .
train:askDate a ask:Question ; ask:of train:Trip ; ask:property train:date ;
  ask:text "Which day? (2026-12-20)" .
```

### The search: a declared lookup

```turtle
train:search a look:Lookup ; look:of train:Trip ;
  look:needs ( train:from train:to train:date ) ;   # blank-node lists aren't allowed in knowledge: see 4
  look:command "python trains.py {train:from} {train:to} {train:date}" .
```

The tool prints Turtle (D42), including what it was searched with:

```turtle
train:FR9612_2026-12-20 a train:Train ; train:forTrip trip:1 ;
  train:from station:MIC ; train:to station:ROM ; train:date "2026-12-20"^^xsd:date ;
  train:departs "08:10:00"^^xsd:time ; train:arrives "11:20:00"^^xsd:time ; train:price 49.90 .
```

### The choice

```turtle
train:choose a pick:Choice ; rdfs:label "choose this train" ;
  pick:option train:Train ; pick:for train:forTrip ; pick:sets train:chosen .
```

## 3. What the packs do

| Pack | Reads | Does |
|---|---|---|
| `ask` | questions | opens a question when a value is missing; closes it when filled; asks again if deleted |
| `lookup` | lookups | requests the tool when all inputs are there; drops results whose inputs no longer match |
| `choice` | choices | records the selected option; unsets it if the option disappears |

A condition ("return date, only for round trips") is written by the author as their own operation. We don't invent a condition language.

## 4. Checked, and not

**Checked on 2026-12-05 with a small experiment:**

- A **generic judge does not work**: "no value for `?p`" has a variable predicate, so the judge appears to read what it writes and is refused as recursion (D38).
- A judge that lists the properties works (the question closes when the value is added), but isn't generic.
- A **generic operation** with the same pattern loads and is offered. So the `ask` pack can be two operations (ask, close), with no engine change.

**Consequence:** questions appear only when operations run, so the application needs autopilot on and listening. A user shouldn't have to know that: probably the package should be able to ask for it. This needs a decision.

**Second experiment (same day): the packs as plain generic operations, with a fake tool.**

| Step | Result |
|---|---|
| new trip | three questions open |
| fill from and to | those close; the date stays |
| fill the date | the search runs once; trains appear |
| change the date | new search; outdated trains are removed |
| change it back | new search again |
| delete `from` | the question reopens; **the old trains stay** (to decide) |
| restore the same `from` | no new search (the results still stand) |

What it took:

- `ask` and `close`: two operations, with variable predicates.
- Lookup: one operation that builds the command and records it (`look:searched`); the command is the signature of what was searched. A step removes the previous record, so `?cmd` must be in `lr:params` or the step doesn't see it.
- Dropping outdated results: one operation, comparing each result with its thing on the `look:needs` properties.

**Limits found:**

- **A generic operation can't take any number of arguments:** aggregates and subqueries are not allowed in operation patterns (D23). The experiment used `look:arg1`..`look:arg3`. A pack would have one operation per number of arguments.
- **Commands run in the folder the server was started from,** not the project's, so `python trains.py` is not found reliably. Needs a decision: for example an `LR_PROJECT` variable set for every command.
- A shared application's tool can't travel in a `.lr.zip` (only `.ttl` and README do).
- Suggestions for a station show "instance of", not its `rdfs:label` (from reading `suggest.py`).

**Still not checked:** validation of the packs' declarations, and the cost of variable-predicate operations with many trips.

## 5. Risks to design for

- **Quoting.** A station called "L'Aquila" breaks a quoted shell argument. Pass identifiers (`station:AQ`), never typed text, and have shapes enforce it.
- **Stale results.** Handled by the results recording their inputs. The tool author must include them, so the check should be part of the `lookup` pack and complain if they're missing.
- **Noise.** Requests, calls and bookkeeping share the sheet. Needs a default view of the user's own things.
- **Silent mistakes.** A typo in `ask:property` produces no question. Packs need shapes for their own declarations, besides the authoring checks already planned.

## 6. Engine and UI work this implies

| Need | Size |
|---|---|
| Draw an open question as a blank cell with its hint; filling it adds the triple | small to medium |
| A view that hides the machinery | small |
| A way for a package to start listening | small, to be decided |
| Shapes for the packs' declarations (knowledge is not validated today, to be checked) | unknown |
| "Why isn't this offered?" | medium, later |

## 7. Suggested order

1. ~~Experiment with the unchecked points of section 4.~~ Done, see there.
2. Build the app **with plain operations**, no packs, and the fake timetable.
3. Add the blank cells.
4. Extract the `ask`, `lookup` and `choice` packs from what was written, and compare.

## 8. Was built: `examples/train-trip` (2026-12-05; the example was retired 2026-12-29)

Plain operations written for trips, no packs. Decisions: no automatic retraction (outdated results are removed by operations that autopilot doesn't pick unless the "tidy up" controller is on); a new search needs a new occasion (`train:SearchWanted`); `LR_PROJECT` (D46).

Learned:
- **An operation that builds a command must check the values itself.** Shapes only flag a user's own edits, so an invalid value reached the command. A lookup pack has to do this.
- The shapes block discarding the chosen train until the choice is withdrawn, with no extra work.
- Questions show as extra rows until the blank cells are built.

