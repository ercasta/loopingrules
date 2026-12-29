"""Live authoring: model edits written back to the file they came from (design D39).

A definition (an operation, a controller, a shape...) is one or more Turtle statements
with the same subject in an authored file. An edit rewrites only those statements: the
rest of the file (other definitions, comments between them, prefixes) stays byte for
byte. Comments inside a rewritten statement are lost.

- `statements(text)`: the statements of a Turtle text, as spans, with their subject.
- `render(g, subject)`: a definition's triples (and the blank nodes under it) as Turtle,
  with the file's prefixes.
- `rewrite(text, g, subject)`: the text with that definition's statements replaced by
  `render(g, subject)` (or removed, when it has no triples left; or appended, when new).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from rdflib import BNode, Graph, URIRef

_WS = " \t\r\n"


@dataclass
class Statement:
    start: int
    end: int       # just after the closing '.' (or the line, for PREFIX/BASE)
    subject: str   # its first token as written: <iri>, prefix:name, [ ...  or @prefix


def statements(text: str) -> list[Statement]:
    """Split Turtle text into statements, respecting strings ("..." '...' and the
    triple-quoted forms), IRIs, comments, and [ ] ( ) nesting."""
    out: list[Statement] = []
    i, n = 0, len(text)
    start = None
    depth = 0
    while i < n:
        c = text[i]
        if start is None:
            if c in _WS:
                i += 1
                continue
            if c == "#":
                i = _eol(text, i)
                continue
            start = i
            if re.match(r"(?i)(prefix|base)\s", text[i:i + 7]):  # SPARQL-style: no '.'
                end = _eol(text, i)
                out.append(Statement(start, end, text[start:end].split()[0]))
                start, i = None, end
                continue
        if c == "#":
            i = _eol(text, i)
        elif c in "\"'":
            i = _string_end(text, i)
        elif c == "<":
            j = text.find(">", i + 1)
            i = n if j < 0 else j + 1
        elif c in "[(":
            depth += 1
            i += 1
        elif c in "])":
            depth -= 1
            i += 1
        elif c == "." and depth == 0 and (i + 1 >= n or text[i + 1] in _WS + "#"):
            out.append(Statement(start, i + 1, _first_token(text, start)))
            start = None
            i += 1
        else:
            i += 1
    return out


def _eol(text: str, i: int) -> int:
    j = text.find("\n", i)
    return len(text) if j < 0 else j


def _string_end(text: str, i: int) -> int:
    q = text[i]
    if text.startswith(q * 3, i):
        j = i + 3
        while j < len(text):
            if text[j] == "\\":
                j += 2
                continue
            if text.startswith(q * 3, j):
                return j + 3
            j += 1
        return len(text)
    j = i + 1
    while j < len(text) and text[j] not in (q, "\n"):
        j += 2 if text[j] == "\\" else 1
    return j + 1


def _first_token(text: str, start: int) -> str:
    if text[start] == "<":
        return text[start:text.index(">", start) + 1]
    if text[start] == "[":
        return "["
    m = re.match(r"[^\s;,]+", text[start:])
    return m.group(0) if m else ""


def subject_of(token: str, g: Graph) -> URIRef | None:
    """The IRI a subject token names, with the file's prefixes; None for a blank node or a directive."""
    if token.startswith("<") and token.endswith(">"):
        return URIRef(token[1:-1])
    if token.startswith("@") or token in ("[", "") or ":" not in token:
        return None
    prefix, local = token.split(":", 1)
    ns = dict(g.namespaces()).get(prefix)
    return URIRef(str(ns) + local) if ns is not None else None


def definition_graph(g: Graph, subject) -> Graph:
    """The subject's triples and those of every blank node reachable from it."""
    out = Graph()
    todo, seen = [subject], set()
    while todo:
        s = todo.pop()
        if s in seen:
            continue
        seen.add(s)
        for t in g.triples((s, None, None)):
            out.add(t)
            if isinstance(t[2], BNode):
                todo.append(t[2])
    return out


def render(g: Graph, subject, namespaces) -> str:
    """A definition as Turtle, without prefix lines."""
    sub = definition_graph(g, subject)
    if not len(sub):
        return ""
    for prefix, ns in namespaces:
        sub.bind(prefix, ns, override=True, replace=True)
    text = sub.serialize(format="turtle")
    lines = [ln for ln in text.splitlines() if not re.match(r"(?i)\s*(@prefix|@base|prefix|base)\s", ln)]
    return "\n".join(lines).strip()


