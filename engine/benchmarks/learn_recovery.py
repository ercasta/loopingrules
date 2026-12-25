"""The synthetic recovery test (`doc/notes/agent_net.md` §13): can a first learner recover a
policy whose answer is known, from decisions captured the way the activity log captures
them -- while a random and a hidden-context policy are *not* recovered?

    .venv/Scripts/python benchmarks/learn_recovery.py [seed] [contexts]

What it does, and why each piece is here:

- **A stand-in user.** Three policies choose among the agent-eligible operations of
  `examples/train-trip`. `P_real` is the answer we want back: among the `train:choose`
  candidates inside the trip's `budget`, the one minimising `price + k*lateness + m*changes`;
  when none is in budget, `also allow a change` (re-search) if changes are not allowed yet,
  else `raise the budget by 20`. `P_random` picks uniformly, `P_hidden` picks by a fact never
  written to the sheet -- the two negative controls that keep "recovered" from being a
  tautology.

- **Driving headless.** A seeded `train-trip` project; one context per decision (the policy
  is stateless, §6). Each decision goes through `Engine.record_decision`, so the *same*
  capture path the UI uses writes a durable record.

- **The feature vocabulary**, as data: named SPARQL expressions over the candidate
  (`GRAPH lr:action`) and the context (the state). Candidate features are the raw signals
  (`price`, `changes`, `late` vs `arriveBy`, `onTime`, `inBudget`); operation features are a
  *systematic* expansion -- each operation indicator times each combination of the state
  conditions (`fit`, `changesAllowed`) -- so the branch in `P_real` is expressible without
  the vocabulary being a re-encoding of it.

- **The learner.** Conditional logit (softmax) maximum likelihood -- convex, and the same
  softmax the engine mixes with -- fit in pure Python (no dependency). The artifact is the
  weights, and the weights are **data**: two SPARQL controllers (`lr:OperationController`
  and `lr:Controller`, D34's two levels) are emitted and loaded back, so the run that
  follows is the engine's own selection over *learned* score functions.

- **The check.** On held-out contexts: does the learned #1 equal the policy's choice, above
  the chance rate? `P_real` must be recovered; the controls must not. The learned weights
  are also compared with the known ones (up to the scale softmax leaves free).

Reconstruction from the log alone (replaying the journal to `journal_tx` to rebuild the
context) is the next step, for the human sessions; here the synthetic states are held in
memory beside their records.

This is a regression target, not a shipped feature: passing proves capture + a first
learner; failing is diagnostic -- the features are too weak (§11.2) or the context is
missing a triple (§6).
"""

from __future__ import annotations

import math
import random
import shutil
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from rdflib import RDF, RDFS, Graph, Literal, Namespace, URIRef, Variable

from loopingrules import activity
from loopingrules.controllers import load_controllers, operation_view
from loopingrules.engine import Engine
from loopingrules.project import Project
from loopingrules.readsets import controller_shape, reads
from loopingrules.store import NamedGraphs, prepared, prologue, select

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
EXAMPLE = EXAMPLES / "train-trip"
T = Namespace("https://example.org/train#")
ST = Namespace("https://example.org/station#")

CHOOSE, ALLOW, STRETCH, WAIT = T.choose, T.allowChanges, T.stretchBudget, T.wait

# The known answer (the weights `P_real` uses; the objective is in €).
K_LATE = 40.0      # penalty per hour late
M_CHANGES = 25.0   # penalty per change
TEMP = 40.0        # P_real is a softmax over the objective at this temperature, not an
                   # exact argmin: a user is not perfectly consistent, and without the
                   # noise a deterministic policy leaves the weights unidentifiable
                   # (every separating direction fits equally well).


# --- the contexts ------------------------------------------------------------

@dataclass
class Train:
    iri: str
    price: float
    departs: str
    arrives: str
    changes: int
    on_time: float  # reliability, a distractor P_real does not use


@dataclass
class Context:
    index: int
    budget: int
    arrive_by: str
    changes_allowed: bool
    trains: list[Train] = field(default_factory=list)


def clock(minutes: int) -> str:
    h, m = divmod(minutes, 60)
    return f"{h % 24:02}:{m:02}"


