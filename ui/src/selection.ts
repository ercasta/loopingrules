import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import type { Term, Triple } from "./api";

export type Col = "s" | "p" | "o";
const COLS: Col[] = ["s", "p", "o"];

/** The thing a selected cell stands for: itself, or the row's subject for a predicate or
 * a plain value. */
export const thingAt = (t: Triple, col: Col): Term => (col === "o" && t.o.kind !== "literal" ? t.o : t.s);

type Options<T> = {
  rows: T[];
  /** Enter on the selected cell */
  onEdit: (t: T, col: Col) => void;
  onDelete: (t: T) => void;
};

/** A selected cell, moved with the arrows. It stays on its triple when the rows change,
 * and goes to the nearest row if that triple disappears. */
export function useSelection<T extends Triple>({ rows, onEdit, onDelete }: Options<T>) {
  const [sel, setSel] = useState<{ key: string; col: Col; index: number } | null>(null);
  const wrap = useRef<HTMLDivElement>(null);

  let index = sel ? rows.findIndex((t) => t.key === sel.key) : -1;
  if (sel && index < 0) index = Math.min(sel.index, rows.length - 1);
  const row: T | undefined = sel ? rows[index] : undefined;
  const col = sel?.col ?? "s";

  useEffect(() => {
    if (sel && row && (row.key !== sel.key || index !== sel.index)) setSel({ key: row.key, col: sel.col, index });
  }, [rows]);

  const select = (i: number, c: Col) => {
    const t = rows[i];
    if (t) setSel({ key: t.key, col: c, index: i });
  };

  useEffect(() => {
    wrap.current?.querySelector("td.sel")?.scrollIntoView({ block: "nearest" });
  }, [sel?.key, sel?.col]);

  /** how many rows a screenful holds, under the sticky header and keeping one in common */
  const page = () => {
    const el = wrap.current;
    const height = el?.querySelector("tbody tr")?.getBoundingClientRect().height;
    return el && height ? Math.max(1, Math.floor(el.clientHeight / height) - 2) : 10;
  };
  const move = (by: number) => select(row ? Math.max(0, Math.min(rows.length - 1, index + by)) : 0, col);

  const onKeyDown = (e: KeyboardEvent) => {
    // keys typed in the row being edited are its own
    if (e.target !== wrap.current || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      move(e.key === "ArrowDown" ? 1 : -1);
    } else if (e.key === "PageDown" || e.key === "PageUp") {
      move(e.key === "PageDown" ? page() : -page());
    } else if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
      select(row ? index : 0, COLS[Math.max(0, Math.min(2, COLS.indexOf(col) + (e.key === "ArrowRight" ? 1 : -1)))]);
    } else if (e.key === "Escape") {
      setSel(null);
    } else if (e.key === "Enter" && row) {
      onEdit(row, col);
    } else if (e.key === "Delete" && row && !e.repeat) {
      onDelete(row);
    } else {
      return;
    }
    e.preventDefault();
  };

  return {
    row,
    col,
    wrap,
    onKeyDown,
    /** select a cell without taking the keyboard */
    select,
    /** select a clicked cell, and take the keyboard */
    click: (i: number, c: Col) => {
      select(i, c);
      wrap.current?.focus({ preventScroll: true });
    },
    focus: () => wrap.current?.focus({ preventScroll: true }),
  };
}
