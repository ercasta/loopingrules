import { useState, type KeyboardEvent } from "react";
import { api, type Term, type Triple } from "../api";

type Props = {
  triple: Triple;
  rownum: number;
  force: boolean;
  /** the column to put the cursor in */
  focus: "s" | "p" | "o";
  onClose: () => void;
  onError: (e: unknown) => void;
};

/** A string is edited as its text, without quotes; other terms as typed in the add row. */
const isText = (t: Term) => t.kind === "literal" && (!t.datatype || t.datatype === "xsd:string");
const written = (t: Term) => (t.kind === "literal" ? (t.datatype === "xsd:integer" || t.datatype === "xsd:boolean" ? (t.value ?? "") : t.n3) : t.short);

/** A sheet row being edited: Enter saves (one undoable edit), Esc cancels. */
export function RowEditor({ triple, rownum, force, focus, onClose, onError }: Props) {
  const text = isText(triple.o);
  const before = { s: written(triple.s), p: written(triple.p), o: text ? (triple.o.value ?? "") : written(triple.o) };
  const [draft, setDraft] = useState(before);
  const [busy, setBusy] = useState(false);

  const save = async () => {
    const change: { s?: string; p?: string; o?: string; text?: string } = {};
    if (draft.s !== before.s) change.s = draft.s;
    if (draft.p !== before.p) change.p = draft.p;
    if (draft.o !== before.o) change[text ? "text" : "o"] = draft.o;
    if (Object.keys(change).length === 0) return onClose();
    setBusy(true);
    try {
      await api.changeTriple(triple, change, force);
      onClose();
    } catch (e) {
      onError(e);
      setBusy(false);
    }
  };

  const onKeyDown = (e: KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      if (!busy) save();
    } else if (e.key === "Escape") {
      onClose();
    }
  };

  const field = (k: "s" | "p" | "o", label: string) => {
    const props = {
      value: draft[k],
      "aria-label": label,
      autoFocus: focus === k,
      spellCheck: false,
      onKeyDown,
      onChange: (e: { target: { value: string } }) => setDraft((d) => ({ ...d, [k]: e.target.value })),
    };
    // text may have several lines: Shift+Enter adds one
    return k === "o" && text ? <textarea rows={Math.min(6, draft.o.split(String.fromCharCode(10)).length)} {...props} /> : <input {...props} />;
  };

  return (
    <tr className="editing">
      <td className="rownum">{rownum}</td>
      <td>{field("s", "subject")}</td>
      <td>{field("p", "predicate")}</td>
      <td>{field("o", "object")}</td>
      <td className="act">
        <button className="icon" title="Save (Enter)" disabled={busy} onClick={save}>
          ✓
        </button>
        <button className="icon" title="Cancel (Esc)" onClick={onClose}>
          ↶
        </button>
      </td>
    </tr>
  );
}