def minutes(text: str) -> int:
    h, m = text.split(":")
    return int(h) * 60 + int(m)


def generate(seed: int, n: int) -> list[Context]:
    """`n` independent contexts: a trip (budget, arriveBy, maybe maxChanges) and a few trains."""
    rng = random.Random(seed)
    out = []
    for i in range(n):
        budget = rng.choice([35, 45, 55, 70, 85, 100, 120])
        arrive_by = clock(60 * rng.randint(10, 13) + 15 * rng.randint(0, 3))
        changes_allowed = rng.random() < 0.4
        trains = []
        for j in range(rng.randint(5, 9)):
            dep = 60 * rng.randint(7, 12) + 10 * rng.randint(0, 5)
            dur = 60 * rng.randint(2, 4) + 15 * rng.randint(0, 3)
            changes = 1 if rng.random() < 0.45 else 0
            trains.append(Train(
                iri=f"ctx{i}_t{j}",
                price=round(rng.uniform(25, 130), 2),
                departs=clock(dep),
                arrives=clock(dep + dur),
                changes=changes,
                on_time=round(rng.uniform(0.5, 0.99), 2)))
        out.append(Context(i, budget, arrive_by, changes_allowed, trains))
    return out


# --- the engine, seeded per context ------------------------------------------

def load_engine(work: Path) -> Engine:
    proj = work / "train-trip"
    shutil.copytree(EXAMPLE, proj, ignore=shutil.ignore_patterns(".lr", "__pycache__"))
    eng = Engine(Project.load(proj), activity_path=work / "activity.jsonl")
    eng.set_validation(False)  # synthetic states: the guard adds cost, not signal
    eng.reuse = False          # independent contexts; never reuse a stale candidate
    return eng


def seed_context(eng: Engine, ctx: Context) -> URIRef:
    """Add one context to the sheet; the caller undoes it afterwards."""
    trip = URIRef(f"{T}trip_{ctx.index}")
    date = Literal("2026-12-20")
    add = [(trip, RDF.type, T.Trip), (trip, T["from"], ST.Milano), (trip, T.to, ST.Roma),
           (trip, T.date, date), (trip, T.budget, Literal(ctx.budget)),
           (trip, T.arriveBy, Literal(ctx.arrive_by))]
    if ctx.changes_allowed:
        add.append((trip, T.maxChanges, Literal(1)))
    for tr in ctx.trains:
        iri = URIRef(T + tr.iri)
        add += [(iri, RDF.type, T.Train), (iri, T.forTrip, trip),
                (iri, T["from"], ST.Milano), (iri, T.to, ST.Roma), (iri, T.date, date),
                (iri, T.price, Literal(tr.price)), (iri, T.departs, Literal(tr.departs)),
                (iri, T.arrives, Literal(tr.arrives)), (iri, T.changes, Literal(tr.changes)),
                (iri, T.onTime, Literal(tr.on_time)),
                (iri, RDFS.label, Literal(f"train {tr.iri}"))]
    eng.edit(add=add)
    return trip


def app_key(app):
    """A stable order over applications, whatever order the matcher returned them in."""
    binds = " ".join(f"{k}={v.n3()}" for k, v in sorted(app.bindings.items()))
    return (str(app.operation.iri), binds)


def eligible(eng: Engine, apps) -> list:
    """Only the agent-eligible candidates: manual-only operations are the human's (§2)."""
    builtin = {op.iri for op in eng.builtin_operations}
    return sorted((a for a in apps if a.operation.iri in builtin), key=app_key)


# --- the stand-in users ------------------------------------------------------

def late(train: Train, by: str) -> float:
    return max(0, minutes(train.arrives) - minutes(by)) / 60.0


def objective(train: Train, by: str) -> float:
    return train.price + K_LATE * late(train, by) + M_CHANGES * train.changes


def _trains_by_app(ctx):
    trains = {t.iri: t for t in ctx.trains}
    return lambda a: trains[str(a.bindings["train"]).rsplit("#", 1)[-1]]


