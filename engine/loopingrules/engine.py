"""The engine: enumerate, validate, score, apply; tool phase between ticks."""

from __future__ import annotations

import shutil
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable, Literal as Lit

from rdflib import RDF, RDFS, BNode, Graph, Literal, URIRef

from . import activity
from . import code as code_mod
from .actions import (Candidate, bucket_thresholds, load_action_proposers, select as select_action)
from .channels import Message, PostError, messages, mint_post, parse_post
from .definitions import Source, conflicts, source
from .judges import Judge, Derived, Dropped, faults, is_derived_fault, load_judges, order
from . import memory as memory_mod
from . import fragments as fragments_mod
from . import translations as translations_mod
from . import taxonomy
from . import boolean as boolean_mod
from . import compile as compile_mod
from .operations import (Application, Operation, application_for, build, condition_violation, empty, holds,
                         load_operations, match, _app_id as app_id)
from .reports import Record, TickReport
from .lint import lint
from .mirror import RdflibMatcher, make_mirror
from .project import GEN, Project, mint
from .readsets import affected, pattern_reads, touched
from . import rules as rules_mod
from .store import (NamedGraphs, NamedView, Overlay, RecordingStore, Union, apply_delta, forget_prefixes,
                    prepared, prologue, recording_copy, select)
from .tools.shell import PendingCall, ShellTool, subprocess_executor
from .tools.decl import Tool, ToolEffectError, load_tools
from .translations import load_translations
from .trust import TrustStore
from .validation import split_shapes, validate, validate_change, violation_key
from .vocab import BUILTIN_SHAPES, DONE, FAILED, LR, PENDING

GEN_PREFIX = str(GEN)  # minted names (D8)

# approver(call) -> True (run), False (reject), None (leave pending for later)
Approver = Callable[[PendingCall], "bool | None"]


@dataclass
class StepResult:
    # applied: `application` was applied; stopped: the no-op `application` won (D21);
    # done: nothing is applicable; awaiting-approval: a tool call waits for a decision.
    status: Lit["applied", "stopped", "awaiting-approval", "done"]
    application: Application | None = None
    report: TickReport | None = None  # the tick's selection report (doc/notes/domino.md)


@dataclass
class ClockEdge:
    """One **edge** of the circuit (doc/notes/circuit.md): the components that fired (`fired`), the
    winning **pick** among them (`pick`, or None), the **merged** places (`merged` -- a predicate
    written by more than one fired component on the edge: the engine *reports* where a merge happened,
    it never resolves one), and the competition `report`."""
    fired: list
    pick: object
    merged: list
    report: object


def _compose(a: tuple[set, set], b: tuple[set, set]) -> tuple[set, set]:
    """Two (added, removed) changes, one after the other, as one."""
    return (a[0] - b[1]) | b[0], (a[1] - b[0]) | b[1]


class _Tick:
    """What validating and scoring share within one tick.

    The sheet's own violations (the baseline for "new" violations) are computed
    only if some resulting state has violations at all.
    """

    def __init__(self, engine: "Engine"):
        self.engine = engine
        p = engine.project
        self.prefixes = prologue(engine.model, p.sheet)
        self.op_prefixes = self.prefixes
        self._baseline: set | None = None

    def baseline(self) -> set:
        if self._baseline is None:
            self._baseline = {violation_key(v) for v in self.engine.sheet_violations()}
        return self._baseline

    def check(self, app: Application, state: Graph, shacl: bool = True) -> bool:
        """Set app.valid and app.violations: postconditions, then new SHACL violations.

        `shacl=False` skips the SHACL gate (the postconditions still run): an action proposer
        may have to pass through an invalid state to reach a valid one (doc/notes/domino.md),
        so its change is not blocked by the shapes."""
        failed = [c for c in app.operation.ensures if not holds(state, c, app.bindings, self.op_prefixes)]
        if failed:
            app.valid, app.violations = False, [condition_violation("lr:ensures", c) for c in failed]
            return False
        if not shacl:  # an action proposer's change is not gated by the shapes (domino.md)
            app.valid, app.violations = True, []
            return True
        if app.noop or not self.engine.validation:  # the sheet's state, or the guard is off (D41)
            app.valid, app.violations = True, []
            return True
        found = self.engine.blocking(self.engine.validate_change(state, app.deletes | app.inserts, terms=True))
        new = [v for v in found if violation_key(v) not in self.baseline()] if found else []
        app.valid, app.violations = not new, new
        return app.valid


