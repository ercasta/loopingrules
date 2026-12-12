import { useEffect, useState } from "react";
import { api, type PasteResult } from "../api";

type Props = {
  /** into the model (definitions, D39) instead of the sheet */
  model: boolean;
  /** text to start from, e.g. a template for a new definition */
  initial?: string;
  force: boolean;
  /** the runtime NL input this draft came from, recorded for the lexicon learner */
  nl?: { text: string; focus?: string | null };
  onClose: () => void;
  onError: (e: unknown) => void;
};

/** Paste Turtle (D40): checked as you type (what would be added, the violations it would
 * cause), then added as one undoable edit. The model's and the sheet's prefixes are known. */
export function PasteDialog({ model, initial, force, nl, onClose, onError }: Props) {
  const [text, setText] = useState(initial ?? "");
  const [check, setCheck] = useState<PasteResult | { error: string } | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!text.trim()) return setCheck(null);
    const t = window.setTimeout(() => {
      api.paste(text, model, true, force, nl).then(setCheck, (e) => setCheck({ error: e instanceof Error ? e.message : String(e) }));
    }, 350);
    return () => window.clearTimeout(t);
  }, [text, model, force]);

  const add = async () => {
    setBusy(true);
    try {
      await api.paste(text, model, false, force, nl);
      onClose();
    } catch (e) {
      onError(e);
    } finally {
      setBusy(false);
    }
  };

  const ok = check && !("error" in check) && check.count > 0;
  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal literal-editor" onClick={(e) => e.stopPropagation()}>
        <header>
          <b>Paste Turtle</b>
          <span className="dim">
            {model ? "into the model: new definitions go to their files" : "into the sheet: one undoable edit"}
          </span>
        </header>
        <textarea
          value={text}
          spellCheck={false}
          autoFocus
          placeholder={model ? 'ex:myOp a lr:Operation ;\n  lr:where "?x a ex:Thing" ;\n  lr:insert "?x ex:seen true" .' : "ex:a a ex:Thing ; ex:name \"a\" ."}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && (e.ctrlKey || e.metaKey) && ok) add();
            if (e.key === "Escape") onClose();
          }}
        />
        <div className="preview">
          {!check && <div className="dim">Prefixes of the model and the sheet are already declared.</div>}
          {check && "error" in check && <div className="preview-error">⚠ {check.error}</div>}
          {check && !("error" in check) && (
            <>
              <div className="preview-head">
                {check.count === 0 ? "nothing new to add" : `${check.count} triple${check.count === 1 ? "" : "s"} to add`}
              </div>
              {(check.violations ?? []).map((v, i) => (
                <div key={i} className="preview-error">
                  would break: {v.focus} {v.path ?? ""} {v.message || v.component}
                </div>
              ))}
              {(check.triples ?? []).slice(0, 100).map((t) => (
                <div key={t.key} className="ins">
                  + {t.s.short} {t.p.short} {t.o.short}
                </div>
              ))}
            </>
          )}
        </div>
        <footer>
          <span className="dim">Ctrl+Enter adds · Esc cancels</span>
          <button className="btn ghost" onClick={onClose}>
            Cancel
          </button>
          <button className="btn primary" disabled={busy || !ok} onClick={add}>
            Add
          </button>
        </footer>
      </div>
    </div>
  );
}
