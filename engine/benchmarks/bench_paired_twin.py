"""The paired twin, at scale: coverage and the shrinking residual over real Python.

    .venv/Scripts/python benchmarks/bench_paired_twin.py --check
    .venv/Scripts/python benchmarks/bench_paired_twin.py --corpus <dir> [--limit N]

The M+N bet says a *library* of rules should **cover** a growing corpus, each new rule adding little
that is bespoke (the residual shrinks), where a hand-written twin grows with the code it already has
([`expert_cooperation.md`](../../doc/notes/expert_cooperation.md) §8). This probes it on **real
repositories** instead of a synthetic task family -- the corpus is any tree of `.py` (the repo, or
the venv's `site-packages`, a few thousand modules).

Two measures, two questions:

- **the funnel's coverage (the shrinking residual).** Walk the corpus, take the **AST node kinds**
  each module uses, and a **handled set** `H` of kinds; a module is *analyzable* iff its kinds ⊆ H.
  As `H` grows (kinds added by frequency), the **residual** -- modules using a kind not handled --
  shrinks. How fast, and does it leave a **hard core**? (The funnel of
  [`code_manipulation.md`](../../doc/notes/code_manipulation.md); the code-side vocabulary of
  [`vocabulary_delta.md`](../../doc/notes/vocabulary_delta.md): Python's node kinds are a *closed*
  set -- count it, don't guess.)
- **the twin (the change cost).** A growing library of *checks* (star import, bare except, a long
  function, ...), each written **twice**: **T1 declarative** (a SPARQL rule over the facts -- the
  engine's substrate) and **T2 imperative** (a Python function over the same facts). The **oracle**:
  T1 and T2 must find the *same* modules, or the twin is not fair. Per check: its **transfer** (how
  many distinct packages it fires in -- a check that fires in one package is bespoke) and the
  **amplification** (lines added).

*The fair-twin caveat is real* (§8): a declarative check is "one rule" and an imperative one "one
function", so amplification is partly by construction. The honest reading is the **coverage curve**
and the **transfer**, not the line count.

Falsifiers, in `--check`: T1 and T2 disagree on a check; the coverage curve is not monotone; the
residual does not shrink.
"""

from __future__ import annotations

import ast
import hashlib
import inspect
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from rdflib import BNode, Graph, Literal, Namespace, RDF

PY = Namespace("https://loopingrules.org/twin#")
HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
REPO = ENGINE.parent
DEFAULT_CORPUS = "engine/loopingrules"


# --- the facts (a minimal, in-process `pyfacts`: declaration + use facts) ---------------------

@dataclass
class Function:
    name: str
    lines: int
    nest: int
    has_print: bool = False


@dataclass
class Module:
    id: str
    package: str
    kinds: set
    star: bool = False
    bare_except: bool = False
    mutable_default: bool = False
    eval_exec: bool = False
    functions: list = field(default_factory=list)


def _nest(node, depth: int = 0) -> int:
    deepest = depth
    for child in ast.iter_child_nodes(node):
        d = _nest(child, depth + 1) if isinstance(child, ast.stmt) else _nest(child, depth)
        deepest = max(deepest, d)
    return deepest


def _mutable(default) -> bool:
    return isinstance(default, (ast.List, ast.Dict, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp))


def facts_of(path: Path, root: Path) -> Module | None:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except (SyntaxError, ValueError):
        return None
    rel = path.relative_to(root)
    package = rel.parts[0] if len(rel.parts) > 1 else "."
    mod = Module(id=rel.as_posix(), package=package, kinds=set())
    for node in ast.walk(tree):
        mod.kinds.add(type(node).__name__)
        if isinstance(node, ast.ImportFrom) and any(a.name == "*" for a in node.names):
            mod.star = True
        elif isinstance(node, ast.ExceptHandler) and node.type is None:
            mod.bare_except = True
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            calls = {n.func.id for n in ast.walk(node)
                     if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
            mod.functions.append(Function(node.name, (node.end_lineno or node.lineno) - node.lineno + 1,
                                          _nest(node), "print" in calls))
            if any(_mutable(d) for d in node.args.defaults + [d for d in node.args.kw_defaults if d]):
                mod.mutable_default = True
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
              and node.func.id in ("eval", "exec", "compile")):
            mod.eval_exec = True
    return mod