def _by_op(apps):
    out = {}
    for a in apps:
        out.setdefault(a.operation.iri, []).append(a)
    return out


def real_argmin(ctx: Context, apps):
    """P_real's preference: the in-budget train with the least objective; when none is in
    budget, `also allow a change` (if not allowed yet), else `raise the budget`."""
    by_op, train = _by_op(apps), _trains_by_app(ctx)
    fit = [a for a in by_op.get(CHOOSE, ()) if train(a).price <= ctx.budget]
    if fit:
        return min(fit, key=lambda a: objective(train(a), ctx.arrive_by))
    if not ctx.changes_allowed and by_op.get(ALLOW):
        return by_op[ALLOW][0]
    return by_op[STRETCH][0]


def policy_real(ctx: Context, apps, rng):
    """`real_argmin`, sampled from a softmax over the objective (a user is not perfectly
    consistent -- and the noise is what makes the weights identifiable)."""
    by_op, train = _by_op(apps), _trains_by_app(ctx)
    fit = [a for a in by_op.get(CHOOSE, ()) if train(a).price <= ctx.budget]
    if fit:
        weights = [math.exp(-objective(train(a), ctx.arrive_by) / TEMP) for a in fit]
        return rng.choices(fit, weights=weights)[0]
    if not ctx.changes_allowed and by_op.get(ALLOW):
        return by_op[ALLOW][0]
    return by_op[STRETCH][0]


def policy_random(ctx: Context, apps, rng):
    return rng.choice(apps)


def policy_hidden(ctx: Context, apps, rng):
    """A control: by a fact never written to the sheet. Deterministic per context, but no
    visible feature predicts it -- the hidden-state failure of §6."""
    return random.Random(f"hidden:{ctx.index}").choice(apps)


# --- features, as data -------------------------------------------------------
# Each feature is a named SPARQL expression. `pre` are the BINDs it needs; both the
# extractor and the emitted controller are built from these, so the fit and the artifact
# cannot drift apart.

@dataclass
class Feature:
    name: str
    level: str  # "op" (rank operations) or "cand" (rank within one)
    expr: str


CAND_PRE = [
    'BIND(xsd:integer(SUBSTR(?arrives, 1, 2)) * 60 + xsd:integer(SUBSTR(?arrives, 4, 2)) AS ?am)',
    'BIND(IF(BOUND(?by), xsd:integer(SUBSTR(?by, 1, 2)) * 60 + xsd:integer(SUBSTR(?by, 4, 2)), ?am) AS ?bm)',
    'BIND(?am - ?bm AS ?ldiff)',
]
CAND_FEATURES = [
    Feature("price", "cand", "?price"),
    Feature("changes", "cand", "?changes"),
    Feature("late", "cand", "IF(?ldiff > 0, ?ldiff / 60.0, 0.0)"),
    Feature("reliable", "cand", "?onTimeRel"),
    Feature("inbudget", "cand", "IF(?price <= ?budget, 1.0, 0.0)"),
]

OP_PRE = [
    'BIND(IF(EXISTS { ?t0 a train:Trip ; train:budget ?b0 . '
    '?m0 a train:Train ; train:forTrip ?t0 ; train:price ?p0 . FILTER(?p0 <= ?b0) }, 1.0, 0.0) AS ?fit)',
    'BIND(IF(EXISTS { ?t1 train:maxChanges ?mc1 }, 1.0, 0.0) AS ?chg)',
]
# The systematic expansion: each operation indicator times each combination of the state's
# conditions. The fit chooses the weights; the basis just spans the branch P_real takes.
OP_FEATURES = []
for _tag, _iri in (("choose", CHOOSE), ("allow", ALLOW), ("stretch", STRETCH), ("wait", WAIT)):
    _ind = f"IF(?op = <{_iri}>, 1.0, 0.0)"
    for _fneg, _f in ((False, "?fit"), (True, "(1.0 - ?fit)")):
        for _cneg, _c in ((False, "?chg"), (True, "(1.0 - ?chg)")):
            OP_FEATURES.append(Feature(
                f"op_{_tag}_{'no' if _fneg else ''}fit_{'no' if _cneg else ''}chg", "op",
                f"{_ind} * {_f} * {_c}"))