def rewrite(text: str, file_graph: Graph, subject: URIRef, new: Graph) -> str:
    """`text` with the statements about `subject` replaced by its triples in `new`
    (rendered with the file's prefixes). Removed if `new` has none; appended if the file
    had no statement about it."""
    spans = [st for st in statements(text) if subject_of(st.subject, file_graph) == subject]
    block = render(new, subject, list(file_graph.namespaces()))
    if not spans:
        if not block:
            return text
        return text.rstrip("\n") + "\n\n" + block + "\n"
    out, last = [], 0
    for k, st in enumerate(spans):
        out.append(text[last:st.start])
        if k == 0 and block:
            out.append(block)
        last = st.end
        if not (k == 0 and block):  # a removed statement takes its line break with it
            while last < len(text) and text[last] in " \t":
                last += 1
            if last < len(text) and text[last] == "\n":
                last += 1
    out.append(text[last:])
    return "".join(out)


# --- editing the model (D39) ------------------------------------------------------------

import json  # noqa: E402
import time  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
from pathlib import Path  # noqa: E402

from rdflib import RDF  # noqa: E402

from .vocab import LR  # noqa: E402

# where a new definition goes, by type, when that file exists (else model.ttl)
NEW_FILE = {LR.Controller: "controllers.ttl", LR.OperationController: "controllers.ttl",
            LR.Judge: "judges.ttl"}


class ModelError(ValueError):
    pass


def root_of(g: Graph, node):
    """The IRI a blank node hangs from (its definition), or the node itself if an IRI."""
    seen = set()
    while isinstance(node, BNode):
        if node in seen:
            return None
        seen.add(node)
        parent = next(iter(g.subjects(None, node)), None)
        if parent is None:
            return None
        node = parent
    return node if isinstance(node, URIRef) else None


def _drop_orphans(g: Graph, candidates) -> None:
    """Blank nodes an edit detached (`candidates`: the objects of removed triples) that
    nothing points to any more, with everything under them."""
    todo = [c for c in candidates if isinstance(c, BNode)]
    while todo:
        b = todo.pop()
        if next(iter(g.subjects(None, b)), None) is not None:
            continue
        for _, _, o in list(g.triples((b, None, None))):
            if isinstance(o, BNode):
                todo.append(o)
        g.remove((b, None, None))


