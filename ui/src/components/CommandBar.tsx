import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { api, type Application } from "../api";
import { autopilotPick, HIDDEN_BINDINGS, ranked } from "../ranking";
import { TermView, TripleLine } from "./TermView";

type Props = {
  apps: Application[];
  loading: boolean;
  onError: (e: unknown) => void;
};

const bindings = (a: Application) => Object.entries(a.bindings).filter(([k]) => !HIDDEN_BINDINGS.has(k));

/** What an application can be found by: its operation and the values it binds. */
const haystack = (a: Application) =>
  [a.operation, ...Object.values(a.bindings).map((b) => b.short)].join(" ").toLowerCase();

const reason = (a: Application) => a.violations.map((v) => v.message || v.component).join("; ");

function Call({ a }: { a: Application }) {
  return (
    <>
      <span className="op">{a.operation}</span>
      {bindings(a).map(([k, v]) => (
        <span key={k} className="chip">
          <span className="var">?{k}</span> <TermView term={v} />
        </span>
      ))}
    </>
  );
}

/** The operations as one row: type to filter the applications (the matches of the
 * operations, not calls with free arguments), see what the highlighted one would change,
 * and press Enter to apply it. */
export function CommandBar({ apps, loading, onError }: Props) {
  const [text, setText] = useState("");
  const [open, setOpen] = useState(false);
  const [index, setIndex] = useState(0);
  const [busy, setBusy] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const list = useRef<HTMLUListElement>(null);

  const pick = useMemo(() => autopilotPick(apps), [apps]);
  const found = useMemo(() => {
    const words = text.toLowerCase().split(/\s+/).filter(Boolean);
    return ranked(apps).filter((a) => words.every((w) => haystack(a).includes(w)));
  }, [apps, text]);
  const current: Application | undefined = found[Math.min(index, found.length - 1)];

  useEffect(() => setIndex(0), [text, apps]);
  useEffect(() => {
    list.current?.querySelector(".on")?.scrollIntoView({ block: "nearest" });
  }, [index, open]);

  const apply = async (a: Application | undefined) => {
    if (!a?.valid || busy || loading) return; // while loading, the list may be out of date
    setBusy(true);
    try {
      await api.apply(a.id);
      setText("");
      input.current?.blur();
    } catch (e) {
      onError(e);
    } finally {
      setBusy(false);
    }
  };

  const onKeyDown = (e: KeyboardEvent) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const step = e.key === "ArrowDown" ? 1 : -1;
      setOpen(true);
      setIndex((i) => Math.max(0, Math.min(i + step, found.length - 1)));
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (open) apply(current);
      else setOpen(true);
    } else if (e.key === "Escape") {
      input.current?.blur();
    }
  };

  return (
    <div className="command-bar">
      <div className="command-row">
        <span className="glyph">⚡</span>
        <input
          ref={input}
          value={text}
          placeholder="Apply an operation: type its name or a value…   ( / )"
          aria-label="Apply an operation"
          spellCheck={false}
          onChange={(e) => {
            setText(e.target.value);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          onClick={() => setOpen(true)}
          onBlur={() => setOpen(false)}
          onKeyDown={onKeyDown}
        />
        {loading && <span className="spinner" />}
        <span className="command-next">
          {pick ? (
            <>
              <span className="dim">autopilot's pick:</span> <Call a={pick} />
            </>
          ) : (
            <span className="dim">nothing to apply</span>
          )}
        </span>
      </div>
      {open && (
        // keeping the mouse from taking the focus keeps the list open while using it
        <div className="command-menu" onMouseDown={(e) => e.preventDefault()}>
          <ul ref={list} role="listbox">
            {found.length === 0 && <li className="empty">No application matches.</li>}
            {found.map((a, i) => (
              <li
                key={a.id}
                role="option"
                aria-selected={a === current}
                className={`${a === current ? "on" : ""} ${a.valid ? "" : "blocked"}`}
                onMouseEnter={() => setIndex(i)}
                onClick={() => apply(a)}
              >
                <Call a={a} />
                {a.noop && <span className="noop">■ stop</span>}
                {pick?.id === a.id && <span className="pick">★</span>}
                {!a.valid && <span className="why">⛔ {reason(a)}</span>}
              </li>
            ))}
          </ul>
          {current && (
            <div className="command-preview">
              <div className="delta">
                {current.deletes.map((t) => (
                  <div key={"-" + t.key} className="del">
                    <span className="sign">−</span>
                    <TripleLine {...t} />
                  </div>
                ))}
                {current.inserts.map((t) => (
                  <div key={"+" + t.key} className="ins">
                    <span className="sign">+</span>
                    <TripleLine {...t} />
                  </div>
                ))}
              </div>
              <div className="dim">
                {current.noop ? "Changes nothing. " : ""}
                {current.valid ? "Enter applies · Esc closes" : "Blocked: it can't be applied."}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
