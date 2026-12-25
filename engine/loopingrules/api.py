"""HTTP + WebSocket API around one Engine (one project per server).

All mutations go through `Session._mutate`, which bumps the version, records which
triples changed (for UI highlighting) and broadcasts a `sheet-changed` event.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import re
import traceback
from pathlib import Path
from typing import Callable

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from rdflib import RDF, BNode, Graph, Literal, URIRef
from rdflib.namespace import XSD
from rdflib.util import from_n3

from .authoring import ModelEditor, ModelError, preview, root_of
from .channels import PostError
from .engine import Engine
from .operations import Application
from .project import GEN, Project, mint, skolemize
from .store import prepared, prologue
from .vocab import LR_VOCAB_SHAPES
from .package import PackageError, declared, export_bytes, manifests, read_manifest
from .security import check_query
from .suggest import Suggester
from . import nl
from .activity import default_path as default_activity_path
from .trust import TemplateError, TrustStore, generalize

UI_DIST = Path(__file__).resolve().parents[2] / "ui" / "dist"


# ---------------------------------------------------------------- terms

class Terms:
    """Term <-> JSON, with short stable labels for blank nodes."""

    def __init__(self, g: Graph):
        self.g = g
        self.bnodes: dict[BNode, str] = {}

    def short(self, t) -> str:
        if isinstance(t, BNode):
            return self.bnodes.setdefault(t, f"_:b{len(self.bnodes) + 1}")
        if isinstance(t, URIRef) and t == RDF.type:
            return "a"
        return t.n3(self.g.namespace_manager)

    def term(self, t) -> dict:
        minted = isinstance(t, URIRef) and str(t).startswith(str(GEN))
        kind = "bnode" if isinstance(t, BNode) or minted else "literal" if isinstance(t, Literal) else "uri"
        out = {"n3": t.n3(), "short": self.short(t), "kind": kind}
        if isinstance(t, Literal):
            out["value"] = str(t)
            if t.datatype:
                out["datatype"] = self.g.namespace_manager.normalizeUri(t.datatype)
        return out

    def typable(self, t) -> str:
        """The form a user would type to get exactly this term back from `parse`."""
        if isinstance(t, Literal):
            if t.datatype in (XSD.integer, XSD.decimal, XSD.boolean):
                return str(t).lower() if t.datatype == XSD.boolean else str(t)
            if (t.datatype in (None, XSD.string)) and not t.language:
                return json.dumps(str(t), ensure_ascii=False)
        return self.short(t)

    def triple(self, t, changed: set | None = None, source: str | None = None, derived: str | None = None) -> dict:
        k = key(t)
        out = {"key": k, "s": self.term(t[0]), "p": self.term(t[1]), "o": self.term(t[2]),
               "changed": bool(changed and k in changed)}
        if source:
            out["source"] = source  # read-only knowledge, from the project or a pack (D28)
        if derived:
            out["derived"] = derived  # kept by a derivation (D38): the derivation's name
        return out

    def parse(self, text: str):
        """Parse a user-typed term: <iri>, prefix:name, a, "literal"(@lang|^^dt), number, true/false, _:bN."""
        s = text.strip()
        if not s:
            raise ValueError("empty term")
        if s == "a":
            return RDF.type
        if s.startswith("_:") and len(s) > 2:
            # user-typed blank node labels become stable minted names (journal-safe)
            return GEN["u_" + re.sub(r"[^A-Za-z0-9_-]", "_", s[2:])]
        if s.startswith("_:"):
            for node, label in self.bnodes.items():
                if label == s:
                    return node
            return from_n3(s)
        if s.startswith(("<", '"')):
            return from_n3(s, nsm=self.g.namespace_manager)
        if s in ("true", "false"):
            return Literal(s == "true")
        if re.fullmatch(r"[+-]?\d+", s):
            return Literal(int(s), datatype=XSD.integer)
        if re.fullmatch(r"[+-]?\d*\.\d+", s):
            return Literal(s, datatype=XSD.decimal)
        if ":" in s:
            try:
                return self.g.namespace_manager.expand_curie(s)
            except ValueError as e:
                raise ValueError(f"unknown prefix in {s!r}") from e
        return Literal(s)  # bare word -> plain string


def key(t) -> str:
    return " ".join(x.n3() for x in t)


# ---------------------------------------------------------------- session

class Session:
    def __init__(self, engine: Engine):
        self.engine = engine
        self.editor = None  # the model editor (D39), set by create_app
        self.terms = Terms(engine.sheet)
        self.version = 0
        self.tick = 0
        self.changed: set[str] = set()
        self.removed: list[dict] = []
        self.lock = asyncio.Lock()
        self.sockets: set[WebSocket] = set()
        self.autopilot_task: asyncio.Task | None = None
        self.autopilot_status = "idle"  # idle | running | awaiting-approval | listening | done | failed
        self.error: str | None = None  # what made the last step fail
        self.listen = False  # D25: when at rest, wait for input instead of stopping
        self.input_event = asyncio.Event()
        self.delay = 0.4
        self.approval_event = asyncio.Event()
        self.log: list[dict] = []
        for w in engine.lint:  # how the model is written (lint.py)
            self._log("info", f"lint: {w}")
        self._apps: tuple[int, list[Application]] | None = None
        self.report: dict | None = None  # the last tick's proposal phase (D35, D37)
        self.checked: tuple[int, list[dict]] | None = None  # D41: (version, violations) of the last "check now"

    # --- events --------------------------------------------------------
    async def broadcast(self, event: dict) -> None:
        for ws in list(self.sockets):
            try:
                await ws.send_json(event)
            except Exception:
                self.sockets.discard(ws)

    def _log(self, kind: str, text: str, **extra) -> dict:
        entry = {"n": len(self.log) + 1, "kind": kind, "text": text, "tick": self.tick, **extra}
        self.log.append(entry)
        del self.log[:-200]
        return entry

    async def _mutate(self, fn: Callable, log: dict | None = None):
        g = self.engine.sheet
        async with self.lock:
            before = set(g)
            result = await asyncio.to_thread(fn)
            after = set(g)
        inserted, deleted = after - before, before - after
        if inserted or deleted:
            self.version += 1
            self.changed = {key(t) for t in inserted}
            self.removed = [self.terms.triple(t) for t in deleted]
        await self.broadcast({"type": "sheet-changed", "version": self.version,
                              "inserted": len(inserted), "deleted": len(deleted), "log": log})
        return result

    # --- applications --------------------------------------------------
    async def applications(self) -> list[Application]:
        if self._apps and self._apps[0] == self.version:
            return self._apps[1]
        async with self.lock:
            apps = await asyncio.to_thread(self.engine.applications)
        self._apps = (self.version, apps)
        return apps

    def app_json(self, a: Application) -> dict:
        t = self.terms
        return {
            "id": a.id, "operation": a.operation.name,
            "bindings": {k: t.term(v) for k, v in sorted(a.bindings.items())},
            "deletes": [t.triple(x) for x in sorted(a.deletes, key=key)],
            "inserts": [t.triple(x) for x in sorted(a.inserts, key=key)],
            "valid": a.valid, "violations": a.violations,
            "scores": a.scores, "total": a.total, "noop": a.noop, "layer": a.operation.layer,
            "manualOnly": a.operation.manual_only,
            # D34: the operation's score ranks operations; `total` ranks within one
            "opScores": a.op_scores, "opTotal": a.op_total,
        }

    # --- model files edited elsewhere (D39) ------------------------------
    async def check_model_files(self) -> str | None:
        async with self.lock:
            result = await asyncio.to_thread(self.editor.check_files)
        if result is None:
            return None
        self._apps = None
        self.version += 1
        self._log("info", "model reloaded: its files changed" if result == "" else result)
        self.input_event.set()
        await self.broadcast({"type": "model-changed", "version": self.version})
        return result

    async def watch_model_files(self, every: float) -> None:
        while True:
            await asyncio.sleep(every)
            try:
                await self.check_model_files()
            except Exception as e:  # keep watching
                self._log("info", f"watching the model files failed: {e!r}")

    # --- autopilot -----------------------------------------------------
    async def _set_status(self, status: str) -> None:
        self.autopilot_status = status
        await self.broadcast({"type": "autopilot", "status": status, "tick": self.tick})

    def report_json(self, report) -> dict:
        t = self.terms
        return {"tick": self.tick, "consulted": list(report.consulted), "errors": list(report.errors),
                "records": [{"proposer": r.proposer, "operation": t.short(URIRef(r.operation)),
                             "bindings": {k: t.short(v) for k, v in sorted(r.bindings.items())},
                             "probability": r.probability, "status": r.status} for r in report.records]}

    async def step(self) -> str:
        result = await self._mutate(self.engine.step)
        if result.status == "applied":
            self.tick += 1
            a = result.application
            entry = self._log("tick", a.operation.name, score=a.op_total, within=a.total,
                              bindings={k: self.terms.short(v) for k, v in a.bindings.items()})
            await self.broadcast({"type": "tick", "tick": self.tick, "entry": entry})
        elif result.status == "stopped":
            a = result.application
            entry = self._log("info", f"autopilot stopped: {a.operation.name} won", score=a.op_total,
                              bindings={k: self.terms.short(v) for k, v in a.bindings.items()})
            await self.broadcast({"type": "log", "entry": entry})
        elif result.status == "awaiting-approval":
            await self.broadcast({"type": "approval-needed"})
        if result.report is not None:  # after the tick count, so it's this tick's number
            self.report = self.report_json(result.report)
        return result.status

    async def fail(self, e: Exception) -> None:
        """A step raised: say so in the terminal and the UI, instead of looking busy."""
        traceback.print_exception(e)
        self.error = f"{type(e).__name__}: {e}"[:2000]
        entry = self._log("error", f"step failed: {self.error}")
        # the step may have changed the sheet before raising
        self._apps = None
        self.version += 1
        await self._set_status("failed")
        await self.broadcast({"type": "sheet-changed", "version": self.version, "log": entry})

    async def _autopilot(self) -> None:
        try:
            await self._set_status("running")
            while True:
                status = await self.step()
                if status in ("done", "stopped"):
                    if self.listen:  # D25: wait for the next post or edit, then carry on
                        self.input_event.clear()
                        await self._set_status("listening")
                        await self.input_event.wait()
                        await self._set_status("running")
                        continue
                    if status == "done":
                        self._log("info", "autopilot done: no applicable operations")
                    await self._set_status("done")
                    return
                if status == "awaiting-approval":
                    await self._set_status("awaiting-approval")
                    self.approval_event.clear()
                    await self.approval_event.wait()
                    await self._set_status("running")
                    continue
                await asyncio.sleep(self.delay)
        except asyncio.CancelledError:
            await self._set_status("idle")
            raise
        except Exception as e:
            await self.fail(e)

    def start(self) -> None:
        if not (self.autopilot_task and not self.autopilot_task.done()):
            self.error = None
            self.autopilot_task = asyncio.create_task(self._autopilot())

    async def stop(self) -> None:
        if self.autopilot_task and not self.autopilot_task.done():
            self.autopilot_task.cancel()
            try:
                await self.autopilot_task
            except asyncio.CancelledError:
                pass

    # --- approvals -----------------------------------------------------
    async def resolve(self, call_id: str, approve: bool) -> None:
        call = next((c for c in self.engine.pending_calls() if self.terms.short(c.iri) == call_id
                     or c.iri.n3() == call_id), None)
        if call is None:
            raise KeyError(call_id)
        entry = self._log("tool", call.command, approved=approve)
        await self._mutate(lambda: self.engine.resolve(call.iri.n3(), approve), log=entry)
        if not self.engine.pending_calls():
            self.approval_event.set()

    async def run_trusted(self) -> None:
        """Run pending calls that now match a trusted template (e.g. right after adding one)."""
        await self._mutate(self.engine.tool_phase)
        if not self.engine.pending_calls():
            self.approval_event.set()


# ---------------------------------------------------------------- app

class TripleIn(BaseModel):
    s: str
    p: str
    o: str
    force: bool = False  # edit even in app mode (the UI's "unlock editing", D25)


class ChangeIn(BaseModel):
    """One sheet triple changed in place. `old` is in n3; a new term left out is kept."""
    old: TripleIn
    s: str | None = None
    p: str | None = None
    o: str | None = None  # a term, as typed in the add row
    text: str | None = None  # or a new value for a string object, keeping its language
    force: bool = False
    # "s", "o": the changed term is a new name for the thing, used wherever the old one is
    rename: list[str] = []
    merge: bool = False  # the new name may belong to something else already


class PostIn(BaseModel):
    turtle: str


class AckIn(BaseModel):
    ids: list[str] | None = None  # n3 of the messages; None = every lr:out message


class FocusIn(BaseModel):
    id: str  # n3 of the lr:Focus request the UI has carried out


class Decision(BaseModel):
    id: str
    approve: bool
    remember: str | None = None  # a template to trust from now on


class TemplateIn(BaseModel):
    template: str


class ModelEditIn(BaseModel):
    """Triples to add to and remove from the definitions (D39). Terms as typed, or n3;
    `_:id` is that exact blank node of the model."""
    add: list[TripleIn] = []
    remove: list[TripleIn] = []
    force: bool = False


class QueryIn(BaseModel):
    query: str


class NLIn(BaseModel):
    """Runtime NL input (`loopingrules/nl.py`): a sentence about the focus."""
    text: str
    focus: str | None = None  # n3 of the thing it is about (e.g. the selected cell)


class PasteIn(BaseModel):
    turtle: str
    model: bool = False   # into the model (D39) instead of the sheet
    dry_run: bool = False  # parse and check only: what would be added
    force: bool = False
    # when the paste came from a runtime NL draft: record the (sentence, proposed, kept) pair
    # for the lexicon learner (`doc/notes/vocabulary_learning.md`)
    nl: NLIn | None = None


class PreviewIn(BaseModel):
    s: str
    p: str
    text: str


class ValidationIn(BaseModel):
    on: bool | None = None  # None: as the model says (lr:validate)


class AutopilotIn(BaseModel):
    delay_ms: int | None = None
    listen: bool | None = None


def create_app(project_path: str | Path, trust_path: str | Path | None = None,
               watch_files: float | None = 1.0, validate: bool | None = None,
               activity_path: str | Path | None = None) -> FastAPI:
    """`watch_files`: how often (seconds) to check the model files for edits made
    elsewhere (D39); None: never. `validate`: whether the shapes guard each step (D41);
    None: as the model says."""
    trust = TrustStore(project_path, trust_path)
    engine = Engine(Project.load(project_path), code_trust=trust.code_trusted,  # D37
                    activity_path=activity_path or default_activity_path(trust.path))  # D49
    engine.set_validation(validate)
    session = Session(engine)
    editor = ModelEditor(engine)  # D39
    session.editor = editor
    manifest = read_manifest(Path(project_path))
    @contextlib.asynccontextmanager
    async def lifespan(_app):
        task = asyncio.create_task(session.watch_model_files(watch_files)) if watch_files else None
        if manifest is not None and manifest.listen:  # D45: the application starts by itself
            session.listen = True
            session.start()
        yield
        await session.stop()
        if task:
            task.cancel()

    app = FastAPI(title="LoopingRules", lifespan=lifespan)
    app.state.session = session

    def trusted(call):
        """Approver: run calls matching a trusted template, leave the rest pending."""
        rule = trust.match(call.command)
        if rule is None:
            return None
        session._log("tool", call.command, approved=True, rule=rule.template)
        return True

    engine.approver = trusted

    def trust_json():
        return [{"id": r.id, "template": r.template} for r in trust.rules()]

    def to_triple(body: TripleIn):
        try:
            s, p, o = (session.terms.parse(x) for x in (body.s, body.p, body.o))
        except Exception as e:
            raise HTTPException(400, str(e))
        # a bare word parses as a string, which only an object can be
        if not isinstance(s, (URIRef, BNode)):
            raise HTTPException(400, f"{body.s!r} can't be a subject: use a name like ex:thing, or _:x for a new node")
        if not isinstance(p, URIRef):
            raise HTTPException(400, f"{body.p!r} can't be a predicate: use a name like ex:name, or a")
        return s, p, o

    direct_edits = manifest.direct_edits if manifest is not None else True

    def editable(body: TripleIn) -> None:
        if not direct_edits and not body.force:
            raise HTTPException(403, "this model is in app mode: direct edits are off "
                                     "(post to lr:in instead, or unlock editing)")

    def message_json(m) -> dict:
        t = session.terms
        return {"id": m.iri.n3(), "short": t.short(m.iri), "channel": m.channel, "order": m.order,
                "text": m.text, "types": [t.short(x) for x in m.types],
                "triples": [t.triple(x) for x in m.triples]}

    @app.get("/api/state")
    async def state():
        return {
            "project": str(Path(project_path).name),
            "package": None if manifest is None else {"title": manifest.title, "version": manifest.version},
            "version": session.version, "tick": session.tick,
            "autopilot": session.autopilot_status, "error": session.error, "delay_ms": int(session.delay * 1000),
            "pending": [{"id": session.terms.short(c.iri), "tool": "shell", "command": c.command,
                         "suggested": generalize(c.command),
                         "declared": declared(manifests(project_path), c.command)}
                        for c in engine.pending_calls()],
            "trust": trust_json(),
            "operations": [o.name for o in engine.operations],
            "controllers": [{"name": c.name, "active": c.active, "weight": c.weight,
                             "query": c.query.strip(), "layer": c.layer, "kind": c.kind}
                            for c in engine.controllers],
            "proposers": proposers_json(),
            "report": session.report,
            "log": session.log[-50:],
            "undo": _undo_label(engine.project.last_undoable()),
            "journal": len(engine.project.journal),
            "directEdits": direct_edits,
            "validation": engine.validation, "modelValidation": engine.model_validation,  # D41
            "listen": session.listen,
            "messages": {ch: len(engine.messages(ch)) for ch in ("in", "out")},
        }

    @app.get("/api/sheet")
    async def sheet():
        g = engine.sheet
        async with session.lock:
            await asyncio.to_thread(engine.refresh)  # derived triples up to date (D38)
            # D41: with validation off, violations are found only when asked ("check now")
            checked = engine.validation or (session.checked is not None and session.checked[0] == session.version)
            violations = (await asyncio.to_thread(engine.sheet_violations) if engine.validation
                          else session.checked[1] if checked else [])
        def order(t):  # named subjects first, then blank nodes in creation order
            s = t[0]
            sub = (1, int(session.terms.short(s)[3:])) if isinstance(s, BNode) else (0, session.terms.short(s))
            return (sub, session.terms.short(t[1]), key(t))

        triples = sorted(engine.view, key=order)  # the sheet plus read-only knowledge (D28)
        nsm = g.namespace_manager
        known = engine.knowledge_source
        derived = engine.derived.source
        return {
            "version": session.version,
            "prefixes": {p: str(ns) for p, ns in nsm.namespaces() if p != "xml"},
            "triples": [session.terms.triple(t, session.changed, None if t in g else known.get(t),
                                             None if t in g or t in known else derived.get(t))
                        for t in triples],
            "dropped": [{"triple": session.terms.triple(d.triple), "derivation": d.derivation, "message": d.message}
                        for d in engine.dropped_derivations()],
            "removed": session.removed,
            "violations": [{**v, "focus": _short_n3(session, v["focus"])} for v in violations],
            "validation": engine.validation, "checked": checked,
        }

    @app.post("/api/validation")
    async def set_validation(body: ValidationIn):
        """Turn the SHACL guard on or off for this session (D41); `on: null` follows the model."""
        async with session.lock:
            await asyncio.to_thread(engine.set_validation, body.on)
        session._apps = None
        session.version += 1
        session._log("info", "validation " + ("on" if engine.validation else "off: the shapes don't guard"))
        await session.broadcast({"type": "sheet-changed", "version": session.version, "inserted": 0, "deleted": 0})
        return {"validation": engine.validation, "modelValidation": engine.model_validation}

    @app.post("/api/check")
    async def check_now():
        """Validate the sheet now, whether validation is on or off (D41)."""
        async with session.lock:
            await asyncio.to_thread(engine.refresh)
            found = await asyncio.to_thread(engine.sheet_violations)
        session.checked = (session.version, found)
        return {"version": session.version,
                "violations": [{**v, "focus": _short_n3(session, v["focus"])} for v in found]}

    vocab_shapes = Graph().parse(data=LR_VOCAB_SHAPES, format="turtle")

    @app.get("/api/suggest")
    async def suggest(field: str, s: str = "", p: str = "", q: str = "", model: bool = False):
        """Autocomplete for the add-row, derived from the SHACL shapes (D15); for the model
        view, from the shapes of the lr: vocabulary over the model (D40)."""
        g, t = (engine.model, session.terms) if model else (engine.view, session.terms)
        sug = Suggester(vocab_shapes if model else engine.shapes, g)

        def term_or_none(text: str):
            try:
                return t.parse(text) if text.strip() else None
            except Exception:
                return None

        subject, predicate = term_or_none(s), term_or_none(p)
        items: list[dict] = []
        constraint: dict = {}
        missing: list[dict] = []
        hint = None
        if field == "s":
            for subj in sorted(set(g.subjects()), key=lambda x: (isinstance(x, BNode), t.short(x))):
                types = ", ".join(sorted(t.short(c) for c in g.objects(subj, RDF.type)))
                items.append({"value": t.typable(subj), "hint": types or "untyped"})
        elif field == "p":
            seen = set()
            if subject is not None:
                for x in sug.predicates(subject):
                    seen.add(x["term"])
                    entry = {"value": t.typable(x["term"]), "hint": x["hint"], "status": x["status"]}
                    items.append(entry)
                    if x["status"] == "missing":
                        missing.append(entry)
            for pred in sorted(set(g.predicates()) - seen, key=t.short):
                items.append({"value": t.typable(pred), "hint": "used in the sheet"})
        elif field == "o" and predicate is not None:
            r = sug.objects(subject, predicate)
            items = [{"value": t.typable(x["term"]), "hint": x["hint"]} for x in r["values"]]
            constraint, hint = r["constraint"], r.get("hint")
        else:
            raise HTTPException(400, "field must be s, p or o (o needs p)")
        if q.strip():
            ql = q.strip().lower()
            # a class is also found by what its shape says it is
            by_hint = field == "o" and predicate == RDF.type
            items = [i for i in items if ql in i["value"].lower() or (by_hint and ql in i["hint"].lower())]
        return {"items": items[:60], "constraint": constraint, "missing": missing, "hint": hint}

    @app.post("/api/sheet/triples")
    async def add_triple(body: TripleIn):
        editable(body)
        if body.s.strip() in ("", "[]"):  # no subject: a new thing, which gets a name
            body = body.model_copy(update={"s": mint().n3()})
        t = to_triple(body)
        entry = session._log("edit", f"+ {' '.join(session.terms.short(x) for x in t)}")
        await session._mutate(lambda: engine.edit(add=[t]), log=entry)
        session.input_event.set()
        return {"version": session.version, "subject": session.terms.short(t[0])}

    @app.post("/api/sheet/delete")
    async def delete_triple(body: TripleIn):
        editable(body)
        try:
            t = tuple(from_n3(x) for x in (body.s, body.p, body.o))
        except Exception as e:
            raise HTTPException(400, str(e))
        if t not in engine.sheet:
            if t in engine.knowledge:
                raise HTTPException(409, f"read-only knowledge from {engine.knowledge_source[t]}")
            raise HTTPException(404, "no such triple")
        entry = session._log("edit", f"− {' '.join(session.terms.short(x) for x in t)}")
        await session._mutate(lambda: engine.edit(remove=[t]), log=entry)
        session.input_event.set()
        return {"version": session.version}

    @app.post("/api/sheet/change")
    async def change_triple(body: ChangeIn):
        """Replace one triple, as a single journaled (and undoable) edit."""
        editable(body)
        try:
            old = tuple(from_n3(x) for x in (body.old.s, body.old.p, body.old.o))
        except Exception as e:
            raise HTTPException(400, str(e))
        if old not in engine.sheet:
            raise HTTPException(404, "no such triple (read-only knowledge can't be edited)")
        s, p, o = old
        typed = to_triple(TripleIn(s=body.s or body.old.s, p=body.p or body.old.p, o=body.o or body.old.o))
        s = typed[0] if body.s is not None else s
        p = typed[1] if body.p is not None else p
        if body.o is not None:
            o = typed[2]
        elif body.text is not None:
            if not isinstance(o, Literal):
                raise HTTPException(400, "only a literal has a text to change")
            o = Literal(body.text, lang=o.language, datatype=o.datatype)
        new = (s, p, o)
        names = {}  # old name -> new name
        for position, i in (("s", 0), ("o", 2)):
            if position in body.rename and new[i] != old[i]:
                if not all(isinstance(x, (URIRef, BNode)) for x in (old[i], new[i])):
                    raise HTTPException(400, "only the name of a thing can be changed everywhere")
                names[old[i]] = new[i]
        taken = [y for y in names.values() if any(
            t != old and y in (t[0], t[2]) for g in (engine.sheet, engine.knowledge) for t in g)]
        if taken and not body.merge:
            raise HTTPException(409, f"already in use: {session.terms.short(taken[0])}")
        renamed = lambda t: (names.get(t[0], t[0]), t[1], names.get(t[2], t[2]))  # noqa: E731
        remove = {old} | {t for x in names for pattern in ((x, None, None), (None, None, x))
                          for t in engine.sheet.triples(pattern)}
        add = {renamed(new if t == old else t) for t in remove}
        if add != remove:
            label = ", ".join(f"{session.terms.short(a)} → {session.terms.short(b)}" for a, b in names.items())
            label = label or " ".join(session.terms.short(x) for x in new)
            entry = session._log("edit", f"✎ {label}")
            await session._mutate(lambda: engine.edit(add=list(add), remove=list(remove)), log=entry)
            session.input_event.set()
        return {"version": session.version}

    @app.get("/api/sheet/uses")
    async def uses(term: str):
        """Where a name is used: what renaming it in the sheet changes, and what it can't."""
        try:
            x = from_n3(term)
        except Exception as e:
            raise HTTPException(400, str(e))
        short = session.terms.short(x)
        # as written in a query: <iri> or prefix:name, not a part of a longer name
        written = re.compile(f"(?<![A-Za-z0-9_:-])({re.escape(short)}|{re.escape(x.n3())})(?![A-Za-z0-9_-])")
        elsewhere = set()
        for g in (engine.project.model, *(layer.graph for layer in engine.project.layers)):
            for s, p, o in g:
                if x in (s, p, o) or (isinstance(o, Literal) and written.search(str(o))):
                    root = root_of(g, s)
                    elsewhere.add(session.terms.short(root if root is not None else s))
        return {"properties": len(list(engine.sheet.triples((x, None, None)))),
                "references": len(list(engine.sheet.triples((None, None, x)))),
                "elsewhere": sorted(elsewhere)}

    @app.post("/api/in")
    async def post_in(body: PostIn):
        """Post a message to lr:in (D25). Refused (422) if it breaks the posting conditions or the shapes."""
        try:
            iri = await session._mutate(lambda: engine.post(body.turtle))
        except PostError as e:
            raise HTTPException(422, {"message": str(e), "violations": e.violations})
        entry = session._log("input", f"posted {session.terms.short(iri)}")
        await session.broadcast({"type": "log", "entry": entry})
        session.input_event.set()
        return {"id": iri.n3(), "short": session.terms.short(iri), "version": session.version}

    @app.post("/api/focus")
    async def focus_done(body: FocusIn):
        """The UI is a tool for lr:Focus requests: it reports having moved to the thing (journaled as a tool result)."""
        try:
            iri = from_n3(body.id)
            entry = session._log("tool", f"focus {session.terms.short(iri)}")
            await session._mutate(lambda: engine.focus_done(iri), log=entry)
        except KeyError as e:
            raise HTTPException(404, str(e))
        return {"version": session.version}

    @app.get("/api/messages")
    async def get_messages(channel: str = "out"):
        if channel not in ("in", "out"):
            raise HTTPException(400, "channel must be in or out")
        return {"version": session.version, "messages": [message_json(m) for m in engine.messages(channel)]}

    @app.post("/api/out/ack")
    async def ack(body: AckIn):
        try:
            ids = None if body.ids is None else [from_n3(x) for x in body.ids]
        except Exception as e:
            raise HTTPException(400, str(e))
        if ids is None:
            ids = [m.iri for m in engine.messages("out")]
        n = await session._mutate(lambda: engine.ack(ids))
        if n:
            session.input_event.set()  # an ack can unblock a policy that waits for readers (doc/guide/rubik.md)
        return {"acked": n, "version": session.version}

    @app.get("/api/applications")
    async def applications(contains: str | None = None):
        apps = await session.applications()
        if contains and contains.strip():
            q = prologue(engine.model, engine.sheet) + f"ASK {{ {contains} }}"
            try:
                check_query(q, "filter")
                apps = [a for a in apps if a.valid and bool(engine.resulting_state(a).query(prepared(q)).askAnswer)]
            except Exception as e:
                raise HTTPException(400, f"bad pattern: {e}")
        return {"version": session.version, "applications": [session.app_json(a) for a in apps]}

    @app.get("/api/activity")
    async def activity_log(limit: int = 50):
        """The decision records (D49/D50): the training data a learned rescorer is fit from."""
        return {"records": engine.activity_log(limit=max(1, limit))}

    @app.post("/api/apply/{app_id}")
    async def apply(app_id: str):
        apps = await session.applications()
        a = next((a for a in apps if a.id == app_id), None)
        if a is None:
            raise HTTPException(404, "application not found (sheet changed?)")
        if not a.valid:
            raise HTTPException(409, "application is invalid")
        engine.record_decision(a, apps, source="manual")  # D49/D50: the training record
        if a.noop:  # choosing to stop: nothing changes, but the choice is logged (D21)
            entry = session._log("info", f"stop chosen: {a.operation.name}", score=a.op_total, manual=True,
                                 bindings={k: session.terms.short(v) for k, v in a.bindings.items()})
            await session.broadcast({"type": "log", "entry": entry})
            return {"version": session.version}
        session.tick += 1
        entry = session._log("tick", a.operation.name, score=a.op_total, within=a.total, manual=True,
                             bindings={k: session.terms.short(v) for k, v in a.bindings.items()})
        await session._mutate(lambda: engine.apply(a), log=entry)
        await session.broadcast({"type": "tick", "tick": session.tick, "entry": entry})
        session.input_event.set()  # a manual move wakes a listening autopilot (D26)
        return {"version": session.version}

    @app.post("/api/autopilot/start")
    async def autopilot_start(body: AutopilotIn | None = None):
        if body and body.delay_ms is not None:
            session.delay = max(0, body.delay_ms) / 1000
        if body and body.listen is not None:
            session.listen = body.listen
        session.start()
        return {"status": "running"}

    @app.post("/api/autopilot/listen")
    async def autopilot_listen(body: AutopilotIn):
        """Turn listening on or off (D25). Turning it off while listening lets autopilot finish."""
        session.listen = bool(body.listen)
        if not session.listen:
            session.input_event.set()
        await session.broadcast({"type": "autopilot", "status": session.autopilot_status, "tick": session.tick})
        return {"listen": session.listen}

    @app.post("/api/autopilot/stop")
    async def autopilot_stop():
        await session.stop()
        return {"status": session.autopilot_status}

    @app.post("/api/autopilot/step")
    async def autopilot_step():
        if session.autopilot_status == "failed":
            session.error = None
            await session._set_status("idle")
        try:
            return {"status": await session.step()}
        except Exception as e:
            await session.fail(e)
            return {"status": "failed"}

    @app.post("/api/reset")
    async def reset_state():
        """Clear the runtime state: back to the seed (D17). The model files and the activity
        log are kept; `.lr/` (the journal and snapshot) goes, so the run starts over."""
        was_running = bool(session.autopilot_task and not session.autopilot_task.done())
        await session.stop()
        async with session.lock:
            await asyncio.to_thread(engine.reset)
        session.terms = Terms(engine.sheet)
        session._apps = None
        session.checked = None
        session.report = None
        session.tick = 0
        session.changed = set()
        session.removed = []
        session.version += 1
        session._log("info", "state cleared: back to the seed")
        await session.broadcast({"type": "reset", "version": session.version})
        if was_running:
            session.start()
        return {"version": session.version}

    @app.post("/api/approvals")
    async def decide(body: Decision):
        if body.remember:
            if not body.approve:
                raise HTTPException(400, "only approvals can be remembered")
            try:
                trust.add(body.remember)
            except TemplateError as e:
                raise HTTPException(400, str(e))
        try:
            await session.resolve(body.id, body.approve)
        except KeyError:
            raise HTTPException(404, "no such pending call")
        if body.remember:
            await session.run_trusted()
        return {"version": session.version}

    @app.get("/api/trust")
    async def trust_list():
        return {"rules": trust_json(), "file": str(trust.path)}

    @app.post("/api/trust")
    async def trust_add(body: TemplateIn):
        try:
            rule = trust.add(body.template)
        except TemplateError as e:
            raise HTTPException(400, str(e))
        await session.run_trusted()
        return {"id": rule.id, "template": rule.template}

    @app.delete("/api/trust/{rule_id}")
    async def trust_remove(rule_id: str):
        try:
            trust.remove(rule_id)
        except KeyError:
            raise HTTPException(404, "no such trusted template")
        await session.broadcast({"type": "trust-changed"})
        return {"rules": trust_json()}

    def proposers_json():
        refs = {r.proposer: r for r in engine.code_refs()}
        out = []
        for pr in engine.proposers:
            ref = refs.get(pr.iri)
            out.append({"name": pr.name, "iri": session.terms.short(pr.iri), "layer": pr.layer,
                        "kind": "query" if pr.query is not None else "code",
                        "status": pr.status, "implementation": pr.implementation,
                        "file": str(ref.file) if ref else None, "sha256": ref.sha256 if ref else None,
                        "approved": bool(ref and trust.code_trusted(ref)),
                        "inputs": [session.terms.short(i) for i in pr.inputs],
                        "reads": len(pr.reads)})
        return out

    def code_ref_named(name: str):
        ref = next((r for r in engine.code_refs() if r.name == name), None)
        if ref is None:
            raise HTTPException(404, "no proposer with declared code by that name")
        return ref

    async def reload_proposers(text: str) -> None:
        async with session.lock:
            await asyncio.to_thread(engine.reload_model)
        session._apps = None
        session._log("info", text)
        session.input_event.set()
        await session.broadcast({"type": "proposers-changed"})

    @app.post("/api/proposers/{name}/approve")
    async def proposer_approve(name: str):
        """Approve a proposer's declared code for this project (D37), pinned to the file's hash."""
        ref = code_ref_named(name)
        try:
            trust.trust_code(ref)
        except FileNotFoundError as e:
            raise HTTPException(400, str(e))
        await reload_proposers(f"approved the code of proposer {name}: {ref.spec}")
        return {"proposers": proposers_json()}

    @app.delete("/api/proposers/{name}/approve")
    async def proposer_revoke(name: str):
        ref = code_ref_named(name)
        trust.revoke_code(ref)
        await reload_proposers(f"revoked the approval of proposer {name}'s code")
        return {"proposers": proposers_json()}

    # --- live authoring (D39) ---------------------------------------------
    def model_term(text: str):
        s = text.strip()
        if s.startswith("_:") and len(s) > 2:
            for node, label in session.terms.bnodes.items():  # a label the UI showed
                if label == s:
                    return node
            return BNode(s[2:])  # an n3 form: that exact blank node
        try:
            return session.terms.parse(s)
        except Exception as e:
            raise HTTPException(400, str(e))

    def model_json():
        t = session.terms
        rows = []
        for src in engine.sources:
            for tr in src.definitions:
                root = tr[0] if isinstance(tr[0], URIRef) else root_of(src.definitions, tr[0])
                row = t.triple(tr)
                if src.layer is None:
                    f = editor.file_of(root) if root is not None else None
                    row["file"] = f.name if f else None
                else:
                    row["pack"] = src.name
                rows.append(((0 if src.layer is None else 1, t.short(root) if root is not None else "",
                              0 if isinstance(tr[0], URIRef) else 1, t.short(tr[0]), t.short(tr[1]), key(tr)), row))
        last = editor.last_undoable()
        return {"triples": [r for _, r in sorted(rows, key=lambda x: x[0])],
                "undo": last[1].get("label") if last else None}

    @app.get("/api/model")
    async def model_get():
        return model_json()

    async def model_changed(text: str) -> None:
        session._apps = None
        session.version += 1
        session._log("edit", text)
        session.input_event.set()
        await session.broadcast({"type": "model-changed", "version": session.version})

    @app.post("/api/model/edit")
    async def model_edit(body: ModelEditIn):
        if not direct_edits and not body.force:
            raise HTTPException(403, "this model is in app mode: model edits are off (unlock editing)")
        add = [tuple(model_term(x) for x in (b.s, b.p, b.o)) for b in body.add]
        remove = [tuple(model_term(x) for x in (b.s, b.p, b.o)) for b in body.remove]
        label = "edit " + ", ".join(sorted({session.terms.short(root_of(engine.project.model, t[0]) or t[0])
                                            for t in add + remove}))
        async with session.lock:
            try:
                files = await asyncio.to_thread(editor.edit, add, remove, label)
            except ModelError as e:
                raise HTTPException(422, str(e))
        await model_changed(f"model: {label} ({', '.join(f.name for f in files)})")
        return model_json()

    @app.post("/api/model/undo")
    async def model_undo():
        async with session.lock:
            try:
                label = await asyncio.to_thread(editor.undo)
            except ModelError as e:
                raise HTTPException(409, str(e))
        if label is None:
            raise HTTPException(404, "no model edit to undo")
        await model_changed(f"model: undid {label}")
        return model_json()

    @app.post("/api/model/preview")
    async def model_preview(body: PreviewIn):
        s, p = model_term(body.s), model_term(body.p)
        async with session.lock:
            out = await asyncio.to_thread(preview, engine, s, p, body.text)
        if "applications" in out:
            out["applications"] = [session.app_json(a) for a in out["applications"]]
        if "triples" in out:
            out["triples"] = [session.terms.triple(x) for x in out["triples"]]
        if "scores" in out:
            out["scores"] = [{**x, "bindings": {k: session.terms.short(v) for k, v in x["bindings"].items()}}
                             for x in out["scores"]]
        if "proposals" in out:
            out["proposals"] = [{"operation": session.terms.short(x.operation),
                                 "bindings": {k: session.terms.short(v) for k, v in x.bindings.items()},
                                 "score": x.score} for x in out["proposals"]]
        return out

    # --- the query box and Turtle paste (D40) -------------------------------
    QUERY_LIMIT = 500

    @app.post("/api/query")
    async def query(body: QueryIn):
        """A read-only SPARQL query on the view (sheet, knowledge, derived triples), with the
        model's prefixes declared. SELECT: rows of terms; CONSTRUCT/DESCRIBE: triples; ASK."""
        text = prologue(engine.model, engine.sheet) + body.query

        def run():
            engine.refresh()
            check_query(text, "query")
            q = prepared(text)
            return q.algebra.name, engine.view.query(q)
        async with session.lock:
            try:
                kind, result = await asyncio.to_thread(run)
            except Exception as e:
                raise HTTPException(400, str(e) or e.__class__.__name__)
        t = session.terms
        if kind == "AskQuery":
            return {"kind": "ask", "value": bool(result.askAnswer)}
        if kind in ("ConstructQuery", "DescribeQuery"):
            triples = sorted(result.graph, key=key)
            return {"kind": "triples", "count": len(triples), "truncated": len(triples) > QUERY_LIMIT,
                    "triples": [t.triple(x) for x in triples[:QUERY_LIMIT]]}
        names = [str(v) for v in result.vars]
        rows = list(result)
        return {"kind": "select", "vars": names, "count": len(rows), "truncated": len(rows) > QUERY_LIMIT,
                "rows": [[t.term(x) if x is not None else None for x in row] for row in rows[:QUERY_LIMIT]]}

    def parse_turtle(text: str) -> Graph:
        g = Graph()
        nl = chr(10)
        prefixes = "".join(f"@prefix {p}: <{ns}> .{nl}" for p, ns in engine.model.namespaces() if p)
        prefixes += "".join(f"@prefix {p}: <{ns}> .{nl}" for p, ns in engine.sheet.namespaces() if p)
        try:
            g.parse(data=prefixes + text, format="turtle")
        except Exception as e:
            raise HTTPException(400, f"not valid Turtle: {e}")
        return g

    @app.post("/api/paste")
    async def paste(body: PasteIn):
        """Turtle pasted into the sheet (one journaled, undoable edit; blank nodes become
        minted names) or into the model (definitions, written to their files, D39)."""
        if not direct_edits and not body.force:
            raise HTTPException(403, "this model is in app mode: direct edits are off (unlock editing)")
        g = parse_turtle(body.turtle)
        if not len(g):
            raise HTTPException(400, "nothing to add")
        t = session.terms
        if body.model:
            triples = sorted(g, key=key)
            if body.dry_run:
                return {"count": len(triples), "triples": [t.triple(x) for x in triples], "violations": []}
            async with session.lock:
                try:
                    files = await asyncio.to_thread(editor.edit, triples, (), "paste")
                except ModelError as e:
                    raise HTTPException(422, str(e))
            await model_changed(f"model: pasted {len(triples)} triples ({', '.join(f.name for f in files)})")
            return {"count": len(triples)}
        skolemize(g)
        added = sorted(set(g) - set(engine.sheet), key=key)
        # a paste from an NL draft: what the converter proposed, for the activity record
        nl_focus = from_n3(body.nl.focus) if body.nl is not None and body.nl.focus else None
        nl_draft = nl.convert(engine, body.nl.text, nl_focus) if body.nl is not None else None

        def check():
            engine.refresh()
            return engine.new_violations(added)  # none when validation is off (D41)
        async with session.lock:
            violations = await asyncio.to_thread(check)
        out = {"count": len(added), "triples": [t.triple(x) for x in added], "violations": violations}
        if body.dry_run or not added:
            return out
        await session._mutate(lambda: engine.edit(add=added), log=session._log("edit", f"pasted {len(added)} triples"))
        if nl_draft is not None:  # one runtime-input record (sentence, proposed, kept terms)
            kept = [o for _, _, o in added if isinstance(o, URIRef)]
            engine.record_input(body.nl.text, nl_focus, nl_draft["spans"], kept)
        return {"count": len(added), "violations": violations}

    @app.post("/api/nl")
    async def nl_input(body: NLIn):
        """Runtime NL input (`loopingrules/nl.py`, `doc/notes/vocabulary_learning.md`): a sentence
        about the focus -> a *draft* (Turtle + the spans it matched). Read-only: the UI shows
        it and applies it through `/api/paste`, so it is one undoable edit, checked by the
        shapes."""
        focus = None
        if body.focus:
            try:
                focus = from_n3(body.focus)
            except Exception:
                raise HTTPException(400, f"bad focus {body.focus!r}")
            if not isinstance(focus, URIRef):
                focus = None
        async with session.lock:
            draft = await asyncio.to_thread(nl.convert, engine, body.text, focus)
        t = session.terms
        return {"turtle": draft["turtle"],
                "spans": [{"span": s["span"], "term": t.term(s["term"])} for s in draft["spans"]],
                "triples": [t.triple(x) for x in draft["triples"]]}

    @app.post("/api/controllers/{name}/toggle")
    async def toggle(name: str):
        c = next((c for c in engine.controllers if c.name == name), None)
        if c is None:
            raise HTTPException(404, "no such controller")
        c.active = not c.active
        session._apps = None
        session.input_event.set()
        await session.broadcast({"type": "controllers-changed"})
        return {"active": c.active}

    @app.get("/api/export")
    async def export(sheet: str = "seed"):
        if sheet not in ("seed", "state", "none"):
            raise HTTPException(400, "sheet must be seed, state or none")
        try:
            name, data = export_bytes(project_path, sheet, engine.sheet if sheet == "state" else None)
        except PackageError as e:
            raise HTTPException(400, str(e))
        return Response(data, media_type="application/zip",
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @app.post("/api/undo")
    async def undo():
        if session.autopilot_status in ("running", "awaiting-approval"):
            raise HTTPException(409, "stop autopilot before undoing")
        tx = engine.project.last_undoable()
        if tx is None:
            raise HTTPException(404, "nothing to undo")
        entry = session._log("undo", f"undo {tx.headers.get('kind', '')} {tx.headers.get('label', '')}".strip())
        await session._mutate(engine.undo, log=entry)
        session.input_event.set()
        return {"version": session.version}

    @app.post("/api/project/save")
    async def save():
        snap = engine.project.snapshot()
        return {"saved": str(snap) if snap else None, "journal": len(engine.project.journal)}

    @app.websocket("/api/events")
    async def events(ws: WebSocket):
        await ws.accept()
        session.sockets.add(ws)
        try:
            while True:
                await ws.receive_text()
        except WebSocketDisconnect:
            session.sockets.discard(ws)

    if UI_DIST.exists():
        app.mount("/assets", StaticFiles(directory=UI_DIST / "assets"), name="assets")

        @app.get("/")
        async def index():
            return FileResponse(UI_DIST / "index.html", headers={"Cache-Control": "no-cache"})  # new builds show up at once

    return app


def _undo_label(tx) -> str | None:
    if tx is None:
        return None
    return f"{tx.headers.get('kind', 'change')}: {tx.headers.get('label', '')}".strip(": ")


def _short_n3(session: Session, n3: str | None) -> str | None:
    if not n3:
        return n3
    try:
        return session.terms.short(from_n3(n3, nsm=session.engine.sheet.namespace_manager))
    except Exception:
        return n3
