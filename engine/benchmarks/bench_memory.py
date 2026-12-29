"""bench_memory -- the ring of recent changes (design D58).

    engine/.venv/Scripts/python engine/benchmarks/bench_memory.py --check

Memory materializes the last `lr:size` journal transactions as triples in the view, so a rule
can read what just happened. It is a projection of the journal: rebuilt from it, never
journaled, correct under undo and replay, and **off unless the model declares it**.

Falsifiers, in `--check`:
  1. a run with memory on differs from the same run with memory off (ticks, or the sheet once
     the engine's own `lr:`/`urn:lr:mem:` triples are set aside) -- memory must be inert;
  2. a judge cannot read the memory (its read-set wake-up does not fire on a change);
  3. the ring does not bound the view (more slots than `lr:size`).

The last line reports the per-tick overhead of keeping the ring, so the cost is not hidden.
"""

from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

from rdflib import RDF, URIRef

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402
from loopingrules.vocab import LR  # noqa: E402

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

# One item resolved per tick, until none is "todo": a short run with a real change every tick.
LOOP = '''
ex:open a lr:Judge ; rdfs:label "open items" ;
  lr:query """CONSTRUCT { ex:goal ex:open ?x } WHERE { ?x a ex:Item ; ex:state "todo" }""" .

ex:doIt a lr:ActionProposer ; rdfs:label "do one" ;
  lr:listensTo ex:open ;
  lr:consideration [ lr:pattern """ex:goal ex:open ?x""" ; lr:weight 1 ; lr:hard true ] ;
  lr:combine lr:Sum ; lr:params "x" ;
  lr:where """ex:goal ex:open ?x . ?x ex:state "todo" .""" ;
  lr:delete """?x ex:state "todo" """ ;
  lr:insert """?x ex:state "done" """ .
'''

MEMORY = "lr:memory a lr:Memory ; lr:size 16 .\n"

# A judge that reads the ring: "what the last change was about" (woken by the memory's change).
MEMORY_JUDGE = '''
ex:last a lr:Judge ; rdfs:label "what changed" ;
  lr:query """CONSTRUCT { ex:journal ex:last ?s }
              WHERE { lr:memory lr:head ?h . ?h lr:about ?s }""" .
'''

N = 12


def make(root: Path, model: str) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    (root / "model.ttl").write_text(PFX + model)
    (root / "sheet.ttl").write_text(PFX + "".join(
        f'ex:i{i} a ex:Item ; ex:state "todo" .\n' for i in range(N)))
    return Engine(Project.load(root, persist=False))


def domain(eng: Engine) -> set:
    """The sheet without the engine's own bookkeeping (memory lives in the view, not the sheet)."""
    return {t for t in eng.sheet if not str(t[1]).startswith(("https://loopingrules.org/ns#", "urn:lr:"))}


def drive(model: str) -> tuple[int, set, float]:
    with tempfile.TemporaryDirectory() as d:
        eng = make(Path(d), model)
        ticks = 0
        t0 = time.perf_counter()
        while eng.step().status == "applied":
            ticks += 1
        ms = (time.perf_counter() - t0) * 1000 / max(1, ticks)
        return ticks, domain(eng), ms


def main() -> int:
    ticks_off, sheet_off, ms_off = drive(LOOP)
    ticks_on, sheet_on, ms_on = drive(MEMORY + LOOP)
    print(f"run: {ticks_off} ticks, memory off; {ticks_on} ticks, memory on "
          f"({ms_off:.2f} -> {ms_on:.2f} ms/tick)")

    with tempfile.TemporaryDirectory() as d:
        eng = make(Path(d), MEMORY + LOOP + MEMORY_JUDGE)
        eng.step()
        woke = (URIRef("https://example.org/journal"), URIRef("https://example.org/last"), None) \
            in eng.derived.graph
        slots = set(eng.memory.subjects(RDF.type, LR.Slot))
        print(f"the memory judge read a change: {woke}; slots held: {len(slots)} (size 16)")

    problems = []
    if ticks_on != ticks_off:
        problems.append(f"memory changed the run: {ticks_on} vs {ticks_off} ticks")
    if sheet_on != sheet_off:
        problems.append("memory changed the final sheet")
    if not woke:
        problems.append("a judge could not read the memory")
    if len(slots) > 16:
        problems.append(f"the ring is not bounded: {len(slots)} slots")
    if problems:
        print("FAIL: " + "; ".join(problems))
        return 1
    print("OK: memory is inert to the run, readable by a judge, and bounded")
    return 0


if __name__ == "__main__":
    if "--check" in sys.argv:
        sys.exit(main())
    ticks_off, _, ms_off = drive(LOOP)
    ticks_on, _, ms_on = drive(MEMORY + LOOP)
    print(f"{ticks_off} ticks: {ms_off:.2f} ms/tick off; {ticks_on} ticks: {ms_on:.2f} ms/tick on")