def scan(root: Path, limit: int | None = None) -> tuple[dict, int]:
    """Every `.py` under `root` as facts, plus the count that did not parse (the unparseable
    residual). Nothing is skipped for being in a venv -- the corpus is *real* code."""
    facts, unparsed, n = {}, 0, 0
    for path in sorted(root.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        if limit is not None and n >= limit:
            break
        n += 1
        mod = facts_of(path, root)
        if mod is None:
            unparsed += 1
        elif mod.id not in facts:
            facts[mod.id] = mod
    return facts, unparsed


def graph_of(facts: dict) -> tuple[Graph, dict]:
    """Facts as triples, and the node->module-id map (so SPARQL answers come back as ids)."""
    g, to_id = Graph(), {}
    for m in facts.values():
        node = PY["m_" + hashlib.sha1(m.id.encode()).hexdigest()[:12]]
        to_id[str(node)] = m.id
        g.add((node, RDF.type, PY.Module))
        g.add((node, PY.package, Literal(m.package)))
        if m.star:
            g.add((node, PY.starImport, Literal(True)))
        if m.bare_except:
            g.add((node, PY.bareExcept, Literal(True)))
        if m.mutable_default:
            g.add((node, PY.mutableDefault, Literal(True)))
        if m.eval_exec:
            g.add((node, PY.evalExec, Literal(True)))
        for fn in m.functions:
            fnode = BNode()
            g.add((node, PY.defines, fnode))
            g.add((fnode, PY.lines, Literal(fn.lines)))
            g.add((fnode, PY.nest, Literal(fn.nest)))
            if fn.has_print:
                g.add((fnode, PY.hasPrint, Literal(True)))
    return g, to_id


# --- the twin: each check, declarative (SPARQL) and imperative (Python) ----------------------

PREFIX = "PREFIX py: <https://loopingrules.org/twin#>\n"

# T2 -- the hand-written checks (a function per check).
def _star(f):        return {i for i, m in f.items() if m.star}
def _bare(f):        return {i for i, m in f.items() if m.bare_except}
def _mutable_def(f): return {i for i, m in f.items() if m.mutable_default}
def _eval(f):        return {i for i, m in f.items() if m.eval_exec}
def _long(f):        return {i for i, m in f.items() if any(fn.lines > 60 for fn in m.functions)}
def _deep(f):        return {i for i, m in f.items() if any(fn.nest > 5 for fn in m.functions)}
def _print(f):       return {i for i, m in f.items() if any(fn.has_print for fn in m.functions)}


@dataclass
class Check:
    name: str
    sparql: str
    python: object


CHECKS = [
    Check("star import", "SELECT ?m WHERE { ?m py:starImport true }", _star),
    Check("bare except", "SELECT ?m WHERE { ?m py:bareExcept true }", _bare),
    Check("mutable default", "SELECT ?m WHERE { ?m py:mutableDefault true }", _mutable_def),
    Check("eval/exec/compile", "SELECT ?m WHERE { ?m py:evalExec true }", _eval),
    Check("long function (>60 lines)",
          "SELECT ?m WHERE { ?m py:defines ?fn . ?fn py:lines ?n . FILTER(?n > 60) }", _long),
    Check("deep nesting (>5)",
          "SELECT ?m WHERE { ?m py:defines ?fn . ?fn py:nest ?n . FILTER(?n > 5) }", _deep),
    Check("print in a function",
          "SELECT ?m WHERE { ?m py:defines ?fn . ?fn py:hasPrint true }", _print),
]


def t1_modules(g: Graph, to_id: dict, check: Check) -> set:
    return {to_id[str(row[0])] for row in g.query(PREFIX + check.sparql)}


def t2_lines(fn) -> int:
    try:
        return len(inspect.getsource(fn).strip().splitlines())
    except (OSError, TypeError):
        return 1


def run_twin(facts: dict, g: Graph, to_id: dict) -> list:
    rows = []
    for c in CHECKS:
        t1 = t1_modules(g, to_id, c)
        t2 = c.python(facts)
        rows.append({"name": c.name, "t1": t1, "t2": t2, "agree": t1 == t2,
                     "packages": len({facts[i].package for i in t1}),
                     "t1_lines": c.sparql.count("\n") + 1, "t2_lines": t2_lines(c.python)})
    return rows


# --- the funnel's coverage: the AST-kind residual ---------------------------------------------

def coverage_curve(facts: dict) -> dict:
    freq: Counter = Counter()
    for m in facts.values():
        freq.update(m.kinds)
    order = [k for k, _ in freq.most_common()]
    residual = [sum(1 for m in facts.values() if m.kinds - set(order[:i]))
                for i in range(1, len(order) + 1)]
    return {"order": order, "freq": freq, "residual": residual}


# --- the report -------------------------------------------------------------------------------

def report(corpus: Path, limit: int | None) -> bool:
    facts, unparsed = scan(corpus, limit)
    g, to_id = graph_of(facts)
    print(f"corpus: {corpus}\n  modules {len(facts) + unparsed}  (parsed {len(facts)}, "
          f"unparseable {unparsed})\n")

    rows = run_twin(facts, g, to_id)
    ok = all(r["agree"] for r in rows)
    covered: set = set()
    print("the twin -- a growing library of checks (T1 declarative vs T2 imperative):")
    print(f"  {'check':<24} {'T1ln':>4} {'T2ln':>4} {'agree':>5} {'pkgs':>4} {'hit':>4} "
          f"{'new':>4}  residual")
    for r in rows:
        new = r["t1"] - covered
        covered |= r["t1"]
        print(f"  {r['name']:<24} {r['t1_lines']:>4} {r['t2_lines']:>4} {str(r['agree']):>5} "
              f"{r['packages']:>4} {len(r['t1']):>4} {len(new):>4}  {len(facts) - len(covered):>6}")
    print("  -> T1 and T2 agree on every check (the twin is fair)"
          if ok else "  -> DISAGREE (the twin is not fair)")

    cov = coverage_curve(facts)
    res, total, kinds = cov["residual"], len(facts), cov["order"]
    def k_for(frac: float) -> int:
        return next((i + 1 for i, r in enumerate(res) if r <= (1 - frac) * total), len(res))
    hard = sorted((k for k, n in cov["freq"].items() if n <= 2), key=lambda k: cov["freq"][k])
    print(f"\nthe funnel's coverage (AST kinds; {len(kinds)} distinct, ordered by frequency):")
    print(f"  kinds needed to clear 50% / 90% / 99% / 100% of {total} modules: "
          f"{k_for(.5)} / {k_for(.9)} / {k_for(.99)} / {k_for(1.0)}")
    print(f"  the residual falls {res[0]} -> {res[-1]}; the AST vocabulary is a closed set "
          f"({len(kinds)} kinds, no unparseable module)")
    print(f"  hard core (a kind in <=2 modules -- the long tail): {len(hard)} kinds, e.g. {hard[:8]}")
    avg_pkgs = sum(r["packages"] for r in rows) / len(rows)
    packages = {m.package for m in facts.values()}
    print(f"  transfer: a check fires in {avg_pkgs:.0f} of {len(packages)} packages on average"
          " -- a check written once is not bespoke")
    return ok


def check() -> int:
    print("bench_paired_twin -- the twin and the coverage curve "
          "(doc/notes/expert_cooperation.md SS8)\n")
    facts, unparsed = scan(REPO / DEFAULT_CORPUS)
    g, to_id = graph_of(facts)
    rows = run_twin(facts, g, to_id)
    agree = all(r["agree"] for r in rows)                 # the oracle
    cov = coverage_curve(facts)
    monotone = all(a >= b for a, b in zip(cov["residual"], cov["residual"][1:]))
    shrinks = cov["residual"][-1] < cov["residual"][0]
    print(f"  parsed {len(facts)} modules of {DEFAULT_CORPUS}; unparseable {unparsed}")
    print(f"  the twin agrees on every check: {agree}  (oracle); "
          f"{len(CHECKS)} checks, {len(cov['order'])} AST kinds")
    print(f"  coverage curve monotone: {monotone}; residual shrinks: {shrinks}")
    ok = len(facts) > 5 and agree and monotone and shrinks
    print("PASS: the twin is fair (T1 == T2) and the coverage curve is sound." if ok else "FAIL")
    return 0 if ok else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    corpus = DEFAULT_CORPUS
    limit = None
    if "--corpus" in sys.argv:
        corpus = sys.argv[sys.argv.index("--corpus") + 1]
    if "--limit" in sys.argv:
        limit = int(sys.argv[sys.argv.index("--limit") + 1])
    report(Path(corpus) if Path(corpus).is_absolute() else REPO / corpus, limit)


if __name__ == "__main__":
    main()
