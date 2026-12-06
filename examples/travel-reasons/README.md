# travel-reasons

A **library pack** (D31): a small taxonomy of **why a trip is taken**, carried as knowledge. A
model that elicits a preference from the reason points at one:

```turtle
<trip> train:reason pur:Appointment .
```

| Reason | |
|---|---|
| `pur:Appointment` | an important appointment |
| `pur:Holiday` | a holiday |
| `pur:Commute` | a routine trip |

The pack **names the reasons**; it never says what a reason *means* — a model that cares reads the
reason and decides for itself (the answerer is the bridge). It also carries `pur:ReasonShape`, so
the UI offers `pur:Reason` (and its `rdfs:label`) when you create or edit one. Install it into any
project with:

```bash
lr add-layer travel-reasons-0.1.0.lr.zip my-project
```
