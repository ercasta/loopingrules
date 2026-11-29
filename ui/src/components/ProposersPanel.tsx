import { api, type Proposer, type TickReport } from "../api";

type Props = {
  proposers: Proposer[];
  report: TickReport | null;
  onError: (e: unknown) => void;
};

const pct = (p: number) => (p >= 0.995 ? "100%" : p < 0.01 ? "<1%" : `${Math.round(p * 100)}%`);

/** The proposers (D35-D37): their status, approving their code, and the last tick's proposals. */
export function ProposersPanel({ proposers, report, onError }: Props) {
  return (
    <>
      <header className="panel-head">
        <h2>
          <span className="glyph">⚑</span> Proposers
        </h2>
      </header>
      <div className="proposers">
        {proposers.map((p) => {
          const ready = p.status === "ready";
          return (
            <div key={p.iri} className={`proposer ${ready ? "ready" : "blocked"}`}>
              <div className="pname">
                <span className={`dot ${ready ? "on" : "off"}`} />
                {p.name}
                <span
                  className="layer"
                  title={
                    p.kind === "query"
                      ? "a SPARQL CONSTRUCT run by the engine (D36)"
                      : `code: ${p.implementation ?? "registered by the host"} (D37)`
                  }
                >
                  {p.kind}
                </span>
                {p.inputs.length > 0 && (
                  <span className="layer" title={`reads the proposals of: ${p.inputs.join(", ")} (D36)`}>
                    ← {p.inputs.join(", ")}
                  </span>
                )}
                {p.layer && (
                  <span className="layer" title={`from the ${p.layer} pack (layers/${p.layer}/)`}>
                    ⧉ {p.layer}
                  </span>
                )}
              </div>
              {p.status === "needs approval" ? (
                <div className="approve-code">
                  <span>
                    Runs <code title={p.file ?? undefined}>{p.implementation}</code> from{" "}
                    {p.layer ? <code>layers/{p.layer}/</code> : "the project folder"}.
                  </span>
                  <button
                    className="btn small good"
                    title={`Trust this file for this project (sha256 ${p.sha256?.slice(0, 12)}…). A changed file asks again.`}
                    onClick={() => api.approveProposer(p.name).catch(onError)}
                  >
                    Allow
                  </button>
                </div>
              ) : !ready ? (
                <div className="pstatus bad">{p.status}</div>
              ) : p.approved ? (
                <div className="pstatus">
                  <span className="trusted">approved</span> <code>{p.implementation}</code>
                  <button className="icon" title="Revoke the approval" onClick={() => api.revokeProposer(p.name).catch(onError)}>
                    ×
                  </button>
                </div>
              ) : null}
            </div>
          );
        })}
      </div>
      {report && (
        <div className="report">
          <div className="report-head">
            Last tick (#{report.tick}): consulted {report.consulted.join(", ")}
          </div>
          {report.errors.map((e, i) => (
            <div key={i} className="report-error">
              ⚠ {e}
            </div>
          ))}
          <ol className="records">
            {report.records.map((r, i) => (
              <li key={i} className={r.status === "chosen" ? "chosen" : r.status.startsWith("invalid") ? "invalid" : ""}>
                <span className="who">{r.proposer}</span>
                <span className="what" title={r.status}>
                  {r.operation}
                  {Object.keys(r.bindings).length > 0 && (
                    <span className="lb">
                      {Object.entries(r.bindings)
                        .map(([k, v]) => `?${k}=${v}`)
                        .join(" ")}
                    </span>
                  )}
                </span>
                <span className="prob">{pct(r.probability)}</span>
                <span className="st">{r.status === "chosen" ? "✓" : r.status.startsWith("invalid") ? "✗" : "·"}</span>
              </li>
            ))}
            {report.records.length === 0 && <li className="empty">No proposals reached the selection.</li>}
          </ol>
        </div>
      )}
    </>
  );
}
