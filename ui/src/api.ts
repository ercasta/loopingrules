export type Term = {
  n3: string;
  short: string;
  kind: "uri" | "bnode" | "literal";
  value?: string;
  datatype?: string;
};

export type Triple = {
  key: string;
  s: Term;
  p: Term;
  o: Term;
  changed: boolean;
  /** read-only knowledge (D28): "knowledge" for the project's own, otherwise the pack's title */
  source?: string;
  /** kept by a derivation (D38): its name. Read-only: it follows the state. */
  derived?: string;
};

export type Violation = {
  focus: string | null;
  path: string | null;
  value: string | null;
  component: string | null;
  severity: string | null;
  message: string;
};

export type Sheet = {
  version: number;
  prefixes: Record<string, string>;
  triples: Triple[];
  removed: Triple[];
  violations: Violation[];
  /** derived triples dropped because they'd break a shape (D38) */
  dropped: { triple: Triple; derivation: string; message: string }[];
  /** D41: whether the shapes guard each step; when off, violations are found only on request */
  validation: boolean;
  /** whether `violations` is current (always when validation is on) */
  checked: boolean;
};

/** A definition's triple (D39): from a project file (editable) or a pack (read-only). */
export type ModelTriple = Triple & { file?: string | null; pack?: string };

export type ModelView = { triples: ModelTriple[]; undo: string | null };

/** What a draft would do on the current state (D39). */
export type Preview = {
  kind?: "operation" | "derivation" | "proposer" | "controller" | "shape" | "other";
  scores?: { operation: string; bindings: Record<string, string>; score: number }[];
  violations?: Violation[];
  error?: string;
  note?: string;
  count?: number;
  applications?: Application[];
  triples?: Triple[];
  proposals?: { operation: string; bindings: Record<string, string>; score: number }[];
};

/** A query box result (D40). */
export type QueryResult =
  | { kind: "select"; vars: string[]; rows: (Term | null)[][]; count: number; truncated: boolean }
  | { kind: "triples"; triples: Triple[]; count: number; truncated: boolean }
  | { kind: "ask"; value: boolean };

export type PasteResult = { count: number; triples?: Triple[]; violations?: Violation[] };

/** A runtime NL draft (`loopingrules/nl.py`): the Turtle to apply, and the spans it matched. */
export type NLDraft = { turtle: string; spans: { span: string; term: Term }[]; triples: Triple[] };

export type Application = {
  id: string;
  operation: string;
  bindings: Record<string, Term>;
  deletes: Triple[];
  inserts: Triple[];
  valid: boolean;
  violations: Violation[];
  /** controllers: rank the applications within their operation (design D34) */
  scores: Record<string, number>;
  total: number;
  /** operation controllers: rank the operations (design D34) */
  opScores: Record<string, number>;
  opTotal: number;
  /** an operation with no effects: when it wins, autopilot stops (design D21) */
  noop: boolean;
  /** the pack the operation comes from (D28) */
  layer: string | null;
  /** never a candidate for an agent; still offered in the UI (design D49) */
  manualOnly: boolean;
};

export type PendingCall = {
  id: string;
  tool: string;
  command: string;
  suggested: string;
  /** null when the project has no package manifest */
  declared: boolean | null;
};

export type TrustRule = { id: string; template: string };

export type LogEntry = {
  n: number;
  kind: "tick" | "tool" | "edit" | "info" | "undo" | "input" | "error";
  text: string;
  tick: number;
  /** the operation's score (D34) */
  score?: number;
  /** the application's score within its operation */
  within?: number;
  manual?: boolean;
  approved?: boolean;
  rule?: string;
  bindings?: Record<string, string>;
};

export type Controller = {
  name: string;
  active: boolean;
  weight: number;
  query: string;
  layer: string | null;
  /** "operation": an lr:OperationController, which ranks operations (D34) */
  kind: "operation" | "application";
};

/** A proposer (designs D35-D37). */
export type Proposer = {
  name: string;
  iri: string;
  layer: string | null;
  kind: "query" | "code";
  /** "ready", "needs approval", "no implementation", "missing file: …", "failed to load: …" */
  status: string;
  implementation: string | null;
  file: string | null;
  sha256: string | null;
  approved: boolean;
  inputs: string[];
  /** how many lr:reads patterns its code declares (D37) */
  reads: number;
};

/** The last tick's proposal phase: who was consulted, what reached the selection. */
export type TickReport = {
  tick: number;
  consulted: string[];
  errors: string[];
  records: {
    proposer: string;
    operation: string;
    bindings: Record<string, string>;
    probability: number;
    /** "chosen", "invalid: …" or "not checked" */
    status: string;
  }[];
};

export type AutopilotStatus = "idle" | "running" | "awaiting-approval" | "listening" | "done" | "failed";

/** A message on lr:in or lr:out (design D25). */
export type Message = {
  id: string;
  short: string;
  channel: "in" | "out";
  order: number;
  text: string | null;
  types: string[];
  triples: Triple[];
};

export type State = {
  project: string;
  version: number;
  tick: number;
  autopilot: AutopilotStatus;
  /** what made the last step fail */
  error: string | null;
  delay_ms: number;
  pending: PendingCall[];
  operations: string[];
  controllers: Controller[];
  proposers: Proposer[];
  report: TickReport | null;
  log: LogEntry[];
  trust: TrustRule[];
  undo: string | null;
  journal: number;
  package: { title: string; version: string } | null;
  /** false = app mode: the sheet is read-only unless unlocked (D25) */
  directEdits: boolean;
  /** D41: whether the shapes guard each step, and what the model says (lr:validate) */
  validation: boolean;
  modelValidation: boolean;
  listen: boolean;
  messages: { in: number; out: number };
};

