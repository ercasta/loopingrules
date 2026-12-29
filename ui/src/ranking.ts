import type { Application } from "./api";

/** Bindings too long or internal to show beside an operation's name. */
export const HIDDEN_BINDINGS = new Set(["cmd", "line", "text", "path"]);

/** Valid first, effects before stopping, then the engine's enumeration order (operation IRI). */
export function ranked(apps: Application[]): Application[] {
  const order = new Map<string, number>();
  apps.forEach((a) => order.has(a.operation) || order.set(a.operation, order.size));
  return [...apps].sort(
    (a, b) =>
      Number(b.valid) - Number(a.valid) ||
      Number(a.noop) - Number(b.noop) ||
      (order.get(a.operation) ?? 0) - (order.get(b.operation) ?? 0),
  );
}

/** The first valid application autopilot could apply, or null. A manual-only operation (D49)
 * is never an agent's, and a no-op means stopping. */
export function autopilotPick(apps: Application[]): Application | null {
  const valid = apps.filter((a) => a.valid && !a.manualOnly && !a.noop);
  return ranked(valid)[0] ?? null;
}
