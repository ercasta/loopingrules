"""The engine: enumerate, validate, score, apply; tool phase between ticks."""

from __future__ import annotations

import random
import shutil
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable, Literal as Lit

from rdflib import RDF, RDFS, Graph, Literal, URIRef, Variable

from . import activity
from .actions import (Candidate, bucket_thresholds, load_action_proposers, select as select_action)
from .channels import Message, PostError, messages, mint_post, parse_post
from .controllers import APPLICATION, OPERATION, Controller, load_controllers, operation_view, scoring_view
from .definitions import Source, conflicts, source
from .judges import Judge, Derived, Dropped, faults, is_derived_fault, load_judges, order
from .experts import Pool, fires as hand_fires, load_experts, root_of
from .operations import (Application, Operation, application_for, build, condition_violation, empty, holds,
                         load_operations, match)
from .proposer_code import CodeRef, code_ref, load
from .proposers import (BUILTIN, Dispatch, Net, Proposal, Proposer, Record, TickReport, load_proposers, mix, read_graph,
                        normalize, proposals_graph, read_proposals)
from .lint import lint
from .mirror import RdflibMatcher, make_mirror
from .project import GEN, Project
from .readsets import affected, controller_shape, pattern_reads, reads, touched
from .store import (NamedGraphs, NamedView, Overlay, RecordingStore, Union, apply_delta, prepared, prologue,
                    recording_copy, select)
from .tools.shell import PendingCall, ShellTool, subprocess_executor
from .validation import split_shapes, validate, validate_change, violation_key
from .vocab import BUILTIN_SHAPES, DONE, LR, PENDING

GEN_PREFIX = str(GEN)  # minted names (D8)

# Pool controllers score experts by identity (doc/notes/experts.md): ?score is trust, ?intensity
# is how strongly the member's hand rises (what a pool passes up to its parent).
_EXPERT = Variable("expert")
_SCORE = Variable("score")
_INTENSITY = Variable("intensity")

# approver(call) -> True (run), False (reject), None (leave pending for later)
Approver = Callable[[PendingCall], "bool | None"]


@dataclass
class StepResult:
    # applied: `application` was applied; stopped: the no-op `application` won (D21);
    # done: nothing is applicable; awaiting-approval: a tool call waits for a decision.
    status: Lit["applied", "stopped", "awaiting-approval", "done"]
    application: Application | None = None
    report: TickReport | None = None  # the proposal phase, when there are proposers (D35)


def choose(apps: list[Application]) -> Application | None:
    """The autopilot's pick among the valid applications (D34): the best operation, then
    the best of its applications.

    - Operations rank by their score (`op_total`). Among equals, an operation with
      effects comes before a no-op (D21: a no-op must strictly win), then the first
      enumerated (by operation IRI).
    - Within the operation, the highest `total` wins; ties go to the first enumerated
      (by parameter values).
    """
    valid = [a for a in apps if a.valid]
    if not valid:
        return None
    lead = min(valid, key=lambda a: (-a.op_total, a.noop))  # min keeps the first of equals
    return max((a for a in valid if a.operation.iri == lead.operation.iri), key=lambda a: a.total)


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
        self.active = [c for c in engine.controllers if c.active and c.kind == APPLICATION]
        self.op_active = [c for c in engine.controllers if c.active and c.kind == OPERATION]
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

    def score(self, app: Application) -> None:
        """Each entry is the controller's weighted contribution (D23), from the current state
        and the application's bindings (D36). A score kept from an earlier tick is reused (D33)."""
        engine = self.engine
        cache = engine._scores.setdefault(app.operation.iri, {}) if engine.reuse else {}
        missing = [c for c in self.active if (app.id, c.iri) not in cache]
        if missing:
            view = engine.view
            graphs = scoring_view(view, app)
            for c in missing:
                gate = engine._ctl_gate.get(c.iri)
                cache[(app.id, c.iri)] = (0.0 if gate is not None and app.operation.iri not in gate
                                          else c.weight * c.score(view, graphs, self.prefixes))
        app.scores = {c.name: cache[(app.id, c.iri)] for c in self.active}

    def op_scores(self, op: Operation) -> dict[str, float]:
        """An operation's weighted score from each operation controller (D34), kept across
        ticks while the change doesn't touch what the controller reads (D33)."""
        engine = self.engine
        cache = engine._op_scores
        missing = [c for c in self.op_active if (op.iri, c.iri) not in cache]
        if missing:
            view = engine.view
            graphs = operation_view(view, op.iri)
            for c in missing:
                gate = engine._ctl_gate.get(c.iri)
                cache[(op.iri, c.iri)] = (0.0 if gate is not None and op.iri not in gate
                                          else c.weight * c.score(view, graphs, self.prefixes))
        return {c.name: cache[(op.iri, c.iri)] for c in self.op_active}