ALL_FEATURES = OP_FEATURES + CAND_FEATURES
# The budget is a *hard filter* (D49 §5), not a preference: only in-budget trains can be
# chosen, so it is authored as a large constant rather than fit, and the candidate weights
# are fit among the in-budget trains alone (no inbudget/price confounding).
FILTER_WEIGHT = 1000.0
FIXED_CAND = {"inbudget": FILTER_WEIGHT}
FIT_CAND = [f for f in CAND_FEATURES if f.name not in FIXED_CAND]


def _select_expr(features) -> str:
    return " ".join(f"({f.expr} AS ?{f.name})" for f in features)


CAND_ALL_QUERY = f"""SELECT ?train {_select_expr(CAND_FEATURES)} WHERE {{
  ?trip a train:Trip .
  ?train train:forTrip ?trip ; train:price ?price ; train:changes ?changes ;
         train:arrives ?arrives ; train:onTime ?onTimeRel .
  OPTIONAL {{ ?trip train:arriveBy ?by }}
  OPTIONAL {{ ?trip train:budget ?budget }}
  {' '.join(CAND_PRE)}
}}"""

OP_QUERY = f"""SELECT {_select_expr(OP_FEATURES)} WHERE {{
  GRAPH lr:action {{ lr:this lr:operation ?op }}
  {' '.join(OP_PRE)}
}}"""


def _row(eng: Engine, query: str, prefixes: str, op):
    return next(iter(select(prepared(prefixes + query), eng.view, operation_view(eng.view, op))), None)


def _vector(row, features) -> list[float]:
    if row is None:
        return [0.0] * len(features)
    out = []
    for f in features:
        v = row.get(Variable(f.name))
        try:
            out.append(float(v.toPython()) if v is not None else 0.0)
        except (TypeError, ValueError):
            out.append(0.0)
    return out


def features_of_support(eng: Engine, prefixes: str, support) -> list[list[float]]:
    """The feature vector of each candidate, from its recorded shape -- `{"operation": IRI,
    "bindings": {var: n3}}` -- so the same code serves a live `Application` and an activity
    record. The candidate features come in one query for every train of the context's trip."""
    ops = {}
    cand = {}
    for row in select(prepared(prefixes + CAND_ALL_QUERY), eng.view, NamedGraphs({})):
        cand[str(row[Variable("train")])] = _vector(row, CAND_FEATURES)
    zero = [0.0] * len(CAND_FEATURES)
    out = []
    for c in support:
        op = URIRef(c["operation"])
        if op not in ops:
            ops[op] = _vector(_row(eng, OP_QUERY, prefixes, op), OP_FEATURES)
        train = (c.get("bindings") or {}).get("train")
        tv = URIRef(train[1:-1]) if train and train.startswith("<") else None
        out.append(ops[op] + (cand.get(str(tv), zero) if tv is not None else zero))
    return out


def support_of(apps) -> list[dict]:
    """The recorded shape of a live application list."""
    return [{"operation": str(a.operation.iri),
             "bindings": {k: v.n3() for k, v in a.bindings.items()}} for a in apps]


def features_of(eng: Engine, prefixes: str, apps) -> dict:
    """{application id: op features ++ candidate features}, computed by SPARQL."""
    return {a.id: v for a, v in zip(apps, features_of_support(eng, prefixes, support_of(apps)))}


# --- the learner: conditional logit (softmax), pure Python -------------------

