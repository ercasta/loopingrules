import { useEffect, useState } from "react";
import { api, type ModelTriple, type Preview } from "../api";

type Props = {
  triple: ModelTriple;
  force: boolean;
  onClose: () => void;
  onError: (e: unknown) => void;
};

/** Edit a definition's literal (a SPARQL fragment, a label...) with a live preview of
 * what the draft would do on the current sheet (D39). Saving rewrites the definition in
 * its file; a model that doesn't load isn't saved. */
export function LiteralEditor({ triple, force, onClose, onError }: Props) {
  const original = triple.o.value ?? "";
  const [text, setText] = useState(original);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const t = window.setTimeout(() => {
      api.preview(triple.s.n3, triple.p.n3, text).then(setPreview, (e) => setPreview({ error: String(e) }));
    }, 350);
    return () => window.clearTimeout(t);
  }, [text, triple.s.n3, triple.p.n3]);

  const save = async () => {
    setBusy(true);
    try {
      await api.modelEdit(
        [{ s: triple.s.n3, p: triple.p.n3, o: JSON.stringify(text) }],
        [{ s: triple.s.n3, p: triple.p.n3, o: triple.o.n3 }],
        force,
      );
      onClose();
    } catch (e) {
      onError(e);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal literal-editor" onClick={(e) => e.stopPropagation()}>
        <header>
          <b>{triple.s.short}</b> <span className="dim">{triple.p.short}</span>
          {triple.file && <span className="file-tag">◆ {triple.file}</span>}
        </header>
        <textarea
          value={text}
          spellCheck={false}
          autoFocus
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) save();
            if (e.key === "Escape") onClose();
          }}
        />
        <div className="preview">
          <PreviewView p={preview} />
        </div>
        <footer>
          <span className="dim">Ctrl+Enter saves into {triple.file ?? "its file"} · Esc cancels</span>
          <button className="btn ghost" onClick={onClose}>
            Cancel
          </button>
          <button className="btn primary" disabled={busy || text === original || !!preview?.error} onClick={save}>
            Save
          </button>
        </footer>
      </div>
    </div>
  );
}

function PreviewView({ p }: { p: Preview | null }) {
  if (!p) return <div className="dim">…</div>;
  if (p.error) return <div className="preview-error">⚠ {p.error}</div>;
  if (p.note) return <div className="dim">{p.note}</div>;
  if (p.kind === "operation") {
    return (
      <>
        <div className="preview-head">
          {p.count === 0 ? "matches nothing right now" : `${p.count} application${p.count === 1 ? "" : "s"} right now`}
        </div>
        {(p.applications ?? []).map((a) => (
          <div key={a.id} className={`preview-app ${a.valid ? "" : "invalid"}`}>
            <code>
              {Object.entries(a.bindings)
                .map(([k, v]) => `?${k}=${v.short}`)
                .join(" ") || "(no parameters)"}
            </code>
            {a.deletes.map((t) => (
              <div key={"-" + t.key} className="del">
                − {t.s.short} {t.p.short} {t.o.short}
              </div>
            ))}
            {a.inserts.map((t) => (
              <div key={"+" + t.key} className="ins">
                + {t.s.short} {t.p.short} {t.o.short}
              </div>
            ))}
            {!a.valid && <div className="preview-error">{a.violations.map((v) => v.message).join("; ")}</div>}
          </div>
        ))}
      </>
    );
  }
  if (p.kind === "judge") {
    return (
      <>
        <div className="preview-head">{p.count} derived triple{p.count === 1 ? "" : "s"}</div>
        {(p.triples ?? []).map((t) => (
          <div key={t.key} className="ins">
            ƒ {t.s.short} {t.p.short} {t.o.short}
          </div>
        ))}
      </>
    );
  }
  if (p.kind === "controller" || p.kind === "action") {
    return (
      <>
        <div className="preview-head">its score on {p.count} current candidate{p.count === 1 ? "" : "s"}</div>
        {(p.scores ?? []).map((x, i) => (
          <div key={i} className="preview-score">
            <code>
              {x.operation}{" "}
              {Object.entries(x.bindings)
                .map(([k, v]) => `?${k}=${v}`)
                .join(" ")}
            </code>
            <b className={x.score > 0 ? "pos" : x.score < 0 ? "neg" : ""}>{x.score > 0 ? `+${x.score}` : x.score}</b>
          </div>
        ))}
      </>
    );
  }
  if (p.kind === "shape") {
    return (
      <>
        <div className="preview-head">
          {p.count === 0 ? "the sheet conforms to this shape" : `${p.count} violation${p.count === 1 ? "" : "s"} in the sheet`}
        </div>
        {(p.violations ?? []).map((v, i) => (
          <div key={i} className="preview-error">
            {v.focus} {v.path ?? ""}: {v.message || v.component}
          </div>
        ))}
      </>
    );
  }
  if (p.kind === "proposer") {
    return (
      <>
        <div className="preview-head">{p.count} proposal{p.count === 1 ? "" : "s"} (with no input proposals)</div>
        {(p.proposals ?? []).map((x, i) => (
          <div key={i}>
            <code>
              {x.operation}{" "}
              {Object.entries(x.bindings)
                .map(([k, v]) => `?${k}=${v}`)
                .join(" ")}
            </code>
          </div>
        ))}
      </>
    );
  }
  return null;
}
