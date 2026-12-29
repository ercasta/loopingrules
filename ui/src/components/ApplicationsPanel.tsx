import { useMemo, useState } from "react";
import { api, type Application } from "../api";
import { autopilotPick, HIDDEN_BINDINGS, ranked } from "../ranking";
import { TermView, TripleLine } from "./TermView";

type Props = {
  apps: Application[];
  loading: boolean;
  operations: string[];
  contains: string;
  setContains: (s: string) => void;
  containsError: string | null;
  onError: (e: unknown) => void;
};

export function ApplicationsPanel(p: Props) {
  const [text, setText] = useState("");
  const [op, setOp] = useState("");
  const [containsDraft, setContainsDraft] = useState(p.contains);
  const [showInvalid, setShowInvalid] = useState(true);

  const sorted = useMemo(() => {
    const q = text.trim().toLowerCase();
    return ranked(p.apps)
      .filter((a) => !op || a.operation === op)
      .filter((a) => showInvalid || a.valid)
      .filter(
        (a) =>
          !q ||
          a.operation.toLowerCase().includes(q) ||
          Object.values(a.bindings).some((b) => b.short.toLowerCase().includes(q)),
      );
  }, [p.apps, text, op, showInvalid]);

  const best = useMemo(() => autopilotPick(p.apps), [p.apps]);

  return (
    <section className="panel apps">
      <header className="panel-head">
        <h2>
          <span className="glyph">⚡</span> Operations
        </h2>
        <div className="stats">
          <span className="stat">{p.apps.filter((a) => a.valid).length} valid</span>
          {p.apps.some((a) => !a.valid) && (
            <span className="stat muted">{p.apps.filter((a) => !a.valid).length} blocked</span>
          )}
          {p.loading && <span className="spinner" />}
        </div>
      </header>

      <div className="filters">
        <input placeholder="Search operation or binding…" value={text} onChange={(e) => setText(e.target.value)} />
        <select value={op} onChange={(e) => setOp(e.target.value)}>
          <option value="">all operations</option>
          {p.operations.map((o) => (
            <option key={o}>{o}</option>
          ))}
        </select>
        <form
          className="contains"
          onSubmit={(e) => {
            e.preventDefault();
            p.setContains(containsDraft);
          }}
        >
          <span className="contains-label">end state ∋</span>
          <input
            className={p.containsError ? "error" : ""}
            placeholder="?f ex:lineCount ?n"
            value={containsDraft}
            onChange={(e) => setContainsDraft(e.target.value)}
            title={p.containsError ?? "SPARQL pattern the resulting state must match"}
          />
        </form>
        <label className="check">
          <input type="checkbox" checked={showInvalid} onChange={(e) => setShowInvalid(e.target.checked)} /> blocked
        </label>
      </div>

      <div className="app-list">
        {sorted.length === 0 && (
          <div className="empty">
            {p.apps.length > 0
              ? "No application matches the filters."
              : "Nothing applicable. The loop has come to rest. 🌙"}
          </div>
        )}
        {sorted.map((a) => {
          const bindings = Object.entries(a.bindings).filter(([k]) => !HIDDEN_BINDINGS.has(k));
          return (
            <article key={a.id} className={`app ${a.valid ? "" : "blocked"} ${best?.id === a.id ? "best" : ""}`}>
              <div className="app-head">
                <span className="op">{a.operation}</span>
                {a.layer && (
                  <span className="pack" title={`from the ${a.layer} pack (layers/${a.layer}/)`}>
                    ⧉ {a.layer}
                  </span>
                )}
                {a.noop && (
                  <span className="noop" title="changes nothing: if it wins, autopilot stops">
                    ■ stop
                  </span>
                )}
                {best?.id === a.id && <span className="pick">★ autopilot pick</span>}
                <button className="btn small" disabled={!a.valid} onClick={() => api.apply(a.id).catch(p.onError)}>
                  {a.noop ? "Stop" : "Apply"}
                </button>
              </div>
              <div className="bindings">
                {bindings.map(([k, v]) => (
                  <span key={k} className="chip">
                    <span className="var">?{k}</span> <TermView term={v} />
                  </span>
                ))}
              </div>
              <div className="delta">
                {a.deletes.map((t) => (
                  <div key={"-" + t.key} className="del">
                    <span className="sign">−</span>
                    <TripleLine {...t} />
                  </div>
                ))}
                {a.inserts.map((t) => (
                  <div key={"+" + t.key} className="ins">
                    <span className="sign">+</span>
                    <TripleLine {...t} />
                  </div>
                ))}
              </div>
              {!a.valid && (
                <div className="violations">
                  {a.violations.map((v, i) => (
                    <div key={i}>
                      {v.component === "lr:ensures" ? (
                        <>⛔ would break: {v.message}</>
                      ) : (
                        <>
                          🛡 {v.focus} {v.path}: {v.message || v.component}
                        </>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </article>
          );
        })}
      </div>
    </section>
  );
}
