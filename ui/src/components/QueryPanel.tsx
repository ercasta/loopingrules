import { useState } from "react";
import { api, type QueryResult } from "../api";
import { TermView } from "./TermView";

type Props = {
  /** the sheet's version: a query runs again when the state changes, if asked */
  version: number;
  onShowInSheet: (subject: string) => void;
};

const EXAMPLE = "SELECT ?s ?p ?o WHERE { ?s ?p ?o } LIMIT 20";
const HISTORY_KEY = "lr-query-history";

function loadHistory(): string[] {
  try {
    return JSON.parse(localStorage.getItem(HISTORY_KEY) ?? "[]") as string[];
  } catch {
    return [];
  }
}

/** The query box (D40): read-only SPARQL on the current state (sheet, knowledge, derived
 * triples), with the model's prefixes declared. SELECT gives rows of terms, CONSTRUCT and
 * DESCRIBE give triples, ASK gives true or false. */
export function QueryPanel({ onShowInSheet }: Props) {
  const [text, setText] = useState(() => loadHistory()[0] ?? EXAMPLE);
  const [result, setResult] = useState<QueryResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [history, setHistory] = useState<string[]>(loadHistory);

  const run = async () => {
    setBusy(true);
    try {
      setResult(await api.query(text));
      setError(null);
      const next = [text, ...history.filter((h) => h !== text)].slice(0, 20);
      setHistory(next);
      try {
        localStorage.setItem(HISTORY_KEY, JSON.stringify(next));
      } catch {
        /* history is a convenience */
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setResult(null);
    } finally {
      setBusy(false);
    }
  };

  const showable = (n3: string, short: string) => (n3.startsWith("<") || n3.startsWith("_:") ? short : null);

  return (
    <section className="panel query">
      <header className="panel-head">
        <h2>
          <span className="glyph">?</span> Query
        </h2>
        <span className="dim small">read-only · the model's prefixes are declared</span>
        {history.length > 1 && (
          <select className="history" value="" onChange={(e) => e.target.value && setText(e.target.value)}>
            <option value="">recent queries…</option>
            {history.map((h) => (
              <option key={h} value={h}>
                {h.replace(/\s+/g, " ").slice(0, 80)}
              </option>
            ))}
          </select>
        )}
      </header>
      <div className="query-box">
        <textarea
          value={text}
          spellCheck={false}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) run();
          }}
        />
        <div className="query-actions">
          <span className="dim small">Ctrl+Enter runs</span>
          <button className="btn primary" disabled={busy || !text.trim()} onClick={run}>
            ▶ Run
          </button>
        </div>
      </div>
      <div className="query-result">
        {error && <div className="preview-error">⚠ {error}</div>}
        {result?.kind === "ask" && <div className={`ask ${result.value ? "yes" : "no"}`}>{result.value ? "true" : "false"}</div>}
        {result?.kind === "select" && (
          <>
            <div className="preview-head">
              {result.count} row{result.count === 1 ? "" : "s"}
              {result.truncated && " (the first 500 shown)"}
            </div>
            <table className="grid">
              <thead>
                <tr>
                  {result.vars.map((v) => (
                    <th key={v}>?{v}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {result.rows.map((row, i) => (
                  <tr key={i} className={i % 2 ? "odd" : "even"}>
                    {row.map((t, j) => (
                      <td key={j}>
                        {t ? (
                          <span
                            className={showable(t.n3, t.short) ? "linkish" : ""}
                            title={showable(t.n3, t.short) ? "show in the sheet" : undefined}
                            onClick={() => showable(t.n3, t.short) && onShowInSheet(t.short)}
                          >
                            <TermView term={t} />
                          </span>
                        ) : (
                          <span className="dim">—</span>
                        )}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        )}
        {result?.kind === "triples" && (
          <>
            <div className="preview-head">
              {result.count} triple{result.count === 1 ? "" : "s"}
              {result.truncated && " (the first 500 shown)"}
            </div>
            <table className="grid">
              <tbody>
                {result.triples.map((t, i) => (
                  <tr key={t.key} className={i % 2 ? "odd" : "even"}>
                    <td>
                      <TermView term={t.s} />
                    </td>
                    <td>
                      <TermView term={t.p} />
                    </td>
                    <td>
                      <TermView term={t.o} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        )}
      </div>
    </section>
  );
}
