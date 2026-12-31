"""The geometry vocabulary: a position word -> a cell (`doc/notes/router.md` §7).

A person rarely names a cell by its coordinate ("c 0 3"): they name a **position** -- "the upper left
corner", "the second column". The words are the **grid pack's** data, exposed as an **axis**:

```turtle
gd:column a lr:Axis ; lr:coordinate gd:x ; lr:lowWord "left" ; lr:highWord "right" .
gd:row    a lr:Axis ; lr:coordinate gd:y ; lr:lowWord "bottom" ; lr:highWord "top" .
```

An axis names the coordinate a cell carries (`lr:coordinate`), a word for its **kind** (its own label,
"row" / "column"), and a word for each **end** (`lr:lowWord` / `lr:highWord`). This module reads that
data and **composes** the words into a cell: it constrains each named axis to the end (or the ordinal)
the words give and keeps the cells that satisfy every constraint. One cell that satisfies them all is
a **land**; none or several is an **ask** (never a guess) -- so "the top row" (a whole row) lands
nothing, and "the upper left corner" (the top end of the row axis and the left end of the column axis)
lands on one cell.

The structure is the engine's own (`lr:Axis`), the words are the pack's, so this reader names no
domain -- the pack supplies the axes. It is the **local parse's** geometry step, beside `nl.py`: where
`_match_term` matches a cell by its name, `locate` matches one by a position.
"""

from __future__ import annotations

from dataclasses import dataclass

from rdflib import RDF, URIRef

from . import mapping
from .vocab import LR

# The order words a coordinate alone cannot express ("the second column"). `last` means the far end.
_ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6,
             "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10, "last": -1}
# the middle of an axis: a word, so it may sit beside the axis kind ("the middle column").
_MIDDLE = {"middle", "mid", "centre", "center"}


def _norm(text: str) -> str:
    return " " + " ".join("".join(ch if ch.isalnum() else " " for ch in str(text).lower()).split()) + " "


@dataclass
class Axis:
    """A coordinate a cell carries, with the words that name it: its kind and its two ends."""

    predicate: URIRef
    words: list[str]        # the axis kind's words ("column", "row")
    low: list[str]          # the low end's words ("left", "bottom")
    high: list[str]         # the high end's words ("right", "top")


def axes(graphs) -> list[Axis]:
    """The axes the packs declare (`lr:Axis`), one per coordinate predicate, in a stable order."""
    seen: set = set()
    out: list[Axis] = []
    for g in graphs:
        for a in g.subjects(RDF.type, LR.Axis):
            if not isinstance(a, URIRef):
                continue
            pred = g.value(a, LR.coordinate)
            if not isinstance(pred, URIRef):
                pred = a
            if pred in seen:
                continue
            seen.add(pred)
            out.append(Axis(pred,
                            mapping.surfaces(graphs, a),
                            [str(o) for o in g.objects(a, LR.lowWord)],
                            [str(o) for o in g.objects(a, LR.highWord)]))
    return sorted(out, key=lambda a: str(a.predicate))


@dataclass
class _Constraint:
    axis: Axis
    kind: str               # "low" | "high" | "middle" | "ordinal"
    n: int | None           # the ordinal's index (1-based; -1 = last), else None
    words: list[str]        # the words that cued it (the evidence)


def _find(toks: list[str], words: list[str]) -> str | None:
    """The longest word of `words` present as a whole token, or None ('up' does not match 'upper')."""
    hits = [w for w in words if _norm(w).strip() in toks]
    return max(hits, key=len) if hits else None


def _ordinal(toks: list[str], words: list[str]) -> tuple[int, str] | None:
    """An order word beside the axis kind: "the second column", "column two". Returns (n, word)."""
    for i, tok in enumerate(toks):
        if tok not in {_norm(w).strip() for w in words}:
            continue
        for j in (i - 1, i + 1):
            if not 0 <= j < len(toks):
                continue
            if toks[j] in _ORDINALS:
                return _ORDINALS[toks[j]], toks[j]
            if toks[j].isdigit():
                return int(toks[j]), toks[j]
            if toks[j] in _MIDDLE:
                return 0, toks[j]        # 0 marks the middle (not a 1-based ordinal)
    return None


def _constraints(axes_: list[Axis], toks: list[str]) -> list[_Constraint] | None:
    """The constraints the words give: an end or an ordinal per axis. None = a contradiction."""
    out: list[_Constraint] = []
    for axis in axes_:
        low, high = _find(toks, axis.low), _find(toks, axis.high)
        if low and high:
            return None                                  # "left right": contradictory, an ask
        if low or high:
            out.append(_Constraint(axis, "low" if low else "high", None, [low or high]))
            continue
        got = _ordinal(toks, axis.words)
        if got is not None:
            n, word = got
            out.append(_Constraint(axis, "middle" if n == 0 else "ordinal",
                                   None if n == 0 else n, [word]))
    return out


def _coord(graphs, instance, predicate) -> int | None:
    """The whole-number coordinate `instance` carries on `predicate`, or None."""
    for g in graphs:
        v = g.value(instance, predicate)
        if v is not None:
            try:
                return int(v)
            except (TypeError, ValueError):
                return None
    return None


def _values(graphs, instances, predicate) -> list[int]:
    """The whole-number coordinate each instance carries on `predicate`, sorted."""
    return sorted({v for v in (_coord(graphs, i, predicate) for i in instances) if v is not None})


def _allowed(values: list[int], c: _Constraint) -> set:
    if c.kind == "low":
        return {values[0]}
    if c.kind == "high":
        return {values[-1]}
    if c.kind == "middle":
        return {values[len(values) // 2]}
    i = len(values) - 1 if c.n == -1 else c.n - 1
    return {values[i]} if 0 <= i < len(values) else set()


def locate(graphs, instances, sentence_norm: str) -> list[tuple]:
    """Compose a **position** in the sentence into the cell that satisfies it: `[(cell, span)]`.

    Nothing to compose (no axis word, or no candidate cells) -> `[]`, so a name match stands. A
    contradiction, or a position that leaves several cells ("the top row"), -> `[]` too: the caller's
    empty result is the **ask** -- a position is composed into **a cell**, never a row or a column
    (`doc/notes/router.md` §4).
    """
    insts = list(instances)
    axes_ = axes(graphs)
    if not insts or not axes_:
        return []
    cons = _constraints(axes_, str(sentence_norm).split())
    if not cons:
        return []
    keep = list(insts)
    spans: list[str] = []
    for c in cons:
        values = _values(graphs, keep, c.axis.predicate)
        allowed = _allowed(values, c) if values else set()
        if not allowed:
            return []
        keep = [i for i in keep if _coord(graphs, i, c.axis.predicate) in allowed]
        if not keep:
            return []
        spans.extend(c.words)
    if len(keep) != 1:
        return []
    toks = str(sentence_norm).split()
    words = sorted(dict.fromkeys(spans),
                   key=lambda w: toks.index(_norm(w).strip()) if _norm(w).strip() in toks else len(toks))
    return [(keep[0], " ".join(words))]
