import { useEffect, useMemo, useRef, useState } from "react";
import type { Term, Triple } from "../api";

const RDF_TYPE = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>";

/** A thing the sheet knows about: a subject, or a resource used as an object. */
export type Thing = { term: Term; types: string[]; label: string; uses: number };

/** Every resource in the sheet (and the knowledge) with its types and a readable label. */
export function thingsIn(triples: Triple[]): Thing[] {
  const by = new Map<string, Thing>();
  const get = (t: Term) => {
    let x = by.get(t.n3);
    if (!x) by.set(t.n3, (x = { term: t, types: [], label: "", uses: 0 }));
    return x;
  };
  for (const t of triples) {
    const s = get(t.s);
    s.uses++;
    if (t.p.n3 === RDF_TYPE && t.o.kind === "uri") s.types.push(t.o.short);
    else if (t.o.kind === "literal" && !s.label && /(label|name|title)$/i.test(t.p.short)) s.label = t.o.value ?? "";
    if (t.o.kind === "uri") get(t.o).uses++;
  }
  return [...by.values()].filter((x) => x.term.kind === "uri");
}

type Props = {
  things: Thing[];
  /** the class the shape expects, if any: things of that class come first */
  cls?: string;
  onPick: (term: Term) => void;
  onClose: () => void;
};

/** A modal to find the thing a triple points to: type to narrow by name, label or type. */
export function LinkPicker({ things, cls, onPick, onClose }: Props) {
  const [q, setQ] = useState("");
  const [onlyClass, setOnlyClass] = useState(!!cls);
  const [active, setActive] = useState(0);
  const list = useRef<HTMLUListElement>(null);

  const shown = useMemo(() => {
    const words = q.toLowerCase().split(/\s+/).filter(Boolean);
    const fits = (x: Thing) => {
      const hay = `${x.term.short} ${x.term.value ?? ""} ${x.label} ${x.types.join(" ")}`.toLowerCase();
      return words.every((w) => hay.includes(w));
    };
    return things
      .filter((x) => (!onlyClass || !cls || x.types.includes(cls)) && fits(x))
      .sort((a, b) => b.uses - a.uses || a.term.short.localeCompare(b.term.short))
      .slice(0, 200);
  }, [things, q, onlyClass, cls]);

  useEffect(() => setActive(0), [q, onlyClass]);
  useEffect(() => {
    list.current?.querySelector(".active")?.scrollIntoView({ block: "nearest" });
  }, [active]);

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Escape") onClose();
    else if (e.key === "ArrowDown") {
      e.preventDefault();
      setActive((a) => Math.min(shown.length - 1, a + 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((a) => Math.max(0, a - 1));
    } else if (e.key === "Enter" && shown[active]) {
      e.preventDefault();
      onPick(shown[active].term);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal link-picker" onClick={(e) => e.stopPropagation()} onKeyDown={onKeyDown}>
        <header>
          <b>Find a thing</b>
          {cls && (
            <label className="dim">
              <input type="checkbox" checked={onlyClass} onChange={(e) => setOnlyClass(e.target.checked)} /> only {cls}
            </label>
          )}
        </header>
        <input
          autoFocus
          spellCheck={false}
          placeholder="name, label or type…"
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
        <ul ref={list}>
          {shown.map((x, i) => (
            <li
              key={x.term.n3}
              className={i === active ? "active" : ""}
              onMouseEnter={() => setActive(i)}
              onClick={() => onPick(x.term)}
            >
              <span className="v">{x.term.short}</span>
              {x.label && <span className="label">{x.label}</span>}
              <span className="types">{x.types.join(" ")}</span>
            </li>
          ))}
          {shown.length === 0 && <li className="none">nothing matches</li>}
        </ul>
        <footer>
          <span className="dim">↑↓ choose · Enter picks · Esc cancels</span>
          <button className="btn ghost" onClick={onClose}>
            Cancel
          </button>
        </footer>
      </div>
    </div>
  );
}
