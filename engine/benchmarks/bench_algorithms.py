"""bench_algorithms -- a judge whose query is code (design D59).

    engine/.venv/Scripts/python engine/benchmarks/bench_algorithms.py --check

A traversal / fixpoint / matching is awkward or impossible to write as one SPARQL CONSTRUCT.
An **algorithm judge** names a function (`lr:algorithm "file.py#name"`), the slice it may read
(`lr:reads`) and the predicates it writes (`lr:derives`); the engine gives it the slice as a set
of triples and takes back a set of triples. The code runs only once the user approves its bytes
(hash-pinned, per project), and its output is **not shape-checked**.

Falsifiers, in `--check`:
  1. it derives before approval (it must be inert until the file's bytes are approved);
  2. the closure is incomplete (a chain of N nodes must reach all of them);
  3. a shape forbids the derived predicate and it is dropped (an algorithm may build through
     facts a shape would refuse);
  4. two loads derive different sets (it must be deterministic, for replay).
"""

from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

from rdflib import URIRef

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402
from loopingrules.trust import TrustStore  # noqa: E402

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
       "@prefix sh: <http://www.w3.org/ns/shacl#> .\n")
EX = "https://example.org/"
LINK, REACH = URIRef(EX + "link"), URIRef(EX + "reachable")

ALGOS = '''
from rdflib import URIRef
REACH = URIRef("https://example.org/reachable")


def reachable(triples):
    edges = {}
    for s, p, o in triples:
        edges.setdefault(s, set()).add(o)
    out = set()
    for start in edges:
        seen, stack = set(), [start]
        while stack:
            for m in edges.get(stack.pop(), ()):
                if m not in seen and m != start:
                    seen.add(m)
                    stack.append(m)
        out |= {(start, REACH, m) for m in seen}
    return out
'''

JUDGE = '''
ex:reach a lr:Judge ; rdfs:label "reachable" ;
  lr:algorithm "algos.py#reachable" ;
  lr:reads [ lr:predicate ex:link ] ;
  lr:derives ex:reachable .
'''

SHAPE = ('ex:NoReach a sh:NodeShape ; sh:targetSubjectsOf ex:reachable ;\n'
         '  sh:property [ sh:path ex:reachable ; sh:maxCount 0 ] .\n')

N = 60


def sheet() -> str:
    return "".join(f"ex:n{i} ex:link ex:n{i + 1} .\n" for i in range(N))


def make(root: Path, model: str) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    (root / "model.ttl").write_text(PFX + model)
    (root / "sheet.ttl").write_text(PFX + sheet())
    (root / "algos.py").write_text(ALGOS)
    return Engine(Project.load(root, persist=False),
                  trust=TrustStore(root, root / "trust.ttl"))


def closure(eng: Engine) -> set:
    return set(eng.derived.graph.triples((None, REACH, None)))


EXPECTED = {(URIRef(f"{EX}n{i}"), REACH, URIRef(f"{EX}n{j}"))
            for i in range(N + 1) for j in range(i + 1, N + 1)}


def main() -> int:
    problems = []

    with tempfile.TemporaryDirectory() as d:  # approval gating + the derivation itself
        eng = make(Path(d) / "a", JUDGE)
        before = closure(eng)  # not approved: nothing
        t0 = time.perf_counter()
        eng.trust_algorithms()  # approve, load, derive
        ms = (time.perf_counter() - t0) * 1000
        derived = closure(eng)

    with tempfile.TemporaryDirectory() as d:  # no shape check
        eng_shaped = make(Path(d) / "b", JUDGE + SHAPE)
        eng_shaped.trust_algorithms()
        kept = closure(eng_shaped)

    with tempfile.TemporaryDirectory() as d:  # determinism
        again = make(Path(d) / "c", JUDGE)
        again.trust_algorithms()
        same = closure(again) == derived

    print(f"chain of {N}: {len(derived)} closure facts in one evaluation ({ms:.1f} ms); "
          f"a tick-per-step fixpoint would take ~{N} ticks")
    if before:
        problems.append("it derived before approval")
    if derived != EXPECTED:
        problems.append(f"the closure is incomplete: {len(derived)} of {len(EXPECTED)}")
    if kept != EXPECTED:
        problems.append("a shape dropped the algorithm's facts (it must not)")
    if not same:
        problems.append("two loads derived different sets")
    if problems:
        print("FAIL: " + "; ".join(problems))
        return 1
    print("OK: inert until approved; the full closure in one evaluation; not shape-checked; "
          "deterministic")
    return 0


if __name__ == "__main__":
    if "--check" in sys.argv:
        sys.exit(main())
    with tempfile.TemporaryDirectory() as d:
        eng = make(Path(d) / "x", JUDGE)
        eng.trust_algorithms()
        print(f"{len(closure(eng))} closure facts over a chain of {N}")
