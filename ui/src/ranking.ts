import type { Application } from "./api";

/** Bindings too long or internal to show beside an operation's name. */
export const HIDDEN_BINDINGS = new Set(["cmd", "line", "text", "path"]);

/** Valid first, then in the order autopilot prefers them. */
export function ranked(apps: Application[]): Application[] {
  // the engine's enumeration order (operation IRI), for ties between operations
  const order = new Map<string, number>();
  apps.forEach((a) => order.has(a.operation) || order.set(a.operation, order.size));
  return [...apps].sort(
    (a, b) =>
      Number(b.valid) - Number(a.valid) ||
      b.opTotal - a.opTotal ||
      Number(a.noop) - Number(b.noop) ||
      (order.get(a.operation) ?? 0) - (order.get(b.operation) ?? 0) ||
      b.total - a.total,
  );
}

/** The autopilot's pick. Same rule as the engine (engine.choose, D34): the best operation
 * first (ties go to effects over stopping, then to the first enumerated), then its best
 * application. */
export function autopilotPick(apps: Application[]): Application | null {
  // D49: a manual-only operation is never the autopilot's pick
  const valid = apps.filter((a) => a.valid && !a.manualOnly);
  const lead = valid.reduce<Application | null>(
    (m, a) => (!m || a.opTotal > m.opTotal || (a.opTotal === m.opTotal && m.noop && !a.noop) ? a : m),
    null,
  );
  return valid
    .filter((a) => a.operation === lead?.operation)
    .reduce<Application | null>((m, a) => (!m || a.total > m.total ? a : m), null);
}