export type Suggestion = { value: string; hint: string; status?: "missing" | "ok" | "full" };

export type ObjectConstraint = {
  kind?: "iri" | "literal" | "enum";
  class?: string;
  datatype?: string;
  nodeKind?: string;
  pattern?: string;
  full?: string;
};

export type SuggestResult = {
  items: Suggestion[];
  constraint: ObjectConstraint;
  missing: Suggestion[];
  hint: string | null;
};

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(`/api${path}`, {
    method,
    headers: body !== undefined ? { "Content-Type": "application/json" } : undefined,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const d = body.detail;
    if (d && typeof d === "object" && "message" in d) {
      const vs = (d.violations ?? []) as Violation[];
      throw new Error([d.message, ...vs.map((v) => `${v.path ?? v.focus ?? ""} ${v.message}`.trim())].join("\n"));
    }
    throw new Error(d ?? `${res.status} ${res.statusText}`);
  }
  return res.json();
}

export const api = {
  state: () => call<State>("GET", "/state"),
  sheet: () => call<Sheet>("GET", "/sheet"),
  applications: (contains?: string) =>
    call<{ version: number; applications: Application[] }>(
      "GET",
      `/applications${contains ? `?contains=${encodeURIComponent(contains)}` : ""}`,
    ),
  suggest: (field: "s" | "p" | "o", s: string, p: string, q: string, model = false) =>
    call<SuggestResult>(
      "GET",
      `/suggest?${new URLSearchParams({ field, s, p, q, ...(model ? { model: "true" } : {}) })}`,
    ),
  query: (query: string) => call<QueryResult>("POST", "/query", { query }),
  nl: (text: string, focus?: string | null) =>
    call<NLDraft>("POST", "/nl", { text, focus: focus ?? null }),
  paste: (turtle: string, model: boolean, dry_run: boolean, force = false, nl?: { text: string; focus?: string | null }) =>
    call<PasteResult>("POST", "/paste", { turtle, model, dry_run, force, nl: nl ?? null }),
  addTriple: (s: string, p: string, o: string, force = false) => call<{ subject: string }>("POST", "/sheet/triples", { s, p, o, force }),
  deleteTriple: (t: Triple, force = false) =>
    call("POST", "/sheet/delete", { s: t.s.n3, p: t.p.n3, o: t.o.n3, force }),
  /** change one triple in place; a term left out is kept */
  changeTriple: (
    t: Triple,
    change: { s?: string; p?: string; o?: string; text?: string; rename?: ("s" | "o")[]; merge?: boolean },
    force = false,
  ) =>
    call("POST", "/sheet/change", { old: { s: t.s.n3, p: t.p.n3, o: t.o.n3 }, ...change, force }),
  /** where a name is used (what renaming it changes, and what it can't) */
  uses: (term: string) =>
    call<{ properties: number; references: number; elsewhere: string[] }>("GET", `/sheet/uses?term=${encodeURIComponent(term)}`),
  post: (turtle: string) => call<{ id: string; short: string }>("POST", "/in", { turtle }),
  /** the sheet has moved to what an lr:Focus request asked for */
  focusDone: (id: string) => call("POST", "/focus", { id }),
  messages: (channel: "in" | "out") => call<{ messages: Message[] }>("GET", `/messages?channel=${channel}`),
  ack: (ids?: string[]) => call<{ acked: number }>("POST", "/out/ack", ids ? { ids } : {}),
  setValidation: (on: boolean | null) =>
    call<{ validation: boolean; modelValidation: boolean }>("POST", "/validation", { on }),
  checkNow: () => call<{ version: number; violations: Violation[] }>("POST", "/check"),
  listen: (listen: boolean) => call("POST", "/autopilot/listen", { listen }),
  apply: (id: string) => call("POST", `/apply/${id}`),
  start: (delay_ms: number, listen?: boolean) => call("POST", "/autopilot/start", { delay_ms, listen }),
  stop: () => call("POST", "/autopilot/stop"),
  step: () => call<{ status: string }>("POST", "/autopilot/step"),
  decide: (id: string, approve: boolean, remember?: string) => call("POST", "/approvals", { id, approve, remember }),
  trust: (template: string) => call("POST", "/trust", { template }),
  untrust: (id: string) => call("DELETE", `/trust/${id}`),
  approveProposer: (name: string) => call("POST", `/proposers/${encodeURIComponent(name)}/approve`),
  revokeProposer: (name: string) => call("DELETE", `/proposers/${encodeURIComponent(name)}/approve`),
  model: () => call<ModelView>("GET", "/model"),
  modelEdit: (
    add: { s: string; p: string; o: string }[],
    remove: { s: string; p: string; o: string }[],
    force = false,
  ) => call<ModelView>("POST", "/model/edit", { add, remove, force }),
  modelUndo: () => call<ModelView>("POST", "/model/undo"),
  preview: (s: string, p: string, text: string) => call<Preview>("POST", "/model/preview", { s, p, text }),
  toggleController: (name: string) => call("POST", `/controllers/${encodeURIComponent(name)}/toggle`),
  undo: () => call("POST", "/undo"),
  reset: () => call<{ version: number }>("POST", "/reset"),
  exportUrl: (sheet: "seed" | "state" | "none") => `/api/export?sheet=${sheet}`,
};

export function connectEvents(onEvent: (e: { type: string }) => void): () => void {
  let ws: WebSocket | null = null;
  let closed = false;
  const open = () => {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    ws = new WebSocket(`${proto}://${location.host}/api/events`);
    ws.onmessage = (m) => onEvent(JSON.parse(m.data));
    ws.onclose = () => {
      if (!closed) setTimeout(open, 1000);
    };
  };
  open();
  return () => {
    closed = true;
    ws?.close();
  };
}
