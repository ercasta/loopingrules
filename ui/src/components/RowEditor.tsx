import { useEffect, useState, type KeyboardEvent } from "react";
import { api, type Term, type Triple } from "../api";
import { LinkPicker, type Thing } from "./LinkPicker";

type Props = {
  triple: Triple;
  rownum: number;
  force: boolean;
  /** the things the sheet knows, for finding what an object points to */
  things: Thing[];
  /** the column to put the cursor in */
  focus: "s" | "p" | "o";
  onClose: () => void;
  onError: (e: unknown) => void;
};

/** A string is edited as its text, without quotes; other terms as typed in the add row. */
const isText = (t: Term) => t.kind === "literal" && (!t.datatype || t.datatype === "xsd:string");
const written = (t: Term) => (t.kind === "literal" ? (t.datatype === "xsd:integer" || t.datatype === "xsd:boolean" ? (t.value ?? "") : t.n3) : t.short);

/** A sheet row being edited: Enter saves (one undoable edit), Esc cancels. */
export function RowEditor({ triple, rownum, force, things, focus, onClose, onError }: Props) {
  const text = isText(triple.o);
  const before = { s: written(triple.s), p: written(triple.p), o: text ? (triple.o.value ?? "") : written(triple.o) };
  const [draft, setDraft] = useState(before);
  const [busy, setBusy] = useState(false);
  const [picking, setPicking] = useState(false);
  // the class the shape expects for this predicate, to put its things first in the picker
  const [cls, setCls] = useState<string | undefined>(undefined);
  useEffect(() => {
    api.suggest("o", triple.s.short, triple.p.short, "").then((r) => setCls(r.constraint.class), () => {});
  }, []);
  const link = !text && !/^["+\-\d]/.test(draft.o.trim()) && triple.o.kind !== "literal";

  // A changed name can be changed everywhere it's used. By default for the subject; not
  // for the object, where a new value usually means pointing at something else.
  const [rename, setRename] = useState({ s: true, o: false });
  const [uses, setUses] = useState<Partial<Record<"s" | "o", Awaited<ReturnType<typeof api.uses>>>>>({});
  useEffect(() => {
    for (const k of ["s", "o"] as const) {
      if (triple[k].kind !== "literal") api.uses(triple[k].n3).then((u) => setUses((all) => ({ ...all, [k]: u })), onError);
    }
  }, []);
  /** the renames on offer: a changed name that is used by more than this triple */
  const offered = (["s", "o"] as const).filter((k) => {
    const u = uses[k];
    return u && draft[k] !== before[k] && u.properties + u.references + u.elsewhere.length > 1;
  });

  const save = async () => {
    const change: { s?: string; p?: string; o?: string; text?: string } = {};
    if (draft.s !== before.s) change.s = draft.s;
    if (draft.p !== before.p) change.p = draft.p;
    if (draft.o !== before.o) change[text ? "text" : "o"] = draft.o;
    if (Object.keys(change).length === 0) return onClose();
    setBusy(true);
    const asked = { ...change, rename: offered.filter((k) => rename[k]) };
    try {
      try {
        await api.changeTriple(triple, asked, force);
      } catch (e) {
        const taken = e instanceof Error && e.message.startsWith("already in use");
        if (!taken) throw e;
        if (!window.confirm(`${(e as Error).message}. Merge the two into one thing?`)) return setBusy(false);
        await api.changeTriple(triple, { ...asked, merge: true }, force);
      }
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
    <>
    <tr className="editing">
      <td className="rownum">{rownum}</td>
      <td>{field("s", "subject")}</td>
      <td>{field("p", "predicate")}</td>
      <td>
        {field("o", "object")}
        {link && (
          <button type="button" className="icon link-find" title="Find the thing to point to" onClick={() => setPicking(true)}>
            🔎
          </button>
        )}
        {picking && (
          <LinkPicker
            things={things}
            cls={cls}
            onPick={(t) => {
              setDraft((d) => ({ ...d, o: t.short }));
              setPicking(false);
            }}
            onClose={() => setPicking(false)}
          />
        )}
      </td>
      <td className="act">
        <button className="icon" title="Save (Enter)" disabled={busy} onClick={save}>
          ✓
        </button>
        <button className="icon" title="Cancel (Esc)" onClick={onClose}>
          ↶
        </button>
      </td>
    </tr>
    {offered.map((k) => (
      <tr key={k} className="editing rename">
        <td />
        <td colSpan={4}>
          <label>
            <input
              type="checkbox"
              checked={rename[k]}
              onChange={(e) => setRename((r) => ({ ...r, [k]: e.target.checked }))}
              onKeyDown={onKeyDown}
            />
            Rename <b>{before[k]}</b> everywhere ({uses[k]!.properties} properties, {uses[k]!.references} references)
          </label>
          {rename[k] && uses[k]!.elsewhere.length > 0 && (
            <span className="warn-text">⚠ also mentioned, and not changed, in: {uses[k]!.elsewhere.join(", ")}</span>
          )}
        </td>
      </tr>
    ))}
    </>
  );
}
