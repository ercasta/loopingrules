# travel-reasons

A **library pack** (D31): a small taxonomy of **why a trip is taken**, carried as knowledge. A
model that elicits a preference from the reason points at one and reads its attributes:

```turtle
<trip> train:reason pur:Appointment .
?why  pur:timeSensitive true .
```

| Reason | Says |
|---|---|
| `pur:Appointment` | `pur:timeSensitive true` — a delay matters |
| `pur:Holiday` | `pur:bulky true` — changes are a nuisance |
| `pur:Commute` | a routine trip |

The pack never says what a reason *is* for a given model — it only describes the reason; the model
reads it and decides. It also carries `pur:ReasonShape`, so the UI offers `pur:Reason` (and its
properties) when you create or edit one. Install it into any project with:

```bash
lr add-layer travel-reasons-0.1.0.lr.zip my-project
```