class Learner:
    """Maximum-likelihood fit of a linear score under a softmax over each decision's
    candidates. Convex; Adam is enough. Standardisation is internal and folded back out,
    since softmax ignores a per-decision constant."""

    def __init__(self, dim, iters=2500, lr=0.15, l2=1e-3):
        self.dim, self.iters, self.lr, self.l2 = dim, iters, lr, l2

    def fit(self, decisions) -> list[float]:
        """`decisions`: [(list of feature vectors, chosen index)]. Returns weights in the
        original feature units (the artifact's weights)."""
        d, n = self.dim, sum(len(xs) for xs, _ in decisions)
        mean, var = [0.0] * d, [0.0] * d
        for xs, _ in decisions:
            for x in xs:
                for k in range(d):
                    mean[k] += x[k]
        for k in range(d):
            mean[k] /= n
        for xs, _ in decisions:
            for x in xs:
                for k in range(d):
                    dev = x[k] - mean[k]
                    var[k] += dev * dev
        std = [math.sqrt(var[k] / n) or 1.0 for k in range(d)]
        live = [k for k in range(d) if var[k] / n > 1e-12]  # a feature that never varies carries no signal
        dl = len(live)
        Z = [[[(x[k] - mean[k]) / std[k] for k in live] for x in xs] for xs, _ in decisions]
        ys = [y for _, y in decisions]
        m, v, w = [0.0] * dl, [0.0] * dl, [0.0] * dl
        b1, b2, eps, corr1, corr2 = 0.9, 0.999, 1e-8, 1.0, 1.0
        for _ in range(self.iters):
            corr1 *= b1
            corr2 *= b2
            g = [0.0] * dl
            for xs, y in zip(Z, ys):
                logits = []
                for x in xs:
                    s = 0.0
                    for k in range(dl):
                        s += w[k] * x[k]
                    logits.append(s)
                top = max(logits)
                ex = [math.exp(s - top) for s in logits]
                tot = 0.0
                for e in ex:
                    tot += e
                inv = 1.0 / tot
                for i, x in enumerate(xs):
                    coef = ex[i] * inv - (1.0 if i == y else 0.0)
                    if coef:
                        for k in range(dl):
                            g[k] += coef * x[k]
            for k in range(dl):
                gk = g[k] / n + 2 * self.l2 * w[k]
                m[k] = b1 * m[k] + (1 - b1) * gk
                v[k] = b2 * v[k] + (1 - b2) * gk * gk
                w[k] -= self.lr * (m[k] / (1 - corr1)) / (math.sqrt(v[k] / (1 - corr2)) + eps)
        full = [0.0] * d
        for k, wk in zip(live, w):
            full[k] = wk / std[k]  # softmax ignores the constant term the mean would add
        return full


# --- the artifact: two controllers, as data ----------------------------------

PREFIXES = """@prefix lr: <https://loopingrules.org/ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix train: <https://example.org/train#> .
@prefix learned: <https://example.org/learned#> .
"""


def _score_expr(weights, features) -> str:
    terms = [f"({weights[k]:.6g} * ({f.expr}))"
             for k, f in enumerate(features) if abs(weights[k]) > 1e-6]
    return " + ".join(terms) if terms else "0.0"


def emit(weights: list[float]) -> str:
    """The learned rescorer as Turtle: an lr:OperationController and an lr:Controller."""
    op_w, cand_w = weights[:len(OP_FEATURES)], weights[len(OP_FEATURES):]
    op_score = _score_expr(op_w, OP_FEATURES)
    cand_score = _score_expr(cand_w, CAND_FEATURES)
    return f"""{PREFIXES}
learned:operations a lr:OperationController ; rdfs:label "learned: operations" ;
  lr:query \"\"\"SELECT (({op_score}) AS ?score) WHERE {{
    GRAPH lr:action {{ lr:this lr:operation ?op }}
    {' '.join(OP_PRE)}
  }}\"\"\" .

learned:candidates a lr:Controller ; rdfs:label "learned: candidates" ;
  lr:query \"\"\"SELECT (({cand_score}) AS ?score) WHERE {{
    GRAPH lr:action {{ lr:this lr:operation ?op ; lr:binds [ lr:var "train" ; lr:value ?train ] }}
    ?train train:forTrip ?trip ; train:price ?price ; train:changes ?changes ;
           train:arrives ?arrives ; train:onTime ?onTimeRel .
    OPTIONAL {{ ?trip train:arriveBy ?by }}
    OPTIONAL {{ ?trip train:budget ?budget }}
    {' '.join(CAND_PRE)}
  }}\"\"\" .
"""


