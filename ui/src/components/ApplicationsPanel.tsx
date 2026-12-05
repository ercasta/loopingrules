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
  /** proposers can still propose when the built-in matching has nothing (D35) */
  hasProposers?: boolean;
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
  const maxAbs = Math.max(
    1,
    ...p.apps.flatMap((a) => [...Object.values(a.scores), ...Object.values(a.opScores)].map(Math.abs)),
  );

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
              : p.hasProposers
                ? "The built-in matching has nothing to apply. Proposers may still propose: see Proposers."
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
                <span className="total" title="operation score · score within the operation (D34)">
                  {fmt(a.opTotal)}
                  {a.valid && Object.keys(a.scores).length > 0 && <span className="within"> · {fmt(a.total)}</span>}
                </span>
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
              {a.valid ? (
                <div className="scores">
                  {[
                    ...Object.entries(a.opScores).map(([name, v]) => [name, v, "op"] as const),
                    ...Object.entries(a.scores).map(([name, v]) => [name, v, "app"] as const),
                  ].map(([name, v, kind]) => (
                    <div
                      key={kind + name}
                      className={`score-row ${kind}`}
                      title={kind === "op" ? "operation controller: ranks the operation" : "controller: ranks within the operation"}
                    >
                      <span className="cname">{name}</span>
                      <span className="bar">
                        <span
                          className={v < 0 ? "neg" : "pos"}
                          style={{ width: `${(Math.abs(v) / maxAbs) * 50}%`, [v < 0 ? "right" : "left"]: "50%" }}
                        />
                      </span>
                      <span className="val">{fmt(v)}</span>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="violations">
                  {a.violations.map((v, i) => (
                    <div key={i}>
                      {v.component === "lr:requires" ? (
                        <>⛔ blocked by: {v.message}</>
                      ) : v.component === "lr:ensures" ? (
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

const fmt = (n: number) => (n > 0 ? `+${n}` : `${n}`);