class Engine:
    def __init__(self, project: Project, shell: ShellTool | None = None, approver: Approver | None = None,
                 proposers: dict | None = None, code_trust: Callable | None = None,
                 activity_path: str | Path | None = None):
        """`proposers`: {proposer IRI: implementation} for the lr:Proposers the model
        declares (D35). The code comes from whoever runs the engine, never from the model.
        `code_trust(CodeRef) -> bool`: whether to load a proposer's declared
        lr:implementation (D37); without it, declared code never runs."""
        self.project = project
        self._impls = {URIRef(str(k)): v for k, v in (proposers or {}).items()}
        self.code_trust = code_trust
        # D49/D50: the activity log lives beside trust (per user), not in the project
        self.activity_path = Path(activity_path) if activity_path else activity.default_path()
        self._code_impls: dict = {}  # (file, sha256, name) -> the loaded implementation
        self.rng = random.Random(0)  # for sampling (D35); reseed for another run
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
        self.sources: list[Source] = [source("project", None, self.project.model)]
        self.sources += [source(layer.name, layer.name, layer.graph) for layer in self.project.layers]
        problems = conflicts(self.sources)
        if problems:
            raise ValueError("conflicting definitions: " + "; ".join(problems))
        self.model = Graph()  # every definition, with every source's prefixes
        self.knowledge = Graph()
        self.knowledge_source: dict = {}
        self.operations: list[Operation] = []
        self.controllers: list[Controller] = []
        self.proposers: list[Proposer] = []
        self.action_proposers: list = []
        judges: list[Judge] = []
        experts, pools, pool_controllers = [], [], []
        folders = {None: self.project.path, **{layer.name: layer.path for layer in self.project.layers}}
        for src in self.sources:
            for prefix, ns in list(src.definitions.namespaces()) + list(src.knowledge.namespaces()):
                self.model.bind(prefix, ns, override=False)
            self.model += src.definitions
            self.operations += load_operations(src.definitions, layer=src.layer)
            self.controllers += load_controllers(src.definitions, layer=src.layer)
            self.proposers += load_proposers(src.definitions, layer=src.layer, folder=folders.get(src.layer))
            self.action_proposers += load_action_proposers(src.definitions, layer=src.layer)
            judges += load_judges(src.definitions, layer=src.layer)
            e, p, pc = load_experts(src.definitions, layer=src.layer)
            experts += e.values()
            pools += p.values()
            pool_controllers += pc.values()
            for t in src.knowledge:
                self.knowledge.add(t)
                self.knowledge_source.setdefault(t, "knowledge" if src.layer is None else src.name)
        self.operations.sort(key=lambda o: str(o.iri))
        self.action_proposers.sort(key=lambda p: str(p.iri))
        # doc/notes/domino.md: each bucket's floor (lr:Normal / lr:Override lr:threshold). The
        # declaration is knowledge, so read it from the definitions and the knowledge together.
        buckets = self.model if not len(self.knowledge) else Union(self.model, self.knowledge)
        self._bucket_thresholds = bucket_thresholds(buckets)
        judges += self._compile_assemblies()  # the declared inputs become judges (domino.md)
        self.judges = order(judges)  # D38: each after those it reads
        self.derived = Derived()
        self._carry = ((set(), set()), (set(), set()))  # (sheet, derived) changes refresh() took early
        # D35: proposers, and the operations only they propose
        by_iri = {op.iri: op for op in self.operations}
        for pr in self.proposers:
            unknown = sorted(str(o) for o in pr.proposes if o not in by_iri)
            if unknown:
                raise ValueError(f"proposer {pr.name} proposes unknown operations: {', '.join(unknown)}")
            self._attach(pr)
        self.proposers.sort(key=lambda pr: str(pr.iri))
        self._ops_by_iri = by_iri
        external = {o for pr in self.proposers for o in pr.proposes}
        # D49: a manual-only operation is never a candidate for an agent; the UI still offers it
        self.manual_operations = [op for op in self.operations if op.manual_only]
        # An *assembled* operation (declared inputs) is a call, not a candidate: it is run by the
        # tool phase when complete, never selected by D34 (doc/notes/domino.md).
        self.assemble_operations = [op for op in self.operations if op.inputs]
        self.builtin_operations = [op for op in self.operations
                                   if op.iri not in external and not op.manual_only and not op.inputs]
        self.display_operations = sorted(self.builtin_operations + self.manual_operations,
                                         key=lambda op: str(op.iri))
        # Experts and pools (doc/notes/experts.md): a hierarchical router over the operations' owners.
        # With no pool, routing is off and every tick is exactly D34/D36.
        self.experts = {e.iri: e for e in experts}
        self.pools = {p.iri: p for p in pools}
        self.pool_controllers = {c.iri: c for c in pool_controllers}
        for p in self.pools.values():
            for m in p.members:
                if m not in self.pools and m not in self.experts:
                    raise ValueError(f"{p.name} has a member {m} that is not an expert or a pool")
        for c in self.pool_controllers.values():
            for p in c.pools:
                if p not in self.pools:
                    raise ValueError(f"{c.name}: lr:pool {p} is not a lr:Pool")
        # each pool sums its own controllers (D34 one level up); a controller names its pool
        self._pool_controllers_for: dict = {}
        for c in sorted(self.pool_controllers.values(), key=lambda c: str(c.iri)):
            for p in c.pools:
                self._pool_controllers_for.setdefault(p, []).append(c)
        self._intensity_cache: dict = {}  # a node's resolved hand intensity, per tick
        # Router inertia (doc/notes/experts.md): each node's decaying momentum. On an applied tick
        # every node on the winning path gains 1, and every node decays by `momentum_decay`.
        self._parents: dict = {}
        for p in self.pools.values():
            for m in p.members:
                self._parents.setdefault(m, []).append(p.iri)
        self._momentum: dict = {iri: 0.0 for iri in [*self.experts, *self.pools]}
        owner: dict = {}
        for e in self.experts.values():
            for o in e.owns:
                if o not in by_iri:
                    raise ValueError(f"{e.name} owns an unknown operation {o}")
                if o in owner:
                    raise ValueError(f"operation {by_iri[o].name} is owned by two experts "
                                     f"({owner[o].name}, {e.name})")
                owner[o] = e
        self._owning_expert = {o: e.iri for o, e in owner.items()}
        self._owned_builtin = {e.iri: [op for op in self.builtin_operations if op.iri in set(e.owns)]
                               for e in self.experts.values()}
        self._unowned_builtin = [op for op in self.builtin_operations if op.iri not in owner]
        self.root_pool = root_of(self.pools)
        self._check_pools()
        self._dispatch = Dispatch(self.proposers)
        self._net = Net(self.proposers)  # D36: who reads whose proposals
        self._change: set | None = None  # this tick's change, for the triggers (set by _begin)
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
        # D33: what each operation and controller reads, and what was kept from the last tick.
        # D57: `self.knowledge` bounds a dynamic name, so a generic rule (a dimension, a hub
        # role) reads a finite set, not ALL -- knowledge is immutable, so it is fixed at load.
        prefixes = prologue(self.model, self.sheet)
        universe = self.knowledge
        self._op_reads = {
            op.iri: frozenset().union(pattern_reads(op.where, prefixes, universe),
                                      *(pattern_reads(c.ask, prefixes, universe) for c in op.requires),
                                      *(pattern_reads(st.where, prefixes, universe) for st in op.steps))
            for op in self.operations}
        self._ctl_reads = {c.iri: reads(prefixes + c.query, universe) for c in self.controllers}
        # The operations a controller's required `lr:this lr:operation` allows (None: any):
        # for the others its query has no row, so its score is 0 without running it.
        self._ctl_gate = {c.iri: controller_shape(prefixes + c.query)["gate"] for c in self.controllers}
        self._kept: dict | None = None   # operation -> its candidates, as enumerated
        self._stale: set = set()         # operations to match again before their candidates are used
        self._scores: dict = {}          # operation -> {(application id, controller IRI): weighted score}
        self._op_scores: dict = {}       # (operation IRI, operation controller IRI) -> weighted score
        self._matcher = None             # this tick's matcher (the synced mirror), set by _begin
        self.mirror = make_mirror(self.knowledge)  # None: patterns are matched by rdflib
        # D38: a judge's triples are checked against the shapes only if a shape could
        # see them: its predicates appear in the shapes, it makes types, or some shape is
        # validated in full anyway (not a local one).
        named = set(self.shapes.objects()) | set(self.shapes.predicates())
        self._derive_checked = {d.iri for d in self.judges
                                if d.predicates & named or RDF.type in d.predicates or len(self.shape_split.other)}
        self._derive(None)  # D38: every judge, from the state as it is
        self.lint = lint(self)  # warnings about how the model is written (lint.py)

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

    # Keep candidates and scores across ticks when the change didn't touch what they read
    # (D33); tests turn it off to compare.
    reuse = True

    # Router inertia (doc/notes/experts.md): a node's momentum decays by this each applied tick,
    # and +1 is added to the winning path — so an incumbent's edge fades (γ = 0: no memory).
    momentum_decay = 0.5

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
            if self.judges and self.mirror:  # judges query the mirror: sync it first
                self.mirror.sync(self.sheet, self.view, None)
            derived = self._derive(None) if self.judges else (set(), set())
        self._matcher = self.mirror.sync(self.sheet, self.view, change) if self.mirror else None
        self._intensity_cache = {}  # hand intensities are recomputed each tick
        if change is not None and (derived[0] or derived[1]):  # a derived value changing is a change too
            change = (change[0] | derived[0], change[1] | derived[1])
        self._change = change[0] | change[1] if change is not None and self._kept is not None else None
        keys = touched(change[0] | change[1]) if change is not None else None
        if not self.reuse or self._kept is None or keys is None:
            self._kept, self._scores, self._op_scores = {}, {}, {}
            self._stale = {op.iri for op in self.operations}
            return
        self._stale |= {op.iri for op in self.operations if affected(self._op_reads[op.iri], keys)}
        dropped = {iri for iri, r in self._ctl_reads.items() if affected(r, keys)}
        if dropped:
            for cache in self._scores.values():
                for k in [k for k in cache if k[1] in dropped]:
                    del cache[k]
            for k in [k for k in self._op_scores if k[1] in dropped]:
                del self._op_scores[k]

    def _candidates(self, op: Operation) -> list[Application]:
        """One operation's candidates: matched (bindings and solutions), not built (D36).
        Matched again only if the operation is stale (D33). Scores are kept for candidates
        that come back, since controllers read only the state and the bindings; `_begin`
        drops those whose controller reads what changed.

        A candidate built in an earlier tick stays built while its operation isn't stale:
        its guards, solutions and steps read nothing that changed, so neither did its effects.
        """
        if op.iri in self._stale:
            self._kept[op.iri] = match(self.view, op, self.model, self._matcher or RdflibMatcher(self.view))
            ids = {a.id for a in self._kept[op.iri]}
            self._scores[op.iri] = {k: v for k, v in self._scores.get(op.iri, {}).items() if k[0] in ids}
            self._stale.discard(op.iri)
        return [replace(a, violations=list(a.violations), scores={}) for a in self._kept[op.iri]]

    def _build(self, app: Application) -> Application:
        """Guards and effects for a candidate (D36), and the knowledge it may not delete (D28).
        Keeps the result on the kept candidate, so later ticks don't build it again."""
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
        """What everything reads: the sheet, the knowledge (D28) and the derived triples
        (D38). Write to `sheet`."""
        fixed = self.knowledge
        if len(self.derived.graph):
            fixed = Union(self.knowledge, self.derived.graph) if len(self.knowledge) else self.derived.graph
        return Union(self.sheet, fixed) if len(fixed) else self.sheet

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
                    if not (affected(d.reads, k) or affected(d.writes, k)):
                        continue
                old = D.outputs.get(d.iri, set())
                new = self._construct(prefixes + d.query)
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

    def _construct(self, text: str) -> set:
        """A judge's CONSTRUCT on the view: on the mirror when it's in sync (fast
        aggregates), else on rdflib."""
        if self.mirror and self.mirror.synced:
            out = self.mirror.construct(text)
            if out is not None:
                return out
        return set(self.view.query(prepared(text)).graph)

    def refresh(self) -> None:
        """Bring the derived triples up to date with the sheet now (D38), e.g. after an
        edit, so the view is current between ticks. What it takes from the store's change
        record is carried to the next tick (_begin), which still sees it as that tick's change."""
        store = self.sheet.store
        if not isinstance(store, RecordingStore):
            return
        ch = store.drain()
        d = (set(), set())
        if self.judges and (ch[0] or ch[1]):
            if self.mirror:  # judges query the mirror: bring it up to the sheet first
                self.mirror.sync(self.sheet, self.view, ch)
            d = self._derive(ch[0] | ch[1])
        (cs, cd) = self._carry
        self._carry = (_compose(cs, ch), _compose(cd, d))

    def dropped_judges(self) -> list[Dropped]:
        return [x for d in self.judges for x in self.derived.dropped.get(d.iri, [])]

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
        """All applications, each validated and scored, for display.

        An application is invalid if a guard (lr:requires) blocks it, if one of its
        operation's postconditions (lr:ensures) fails on its resulting state, or if
        its resulting state has SHACL violations that the current state does not
        have (so an already-invalid sheet, see D13, does not block everything).
        Each carries its operation's score (`op_scores`, D34); only valid ones are
        scored within their operation (`scores`).

        This matches every operation and validates every application. Autopilot uses
        `pick`, which matches and validates only as much as it needs. Operations only
        proposers propose (D35) aren't matched, and a manual-only operation (D49) is
        shown to the human but never proposed to an agent.
        """
        apps = self._enumerate(self.display_operations)
        tick = _Tick(self)
        for app in apps:
            app.op_scores = tick.op_scores(app.operation)
            if not app.valid:  # blocked by a guard: no delta to check or score
                continue
            tick.check(app, self.resulting_state(app))
            if app.valid:
                tick.score(app)
        return apps

    # --- experts and pools (doc/notes/experts.md) -------------------------------
    def _check_pools(self) -> None:
        """A pool may not be reached through a cycle (or walking it never ends)."""
        if self.root_pool is None:
            return
        state: dict = {}

        def visit(iri) -> None:
            state[iri] = "open"
            if iri in self.pools:
                for m in self.pools[iri].members:
                    if m in self.pools:
                        if state.get(m) == "open":
                            raise ValueError(f"the expert pools form a cycle through {self.pools[m].name}")
                        if state.get(m) is None:
                            visit(m)
            state[iri] = "done"

        visit(self.root_pool)

    def _raises(self, iri) -> bool:
        """Whether an expert (or any member of a pool) raises a hand this tick."""
        if iri in self.experts:
            return self.experts[iri].raises(self.view, self._change)
        pool = self.pools[iri]
        if pool.hands and any(hand_fires(h, self.view, self._change) for h in pool.hands):
            return True
        return any(self._raises(m) for m in pool.members)

    def _pool_rank(self, pool: Pool):
        """One pool's raised members, their summed trust, and the intensity each contributes.

        The controllers are the pool's own (D34 one level up): each returns `?score` (trust)
        and may return `?intensity`, the intensity that member contributes to the pool's hand.
        A controller with no `lr:pool` is linted and scores nowhere.
        """
        raised = [m for m in pool.members if self._raises(m)]
        trust = {m: 0.0 for m in raised}
        contrib: dict = {}
        for ctl in [c for c in self._pool_controllers_for.get(pool.iri, []) if c.active]:
            scores, intens = self._pool_run(pool.iri, ctl, raised)
            for m, s in scores.items():
                if m in trust:
                    trust[m] += ctl.weight * s
            for m, v in intens.items():
                if m in trust and v > contrib.get(m, float("-inf")):
                    contrib[m] = v
        return raised, trust, contrib

    def _intensity(self, iri) -> float:
        """A node's hand intensity: what its parent reads. An expert's is declared
        (`lr:intensity`, default 1); a pool's is its controllers' `?intensity` for its raised
        members, else each member's own intensity — the loudest member (a fixed rule)."""
        if iri in self._intensity_cache:
            return self._intensity_cache[iri]
        if iri in self.experts:
            value = self.experts[iri].intensity
        else:
            raised, _trust, contrib = self._pool_rank(self.pools[iri])
            value = max((contrib.get(m, self._intensity(m)) for m in raised), default=0.0)
        self._intensity_cache[iri] = value
        return value

    def _winning_nodes(self, expert) -> set:
        """Every node on an expert's path to the root: itself, its pool, that pool's pool, up."""
        out: set = set()
        stack = [expert]
        while stack:
            n = stack.pop()
            if n in out:
                continue
            out.add(n)
            stack += self._parents.get(n, [])
        return out

    def _update_momentum(self, op_iri) -> None:
        """One applied tick: every node's momentum decays, and the winning path gains 1. A
        node's momentum is what a pool controller reads (`?expert lr:momentum`) for inertia."""
        for k in self._momentum:
            self._momentum[k] *= self.momentum_decay
        expert = self._owning_expert.get(op_iri)
        if expert is not None:
            for n in self._winning_nodes(expert):
                self._momentum[n] = self._momentum.get(n, 0.0) + 1.0

    def _pool_order(self, pool: Pool, members: list) -> list:
        """The raised members, the pool's controllers' summed trust highest first (ties by IRI)."""
        _raised, trust, _contrib = self._pool_rank(pool)
        return sorted(members, key=lambda m: (-trust.get(m, 0.0), str(m)))

    def _pool_run(self, pool_iri, ctl, members: list):
        """One controller: {member: ?score} and {member: ?intensity} (only where bound). GRAPH
        lr:hands carries the pool, every raised member, its manifest, and its resolved
        intensity (`lr:intensity`), so a controller reads how strongly each member's hand rises."""
        wanted = set(members)
        hands = Graph(identifier=LR.hands)
        hands.add((LR.this, LR.pool, pool_iri))
        for m in members:
            hands.add((LR.this, LR.expert, m))
            for t in self.model.triples((m, None, None)):
                if t[1] != LR.intensity:  # the resolved value is injected below
                    hands.add(t)
            hands.add((m, LR.intensity, Literal(self._intensity(m))))
            hands.add((m, LR.momentum, Literal(self._momentum.get(m, 0.0))))
        view = self.view
        named = NamedGraphs({LR.before: lambda: NamedView(view, LR.before),
                             LR.hands: lambda: hands})
        q = prepared(prologue(self.model, self.sheet) + ctl.query)
        scores: dict = {}
        intens: dict = {}
        for row in select(q, view, named):
            e = row.get(_EXPERT)
            if e not in wanted:
                continue
            v = row.get(_SCORE)
            try:
                scores[e] = float(v.toPython()) if v is not None else 0.0
            except (TypeError, ValueError, AttributeError) as ex:
                raise ValueError(f"{ctl.name}: ?score is not numeric: {v!r}") from ex
            i = row.get(_INTENSITY)
            if i is not None:
                try:
                    intens[e] = float(i.toPython())
                except (TypeError, ValueError, AttributeError) as ex:
                    raise ValueError(f"{ctl.name}: ?intensity is not numeric: {i!r}") from ex
        return scores, intens

    def _route(self) -> list | None:
        """The operations as groups, in the experts' order (top-down), or None with no pool.
        A member that didn't raise a hand is skipped, so its branch is not walked."""
        if self.root_pool is None:
            return None
        groups: list = []
        seen: set = set()

        def walk(iri) -> None:
            if iri in seen:
                return
            seen.add(iri)
            if iri in self.pools:
                pool = self.pools[iri]
                raised, _trust, _contrib = self._pool_rank(pool)
                for m in self._pool_order(pool, raised):
                    walk(m)
            else:
                ops = self._owned_builtin.get(iri)
                if ops:
                    groups.append(ops)

        walk(self.root_pool)
        if self._unowned_builtin:  # operations no expert owns are always candidates
            groups.append(self._unowned_builtin)
        return groups

    def _ranked_operations(self, tick: "_Tick") -> list:
        """Autopilot's operation order: routed by the experts (doc/notes/experts.md) when a pool
        exists, else D34's flat ranking. Within a group, the operation controllers order."""
        def key(op):
            return (-sum(tick.op_scores(op).values()), op.noop)

        groups = self._route()
        if groups is None:
            return sorted(self.builtin_operations, key=key)
        return [op for g in groups for op in sorted(g, key=key)]

    def pick(self) -> Application | None:
        """The application autopilot would choose: `choose` over the agent-eligible
        applications (D34; a manual-only operation, D49, is never proposed to an agent).

        Two steps (D34): rank the operations by their operation controllers, then go
        down the ranking. Each operation is matched only when its turn comes; its
        candidates are scored by the controllers and validated in score order, and the
        first valid one wins. Operations ranked below the winner are never matched.
        """
        self._begin()
        return self._pick()

    def _pick(self) -> Application | None:
        tick = _Tick(self)
        # The experts route the operations (doc/notes/experts.md); with no pool, D34's flat ranking.
        for op in self._ranked_operations(tick):  # sorted is stable: among equals, operation IRI order
            apps = [a for a in self._candidates(op) if a.valid]
            if not apps:
                continue
            op_scores = tick.op_scores(op)
            for app in apps:
                app.op_scores = dict(op_scores)
                tick.score(app)
            # D36: build and check in score order; the first that passes wins. One a guard
            # blocks, or that changes nothing, is passed over (D21: as if never enumerated).
            for app in sorted(apps, key=lambda a: -a.total):  # stable: among equals, the first enumerated
                self._build(app)
                if not app.valid or empty(app):
                    continue
                if tick.check(app, self.sheet if app.noop else self.resulting_state(app)):
                    return app
        return None

    # --- action proposers (doc/notes/domino.md) --------------------------
    def _awake(self, proposer) -> bool:
        """A proposer is awake when a judge it names has a current report.

        A proposer that names no judge is always awake; a judge that found nothing wakes
        nobody, and a proposer is only ever asked about the judges it named (domino.md).
        """
        if not proposer.listens_to:
            return True
        return any(self.derived.outputs.get(j) for j in proposer.listens_to)

    def decide_actions(self, record: bool = False) -> tuple[Application | None, TickReport]:
        """One tick with action proposers: the highest bucket that has an applicable action
        wins, the best score within it, above that bucket's threshold (doc/notes/domino.md).

        An action is applicable when it builds and its postconditions hold; the SHACL shapes
        do **not** gate it, because reaching a valid state may mean passing through an invalid
        one. Nothing above the floor means the drive has decayed to rest: the run is done.

        `record`: write the decision to the acquisition log (the choice and the full support),
        which is what the tick does (`step`) and inspection does not.
        """
        self._begin()
        report = TickReport()
        tick = _Tick(self)
        prefixes = prologue(self.model, self.sheet)
        thresholds = self._bucket_thresholds
        matcher = self._matcher or RdflibMatcher(self.view)
        candidates: list[Candidate] = []
        for p in self.action_proposers:
            if not self._awake(p):
                continue
            report.consulted.append(p.name)
            for app in match(self.view, p.operation, self.model, matcher):
                build(app, self.view, self.model, matcher)
                self._protect_knowledge([app])
                if not app.valid or empty(app):
                    continue
                # postconditions hold; the shapes don't gate an action (domino.md)
                if not tick.check(app, self.resulting_state(app), shacl=False):
                    continue
                candidates.append(Candidate(p, app, p.score(self.view, app.bindings, prefixes)))
        winner = select_action(candidates, thresholds)
        for c in candidates:
            report.records.append(Record(c.proposer.name, str(c.application.operation.iri),
                                         dict(c.application.bindings), c.score, 1.0,
                                         "chosen" if c is winner else "not checked"))
        if record and winner is not None:
            self.record_action(winner, candidates)  # the acquisition record (doc/notes/domino.md)
        return (winner.application if winner else None), report

    def record_action(self, winner, candidates) -> dict | None:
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
        for entry, c in zip(rec["support"], candidates):
            entry["proposer"] = c.proposer.name
            entry["utility"] = float(c.score)
        activity.write(self.activity_path, rec)
        return rec

    def _attach(self, pr: Proposer) -> None:
        """Give a proposer its code (D37): the host's, else its declared file if trusted."""
        pr.impl, pr.status = self._impls.get(pr.iri), "ready"
        if pr.impl is not None or pr.query is not None:
            return
        ref = code_ref(pr)
        if ref is None:
            pr.status = "no implementation"
        elif not ref.sha256:
            pr.status = f"missing file: {ref.file.name}"
        elif self.code_trust is None or not self.code_trust(ref):
            pr.status = "needs approval"
        else:
            key = (str(ref.file), ref.sha256, ref.attr)
            try:
                if key not in self._code_impls:
                    self._code_impls[key] = load(ref)
                pr.impl = self._code_impls[key]
            except Exception as e:  # broken code doesn't stop the model from loading
                pr.status = f"failed to load: {e!r}"

    def code_refs(self) -> list[CodeRef]:
        """The declared proposer code of the model (D37), whether approved or not."""
        return [r for r in (code_ref(pr) for pr in self.proposers if pr.iri not in self._impls) if r is not None]

    # --- proposers (D35, D36) -----------------------------------------------
    # Deterministic mode (None): wait for every consulted proposer, one after the other.
    # Live mode (seconds): run each level's code proposers in threads; one that misses the
    # deadline is an error, and its output is empty for the tick.
    deadline: float | None = None
    sampling = False  # draw from the mix (seeded) instead of taking its best
    builtin_weight = 1.0
    _pool: ThreadPoolExecutor | None = None

    def decide(self) -> tuple[Application | None, TickReport]:
        """One tick's choice with proposers (D35, D36).

        1. The built-in proposer (D34) proposes: its winner with probability 1, or, when
           some proposer reads its output, every candidate in D34's order.
        2. The other proposers run level by level (the net): those without inputs when
           their trigger fires; those with inputs when it fires (or always, without a
           trigger), else they pass their inputs through.
        3. The selection mixes the outputs nobody reads (the sinks) by weight, and ranks
           them: the operation preferences (D34's operation controllers) first, a no-op
           after an operation with effects (D21), then probability, proposer IRI, rank.
        4. Each in that order (or by drawing, when sampling) is checked like any
           application; the first valid one wins.
        """
        self._begin()
        report = TickReport()
        net, view = self._net, self.view
        fired = self._dispatch.fired(self._change, view)
        tick = _Tick(self)
        outputs: dict = {}
        self._tick_candidates: dict = {}  # proposal key -> the built-in's matched candidate
        self._prechecked = None
        report.consulted.append("built-in")
        if net.builtin_consumed:
            outputs[BUILTIN] = self._builtin_all(tick)
        else:
            win = self._pick()
            outputs[BUILTIN] = [] if win is None else [Proposal(win.operation.iri, win.bindings, win.total,
                                                                 1.0, BUILTIN)]
            if win is not None:
                self._tick_candidates[outputs[BUILTIN][0].key()] = self._prechecked = win
        weights = {BUILTIN: self.builtin_weight, **{pr.iri: pr.weight for pr in self.proposers}}

        for level in net.levels:
            calls = {}
            for pr in level:
                inputs = mix([(outputs.get(i, []), weights[i]) for i in pr.inputs if i in weights]) \
                    if pr.inputs else None
                if not (pr.active and pr.runnable) or not (pr.iri in fired or (pr.inputs and not pr.triggers)):
                    outputs[pr.iri] = inputs or []  # not consulted: passes its inputs through
                    continue
                report.consulted.append(pr.name)
                calls[pr.iri] = (pr, inputs)
            threaded = {k: v for k, v in calls.items() if self.deadline is not None and v[0].query is None}
            if threaded:
                if self._pool is None:
                    self._pool = ThreadPoolExecutor(max(4, len(self.proposers)))
                futures = {k: self._pool.submit(*self._call(pr, inputs)) for k, (pr, inputs) in threaded.items()}
                done, _ = wait(futures.values(), timeout=self.deadline)
            for k, (pr, inputs) in calls.items():
                if k in threaded:
                    f = futures[k]
                    if f not in done:
                        report.errors.append(f"proposer {pr.name} missed the deadline ({self.deadline:g} s)")
                        outputs[k] = []
                        continue
                    outputs[k] = self._consult(pr, report, f.result)
                else:
                    fn, *args = self._call(pr, inputs)
                    outputs[k] = self._consult(pr, report, lambda fn=fn, args=args: fn(*args))

        entries = mix([(outputs.get(x, []), weights[x]) for x in net.sinks])
        names = {BUILTIN: "built-in", **{pr.iri: pr.name for pr in self.proposers}}
        ranked = []
        for p in entries:
            op = self._ops_by_iri.get(p.operation)
            pref = sum(tick.op_scores(op).values()) if op is not None else 0.0
            rec = Record(names.get(p.by, str(p.by)), str(p.operation), dict(p.bindings), p.score, p.probability)
            report.records.append(rec)
            ranked.append(((-pref, bool(op and op.noop), -p.probability, str(p.by), p.rank, p.key()), p, rec))
        ranked.sort(key=lambda x: x[0])
        while ranked:
            if self.sampling:  # among the best operation preference, draw by probability
                tier = [x for x in ranked if x[0][:2] == ranked[0][0][:2]]
                r, i = self.rng.random() * sum(x[1].probability for x in tier), 0
                while i < len(tier) - 1 and r >= tier[i][1].probability:
                    r -= tier[i][1].probability
                    i += 1
                item = tier[i]
                ranked.remove(item)
            else:
                item = ranked.pop(0)
            _, prop, rec = item
            app, why = self._check_proposal(prop, tick)
            rec.status = "invalid: " + why if why else "chosen"
            if why is None:
                return app, report
        return None, report

    def _builtin_all(self, tick: "_Tick") -> list[Proposal]:
        """Every candidate of the built-in operations, not built, in D34's order (operation
        preference, effects before a no-op, operation IRI, then the controllers' score
        within), with equal probabilities: the order is carried as the rank."""
        ranked = self._ranked_operations(tick)
        out = []
        for op in ranked:
            apps = [a for a in self._candidates(op) if a.valid]
            for app in apps:
                tick.score(app)
            for app in sorted(apps, key=lambda a: -a.total):
                p = Proposal(op.iri, app.bindings, app.total, None, BUILTIN, len(out))
                self._tick_candidates[p.key()] = app
                out.append(p)
        return [replace(p, probability=1.0 / len(out)) for p in out]

    def _call(self, pr: Proposer, inputs):
        """(function, *arguments) that run one proposer."""
        if pr.query is not None:
            return (self._run_query, pr, inputs or [])
        reads = read_graph(self.view, pr.reads)  # D37: only what it declares
        return (pr.impl, reads) if not pr.inputs else (pr.impl, reads, inputs or [])

    def _run_query(self, pr: Proposer, inputs: list[Proposal]) -> list[Proposal]:
        """A query proposer (D36): its CONSTRUCT on the current state, with the input
        proposals as GRAPH lr:proposals; the lr:Proposals it builds are its output."""
        from rdflib.plugins.sparql.evaluate import evalPart
        from rdflib.plugins.sparql.sparql import QueryContext
        view = self.view
        q = prepared(prologue(self.model, self.sheet) + pr.query)
        named = NamedGraphs({LR.before: lambda: NamedView(view, LR.before),
                             LR.proposals: lambda: proposals_graph(inputs)})
        ctx = QueryContext(named, initBindings={})
        ctx.graph = view
        ctx.prologue = q.prologue
        result = evalPart(ctx, q.algebra)
        return read_proposals(result["graph"])

    def _consult(self, pr: Proposer, report: TickReport, call) -> list[Proposal]:
        """A proposer's output as a distribution, or [] after logging an error."""
        try:
            out = call()
        except Exception as e:  # a proposer's failure is an error of the tick, not of the engine
            report.errors.append(f"proposer {pr.name} failed: {e!r}")
            return []
        props, pass_score = out if isinstance(out, tuple) else (out, None)
        bad = [p for p in props if p.operation not in self._ops_by_iri]
        if bad:
            report.errors.append(f"proposer {pr.name} proposed unknown operations: "
                                 + ", ".join(sorted({str(p.operation) for p in bad})))
            props = [p for p in props if p not in bad]
        return normalize(pr, list(props), pass_score)

    def _check_proposal(self, prop: Proposal, tick: _Tick) -> tuple[Application | None, str | None]:
        """Check a proposal against the current sheet, as any application: lr:where with the
        bindings, the guards, the effects, the knowledge (D28), then lr:ensures and SHACL.
        One the built-in proposer matched this tick is built from its match."""
        cand = self._tick_candidates.get(prop.key())
        if cand is not None:
            app = self._build(cand)
            if not app.valid:
                return None, "; ".join(v["message"] for v in app.violations)
            if empty(app):
                return None, "it changes nothing"
            if cand is self._prechecked:  # the built-in's winner: already checked by _pick
                return app, None
        else:
            op = self._ops_by_iri.get(prop.operation)
            if op is None:
                return None, "unknown operation"
            if op.manual_only:
                return None, "a manual-only operation is never proposed to an agent (D49)"
            app = application_for(self.view, op, dict(prop.bindings), self.model, self._matcher)
            if isinstance(app, str):
                return None, app
            self._protect_knowledge([app])
            if not app.valid:
                return None, app.violations[0]["message"]
        if not tick.check(app, self.sheet if app.noop else self.resulting_state(app)):
            return None, "; ".join(v.get("message") or str(v.get("component")) for v in app.violations[:3])
        return app, None

    def resulting_state(self, app: Application) -> Graph:
        """The state after `app`, as a read-only overlay on the sheet (not a copy).

        For a no-op, the sheet itself. Do not modify either.
        """
        if app.noop:
            return self.view
        return Overlay(self.view, app.deletes, app.inserts)

    def apply(self, app: Application, run_tools: bool = True, kind: str = "tick",
              checked: bool | None = None) -> None:
        if app.noop:  # choosing to stop changes nothing, so there's nothing to journal
            return
        apply_delta(self.sheet, app.deletes, app.inserts)
        self._update_momentum(app.operation.iri)  # router inertia: the winning path gains 1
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
        report = None
        checked = None
        best = None
        if self.action_proposers:  # the action-proposer model (doc/notes/domino.md)
            best, report = self.decide_actions(record=True)
            checked = False  # an action's change is not SHACL-checked, so journal it as unchecked
        if best is None:  # nothing above the floor: the ordinary path still runs (the bridge below)
            best, report = self._ordinary_tick(report)
            checked = None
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

    def _ordinary_tick(self, report):
        """The original selection path (D34, D35-D36). It is the **coexistence bridge**
        (doc/notes/domino.md): while a model still carries ordinary operations, they run when no
        action proposer is above its floor, so nothing is thrown away on day one. It goes once every
        move is an action proposer. `report` (the action tick's, if any) passes through when `pick`
        runs."""
        if any(pr.active and pr.runnable for pr in self.proposers):
            return self.decide()
        return self.pick(), report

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
