import { useEffect, useState, type ReactNode } from "react";
import { api, type Controller, type LogEntry, type Proposer, type TickReport, type TrustRule } from "../api";
import { ProposersPanel } from "./ProposersPanel";
import { Splitter, useDrawerWidth } from "./Splitter";

export type Tab = "messages" | "operations" | "controllers" | "activity" | "trust";

const TABS: { id: Tab; glyph: string; label: string }[] = [
  { id: "messages", glyph: "\u21c4", label: "Messages" },
  { id: "operations", glyph: "\u26a1", label: "Operations" },
  { id: "controllers", glyph: "\u25ce", label: "Controllers" },
  { id: "activity", glyph: "\u224b", label: "Activity" },
  { id: "trust", glyph: "\u2605", label: "Trusted commands" },
];

type Props = {
  tab: Tab | null;
  setTab: (tab: Tab | null) => void;
  /** messages not yet seen */
  unread: number;
  /** the I/O panel (D25) */
  messages: ReactNode;
  operations: ReactNode;
  controllers: Controller[];
  proposers: Proposer[];
  report: TickReport | null;
  trust: TrustRule[];
  log: LogEntry[];
  onError: (e: unknown) => void;
};

/** Everything but the sheet, in tabs on the right: closed, only the strip of tabs shows.
 * The bodies stay mounted, so drafts and filters survive switching tabs. */
export function Drawer({ tab, setTab, unread, messages, operations, controllers, proposers, report, trust, log, onError }: Props) {
  const width = useDrawerWidth();

  const body = (id: Tab, content: ReactNode) => {
    const label = TABS.find((t) => t.id === id)!.label;
    return (
      <section className={`panel drawer-body ${id}`} hidden={tab !== id}>
        {id !== "operations" && (
          <header className="panel-head">
            <h2>{label}</h2>
          </header>
        )}
        {content}
      </section>
    );
  };

  return (
    <>
      {tab && <Splitter title="Drag to resize; double-click to reset" onDrag={width.drag} onReset={width.reset} />}
      <div className="drawer" style={{ width: width.px }} hidden={!tab}>
        {body("messages", messages)}
        {body("operations", operations)}
        {body(
          "controllers",
          <div className="drawer-scroll">
      <div className="controllers">
        {controllers.map((c) => (
          <div key={c.name} className={`controller ${c.active ? "on" : "off"}`}>
            <button className="switch" onClick={() => api.toggleController(c.name).catch(onError)} title="toggle">
              <span />
            </button>
            <div>
              <div className="cname">
                {c.name}
                <span
                  className="layer"
                  title={
                    c.kind === "operation"
                      ? "lr:OperationController: ranks the operations (D34)"
                      : "lr:Controller: ranks the applications of the chosen operation (D34)"
                  }
                >
                  {c.kind === "operation" ? "operations" : "within"}
                </span>
                {c.weight !== 1 && (
                  <span className="layer" title="lr:weight: this controller's score is multiplied by this">
                    ×{c.weight}
                  </span>
                )}
                {c.layer && (
                  <span className="layer" title={`from the ${c.layer} controller pack (layers/${c.layer}/)`}>
                    ⧉ {c.layer}
                  </span>
                )}
              </div>
              <code className="query">{c.query.replace(/\s+/g, " ")}</code>
            </div>
          </div>
        ))}
      </div>

            {proposers.length > 0 && <ProposersPanel proposers={proposers} report={report} onError={onError} />}
          </div>,
        )}
        {body(
          "activity",
      <ol className="log">
        {[...log].reverse().map((e) => (
          <li key={e.n} className={`log-${e.kind} ${e.approved === false ? "rejected" : ""}`}>
            <span className="tick">{e.kind === "tick" ? `#${e.tick}` : ""}</span>
            <span className="icon">
              {e.kind === "tick" ? (e.manual ? "✋" : "⟳") : e.kind === "tool" ? (e.approved ? "⚙" : "⊘") : e.kind === "edit" ? "✎" : e.kind === "undo" ? "↶" : e.kind === "input" ? "⇥" : e.kind === "error" ? "⚠" : "■"}
            </span>
            <span className="text">
              {e.kind === "tool" ? <code>{e.text}</code> : e.text}
              {e.rule && <span className="trusted">trusted</span>}
              {e.bindings && (
                <span className="lb">
                  {Object.entries(e.bindings)
                    .filter(([k]) => !["cmd", "line", "text", "path", "call"].includes(k))
                    .map(([k, v]) => `?${k}=${v}`)
                    .join(" ")}
                </span>
              )}
            </span>
            {e.score !== undefined && <span className="sc">{e.score > 0 ? `+${e.score}` : e.score}</span>}
          </li>
        ))}
        {log.length === 0 && <li className="empty">No activity yet. Apply an operation or start autopilot.</li>}
      </ol>,
        )}
        {body(
          "trust",
      <div className="trust">
        {trust.length === 0 && <div className="trust-empty">Every tool call asks first.</div>}
        {trust.map((r) => (
          <div key={r.id} className="trust-rule">
            <code>{r.template}</code>
            <button className="icon" title="Stop trusting" onClick={() => api.untrust(r.id).catch(onError)}>
              ×
            </button>
          </div>
        ))}
      </div>,
        )}
      </div>
      <nav className="tabs" aria-label="Panels">
        {TABS.map((t) => (
          <button
            key={t.id}
            className={tab === t.id ? "on" : ""}
            aria-pressed={tab === t.id}
            title={t.label}
            onClick={() => setTab(tab === t.id ? null : t.id)}
          >
            <span className="glyph">{t.glyph}</span>
            <span className="tab-label">{t.label.split(" ")[0]}</span>
            {t.id === "messages" && unread > 0 && <span className="badge">{unread}</span>}
          </button>
        ))}
      </nav>
    </>
  );
}

const key = (project: string) => `lr-tab:${project}`;

/** The open tab, remembered per project. A project seen for the first time starts closed,
 * unless it already has something to say: then its messages are shown. */
export function useTab(project: string | undefined, hasMessages: boolean) {
  const [tab, set] = useState<Tab | null>(null);
  const [loaded, setLoaded] = useState<string>();

  useEffect(() => {
    if (!project || loaded === project) return;
    const saved = localStorage.getItem(key(project));
    set(saved === null ? (hasMessages ? "messages" : null) : (TABS.find((t) => t.id === saved)?.id ?? null));
    setLoaded(project);
  }, [project, hasMessages, loaded]);

  const setTab = (t: Tab | null) => {
    set(t);
    if (project) localStorage.setItem(key(project), t ?? "");
  };
  return [tab, setTab] as const;
}