def install(eng: Engine, ttl: str) -> None:
    """Replace the project's controllers with the learned ones and rebuild what they need."""
    g = Graph()
    g.parse(data=ttl, format="turtle")
    eng.controllers = load_controllers(g, layer="learned")
    prefixes = prologue(eng.model, eng.sheet)
    eng._ctl_reads = {c.iri: reads(prefixes + c.query) for c in eng.controllers}
    eng._ctl_gate = {c.iri: controller_shape(prefixes + c.query)["gate"] for c in eng.controllers}
    eng._scores, eng._op_scores = {}, {}


# --- the experiment ----------------------------------------------------------
# The support and the features depend only on the context, not on the policy, so each
# context is seeded and read once; the policies are then played over the cache. The engine
# is needed again only for the replay, which is the engine's own selection.

POLICIES = {"P_real": policy_real, "P_random": policy_random, "P_hidden": policy_hidden}


@dataclass
class Played:
    """One context, its agent-eligible support and features, and each policy's choice."""
    ctx: Context
    apps: list
    feats: dict
    choices: dict  # policy name -> application id
    targets: dict  # policy name -> the id the learner should reproduce


def gather(eng: Engine, ctxs, seed: int) -> list[Played]:
    rng = {name: random.Random(seed + 17 * i) for i, name in enumerate(POLICIES)}
    out = []
    for ctx in ctxs:
        seed_context(eng, ctx)
        try:
            full = eng.applications()
            apps = eligible(eng, full)
            feats = features_of(eng, prologue(eng.model, eng.sheet), apps)
            choices = {name: POLICIES[name](ctx, apps, rng[name]) for name in POLICIES}
            # P_real is judged against its preference (the argmin), the controls against the
            # very choice they made; the recorded decision is each policy's actual choice.
            targets = {name: (real_argmin(ctx, apps) if name == "P_real" else choices[name])
                       for name in POLICIES}
            for name in POLICIES:
                eng.record_decision(choices[name], full, source=name)
        finally:
            eng.undo()
        out.append(Played(ctx, apps, feats, {n: a.id for n, a in choices.items()},
                          {n: a.id for n, a in targets.items()}))
    return out


def learn_rows(rows) -> list[float]:
    """Fit the two levels the way the engine composes them (D34): an operation controller
    over the operations present in each decision, and a candidate controller over the
    in-budget trains of the chosen `train:choose`. `rows` is `[(operations, features, chosen
    index)]`; returns the weights in `ALL_FEATURES` order. The same fit serves a live run and
    a reconstructed activity log."""
    op_data, cand_data = [], []
    nop, nfit = len(OP_FEATURES), len(FIT_CAND)
    inbudget = len(OP_FEATURES) + CAND_FEATURES.index(next(f for f in CAND_FEATURES if f.name == "inbudget"))
    for ops, X, y in rows:
        order = sorted(set(ops), key=str)
        rep = {}
        for o, x in zip(ops, X):
            rep.setdefault(o, x)
        op_data.append(([rep[o][:nop] for o in order], order.index(ops[y])))
        idx = [i for i, o in enumerate(ops) if o == CHOOSE and X[i][inbudget] > 0.5]
        if y in idx:  # a control may pick outside the budget filter
            cand_data.append(([X[i][nop:nop + nfit] for i in idx], idx.index(y)))
    op_w = Learner(len(OP_FEATURES), iters=700).fit(op_data)
    cand_w = Learner(nfit, iters=4000).fit(cand_data)
    full = list(op_w)
    for f in CAND_FEATURES:
        full.append(FIXED_CAND[f.name] if f.name in FIXED_CAND else cand_w[FIT_CAND.index(f)])
    return full


def learn(played: list[Played], name: str) -> list[float]:
    """Fit from in-memory decisions (the synthetic test)."""
    rows = []
    for p in played:
        chosen = next(a for a in p.apps if a.id == p.choices[name])
        rows.append(([a.operation.iri for a in p.apps], [p.feats[a.id] for a in p.apps],
                     p.apps.index(chosen)))
    return learn_rows(rows)


def argmax(vectors, weights) -> int:
    return max(range(len(vectors)), key=lambda i: (sum(w * x for w, x in zip(weights, vectors[i])), -i))


