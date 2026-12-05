import { useEffect, useState, type CSSProperties, type PointerEvent } from "react";

const KEY = "lr-columns";
/** side: the right column in px; split: the sheet's share of the two others. */
const DEFAULTS = { side: 360, split: 0.55 };
const clamp = (v: number, lo: number, hi: number) => Math.min(Math.max(v, lo), hi);

/** The widths of the layout's columns, remembered across reloads. */
export function useColumns() {
  const [cols, setCols] = useState<typeof DEFAULTS>(() => {
    try {
      return { ...DEFAULTS, ...JSON.parse(localStorage.getItem(KEY) ?? "{}") };
    } catch {
      return DEFAULTS;
    }
  });
  useEffect(() => localStorage.setItem(KEY, JSON.stringify(cols)), [cols]);

  return {
    style: { "--side": `${cols.side}px`, "--left": `${cols.split}fr`, "--right": `${1 - cols.split}fr` } as CSSProperties,
    dragSide: (x: number, layout: DOMRect) =>
      setCols((c) => ({ ...c, side: Math.round(clamp(layout.right - x, 260, layout.width * 0.6)) })),
    dragSplit: (x: number, layout: DOMRect) =>
      setCols((c) => ({ ...c, split: clamp((x - layout.left) / (layout.width - c.side), 0.2, 0.8) })),
    reset: () => setCols(DEFAULTS),
  };
}

type Props = { title: string; onDrag: (x: number, layout: DOMRect) => void; onReset: () => void };

/** The gap between two columns, which can be dragged. */
export function Splitter({ title, onDrag, onReset }: Props) {
  const move = (e: PointerEvent<HTMLDivElement>) => {
    const el = e.currentTarget;
    if (el.hasPointerCapture(e.pointerId)) onDrag(e.clientX, el.parentElement!.getBoundingClientRect());
  };
  return (
    <div
      className="splitter"
      title={title}
      onPointerDown={(e) => {
        e.preventDefault();
        e.currentTarget.setPointerCapture(e.pointerId);
      }}
      onPointerMove={move}
      onDoubleClick={onReset}
    />
  );
}
