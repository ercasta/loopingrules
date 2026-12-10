# architect

A small **architecture designer**: a project's requirements pick components from a **catalog**,
and the model finds a design that fits. The point is not the catalog — it's that a requirement is
*data*, so adding one is a line, not a rewrite.

- `knowledge.ttl`: the catalog (D28). Capabilities and the components that provide them, each with
  a **hosting** (`OnPrem` / `Cloud` / `Any`) and a **licence cost**. Read-only; shared across designs.
- `sheet.ttl`: the projects. `ar:proj` runs **on-premises** with a small budget; `ar:proj2` hasn't
  said where it runs.
- `model.ttl`: the shapes and the operations — `select` a compatible component for an uncovered
  capability, `waive` a hosting constraint nothing fits, `defaultHosting` for an unstated one, and two
  **findings** (a capability nothing provides; an over-budget design).
- `controllers.ttl`: the preferences — cheaper components first (a within-operation controller, D34);
  and a second, off by default, to see the choice move.
- `derivations.ttl`: the estimate — the sum of the chosen components' licence cost (D38).

```bash
lr run examples/architect
```

## What it shows

1. **A hard constraint is a filter, not a check.** `select`'s `lr:where` only matches a compatible
   component, so an on-prem project can never pick a cloud one — no shape needed.
2. **A soft preference is a controller.** Among the compatibles, `cheap` ranks by cost.
3. **Repair.** Content delivery is cloud-only, so an on-prem project has no candidate: `waive` relaxes
   the hosting for *that capability* and records why (an `lr:out` message), and `selectWaived` then
   fills it. The trajectory goes **off track and back on**.
4. **Clarify.** A project with no `ar:hosting` is defaulted to `ar:Any`, and told
   (`specified → default → ask → stop`, [`patterns.md`](../../doc/patterns.md) §4).
5. **Assess.** Feature flags have no component, and the design is over budget: both are **findings**,
   so `lr check` fails — a human is asked, not surprised.

## The point: requirements are cheap

To add a requirement you add a line to `sheet.ttl` (`ar:capability ar:NewThing`). To make it
satisfiable you add a component to `knowledge.ttl`. Neither touches the operations, the controllers or
the shapes — contrast a hand-written designer, where "support another hosting policy" edits every
decision that names one. That difference is the M+N bet ([`doc/expert_cooperation.md`](../../doc/expert_cooperation.md) §8).

## Next

- **Substitute**: a design that no longer fits (a new budget, a new constraint) is repaired in place,
  not rebuilt.
- **A real ask**: when even the default is wrong, a request the user answers (not just a default).
- **Dependencies**: components that require others (`ar:dependsOn`), and `Any`-hosting reconciliation.
- **Elicited risk**: cost is derived; "how risky is this choice" is a judgement — an ask.