def evaluate(played: list[Played], name: str, weights) -> tuple[float, float]:
    """Held-out agreement: does the learned #1 equal the target? Plus the chance rate (a
    uniform pick over the same support) for reference."""
    def right(p):
        vectors = [p.feats[a.id] for a in p.apps]
        return p.apps[argmax(vectors, weights)].id == p.targets[name]
    return sum(1 for p in played if right(p)) / len(played), \
        sum(1.0 / len(p.apps) for p in played) / len(played)


def replay(eng: Engine, played: list[Played], name: str, limit: int | None = None) -> float:
    """The end-to-end check: the engine's own `pick()` over the learned controllers (the
    expensive path -- SPARQL per operation -- so a sample by default)."""
    sample = played if limit is None else played[:limit]
    hits = 0
    for p in sample:
        seed_context(eng, p.ctx)
        try:
            picked = eng.pick()
        finally:
            eng.undo()
        hits += picked is not None and picked.id == p.targets[name]
    return hits / len(sample)


# --- the dry run: learn from the log alone -----------------------------------
# The synthetic test held its contexts in memory; the human session will not -- it leaves only
# the activity log. This mode proves the chain with no human: drive the engine and write real
# records, then rebuild every context from the journal and fit from that alone.

DRY_POLICIES = {"P_real": lambda ctx, apps, rng: real_argmin(ctx, apps),  # deterministic
                "P_random": policy_random, "P_hidden": policy_hidden}


def eligible_support(eng: Engine, support) -> list[dict]:
    """A recorded support's agent-eligible candidates: a manual-only operation is the
    human's (§2), so an agent is never trained to propose one."""
    builtin = {str(op.iri) for op in eng.builtin_operations}
    return [c for c in support if c["operation"] in builtin]


def dry_run(seed: int, n: int) -> int:
    work = Path(tempfile.mkdtemp())
    try:
        eng = load_engine(work)
        rng = {name: random.Random(seed + 17 * i) for i, name in enumerate(DRY_POLICIES)}
        for ctx in generate(seed, n):
            seed_context(eng, ctx)
            try:
                full = eng.applications()
                apps = eligible(eng, full)
                for name in DRY_POLICIES:
                    eng.record_decision(DRY_POLICIES[name](ctx, apps, rng[name]), full, source=name)
            finally:
                eng.undo()

        # from here on: only the log, the journal and the model
        records = activity.read(eng.activity_path, project=eng.project)
        groups: dict = {}
        for rec in records:
            groups.setdefault((rec["journal_tx"], rec["state"]), []).append(rec)
        rows = {name: [] for name in DRY_POLICIES}
        for recs in groups.values():
            sheet = activity.reconstruct(eng.project, recs[0])  # rebuilds and verifies the hash
            eng.project.sheet = sheet                           # the feature queries read it
            prefixes = prologue(eng.model, eng.sheet)
            support = eligible_support(eng, recs[0]["support"])
            X = features_of_support(eng, prefixes, support)
            ops = [URIRef(c["operation"]) for c in support]
            for rec in recs:
                if rec["source"] not in rows:
                    continue
                y = next(i for i, c in enumerate(support)
                         if c["operation"] == rec["choice"]["operation"]
                         and c["bindings"] == rec["choice"]["bindings"])
                rows[rec["source"]].append((ops, X, y))

        print(f"{len(records)} records over {len(groups)} contexts: all rebuilt from the "
              f"journal and hash-verified; features recomputed from the log")
        recovered = {}
        for name in DRY_POLICIES:
            data, split = rows[name], int(len(rows[name]) * 0.7)
            weights = learn_rows(data[:split])
            held = data[split:]
            agreement = sum(1 for _, X, y in held if argmax(X, weights) == y) / len(held)
            chance = sum(1.0 / len(X) for _, X, _ in held) / len(held)
            print(f"  {name:9} held-out agreement: {agreement:5.2f}  (chance {chance:4.2f})")
            recovered[name] = agreement
        for name in ("P_random", "P_hidden"):
            assert recovered[name] <= 0.45, \
                f"{name} was recovered ({recovered[name]:.2f}) -- not a control"
        assert recovered["P_real"] >= 0.9, f"P_real was not recovered: {recovered['P_real']:.2f}"
        live_check()
        print("PASS: learned from the log alone; P_real recovered, the controls were not.")
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


