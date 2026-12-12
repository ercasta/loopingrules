import { lazy, Suspense, useCallback, useEffect, useRef, useState } from "react";
import { api, connectEvents, type Application, type Message, type Sheet, type State, type Term } from "./api";
import { ApplicationsPanel } from "./components/ApplicationsPanel";
import { ApprovalBanner } from "./components/ApprovalBanner";
import { CommandBar } from "./components/CommandBar";
import { Drawer, useTab } from "./components/Drawer";
import { IOPanel } from "./components/IOPanel";
import { QueryPanel } from "./components/QueryPanel";
import { SheetPanel } from "./components/SheetPanel";

// Cytoscape is loaded only when the Graph tab is opened (D27).
const GraphPanel = lazy(() => import("./components/GraphPanel"));

const STATUS_LABEL = {
  idle: "manual",
  running: "autopilot",
  "awaiting-approval": "awaiting approval",
  listening: "listening",
  done: "at rest",
  failed: "failed",
} as const;

export function App() {
  const [state, setState] = useState<State | null>(null);
  const [sheet, setSheet] = useState<Sheet | null>(null);
  const [apps, setApps] = useState<Application[]>([]);
  const [appsLoading, setAppsLoading] = useState(false);
  const [contains, setContains] = useState("");
  const [containsError, setContainsError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [speed, setSpeed] = useState(400);
  const [out, setOut] = useState<Message[]>([]);
  const [unlocked, setUnlocked] = useState(false); // app mode only; resets on reload (D25)
  const [sendMessages, setSendMessages] = useState(() => localStorage.getItem("lr-send-messages") === "true");
  const [view, setView] = useState<"sheet" | "graph" | "query">("sheet");
  const [sheetFilter, setSheetFilter] = useState<{ text: string; n: number }>({ text: "", n: 0 });
  const refreshTimer = useRef<number | undefined>(undefined);
  const [theme, setTheme] = useState<"light" | "dark">(
    () => (localStorage.getItem("lr-theme") as "light" | "dark" | null) ?? "light",
  );

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("lr-theme", theme);
  }, [theme]);

  useEffect(() => localStorage.setItem("lr-send-messages", String(sendMessages)), [sendMessages]);

  // "/" goes to the operation row, "n" to the new-triple row (opening the sheet if needed).
  const [wantsAdd, setWantsAdd] = useState(false);
  // the thing selected in the sheet, and the one the operation row is narrowed to
  const selected = useRef<Term | null>(null);
  const [target, setTarget] = useState<Term | null>(null);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey || e.altKey || document.querySelector(".modal-backdrop")) return;
      if ((e.target as HTMLElement).closest("input:not([type=checkbox]):not([type=range]), textarea, select")) return;
      if (e.key === "/") {
        e.preventDefault();
        setTarget(selected.current);
        document.querySelector<HTMLInputElement>(".command-row input")?.focus();
      } else if (e.key === "n") {
        e.preventDefault();
        setView("sheet");
        setWantsAdd(true);
      } else if (e.key === "w") {
        // say it in words about the selected thing; the sheet if the current view has no
        // words row (the graph shows one only once a node is selected)
        e.preventDefault();
        const focusWords = () => document.querySelector<HTMLInputElement>(".nl-row input")?.focus();
        if (document.querySelector(".nl-row input")) focusWords();
        else {
          setView("sheet");
          window.setTimeout(focusWords, 0);
        }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
  const flash = useCallback((msg: string) => {
    setToast(msg);
    window.setTimeout(() => setToast(null), 4000);
  }, []);
  const onError = useCallback((e: unknown) => flash(e instanceof Error ? e.message : String(e)), [flash]);

  const refresh = useCallback(async () => {
    try {
      const [st, sh, msgs] = await Promise.all([api.state(), api.sheet(), api.messages("out")]);
      setState(st);
      setSheet(sh);
      setOut(msgs.messages);
      setAppsLoading(true);
      try {
        const r = await api.applications(contains || undefined);
        setApps(r.applications);
        setContainsError(null);
      } catch (e) {
        setContainsError(e instanceof Error ? e.message : String(e));
      } finally {
        setAppsLoading(false);
      }
    } catch (e) {
      onError(e);
    }
  }, [contains, onError]);

  useEffect(() => {
    refresh();
    return connectEvents(() => {
      window.clearTimeout(refreshTimer.current);
      refreshTimer.current = window.setTimeout(refresh, 60);
    });
  }, [refresh]);

  const [tab, setTab] = useTab(state?.project, out.length > 0);
  // Messages seen while their tab was open; the others are counted on the tab.
  const [seen, setSeen] = useState<ReadonlySet<string>>(new Set());
  useEffect(() => {
    if (tab === "messages") setSeen(new Set(out.map((m) => m.id)));
  }, [tab, out]);
  const unread = tab === "messages" ? 0 : out.filter((m) => !seen.has(m.id)).length;

  const appMode = state ? !state.directEdits : false;
  const status = state?.autopilot ?? "idle";
  const running = status === "running" || status === "awaiting-approval" || status === "listening";
  const listen = state?.listen ?? false;
  const pending = state?.pending ?? [];

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <span className="logo">⟳</span>
          <span className="name">
            Looping<b>Rules</b>
          </span>
          <span className="tagline">semantic spreadsheet</span>
        </div>
        <span className="project" title={`${state?.journal ?? 0} changes journaled in .lr/`}>
          ▸ {state?.project ?? "…"}
          {state?.package && <span className="pkg"> · {state.package.title} {state.package.version}</span>}
        </span>
        <div className="counters">
          <span>
            tick <b>{state?.tick ?? 0}</b>
          </span>
          <span>
            v<b>{state?.version ?? 0}</b>
          </span>
        </div>
        <div className="seg views" title="The same triples as a sheet or a graph, or queried with SPARQL">
          <button className={view === "sheet" ? "on" : ""} onClick={() => setView("sheet")}>
            ▦ Sheet
          </button>
          <button className={view === "graph" ? "on" : ""} onClick={() => setView("graph")}>
            ◈ Graph
          </button>
          <button className={view === "query" ? "on" : ""} onClick={() => setView("query")}>
            ? Query
          </button>
        </div>
        <span className={`status status-${status}`}>
          <span className="dot" /> {STATUS_LABEL[status]}
        </span>
        <div className="controls">
          <button className="btn" disabled={running} onClick={() => api.step().catch(onError)} title="One autopilot tick">
            ⏭ Step
          </button>
          {running ? (
            <button className="btn danger" onClick={() => api.stop().catch(onError)}>
              ■ Stop
            </button>
          ) : (
            <button className="btn primary" onClick={() => api.start(speed).catch(onError)}>
              ▶ Autopilot
            </button>
          )}
          <label className="listen" title="When nothing is left to do, wait for the next message or edit instead of stopping">
            <input type="checkbox" checked={listen} onChange={(e) => api.listen(e.target.checked).catch(onError)} />
            listen
          </label>
          <label className="speed" title="Delay between ticks">
            <input type="range" min={0} max={1500} step={50} value={speed} onChange={(e) => setSpeed(+e.target.value)} />
            <span>{speed} ms</span>
          </label>
          <button
            className="btn ghost"
            disabled={!state?.undo || running}
            onClick={() => api.undo().catch(onError)}
            title={state?.undo ? `Undo ${state.undo}` : "Nothing to undo"}
          >
            ↶ Undo
          </button>
          <details className="menu">
            <summary className="btn ghost" title="Download a shareable .lr.zip">
              ⇩ Export
            </summary>
            <div className="menu-list">
              <a href={api.exportUrl("seed")} download>
                Model + controllers + example sheet
                <span>what you authored: the usual way to share</span>
              </a>
              <a href={api.exportUrl("state")} download>
                Model + controllers + current state
                <span>share where you are right now</span>
              </a>
              <a href={api.exportUrl("none")} download>
                Model + controllers only
                <span>no data at all</span>
              </a>
            </div>
          </details>
          <details className="menu">
            <summary className="btn ghost" title="Settings" aria-label="Settings">
              ⚙
            </summary>
            <div className="menu-list">
              <label className="setting">
                <input
                  type="checkbox"
                  checked={sendMessages || appMode}
                  disabled={appMode}
                  onChange={(e) => setSendMessages(e.target.checked)}
                />
                Send messages
                <span>
                  {appMode
                    ? "always on: this model takes its input as messages"
                    : "advanced: post requests to the model (lr:in). Its replies show either way."}
                </span>
              </label>
              <button
                className="setting danger"
                title="Delete the run history (.lr/) and go back to the seed"
                onClick={() => {
                  if (
                    window.confirm(
                      "Clear the state?\n\nThis deletes the run history (.lr/) and starts again from the seed. Your model files and your activity log are kept.",
                    )
                  ) {
                    api.reset().catch(onError);
                  }
                }}
              >
                ⟲ Clear state
                <span>delete the run history and go back to the seed</span>
              </button>
            </div>
          </details>
          <button
            className="btn ghost theme"
            onClick={() => setTheme(theme === "light" ? "dark" : "light")}
            title={theme === "light" ? "Switch to dark theme" : "Switch to light theme"}
          >
            {theme === "light" ? "☾" : "☀"}
          </button>
        </div>
      </header>

      {state?.error && (
        <div className="approvals">
          <div className="failure" role="alert">
            <b>⚠ The last step failed, so nothing is running.</b>
            <code>{state.error}</code>
            <span>The full traceback is in the terminal running lr.</span>
          </div>
        </div>
      )}

      {pending.length > 0 && (
        <div className="approvals">
          {pending.map((c) => (
            <ApprovalBanner key={c.id} call={c} onError={onError} />
          ))}
        </div>
      )}

      <CommandBar apps={apps} loading={appsLoading} target={target} setTarget={setTarget} onError={onError} />

      <main className="layout">
        {view === "graph" ? (
          <Suspense fallback={<section className="panel graph">Loading the graph…</section>}>
            <GraphPanel
              sheet={sheet}
              theme={theme}
              onShowInSheet={(subject) => {
                setSheetFilter((f) => ({ text: subject, n: f.n + 1 }));
                setView("sheet");
              }}
            />
          </Suspense>
        ) : view === "query" ? (
          <QueryPanel
            version={sheet?.version ?? 0}
            onShowInSheet={(subject) => {
              setSheetFilter((f) => ({ text: subject, n: f.n + 1 }));
              setView("sheet");
            }}
          />
        ) : (
          <SheetPanel
            sheet={sheet}
            onError={onError}
            appMode={appMode}
            unlocked={unlocked}
            onUnlock={setUnlocked}
            filter={sheetFilter}
            onSelect={(thing) => (selected.current = thing)}
            addRequest={wantsAdd}
            onAddHandled={() => setWantsAdd(false)}
          />
        )}
        <Drawer
          tab={tab}
          setTab={setTab}
          unread={unread}
          messages={<IOPanel out={out} visible={tab === "messages"} canSend={sendMessages || appMode} waiting={state?.messages.in ?? 0} onError={onError} />}
          operations={
            <ApplicationsPanel
              apps={apps}
              loading={appsLoading}
              operations={state?.operations ?? []}
              contains={contains}
              setContains={setContains}
              containsError={containsError}
              onError={onError}
              hasProposers={(state?.proposers.length ?? 0) > 0}
            />
          }
          controllers={state?.controllers ?? []}
          proposers={state?.proposers ?? []}
          report={state?.report ?? null}
          trust={state?.trust ?? []}
          log={state?.log ?? []}
          onError={onError}
        />
      </main>

      {toast && <div className="toast">{toast}</div>}
    </div>
  );
}