class ModelEditor:
    """Edits to the project's definitions, written to the files they came from (D39).
    Packs are read-only. Every edit is journaled (.lr/model-history.jsonl) with the files'
    text before and after, for undo."""

    def __init__(self, engine):
        self.engine = engine
        self.mtimes = self._mtimes()

    @property
    def project(self):
        return self.engine.project

    # --- where things are ---------------------------------------------------
    def file_of(self, root) -> Path | None:
        return next((f for f, g in self.project.files.items() if (root, None, None) in g), None)

    def pack_of(self, root) -> str | None:
        return next((layer.name for layer in self.project.layers if (root, None, None) in layer.graph), None)

    def _new_file(self, types) -> Path:
        for t in types:
            name = NEW_FILE.get(t)
            if name and (self.project.path / name).exists():
                return self.project.path / name
        return self.project.path / "model.ttl"

    # --- editing --------------------------------------------------------------
    def edit(self, add=(), remove=(), label: str = "model edit") -> list[Path]:
        """Apply triples to add and remove to the definitions; returns the files written.
        Raises ModelError (and changes nothing) if a triple belongs to a pack, if a new
        definition has no type, or if the model doesn't load afterwards."""
        model = self.project.model
        scratch = Graph()
        scratch += model
        for t in add:
            scratch.add(t)
        by_root: dict = {}
        for kind, triples in (("remove", remove), ("add", add)):
            for t in triples:
                root = t[0] if isinstance(t[0], URIRef) else root_of(scratch, t[0])
                if root is None:
                    raise ModelError(f"{t[0].n3()} doesn't belong to a definition")
                by_root.setdefault(root, {"add": [], "remove": []})[kind].append(t)
        targets: dict = {}
        for root, ch in by_root.items():
            f = self.file_of(root)
            if f is None:
                pack = self.pack_of(root)
                if pack is not None:
                    raise ModelError(f"{root.n3(model.namespace_manager)} comes from the pack {pack}, "
                                     "which is read-only: change the project instead (D39)")
                types = [o for s, p, o in ch["add"] if s == root and p == RDF.type]
                if not types:
                    raise ModelError(f"a new definition starts with its type: "
                                     f"{root.n3(model.namespace_manager)} a lr:Operation (or another type)")
                f = self._new_file(types)
            targets[root] = f
        before = {f: (f.read_text(encoding="utf-8") if f.exists() else None) for f in set(targets.values())}
        graphs_before = {f: self.project.files.get(f) for f in before}
        try:
            for f in before:
                g = Graph()
                old = self.project.files.get(f)
                if old is not None:
                    g += old
                    for prefix, ns in old.namespaces():
                        g.bind(prefix, ns, override=True, replace=True)
                self.project.files[f] = g
            for root, ch in by_root.items():
                g = self.project.files[targets[root]]
                for t in ch["remove"]:
                    g.remove(t)
                for t in ch["add"]:
                    g.add(t)
                _drop_orphans(g, [t[2] for t in ch["remove"]])
            texts = {}
            for f, text in before.items():
                g = self.project.files[f]
                text = text if text is not None else ""
                text = self._declare_prefixes(text, g, [r for r, tf in targets.items() if tf == f])
                for root in [r for r, tf in targets.items() if tf == f]:
                    text = rewrite(text, g, root, g)
                texts[f] = text
            for f, text in texts.items():
                f.write_text(text, encoding="utf-8", newline="")
            self.project.rebuild_model()
            self.engine.reload_model()
        except Exception as e:
            for f, text in before.items():
                if text is None:
                    f.unlink(missing_ok=True)
                    self.project.files.pop(f, None)
                else:
                    f.write_text(text, encoding="utf-8", newline="")
                    self.project.files[f] = graphs_before[f]
            self.project.rebuild_model()
            self.engine.reload_model()
            self.mtimes = self._mtimes()
            raise ModelError(str(e)) from e
        self.mtimes = self._mtimes()
        self._journal({"label": label, "files": {str(f): [before[f], texts[f]] for f in before}})
        return list(before)

    def _declare_prefixes(self, text: str, g: Graph, roots) -> str:
        """Add @prefix lines for the namespaces the edited definitions use that the file
        doesn't declare yet (taken from the project's model)."""
        have = {str(ns) for _, ns in g.namespaces()}
        known = {str(ns): p for p, ns in self.project.model.namespaces() if p}
        needed = []
        for root in roots:
            for t in definition_graph(g, root):
                for x in t:
                    if isinstance(x, URIRef):
                        for ns, p in known.items():
                            if str(x).startswith(ns) and ns not in have and p not in dict(g.namespaces()):
                                needed.append((p, ns))
                                have.add(ns)
                                g.bind(p, ns)
        if not needed:
            return text
        lines = "".join(f"@prefix {p}: <{ns}> .\n" for p, ns in needed)
        directives = [st for st in statements(text) if st.subject.startswith("@") or
                      st.subject.lower() in ("prefix", "base")]
        at = directives[-1].end + 1 if directives else 0
        return text[:at] + lines + text[at:]

    # --- the journal and undo ----------------------------------------------------
    @property
    def journal_path(self) -> Path:
        return self.project.state_dir / "model-history.jsonl"

    def _journal(self, entry: dict) -> None:
        entry = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), **entry}
        if self.project.persist:
            self.project.state_dir.mkdir(parents=True, exist_ok=True)
            with open(self.journal_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry) + "\n")
        else:
            self._memory = getattr(self, "_memory", []) + [entry]

    def entries(self) -> list[dict]:
        if not self.project.persist:
            return list(getattr(self, "_memory", []))
        if not self.journal_path.exists():
            return []
        return [json.loads(x) for x in self.journal_path.read_text(encoding="utf-8").splitlines() if x.strip()]

    def last_undoable(self) -> tuple[int, dict] | None:
        entries = self.entries()
        undone = {e["undoes"] for e in entries if "undoes" in e}
        for i in range(len(entries) - 1, -1, -1):
            if "undoes" not in entries[i] and i not in undone:
                return i, entries[i]
        return None

    def undo(self) -> str | None:
        """Put back the files as they were before the latest model edit. Refused if a
        file changed since (edited by hand)."""
        last = self.last_undoable()
        if last is None:
            return None
        i, entry = last
        for f, (old, new) in entry["files"].items():
            current = Path(f).read_text(encoding="utf-8") if Path(f).exists() else None
            if current != new:
                raise ModelError(f"{Path(f).name} changed since that edit: undo it in your editor")
        for f, (old, new) in entry["files"].items():
            if old is None:
                Path(f).unlink(missing_ok=True)
            else:
                Path(f).write_text(old, encoding="utf-8", newline="")
        self.project.read_files()
        self.engine.reload_model()
        self.mtimes = self._mtimes()
        self._journal({"undoes": i, "label": entry.get("label", ""), "files": {}})
        return entry.get("label", "")

    # --- files edited elsewhere ------------------------------------------------------
    def _mtimes(self) -> dict:
        p = self.project.path
        files = list(p.glob("*.ttl")) + list((p / "layers").glob("*/*.ttl"))
        return {str(f): f.stat().st_mtime_ns for f in files if f.name != "sheet.ttl"}

    def check_files(self) -> str | None:
        """Reload the model if a project or pack file changed on disk (an edit in a text
        editor). Returns None if nothing changed, "" if reloaded, else why the new files
        don't load (the running model stays as it was)."""
        now = self._mtimes()
        if now == self.mtimes:
            return None
        self.mtimes = now
        files, layers, model = self.project.files, self.project.layers, self.project.model
        try:
            self.project.read_files()
            self.project.reload_layers()
            self.engine.reload_model()
            return ""
        except Exception as e:
            self.project.files, self.project.layers = files, layers
            self.project.model = self.project.controllers = model
            self.engine.reload_model()
            return f"the model files don't load: {e}"