def live_check() -> None:
    """A real trip through the shell tool and then a choice, reconstructed from the journal --
    this exercises tool-output journaling, which the seeded contexts don't."""
    work = Path(tempfile.mkdtemp())
    try:
        proj = work / "train-trip"
        shutil.copytree(EXAMPLE, proj, ignore=shutil.ignore_patterns(".lr", "__pycache__"))
        eng = Engine(Project.load(proj), approver=lambda call: True,
                     activity_path=work / "activity.jsonl")
        trip = URIRef(T + "live_trip")
        eng.edit(add=[(trip, RDF.type, T.Trip), (trip, RDF.type, T.SearchWanted),
                      (trip, T["from"], ST.Milano), (trip, T.to, ST.Roma),
                      (trip, T.date, Literal("2026-12-20")), (trip, T.budget, Literal(60))])
        eng.run(max_ticks=40)  # the search runs the tool; the trains appear
        apps = eng.applications()
        trains = [a for a in eligible(eng, apps) if a.operation.iri == CHOOSE and a.valid]
        assert trains, "the search produced no train to choose"
        rec = eng.record_decision(trains[0], apps, source="manual")
        sheet = activity.reconstruct(eng.project, rec)
        assert len(list(sheet.subjects(RDF.type, T.Train))) == len(trains)
        print(f"  live:   a real tool search ({len(trains)} trains) then a choice -- rebuilt "
              f"from the journal and hash-verified")
    finally:
        shutil.rmtree(work, ignore_errors=True)


def experiment(seed: int, n: int) -> int:
    ctxs = generate(seed, n)
    split = int(n * 0.7)
    work = Path(tempfile.mkdtemp())
    try:
        eng = load_engine(work)
        print(f"{n} contexts ({split} train, {n - split} test); features: "
              f"{len(OP_FEATURES)} operation + {len(CAND_FEATURES)} candidate = {len(ALL_FEATURES)}")
        played = gather(eng, ctxs, seed)
        train, test = played[:split], played[split:]
        recovered = {}
        for name in POLICIES:
            weights = learn(train, name)
            agreement, chance = evaluate(test, name, weights)
            install(eng, emit(weights))
            rep = replay(eng, test, name, limit=40)
            print(f"  {name:9} held-out agreement: {agreement:5.2f}  (chance {chance:4.2f})  "
                  f"engine replay: {rep:5.2f}")
            if name == "P_real":
                cand = weights[len(OP_FEATURES):]
                price = abs(cand[0]) or 1e-9
                # the preference direction among the informative features (reliable is a
                # distractor: softmax leaves the scale free and finite data leaves it noisy)
                known = [1.0, M_CHANGES, K_LATE]
                dot = sum(abs(c) * k for c, k in zip(cand[:3], known))
                cos = dot / (math.sqrt(sum(c * c for c in cand[:3])) * math.sqrt(sum(k * k for k in known)))
                print(f"            recovered  late/price = {abs(cand[2]) / price:5.1f} (known {K_LATE})"
                      f"   changes/price = {abs(cand[1]) / price:5.1f} (known {M_CHANGES})"
                      f"   direction cos = {cos:.3f}")
                assert cos > 0.9, f"the recovered preference is off direction (cos {cos:.3f})"
            recovered[name] = (agreement, rep)
        for name in ("P_random", "P_hidden"):
            assert recovered[name][0] <= 0.45, \
                f"{name} was recovered (agreement {recovered[name][0]:.2f}) -- not a control"
        assert recovered["P_real"][0] >= 0.9 and recovered["P_real"][1] >= 0.9, \
            f"P_real was not recovered: {recovered['P_real']}"
        print("PASS: P_real recovered; the controls were not.")
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    replay = "--replay" in sys.argv
    seed = int(args[0]) if args else 7
    n = int(args[1]) if len(args) > 1 else (60 if replay else 200)
    sys.exit(dry_run(seed, n) if replay else experiment(seed, n))


if __name__ == "__main__":
    main()