class Engine:
    def __init__(self, project: Project, shell: ShellTool | None = None, approver: Approver | None = None,
                 activity_path: str | Path | None = None, trust: TrustStore | None = None):
        self.project = project
        # D49/D50: the activity log lives beside trust (per user), not in the project
        self.activity_path = Path(activity_path) if activity_path else activity.default_path()
        # D59: algorithm code runs only once the user approves its bytes, per project (D37's shape)
        self.trust = trust if trust is not None else TrustStore(project.path)
        if not isinstance(project.sheet.store, RecordingStore):  # see every change (D33)
            project.sheet = recording_copy(project.sheet)
        # D46: commands find the project's own tools through $LR_PROJECT
        self.shell = shell or ShellTool(subprocess_executor(
            variables={"LR_PROJECT": Path(project.path).resolve().as_posix()}))
        self.approver = approver
        self._calls_applied = None  # the last call the tool phase ran (a tool or an assembled operation)
        self.reload_model()

    # --- model -----------------------------------------------------------
    def reload_model(self) -> None:
        """Sort the project's and the packs' triples into definitions and knowledge (D28)."""
        forget_prefixes(self.project.sheet)  # this pass rebinds namespaces on the sheet
        self.sources: list[Source] = [source("project", None, self.project.model)]
        self.sources += [source(layer.name, layer.name, layer.graph) for layer in self.project.layers]
        problems = conflicts(self.sources)
        if problems:
            raise ValueError("conflicting definitions: " + "; ".join(problems))
        self.model = Graph()  # every definition, with every source's prefixes
        self.knowledge = Graph()
        self.knowledge_source: dict = {}
        self.operations: list[Operation] = []
        self.action_proposers: list = []
        judges: list[Judge] = []
        translators: list = []
        for src in self.sources:
            for prefix, ns in list(src.definitions.namespaces()) + list(src.knowledge.namespaces()):
                self.model.bind(prefix, ns, override=False)
            self.model += src.definitions
            self.operations += load_operations(src.definitions, layer=src.layer)
            self.action_proposers += load_action_proposers(src.definitions, layer=src.layer)
            # D59: algorithm code is named relative to the folder of the .ttl that declares it
            root = self.project.path if src.layer is None else next(
                (layer.path for layer in self.project.layers if layer.name == src.layer), self.project.path)
            judges += load_judges(src.definitions, layer=src.layer, root=root)
            translators += load_translations(src.definitions, layer=src.layer)
            for t in src.knowledge:
                self.knowledge.add(t)
                self.knowledge_source.setdefault(t, "knowledge" if src.layer is None else src.name)
        self.operations.sort(key=lambda o: str(o.iri))
        self.action_proposers.sort(key=lambda p: str(p.iri))
        # D7/D59: the **declared tools** -- a named command a pack ships, with its purity flag
        # (`lr:pure`, doc/notes/algorithm_tools.md). A pure tool's only effect is its triples, so
        # `run_tool` may run it speculatively; the engine trusts the flag, it does not verify it.
        self.tools = load_tools(self.model)
        self._tool_errors: dict = {}
        # doc/notes/domino.md: each bucket's floor (lr:Normal / lr:Override lr:threshold). The
        # declaration is knowledge, so read it from the definitions and the knowledge together.
        buckets = self.model if not len(self.knowledge) else Union(self.model, self.knowledge)
        self._bucket_thresholds = bucket_thresholds(buckets)
        judges += self._compile_assemblies()  # the declared inputs become judges (domino.md)
        judges += self._compile_subsumption(buckets)  # the safe translation (subsumption.md)
        judges += self._compile_boolean(buckets)  # and/or/not over predicates (boolean.md)
        self.judges = order(judges)  # D38: each after those it reads
        # translations -- a shape read as another shape, only in a stalled tick's fallback
        # overlay (doc/notes/translations.md). A flat depth, recency order, never merged.
        self.translations = sorted(translators, key=lambda t: str(t.iri))
        self.translation_depth = translations_mod.depth(buckets)
        self.translations_on = True
        self.derived = Derived()
        self._carry = ((set(), set()), (set(), set()))  # (sheet, derived) changes refresh() took early
        # D49: a manual-only operation is never a candidate for an agent; the UI still offers it
        self.manual_operations = [op for op in self.operations if op.manual_only]
        # An *assembled* operation (declared inputs) is a call, not a candidate: it is run by the
        # tool phase when complete, never selected by D34 (doc/notes/domino.md).
        self.assemble_operations = [op for op in self.operations if op.inputs]
        self.builtin_operations = [op for op in self.operations
                                   if not op.manual_only and not op.inputs]
        self.display_operations = sorted(self.builtin_operations + self.manual_operations,
                                         key=lambda op: str(op.iri))
        # so the sheet shows and parses the packs' names too (never rebinding what it has)
        have = {p for p, _ in self.sheet.namespaces()} | {str(ns) for _, ns in self.sheet.namespaces()}
        for prefix, ns in self.model.namespaces():
            if prefix and prefix not in have and str(ns) not in have:
                self.sheet.bind(prefix, ns)
        # D41: the SHACL guard can be switched off; lr:validate false on the package is the
        # model's default, set_validation() overrides it for a session
        pkg = next(iter(self.project.model.subjects(RDF.type, LR.Package)), None)
        self.model_validation = pkg is None or str(
            self.project.model.value(pkg, LR.validate, default="true")).lower() != "false"
        self.shapes = Graph()
        self.shapes += self.model
        self.shapes.parse(data=BUILTIN_SHAPES, format="turtle")
        self.shape_split = split_shapes(self.shapes)
        # D33: what each operation reads, and what was kept from the last tick.
        # D57: `self.knowledge` bounds a dynamic name, so a generic rule (a dimension, a hub
        # role) reads a finite set, not ALL -- knowledge is immutable, so it is fixed at load.
        prefixes = prologue(self.model, self.sheet)
        universe = self.knowledge
        self._op_reads = {
            op.iri: pattern_reads(op.where, prefixes, universe)
            for op in self.operations}
        self._kept: dict | None = None   # operation -> its candidates, as enumerated
        self._stale: set = set()         # operations to match again before their candidates are used
        self._matcher = None             # this tick's matcher (the synced mirror), set by _begin
        self.mirror = make_mirror(self.knowledge)  # None: patterns are matched by rdflib
        # D60: the compiled lookup -- the translations' cheap composites, composed and verified up
        # front, so a stalled tick applies one *hop* instead of searching a chain. Off unless the
        # model asks (`lr:translations lr:macros true`), so every existing model is unchanged.
        self.macros: list = []
        self.macro_dropped: list = []
        if compile_mod.enabled(buckets) and self.translations and self.translation_depth > 1:
            self.macros, self.macro_dropped = compile_mod.build(
                self.translations, self.translation_depth, prefixes)
        # D58: the memory -- the ring of recent changes, a projection of the journal tail. Off
        # unless the model declares lr:memory (so every existing model is unchanged).
        self.memory_size = memory_mod.size(buckets)
        self.memory = memory_mod.build(self.project.journal, self.memory_size)
        self._memory_tx = len(self.project.journal)
        self._mem_slots = ({tx.n % self.memory_size: tx.n
                            for tx in self.project.journal[-self.memory_size:]} if self.memory_size else {})
        if self.memory_size:
            self.sheet.bind("mem", memory_mod.MEMORY_NS, override=False)
        forget_prefixes(self.model, self.sheet)  # all load-time binds are done; cache afresh
        if self.mirror and len(self.memory):
            self.mirror.sync_memory(set(self.memory), set())
        # D38: a judge's triples are checked against the shapes only if a shape could
        # see them: its predicates appear in the shapes, it makes types, or some shape is
        # validated in full anyway (not a local one). D59: an *algorithm* judge is never
        # checked -- it may build through facts a shape would refuse.
        named = set(self.shapes.objects()) | set(self.shapes.predicates())
        self._derive_checked = {d.iri for d in self.judges
                                if not d.algorithm
                                and (d.predicates & named or RDF.type in d.predicates
                                     or len(self.shape_split.other))}
        # A **switch** (`lr:enabled`) is opt-in: with none in the model, the knowledge or the sheet,
        # `_enabled` is a constant True and no model pays for the lookup (a run that writes one starts
        # reading them, `_derive`).
        self._switches = any(next(g.triples((None, LR.enabled, None)), None) is not None
                             for g in (self.model, self.knowledge, self.sheet))
        self._load_algorithms()  # D59: resolve the code; only approved files are run
        self._derive(None)  # D38: every judge, from the state as it is
        self.lint = lint(self)  # warnings about how the model is written (lint.py)

    def _load_algorithms(self) -> None:
        """Resolve each algorithm judge's code (D59). A file whose bytes the user has approved
        for this project is imported; anything else stays inert, with the reason kept."""
        self._algorithm_fns: dict = {}
        self._algorithm_errors: dict = {}
        for d in self.judges:
            if not d.algorithm:
                continue
            try:
                file, name = code_mod.parse(d.code)
                path = (Path(d.root or self.project.path) / file).resolve()
                digest = code_mod.digest(path)
                if not self.trust.code_trusted(path, digest):
                    self._algorithm_errors[d.iri] = (
                        f"needs approval: {path.name} ({digest[:12]})")
                    continue
                self._algorithm_fns[d.iri] = code_mod.load(path, name)
            except Exception as e:  # a missing file, a syntax error, a bad name ...
                self._algorithm_errors[d.iri] = str(e)

    def trust_algorithms(self) -> list[str]:
        """Approve the code files the model declares (their bytes, now) for this project, and
        load them. `lr run` and `lr check` call this with `--trust-code`."""
        approved = []
        for d in self.judges:
            if not d.algorithm:
                continue
            file, _ = code_mod.parse(d.code)
            path = (Path(d.root or self.project.path) / file).resolve()
            self.trust.trust_code(path, code_mod.digest(path))
            approved.append(str(path))
        self._load_algorithms()
        if self.judges:  # recompute so the newly-approved judges' facts appear now
            d = self._derive(None)
            (cs, cd) = self._carry
            self._carry = (cs, _compose(cd, d))
        self.lint = lint(self)  # the "needs approval" warnings are gone
        return approved

    def algorithm_notes(self) -> dict:
        """The algorithm judges that are not running, and why (needs approval, a bad file, ...)."""
        return dict(self._algorithm_errors)

    def _compile_assemblies(self) -> list[Judge]:
        """Turn an operation's declared inputs into **judges** (doc/notes/domino.md): for each
        `lr:input`, a judge writing `?subject lr:openInput <via>` while the subject lacks a
        `<via>` of the input's class. An action proposer reads that fact and fills the slot; the
        operation's own `lr:where` then matches and it runs. Nothing is written for an operation
        with no declared inputs, so every existing model is unchanged."""
        g = Graph()
        g.bind("lr", LR)
        for op in self.operations:
            if op.subject is None or not op.inputs:
                continue
            s = op.subject.param
            for inp in op.inputs:
                iri = URIRef(f"{op.iri}-input-{inp.param}")
                g.add((iri, RDF.type, LR.Judge))
                g.add((iri, RDFS.label, Literal(f"{op.name}: the input {inp.param} is open")))
                g.add((iri, LR.query, Literal(
                    f"CONSTRUCT {{ ?{s} <{LR.openInput}> <{inp.via}> }} WHERE {{ "
                    f"?{s} a <{op.subject.cls}> . "
                    f"FILTER NOT EXISTS {{ ?{s} <{inp.via}> ?{inp.param} . ?{inp.param} a <{inp.cls}> }} }}")))
        return load_judges(g) if len(g) else []

    def _compile_subsumption(self, graph) -> list[Judge]:
        """The **safe translation** (doc/notes/subsumption.md) and the **one-vocabulary** relation
        (doc/notes/shape_surface.md, D61): `rdfs:subClassOf` / `subPropertyOf` are always on, and a
        `vocab:refines` edge entails both sides (position-determined), so their closure is materialized
        as derived triples by ordinary judges and everything that reads the view subsumes with no change
        to matching. A model with neither emits none, so every existing model is unchanged."""
        g = taxonomy.judges(graph)
        return load_judges(g) if len(g) else []

    def _compile_boolean(self, graph) -> list[Judge]:
        """Boolean algebra (doc/notes/boolean.md): each declared expression (`bool:And` / `bool:Or` /
        `bool:Not`) becomes a judge writing `?s <expr> true` when it holds. Constant predicates keep
        the read set bounded. A model with no expression compiles none, so it is unchanged."""
        g = boolean_mod.judges(graph)
        return load_judges(g) if len(g) else []

    @property
    def sheet(self) -> Graph:
        return self.project.sheet

    # --- validation on or off (D41) ----------------------------------------
    _validation_override: bool | None = None

    @property
    def validation(self) -> bool:
        """Whether the SHACL shapes guard applications, posts and derived triples. When off,
        violations are found only when asked (sheet_violations, lr check)."""
        return self.model_validation if self._validation_override is None else self._validation_override

    def set_validation(self, on: bool | None) -> None:
        """Turn the guard on or off for this session; None: as the model says. Turning it on
        checks the derived triples kept while it was off (an invalid one is dropped)."""
        was = self.validation
        self._validation_override = on
        if self.validation and not was and self.judges:
            self.refresh()  # the mirror up to the sheet, the pending change carried
            d = self._derive(None, recheck=True)
            (cs, cd) = self._carry
            self._carry = (cs, _compose(cd, d))

    # Keep candidates across ticks when the change didn't touch what they read (D33); tests
    # turn it off to compare.
    reuse = True

    def _begin(self) -> None:
        """Start a tick: take the change since the last one, sync the mirror, and decide
        what it invalidates (D33). Operations are matched later, when they're needed
        (`_candidates`): one the change touched stays stale until it's matched again."""
        store = self.sheet.store
        if isinstance(store, RecordingStore):
            self.refresh()  # D38: derived triples first; the change is carried
            (change, derived), self._carry = self._carry, ((set(), set()), (set(), set()))
        else:
            change = None
            self._sync_memory()  # D58: the memory, from the journal
            if self.judges and self.mirror:  # judges query the mirror: sync it first
                self.mirror.sync(self.sheet, self.view, None)
            derived = self._derive(None) if self.judges else (set(), set())
        self._matcher = self.mirror.sync(self.sheet, self.view, change) if self.mirror else None
        if change is not None and (derived[0] or derived[1]):  # a derived value changing is a change too
            change = (change[0] | derived[0], change[1] | derived[1])
        keys = touched(change[0] | change[1]) if change is not None else None
        if not self.reuse or self._kept is None or keys is None:
            self._kept = {}
            self._stale = {op.iri for op in self.operations}
            return
        self._stale |= {op.iri for op in self.operations if affected(self._op_reads[op.iri], keys)}

    def _candidates(self, op: Operation) -> list[Application]:
        """One operation's candidates: matched (bindings and solutions), not built (D36).
        Matched again only if the operation is stale (D33).

        A candidate built in an earlier tick stays built while its operation isn't stale:
        its solutions read nothing that changed, so neither did its effects.
        """
        if op.iri in self._stale:
            self._kept[op.iri] = match(self.view, op, self.model, self._matcher or RdflibMatcher(self.view))
            self._stale.discard(op.iri)
        return [replace(a, violations=list(a.violations)) for a in self._kept[op.iri]]

    def _build(self, app: Application) -> Application:
        """Effects for a candidate, and the knowledge it may not delete (D28). Keeps the result
        on the kept candidate, so later ticks don't build it again."""
        if not app.built:
            build(app, self.view, self.model, self._matcher or RdflibMatcher(self.view))
            kept = next((k for k in self._kept.get(app.operation.iri, ()) if k.id == app.id), None)
            if kept is not None and not kept.built:
                kept.deletes, kept.inserts, kept.built = app.deletes, app.inserts, True
                kept.valid, kept.violations = app.valid, list(app.violations)
        self._protect_knowledge([app])
        return app

    def _enumerate(self, operations=None) -> list[Application]:
        """Every operation's applications, built, without those that change nothing.
        Defaults to the built-in (agent-eligible) operations; `applications()` also shows
        the manual-only ones, which only the human applies (D49)."""
        self._begin()
        ops = self.builtin_operations if operations is None else operations
        apps = [self._build(a) for op in ops for a in self._candidates(op)]
        return [a for a in apps if not empty(a)]

    @property
    def view(self) -> Graph:
        """What everything reads: the sheet, the knowledge (D28), the derived triples
        (D38) and the memory (D58). Write to `sheet`."""
        layers = [g for g in (self.knowledge, self.derived.graph, self.memory) if len(g)]
        return Union(self.sheet, *layers) if layers else self.sheet

    @property
    def asserted(self) -> Graph:
        """The sheet and the knowledge: what isn't derived."""
        return Union(self.sheet, self.knowledge) if len(self.knowledge) else self.sheet

    # --- judges (D38) -------------------------------------------------
    def _derive(self, changed: set | None, recheck: bool = False) -> tuple[set, set]:
        """Recompute the judges a change touches (all of them when `changed` is None),
        in order, dropping derived triples that break a shape (only while validation is on,
        D41). `recheck`: check every derived triple, not only those that changed. Returns
        the derived graph's (added, removed)."""
        if not self.judges:
            return set(), set()
        D, g = self.derived, self.derived.graph
        added, removed = set(), set()
        keys = None if changed is None else touched(changed)
        if keys and LR.enabled in keys:
            self._switches = True  # a run wrote a switch: read them from now on (`_enabled`)

        def owned_elsewhere(t, iri):
            return any(t in out for k, out in D.outputs.items() if k != iri)

        mirror = self.mirror

        def put(t):
            if t not in g:
                g.add(t)
                if mirror:
                    mirror.sync_derived({t}, set())
                if t in removed:
                    removed.discard(t)
                else:
                    added.add(t)

        def take(t, iri):
            if t in g and not owned_elsewhere(t, iri):
                g.remove(t)
                if mirror:
                    mirror.sync_derived(set(), {t})
                if t in added:
                    added.discard(t)
                else:
                    removed.add(t)

        asserted = self.asserted
        prefixes = prologue(self.model, self.sheet)
        forced: set = set()  # judges to run again: they read a triple that was dropped
        for _round in range(4):
            # 1. run, in order, those the change touches: what they read, or their
            #    predicates (a stated value may now clash with a derived one)
            ran, check = [], set()
            for d in self.judges:
                if keys is not None and d.iri not in forced:
                    k = keys | touched(added | removed)
                    # a change touches a component if it touches what it reads or writes -- or its
                    # own switch (`lr:enabled`), which every component reads (the composability slice)
                    if not (LR.enabled in k or affected(d.reads, k) or affected(d.writes, k)):
                        continue
                old = D.outputs.get(d.iri, set())
                new = set() if not self._enabled(d) else (  # a switched-off judge keeps nothing derived
                    self._rule_judge(d) if d.rule is not None else (
                        self._algorithm(d) if d.algorithm else self._construct(prefixes + d.query)))
                D.outputs[d.iri] = new
                for t in old - new:
                    take(t, d.iri)
                for t in new:
                    put(t)
                ran.append(d)
                if d.iri in self._derive_checked and self.validation:
                    if recheck:
                        check |= new
                    # what may now break a shape: its triples that changed or were dropped,
                    # and stated triples with its predicates that changed
                    check |= (old ^ new) | {x.triple for x in D.dropped.get(d.iri, [])}
                    check |= {t for t in (changed or ()) if t[1] in d.predicates}
                D.dropped[d.iri] = []
            # 2. one validation for all of them; drop the derived triples a violation is due to
            mine = {t: d for d in ran if d.iri in self._derive_checked for t in D.outputs[d.iri]}
            dropped_preds: set = set()
            for _ in range(3):  # dropping can uncover more
                if not check:
                    break
                found = self.validate_change(self.view, check, terms=True)
                bad = {x: v for x, v in faults(found, set(mine), asserted)}
                if not bad:
                    break
                for x, v in bad.items():
                    d = mine.pop(x)
                    D.outputs[d.iri].discard(x)
                    take(x, d.iri)
                    D.dropped[d.iri].append(Dropped(x, d.name, v.get("message") or str(v.get("component"))))
                    dropped_preds |= touched({x})
                check = set(bad)
            # 3. those that read what was dropped run again (rare)
            forced = {d.iri for d in self.judges if dropped_preds and affected(d.reads, dropped_preds)}
            if not forced:
                break
            keys = set()  # in the next round, only the forced ones run
        D.source = {t: d.name for d in reversed(self.judges) for t in D.outputs.get(d.iri, ())}
        return added, removed

    def _enabled(self, component) -> bool:
        """A component's **switch** (`lr:enabled`): a judge or an action proposer runs unless the state
        says otherwise (`false`; absent means on, so every existing model is unchanged).

        It is a **place**, not code -- a `when / then` rule, a prompt or the assembler can flip it
        **mid-run** (doc/notes/assemble.md §8: activation as data) -- so it is read from the view each
        tick, and a change to `lr:enabled` makes a judge current (`_derive`). It is **opt-in**: with no
        switch anywhere in the model or the state (`_switches`), this is a constant True and no model
        pays for the lookup."""
        if not self._switches:
            return True
        value = self.view.value(component.iri, LR.enabled)
        return value is None or str(value).lower() != "false"

    def _construct(self, text: str) -> set:
        """A judge's CONSTRUCT on the view: on the mirror when it's in sync (fast
        aggregates), else on rdflib."""
        if self.mirror and self.mirror.synced:
            out = self.mirror.construct(text)
            if out is not None:
                return out
        return set(self.view.query(prepared(text)).graph)

    def _read_slice(self, slice_: tuple) -> set:
        """The declared slice an algorithm judge may see: the matching triples of the view."""
        view = self.view
        out: set = set()
        for pattern in slice_:
            out |= set(view.triples(pattern))
        return out

    def _rule_judge(self, d: Judge) -> set:
        """Run a judge written as a `when / then` rule (doc/notes/rule_triples.md): match the condition
        directly over the view -- no query is rendered -- and take its `add` edits."""
        return rules_mod.derive(d.rule, self.view)

    def _algorithm(self, d: Judge) -> set:
        """Run an algorithm judge (D59): give it the declared read slice, take back a set of
        triples. The *effect* is bounded, not the content: the facts go to the derived layer and
        are **not shape-checked**, and a bad run yields nothing rather than breaking the tick."""
        fn = self._algorithm_fns.get(d.iri)
        if fn is None:
            return set()
        try:
            out = fn(self._read_slice(d.slice))
            return self._checked_output(d, out)
        except Exception as e:
            self._algorithm_errors[d.iri] = str(e)
            return set()

    @staticmethod
    def _checked_output(d: Judge, out) -> set:
        """The triples an algorithm judge returned, kept only if they are well formed: real
        three-part facts, no blank nodes (they would not stay the same across recomputation),
        and only the predicates the judge declared (`lr:derives`: the order and staleness)."""
        triples: set = set()
        for t in out:
            if not (isinstance(t, tuple) and len(t) == 3):
                raise ValueError("an algorithm must return three-part facts")
            s, p, o = t
            if isinstance(s, BNode) or isinstance(o, BNode):
                raise ValueError("an algorithm may not return blank nodes: derived values must "
                                 "stay the same nodes when recomputed")
            if not isinstance(s, URIRef) or not isinstance(p, URIRef):
                raise ValueError("an algorithm returned an invalid subject or predicate")
            if p not in d.predicates:
                raise ValueError(f"an algorithm judge derives only its declared predicates "
                                 f"(lr:derives); got {p.n3()}")
            triples.add(t)
        return triples

    def _sync_memory(self) -> tuple[set, set]:
        """Bring the memory (the ring of recent changes, D58) up to the journal. Returns its
        (added, removed). Incremental: only the new transactions (and the slot each evicts) are
        touched, so the cost is what changed, not the ring's size."""
        if not self.memory_size:
            return set(), set()
        n = len(self.project.journal)
        if n == self._memory_tx:
            return set(), set()
        size = self.memory_size
        added: set = set()
        removed: set = set()

        def take(t):
            if t in self.memory:
                self.memory.remove(t)
                removed.add(t)

        def put(t):
            if t not in self.memory:
                self.memory.add(t)
                added.add(t)

        for tx in self.project.journal[self._memory_tx:n]:
            idx = tx.n % size
            old = self._mem_slots.get(idx)
            if old is not None:  # the slot this transaction overwrites
                for t in memory_mod.commit(self.project.journal[old], size):
                    take(t)
            for t in memory_mod.commit(tx, size):
                put(t)
            self._mem_slots[idx] = tx.n
        for t in list(self.memory.triples((LR.memory, LR.head, None))) + \
                list(self.memory.triples((LR.memory, LR.seq, None))):
            take(t)  # the cursor moves
        for t in memory_mod.cursor(self.project.journal[n - 1].n, size):
            put(t)
        self._memory_tx = n
        if self.mirror and (added or removed):
            self.mirror.sync_memory(added, removed)
        return added, removed

    def refresh(self) -> None:
        """Bring the derived triples (D38) and the memory (D58) up to date with the sheet now,
        e.g. after an edit, so the view is current between ticks. What it takes from the store's
        change record is carried to the next tick (_begin), which still sees it as that tick's
        change."""
        store = self.sheet.store
        if not isinstance(store, RecordingStore):
            self._sync_memory()  # the memory still follows the journal
            return
        ch = store.drain()
        mem = self._sync_memory()
        d = (set(), set())
        changed = ch[0] | ch[1] | mem[0] | mem[1]
        if self.judges and changed:
            if self.mirror:  # judges query the mirror: bring it up to the sheet first
                self.mirror.sync(self.sheet, self.view, ch)
            d = self._derive(changed)
        (cs, cd) = self._carry
        # a memory change is a change like a derived one: it joins the tick's change (D58)
        self._carry = (_compose(cs, ch), _compose(_compose(cd, d), mem))

    def dropped_judges(self) -> list[Dropped]:
        return [x for d in self.judges for x in self.derived.dropped.get(d.iri, [])]

    def fragments(self) -> list[dict]:
        """Each rule's SPARQL **tier** (doc/notes/rule_ir.md): the fragment it is written in, and so
        whether it can compose. A report, never a gate."""
        return fragments_mod.classify(self.model)

    def _protect_knowledge(self, apps: list[Application]) -> list[Application]:
        """An application that would delete knowledge is invalid (D28). Deleting a triple
        that is only derived does nothing, so it isn't part of the effects (D38)."""
        if len(self.derived.graph):
            for app in apps:
                if app.deletes and any(t in self.derived.graph and t not in self.sheet for t in app.deletes):
                    app.deletes = {t for t in app.deletes if t in self.sheet or t not in self.derived.graph}
        if len(self.knowledge):
            for app in apps:
                hit = next((t for t in app.deletes if t in self.knowledge and t not in self.sheet), None)
                if app.valid and hit is not None:
                    app.valid = False
                    app.violations = [{"focus": None, "path": None, "value": None, "component": "knowledge",
                                       "severity": None,
                                       "message": f"would delete knowledge from {self.knowledge_source[hit]}"}]
        return apps

    # Validate only where a change can matter (validation.validate_change); tests turn it
    # off to compare with validating everything.
    incremental_shacl = True

    def validate_change(self, state: Graph, changed: set, terms: bool = False) -> list[dict]:
        """The violations of `state` (the view after `changed`) that the change could have
        caused. Compared with the sheet's own violations, they give the new ones."""
        if self.incremental_shacl:
            return validate_change(state, changed, self.shapes, self.shape_split, terms=terms)
        return validate(state, self.shapes, terms=terms)

    def blocking(self, found: list[dict]) -> list[dict]:
        """Violations without those a derived triple causes (D38: an invalid derived triple
        is dropped, it never blocks). `found` must have been validated with terms."""
        if self.judges and len(self.derived.graph):
            asserted = self.asserted
            found = [v for v in found if not is_derived_fault(v, self.derived.graph, asserted)]
        for v in found:
            v.pop("terms", None)
        return found

    def sheet_violations(self) -> list[dict]:
        return validate(self.view, self.shapes)

    # --- applications ----------------------------------------------------
    def applications(self) -> list[Application]:
        """All applications, each validated, for display.

        An application is invalid if one of its operation's postconditions (lr:ensures)
        fails on its resulting state, or if its resulting state has SHACL violations that
        the current state does not have (so an already-invalid sheet, see D13, does not
        block everything). A manual-only operation (D49) is shown to the human but never
        proposed to an agent.
        """
        apps = self._enumerate(self.display_operations)
        tick = _Tick(self)
        for app in apps:
            tick.check(app, self.resulting_state(app))
        return apps

    # --- action proposers (doc/notes/domino.md) --------------------------
    def _awake(self, proposer, fired=None) -> bool:
        """A proposer is awake when a judge it names has a current report.

        A proposer that names no judge is always awake; a judge that found nothing wakes
        nobody, and a proposer is only ever asked about the judges it named (domino.md).

        `fired`: the judges that produced output **in the state being competed on** -- the search's
        derived layer, carried on a searched view (`search.py`). It is what lets a reading that wakes
        a judge wake the proposer that listens to it (doc/notes/interpretations.md §3). None: compete
        on the base view, whose judge outputs are the tick's own (`self.derived.outputs`).
        """
        if not proposer.listens_to:
            return True
        if fired is not None:
            return bool(proposer.listens_to & fired)
        return any(self.derived.outputs.get(j) for j in proposer.listens_to)

    # --- translations (doc/notes/translations.md) ------------------------
    def set_translations(self, on: bool) -> None:
        """Turn the whole translation system on or off for this session. The hallucination lever
        (doc/notes/translations.md): disabled, a stalled tick stays stalled and no reading happens."""
        self.translations_on = bool(on)

    def _translate(self) -> tuple[Graph, list]:
        """The greedy depth-1 read: read the current view through the enabled translations, in
        **recency** order, up to the flat **depth** (N), each pass seeing the previous one's triples.
        Returns (the translated triples, the chain that fired). It is a **reading**: the triples are
        never merged into the view or the sheet. It is the fast path a stalled tick tries before the
        **search** (`_search_unstall`), of which it is the depth-1, no-backtracking special case."""
        enabled = [t for t in self.translations if t.enabled]
        if not enabled or self.translation_depth <= 0 or not self.translations_on:
            return Graph(), []
        prefixes = prologue(self.model, self.sheet)
        out = Graph()
        used: list = []
        for t in translations_mod.rank(enabled, self.project.journal):
            if len(used) >= self.translation_depth:
                break
            base = self.view
            if len(out):
                graphs = list(self.view.graphs) if isinstance(self.view, Union) else [self.view]
                base = Union(*graphs, out)
            got = set(base.query(prepared(prefixes + t.query)).graph)
            if got:  # the pass fired: it read the shape as this one
                for triple in got:
                    out.add(triple)
                used.append(t)
        return out, used

    # --- the search (doc/notes/interpretations.md) ------------------------
    def search(self, goal, *, max_depth: int = 4, include_moves: bool = False):
        """Explore readings (and, optionally, moves) to a state where `goal(view)` holds: a
        depth-first search with a per-node **cursor**, a **visited set** and a **one-step
        surrender** (doc/notes/interpretations.md §5). Nothing is applied -- the caller decides
        whether to apply the winning path. The tick uses it (`_search_unstall`) when it stalls; this
        is the same tool a loop or a probe may call directly."""
        from . import search as search_mod
        return search_mod.search(self, goal, max_depth=max_depth, include_moves=include_moves)

    def decide_actions(self, record: bool = False) -> tuple[Application | None, TickReport]:
        """One tick with action proposers: the highest bucket that has an applicable action
        wins, the best score within it, above that bucket's threshold (doc/notes/domino.md).

        An action is applicable when it builds and its postconditions hold; the SHACL shapes
        do **not** gate it, because reaching a valid state may mean passing through an invalid
        one. Nothing above the floor means the drive has decayed to rest: the run is done.

        `record`: write the decision to the acquisition log (the choice and the full support),
        which is what the tick does (`step`) and inspection does not.

        When nothing matches exactly, the tick **falls back** (doc/notes/interpretations.md §5):
        first the cheap depth-1 greedy read (`_translate`, recency order), then -- if that does not
        unstall -- the **search** over the readings (depth-first to the flat depth N) for a state
        where a proposer applies. The reading is a *reading*: never merged into the sheet or the
        shared view, only used to reach the one winning action (which *is* applied).
        """
        self._begin()
        report = TickReport()
        tick = _Tick(self)
        prefixes = prologue(self.model, self.sheet)
        thresholds = self._bucket_thresholds

        candidates = self._compete(self.view, self._matcher or RdflibMatcher(self.view),
                                   report=report, tick=tick, prefixes=prefixes)
        winner = select_action(candidates, thresholds)
        if winner is None:
            # the fallback (doc/notes/interpretations.md §5): nothing matched exactly. First the
            # cheap depth-1 greedy read (recency), then -- if that does not unstall -- the **search**
            # over the readings for a state where a proposer applies. Neither merges the reading;
            # only the one winning action is applied.
            def take(base: Graph):
                reached = self._compete(base, RdflibMatcher(base), report=report,
                                        tick=tick, prefixes=prefixes)
                return select_action(reached, thresholds), reached

            graphs = list(self.view.graphs) if isinstance(self.view, Union) else [self.view]
            # tier 1 (D60): the compiled lookup -- one hop per macro, before the walk.
            if winner is None and self.macros:
                for macro in self.macros:
                    got = set(self.view.query(prepared(prefixes + macro.query)).graph)
                    if not got:
                        continue
                    forward = Graph()
                    for triple in got:
                        forward.add(triple)
                    report.translated = [t.name for t in macro.chain]
                    fallback_winner, reached = take(Union(*graphs, forward))
                    if fallback_winner is not None:
                        winner, candidates = fallback_winner, reached
                        break
            # tier 2 (D60): the bounded walk -- the greedy depth-N read of the authored translations.
            if winner is None:
                read, used = self._translate()
                if used:
                    report.translated = [t.name for t in used]
                    fallback_winner, reached = take(Union(*graphs, read))
                    if fallback_winner is not None:
                        winner, candidates = fallback_winner, reached
            # tier 3: the search over the readings (never a promotion -- D60).
            if winner is None:
                found = self._search_unstall(report, tick, prefixes)
                if found is not None:
                    fallback_winner, reached = take(found.state)
                    if fallback_winner is not None:
                        winner, candidates = fallback_winner, reached
        report.consulted = list(dict.fromkeys(report.consulted))
        for c in candidates:
            report.records.append(Record(c.proposer.name, str(c.application.operation.iri),
                                         dict(c.application.bindings), c.score, 1.0,
                                         "chosen" if c is winner else "not checked",
                                         comment=c.proposer.comment, woken_by=list(c.woken_by),
                                         reasons=list(c.reasons)))
        if record and winner is not None:
            self.record_action(winner, candidates, report)  # the acquisition record (domino.md)
        return (winner.application if winner else None), report

    def clock(self) -> "ClockEdge":
        """One **edge** of the circuit (doc/notes/circuit.md): settle the derived layer, then fire
        **every enabled component at once** -- a **flow** (the default) all apply; a **pick**
        (`lr:pick true`) competes, one wins. The effects merge by plain **set semantics**
        (`state' = (state ∪ adds) \\ deletes`); a place written by more than one fired component is
        **reported** (`ClockEdge.merged`), never resolved -- the merge law is the author's (the rule).
        They are applied in a deterministic order from **one snapshot**, with no re-derive between --
        which is what *one edge* means for a set-based state."""
        self._begin()
        report = TickReport()
        tick = _Tick(self)
        prefixes = prologue(self.model, self.sheet)
        matcher = self._matcher or RdflibMatcher(self.view)
        cands = self._compete(self.view, matcher, report=report, tick=tick, prefixes=prefixes)
        flows = [c for c in cands if not c.proposer.pick]
        winner = select_action([c for c in cands if c.proposer.pick], self._bucket_thresholds)
        chosen = sorted(flows, key=lambda c: str(c.proposer.iri)) + ([winner] if winner else [])
        per_place: dict = {}
        for c in chosen:
            for p in {p for _s, p, _o in c.application.inserts}:
                per_place[p] = per_place.get(p, 0) + 1
        merged = sorted((p for p, n in per_place.items() if n > 1), key=str)
        for c in chosen:
            self.apply(c.application, run_tools=False)
        if chosen:
            self.tool_phase()
        report.consulted = list(dict.fromkeys(report.consulted))
        return ClockEdge(chosen, winner, merged, report)

    def _compete(self, base: Graph, matcher, report: TickReport | None = None,
                 tick: "_Tick | None" = None, prefixes: str | None = None) -> list[Candidate]:
        """The competition at one state: every **awake** proposer's applicable, built action, scored
        (doc/notes/domino.md). The SHACL shapes do **not** gate an action, because reaching a valid
        state may mean passing through an invalid one. `report`, when given, collects who was
        consulted and why each proposer woke; the search's goal passes none, so a speculative node
        never pollutes the tick's report."""
        tick = tick or _Tick(self)
        prefixes = prefixes if prefixes is not None else prologue(self.model, self.sheet)
        fired = getattr(base, "fired_judges", None)  # a searched state's judges (search.py), else None
        out: list[Candidate] = []
        for p in self.action_proposers:
            if not self._enabled(p) or not self._awake(p, fired):  # the switch, then the wake
                continue
            if report is not None:
                report.consulted.append(p.name)
            # why this proposer is awake: the judges it names that produced a report *in this state*
            if fired is not None:
                woken = tuple((d.name, d.comment) for d in self.judges
                              if d.iri in p.listens_to and d.iri in fired)
            else:
                woken = tuple((d.name, d.comment) for d in self.judges
                              if d.iri in p.listens_to and self.derived.outputs.get(d.iri))
            if p.is_rule:  # the `when / then` form: matched directly (doc/notes/rule_triples.md §6)
                for binding, params, inserts, deletes in p.rule_candidates(base, mint):
                    app = Application(app_id(p.operation, params), p.operation, params,
                                      deletes, inserts, built=True)
                    self._protect_knowledge([app])
                    if not app.valid:
                        continue
                    if not tick.check(app, self.resulting_state(app, base), shacl=False):
                        continue
                    reasons = tuple(p.rule_breakdown(base, binding, self.model))
                    score = p.score_of(reasons)
                    out.append(Candidate(p, app, score, reasons, woken))
                continue
            for app in match(base, p.operation, self.model, matcher):
                build(app, base, self.model, matcher)
                self._protect_knowledge([app])
                if not app.valid or empty(app):
                    continue
                # postconditions hold; the shapes don't gate an action (domino.md)
                if not tick.check(app, self.resulting_state(app, base), shacl=False):
                    continue
                # one breakdown, two uses: the score and the reasons are the same numbers
                reasons = tuple(p.breakdown(base, app.bindings, prefixes, matcher))
                score = p.score_of(reasons)
                out.append(Candidate(p, app, score, reasons, woken))
        return out

    def _search_unstall(self, report: TickReport, tick: _Tick, prefixes: str):
        """The generalised fallback (doc/notes/interpretations.md §5): a stalled tick **searches** the
        readings -- depth-first, to the flat depth N -- for a state where a proposer applies, and
        returns that `Found` (nothing applied, the tree virtual). `Engine._translate` is the depth-1,
        recency-ordered special case; the search **backtracks**, so a chain the single greedy pass
        misses is still reachable. None when there is nothing to search."""
        depth = self.translation_depth
        if depth <= 0 or not self.translations_on or not self.translations:
            return None
        from . import search as search_mod
        thresholds = self._bucket_thresholds

        def applies(view: Graph) -> bool:
            return select_action(self._compete(view, RdflibMatcher(view), tick=tick, prefixes=prefixes),
                                 thresholds) is not None

        found = search_mod.search(self, applies, max_depth=depth, include_moves=False)
        if found is not None:
            report.translated = [s.name for s in found.steps]  # the winning chain (an explanation)
            report.explored, report.pruned = found.explored, found.pruned
        return found

    def record_action(self, winner, candidates, report: TickReport | None = None) -> dict | None:
        """Append one action-proposer decision to the acquisition log (doc/notes/domino.md): the
        state's reference, the choice with its utility, and the full **support** -- every competing
        action. The miner reads the not-chosen side from the support; the replay re-runs the context
        from the record alone. Nothing when the project isn't persistent (D29)."""
        if not self.project.persist:
            return None
        rec = activity.record(self.project, winner.application, [c.application for c in candidates],
                              source="autopilot")
        rec["choice"]["proposer"] = winner.proposer.name
        rec["choice"]["utility"] = float(winner.score)
        # the explanation, recorded so the decision is self-explaining (D49/D52, pack_authoring §5)
        rec["choice"]["comment"] = winner.proposer.comment
        rec["choice"]["reasons"] = [{"reason": r, "contribution": float(v)} for r, v in winner.reasons]
        rec["choice"]["woken_by"] = [{"judge": n, "comment": c} for n, c in winner.woken_by]
        if report is not None and report.translated:
            # the reading chain the decision leaned on (doc/notes/translations.md §4, D52): the
            # enabled set and the flat depth are pinned by the model version; the chain is *why* the
            # action was reachable. The speculative tree is not kept -- only the winning path.
            rec["choice"]["readings"] = list(report.translated)
            rec["readings"] = {"chain": list(report.translated), "depth": self.translation_depth,
                               "explored": report.explored, "pruned": report.pruned}
        for entry, c in zip(rec["support"], candidates):
            entry["proposer"] = c.proposer.name
            entry["utility"] = float(c.score)
        activity.write(self.activity_path, rec)
        return rec

    def resulting_state(self, app: Application, base: Graph | None = None) -> Graph:
        """The state after `app`, as a read-only overlay on `base` (the view, or a fallback
        translation overlay), not a copy.

        For a no-op, `base` itself. Do not modify either.
        """
        view = self.view if base is None else base
        if app.noop:
            return view
        return Overlay(view, app.deletes, app.inserts)

    def apply(self, app: Application, run_tools: bool = True, kind: str = "tick",
              checked: bool | None = None) -> None:
        if app.noop:  # choosing to stop changes nothing, so there's nothing to journal
            return
        apply_delta(self.sheet, app.deletes, app.inserts)
        # Effects are computed once and kept while nothing they read changes, new names
        # included: once applied, compute them again, or the next time makes nothing new.
        for kept in (self._kept or {}).get(app.operation.iri, ()):
            if kept.id == app.id:
                kept.built, kept.deletes, kept.inserts = False, set(), set()
        nm = self.sheet.namespace_manager
        # D41: the guard was off, or (an action proposer) the change was not gated by it
        unchecked = {"validated": "false"} if checked is False or not self.validation else {}
        self.project.record(app.inserts, app.deletes, kind=kind, label=app.operation.name,
                            bindings=" ".join(f"?{k}={v.n3(nm)}" for k, v in sorted(app.bindings.items())),
                            **unchecked)
        if run_tools:
            self.tool_phase()

    # --- the activity log (D49/D50) ---------------------------------------
    def record_decision(self, app: Application, support: list[Application],
                        source: str = "manual") -> dict | None:
        """Append one decision to the durable activity log (`doc/notes/agent_net.md` §7): the
        choice, the full support, the model version, and the context's reference. Nothing
        when the project isn't persistent (D29: `lr check` writes nothing)."""
        if not self.project.persist:
            return None
        rec = activity.record(self.project, app, support, source)
        activity.write(self.activity_path, rec)
        return rec

    def record_input(self, sentence: str, focus, proposed: list[dict],
                     kept: list | None = None, correction: list[dict] | None = None) -> dict | None:
        """Append one runtime-input record (`doc/notes/vocabulary_learning.md`): the utterance, the
        spans the converter proposed, the terms the user kept. The learner
        (`benchmarks/learn_vocabulary.py`) reads these. Nothing when the project isn't
        persistent."""
        if not self.project.persist:
            return None
        rec = activity.input_record(self.project, sentence, str(focus) if focus is not None else None,
                                    proposed, kept or [], correction or [])
        activity.write(self.activity_path, rec)
        return rec

    def activity_log(self, limit: int | None = None) -> list[dict]:
        """The decisions recorded so far, oldest first (the last `limit` when given)."""
        return activity.read(self.activity_path, project=self.project, limit=limit)

    def reset(self) -> None:
        """Clear the runtime state: back to the seed (D17). The authored model files are
        never touched; only `.lr/` (the journal and snapshot) goes, so the run starts over."""
        shutil.rmtree(self.project.state_dir, ignore_errors=True)
        self.project = Project.load(self.project.path, persist=self.project.persist)
        self.project.sheet = recording_copy(self.project.sheet)
        self.reload_model()

    # --- journaled changes outside operations -----------------------------
    def _journaled(self, fn: Callable[[], None], **headers) -> None:
        before = set(self.sheet)
        fn()
        after = set(self.sheet)
        self.project.record(after - before, before - after, **headers)

    def edit(self, add=(), remove=()) -> None:
        """A manual change to the sheet, journaled as one transaction."""
        locked = [t for t in remove if t in self.knowledge and t not in self.sheet]
        if locked:
            raise ValueError(f"read-only knowledge from {self.knowledge_source[locked[0]]}: "
                             f"{' '.join(x.n3() for x in locked[0])}")

        def do():
            for t in remove:
                self.sheet.remove(t)
            for t in add:
                self.sheet.add(t)
        self._journaled(do, kind="edit")

    def new_violations(self, added) -> list[dict]:
        """The violations that adding these triples would add (none with validation off)."""
        if not self.validation:
            return []
        added = set(added)
        found = self.blocking(self.validate_change(Overlay(self.view, (), added), added, terms=True))
        if not found:
            return []
        baseline = {violation_key(v) for v in self.sheet_violations()}
        return [v for v in found if violation_key(v) not in baseline]

    # --- channels (D25) ----------------------------------------------------
    def post(self, text: str):
        """Post a message to lr:in; returns its minted IRI.

        Raises PostError if the snippet breaks the posting conditions, or if it would add
        SHACL violations (a malformed command is refused, unlike a direct edit).
        """
        triples, root = parse_post(text, self.model, self.sheet)
        added, iri = mint_post(triples, root)
        new = self.new_violations(added)
        if new:
            raise PostError("the message breaks the model's shapes", new)
        apply_delta(self.sheet, (), added)
        self.project.record(added, (), kind="input", label=iri.n3(self.sheet.namespace_manager))
        return iri

    def messages(self, channel: str) -> list[Message]:
        return messages(self.project, channel)

    def ack(self, iris) -> int:
        """Acknowledge lr:out messages: delete them and their parts. Returns how many."""
        wanted = set(iris)
        found = [m for m in self.messages("out") if m.iri in wanted]
        gone = {t for m in found for t in m.triples}
        if gone:
            apply_delta(self.sheet, gone, ())
            self.project.record((), gone, kind="ack",
                                label=" ".join(m.iri.n3(self.sheet.namespace_manager) for m in found))
        return len(found)

    def undo(self):
        """Revert the latest journaled change; returns its transaction or None."""
        return self.project.undo()

    # --- tools -----------------------------------------------------------
    def run_tool(self, tool: Tool, args=(), *, state: Graph | None = None) -> set:
        """Run a declared **pure** tool over `state` (default: the sheet) and return the triples it
        **adds** -- writing nothing and journaling nothing, so the run is safe to **roll back**: a
        search keeps the triples if its branch wins and discards them if it loses
        (doc/notes/algorithm_tools.md; assemble.md §8).

        Only a tool declared **side-effect free** (`lr:pure`) may run here: its only effect is the
        triples, so nothing outside the engine can be left behind. An effectful tool is refused -- the
        honest outcome is the **ask**, or a committed run through the tool phase (`tool_phase`). The
        claim is **trusted**, not verified (a tool is an external process); the D42 rules still bound
        its output. A tool that fails yields no triples (the reason is kept in `tool_errors`)."""
        if not tool.pure:
            raise ToolEffectError(
                f"{tool.label} is not declared side-effect free (lr:pure): running it speculatively "
                f"would leave a side effect -- it needs a commit")
        command = tool.render(args)
        base = Graph()
        base += (state if state is not None else self.sheet)
        before = set(base)
        call = PendingCall(BNode(), command, format=tool.format)
        self.shell.run(base, call, prefixes=(self.model, self.sheet))
        code = base.value(call.iri, LR.exitCode)
        failed = base.value(call.iri, LR.status) == FAILED or (code is not None and int(code) != 0)
        if failed:
            lines = [str(base.value(n, LR.text)) for n in base.objects(call.iri, LR.stderrLine)]
            self._tool_errors[tool.iri] = "; ".join(lines) or f"the tool exited {code}"
        else:
            self._tool_errors[tool.iri] = None
        return {t for t in base if t not in before and t[0] != call.iri}

    def tool_errors(self) -> dict:
        """Why a speculative tool run produced no triples (a failed command, a refused output)."""
        return {k: v for k, v in self._tool_errors.items() if v}

    def pending_calls(self) -> list[PendingCall]:
        return self.shell.pending(self.sheet)

    def _run_call(self, call: PendingCall) -> None:
        def check(added: set) -> list[str]:  # D42: tool output is checked like a paste
            return [f"{v['focus']}{' ' + v['path'] if v['path'] else ''}: {v['message']}"
                    for v in self.new_violations(added)]
        self.shell.run(self.sheet, call, prefixes=(self.model, self.sheet), check=check)

    def _ready_assembled(self) -> list[Application]:
        """The **assembled** operations that are *ready*: their declared inputs are all present, so
        the operation matches. These are *run* as calls (in the tool phase), never selected as
        candidates (doc/notes/domino.md)."""
        if not self.assemble_operations:
            return []
        if self.judges:
            self.refresh()  # the compiled judge (an open input) must be current before matching
        matcher, tick, out = RdflibMatcher(self.view), _Tick(self), []
        for op in self.assemble_operations:
            for app in match(self.view, op, self.model, matcher):
                build(app, self.view, self.model, matcher)
                self._protect_knowledge([app])
                if not app.valid or empty(app):
                    continue
                if tick.check(app, self.resulting_state(app)):
                    out.append(app)
        return out

    def tool_phase(self) -> None:
        """Between ticks: run the **calls** that are built. A tool call waits for the approver's
        decision; an **assembled operation** — its declared inputs all present — runs without one.
        Both are a call, built step by step and then *run* (doc/notes/domino.md), so an assembled
        operation runs exactly where a tool call does."""
        self._calls_applied = None
        for app in self._ready_assembled():
            self.apply(app, run_tools=False, kind="tick")
            if self.judges:
                self.refresh()
            self._calls_applied = app
        if self.approver is None:
            return
        for call in self.pending_calls():
            decision = self.approver(call)
            if decision is True:
                self._journaled(lambda: self._run_call(call), kind="tool", label=call.command)
            elif decision is False:
                self._journaled(lambda: self.shell.reject(self.sheet, call), kind="tool-rejected", label=call.command)

    def focus_done(self, iri: URIRef) -> None:
        """The UI has moved to what an lr:Focus request asked for: a tool's result, journaled as one."""
        if (iri, RDF.type, LR.Focus) not in self.sheet or (iri, LR.status, PENDING) not in self.sheet:
            raise KeyError(f"No pending focus request {iri.n3()}")
        self._journaled(lambda: self.sheet.set((iri, LR.status, DONE)), kind="tool",
                        label=f"focus {iri.n3(self.sheet.namespace_manager)}")

    def resolve(self, call_id: str, approve: bool) -> None:
        for call in self.pending_calls():
            if call.iri.n3() == call_id:
                action = self._run_call if approve else (lambda c: self.shell.reject(self.sheet, c))
                self._journaled(lambda: action(call),
                                kind="tool" if approve else "tool-rejected", label=call.command)
                return
        raise KeyError(f"No pending call {call_id}")

    # --- autopilot -------------------------------------------------------
    def step(self) -> StepResult:
        """One autopilot tick. The previous tick's calls run first (tools and assembled operations)."""
        self.tool_phase()
        if self.pending_calls():
            return StepResult("awaiting-approval")
        best, report = self.decide_actions(record=True)  # the action-proposer model (domino.md)
        checked = False  # an action's change is not SHACL-checked, so journal it as unchecked
        if best is None:
            if self._calls_applied is not None:  # the tool phase ran a call (an assembled operation)
                return StepResult("applied", self._calls_applied, report)
            return StepResult("done", report=report)
        if best.noop:
            return StepResult("stopped", best, report)
        self.apply(best, run_tools=False, checked=checked)
        if self.judges:
            self.refresh()  # so the view shows this tick's derived values (D38)
        return StepResult("applied", best, report)

    def run(self, max_ticks: int | None = None, on_step: Callable[[StepResult], None] | None = None) -> StepResult:
        ticks = 0
        while max_ticks is None or ticks < max_ticks:
            result = self.step()
            if on_step:
                on_step(result)
            if result.status != "applied":
                return result
            ticks += 1
        return StepResult("applied")
