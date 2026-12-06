"""The activity log: one durable record per decision (designs D49/D50, `doc/agent_net.md` §7).

The training data a learned rescorer is fit from. Kept **beside the trust file** — by default
`~/.loopingrules/activity.jsonl`, overridable with `LR_ACTIVITY` (trust is `LR_TRUST`, D10) —
so it is personal rather than part of the project, and survives both "delete `.lr/` to start
over" (D17) and copying the project. Each record is tagged with its project's path, so one file
holds many projects.

Nothing is written when the project isn't persistent — so `lr check`, which "starts fresh and
writes nothing" (D29), writes nothing here either.

A record holds, for one decision:
- `source`: `manual` (the clean, user-driven signal) or `autopilot`;
- `choice`: the applied application (operation IRI, bindings, no-op);
- `support`: the **full** applicable set at that moment — every candidate, not only the ones
  an agent surfaced, so the data isn't biased by the current assembly (§7);
- `model`: a fingerprint of the authored files (the model version) — editing an operation
  changes it, so a learned assembly can be pinned and refit (§7);
- `journal_tx` and `state`: the context's reference. The journal is a deterministic replay,
  so the context is `seed + journal[:journal_tx]`; `state` (a sheet fingerprint) detects a
  journal that was reset (`.lr/` deleted, D17).
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

FILE = "activity.jsonl"


def default_path(trust_path=None) -> Path:
    """Beside the trust file (D10): `~/.loopingrules/activity.jsonl`, or `LR_ACTIVITY`."""
    env = os.environ.get("LR_ACTIVITY")
    if env:
        return Path(env)
    base = Path(trust_path).parent if trust_path is not None else Path.home() / ".loopingrules"
    return base / FILE


def model_version(project) -> str:
    """A stable fingerprint of the model: the bytes of every authored `*.ttl`, project and
    packs. Bytes, not a parsed graph, because blank-node labels change on every load."""
    entries: list[tuple[str, Path]] = [("", f) for f in project.model_files()]
    for layer in sorted(project.layers, key=lambda l: l.name):
        entries += [(layer.name, f) for f in sorted(layer.path.glob("*.ttl"))]
    h = hashlib.sha256()
    for layer_name, f in sorted(entries, key=lambda e: (e[0], e[1].name)):
        h.update(layer_name.encode("utf-8"))
        h.update(b"\0")
        h.update(f.name.encode("utf-8"))
        h.update(b"\0")
        h.update(f.read_bytes())
        h.update(b"\0")
    return h.hexdigest()


def state_fingerprint(sheet) -> str:
    """A fingerprint of the sheet, so a record points at a state even if the journal is gone."""
    h = hashlib.sha256()
    for t in sorted(sheet, key=lambda t: (str(t[0]), str(t[1]), str(t[2]))):
        h.update(" ".join(x.n3() for x in t).encode("utf-8"))
        h.update(b"\n")
    return h.hexdigest()


def candidate(app) -> dict:
    """One candidate of the support: enough to rank or fit without the whole graph."""
    return {
        "operation": str(app.operation.iri),
        "name": app.operation.name,
        "bindings": {k: v.n3() for k, v in sorted(app.bindings.items())},
        "valid": bool(app.valid),
        "noop": bool(app.noop),
        "opScores": {str(k): v for k, v in app.op_scores.items()},
        "scores": {str(k): v for k, v in app.scores.items()},
        "opTotal": app.op_total,
        "total": app.total,
    }


def record(project, app, support, source: str) -> dict:
    """Build one decision record (the caller writes it)."""
    return {
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "project": str(Path(project.path).resolve()),
        "source": source,
        "model": model_version(project),
        "journal_tx": len(project.journal),
        "state": state_fingerprint(project.sheet),
        "choice": candidate(app),
        "support": [candidate(a) for a in support],
    }


def write(path, rec: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def read(path, project=None, limit: int | None = None) -> list[dict]:
    """One project's records, oldest first; the last `limit` of them when given."""
    path = Path(path)
    if not path.exists():
        return []
    key = str(Path(project.path).resolve()) if project is not None else None
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        if key is None or rec.get("project") == key:
            out.append(rec)
    return out[-limit:] if limit else out