# --- live preview (D39) ----------------------------------------------------------------

PREVIEW_LIMIT = 25


def preview(engine, subject, predicate, text: str) -> dict:
    """What a draft would do on the current state, changing nothing: the definition of
    `subject` with `predicate` set to the literal `text`. An operation: its applications
    (the first PREVIEW_LIMIT, built); a judge: the triples it would derive; a query
    proposer: its proposals; a controller: whether it loads. Errors are returned, not raised."""
    from rdflib import Literal

    from .controllers import load_controllers
    from .judges import load_judges
    from .mirror import RdflibMatcher
    from .operations import build, load_operations, match
    from .proposers import load_proposers, read_proposals
    from .store import prepared, prologue

    model = engine.project.model
    root = root_of(model, subject) if isinstance(subject, BNode) else subject  # e.g. lr:requires [ ... ]
    if root is None:
        return {"error": "that node doesn't belong to a definition"}
    draft = definition_graph(model, root)
    for prefix, ns in engine.model.namespaces():
        draft.bind(prefix, ns, override=False)
    old = list(draft.triples((subject, predicate, None)))
    if len(old) > 1:
        return {"error": "this property has several values: edit them one at a time"}
    for t in old:
        draft.remove(t)
    draft.add((subject, predicate, Literal(text)))
    types = set(draft.objects(root, RDF.type))
    subject = root
    view = engine.view
    try:
        if LR.Operation in types:
            [op] = load_operations(draft)
            matcher = RdflibMatcher(view)
            apps = match(view, op, engine.model, matcher)
            shown = [build(a, view, engine.model, matcher) for a in apps[:PREVIEW_LIMIT]]
            return {"kind": "operation", "count": len(apps), "applications": shown}
        if LR.Judge in types:
            [d] = load_judges(draft)
            triples = set(view.query(prepared(prologue(engine.model, engine.sheet) + d.query)).graph)
            return {"kind": "judge", "count": len(triples), "triples": sorted(triples)[:PREVIEW_LIMIT * 4]}
        if LR.ActionProposer in types:
            from .actions import load_action_proposers
            [p] = load_action_proposers(draft)
            matcher = RdflibMatcher(view)
            prefixes = prologue(engine.model, engine.sheet)
            apps = match(view, p.operation, engine.model, matcher)
            scores = []
            for a in apps[:PREVIEW_LIMIT]:
                build(a, view, engine.model, matcher)
                scores.append({"operation": p.name, "bindings": a.bindings,
                               "score": p.score(view, a.bindings, prefixes)})
            return {"kind": "action", "count": len(apps), "scores": scores}
        if LR.Proposer in types:
            [pr] = load_proposers(draft)
            if pr.query is None:
                return {"kind": "proposer", "note": "its code runs only in a tick"}
            result = view.query(prepared(prologue(engine.model, engine.sheet) + pr.query))
            props = read_proposals(result.graph)
            return {"kind": "proposer", "count": len(props), "proposals": props[:PREVIEW_LIMIT]}
        if types & {LR.Controller, LR.OperationController}:
            from .controllers import OPERATION, operation_view, scoring_view
            [c] = load_controllers(draft)
            prefixes = prologue(engine.model, engine.sheet)
            apps = engine.applications()
            scores = []
            if c.kind == OPERATION:
                for op in {a.operation.iri: a.operation for a in apps}.values():
                    scores.append({"operation": op.name, "bindings": {},
                                   "score": c.score(view, operation_view(view, op.iri), prefixes)})
            else:
                for a in apps[:PREVIEW_LIMIT]:
                    scores.append({"operation": a.operation.name, "bindings": a.bindings,
                                   "score": c.score(view, scoring_view(view, a), prefixes)})
            return {"kind": "controller", "count": len(scores), "scores": scores}
        from .validation import SH, validate
        if (types & {SH.NodeShape, SH.PropertyShape} or (subject, SH.path, None) in draft
                or (subject, SH.targetClass, None) in draft):
            found = validate(view, draft)
            return {"kind": "shape", "count": len(found), "violations": found[:PREVIEW_LIMIT * 4]}
        return {"kind": "other", "note": "nothing to preview for this kind of definition"}
    except Exception as e:
        return {"error": str(e) or e.__class__.__name__}
