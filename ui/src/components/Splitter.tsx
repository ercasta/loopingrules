import { useEffect, useState, type PointerEvent } from "react";

const KEY = "lr-drawer";
const DEFAULT = 380;

/** The drawer's width in px, remembered across reloads. */
export function useDrawerWidth() {
  const [px, setPx] = useState(() => Number(localStorage.getItem(KEY)) || DEFAULT);
  useEffect(() => localStorage.setItem(KEY, String(px)), [px]);
  return {
    px,
    // the drawer ends where the strip of tabs begins
    drag: (x: number, layout: DOMRect, strip: number) =>
      setPx(Math.round(Math.min(Math.max(layout.right - strip - x, 280), layout.width * 0.7))),
    reset: () => setPx(DEFAULT),
  };
}

type Props = { title: string; onDrag: (x: number, layout: DOMRect, strip: number) => void; onReset: () => void };

/** The gap beside the drawer, which can be dragged. */
export function Splitter({ title, onDrag, onReset }: Props) {
  const move = (e: PointerEvent<HTMLDivElement>) => {
    const el = e.currentTarget;
    if (el.hasPointerCapture(e.pointerId)) {
      const layout = el.parentElement!;
      const strip = layout.querySelector<HTMLElement>(":scope > .tabs")?.offsetWidth ?? 0;
      onDrag(e.clientX, layout.getBoundingClientRect(), strip);
    }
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
