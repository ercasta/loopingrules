"""bench_assembly -- an operation is *built*, not selected (doc/notes/domino.md).

    engine/.venv/Scripts/python engine/benchmarks/bench_assembly.py --check

In the new model there is no operation-level ranking (that two-level mechanism is thrown): an
operation application is **assembled** step by step by judges and action proposers, then *run* when
its inputs are all present, like a tool call. The declaration is the seed's *"compile the judges from
the operation declaration"*: the operation says which inputs it needs (a variable, its class, the
property it rides on), and the engine **compiles a judge** per input that reports it as open (the
open question of an opaque operation's declared shape).

  1. the declaration compiles: one judge per declared input, from structure (not hand-written SPARQL);
  2. the judges fire: the subject's missing inputs are reported;
  3. the tick builds it: an action proposer fills one open input per tick;
  4. the operation runs when complete (its own lr:where then matches);
  5. the control: with no fillers, it never builds and never runs.

Falsifier, in `--check`: no judges are compiled; the open inputs are not reported; the fillers do not
build; the operation does not run when complete; or it runs with a slot still open.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from rdflib import Literal, URIRef

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402
from loopingrules.vocab import LR  # noqa: E402

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/> . "
       "@prefix train: <https://example.org/train#> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")

B1, BOOKED, OPEN = (URIRef("https://example.org/b1"), URIRef("https://example.org/booked"),
                    LR.openInput)

# The operation declares its *shape*: the node it assembles (lr:subject) and the inputs it needs
# (lr:input: variable, class, the property it rides on). It runs only when they are all present.
BOOK = PFX + '''
ex:book a lr:Operation ; rdfs:label "book the trip" ;
  lr:subject [ lr:param "b" ; lr:class ex:Booking ] ;
  lr:input   [ lr:param "train" ; lr:class train:Train ; lr:via train:train ] ;
  lr:input   [ lr:param "seat"  ; lr:class train:Seat  ; lr:via train:seat  ] ;
  lr:params "b" ;
  lr:where """ ?b a ex:Booking ; train:train ?train ; train:seat ?seat .
               ?train a train:Train . ?seat a train:Seat .
               FILTER NOT EXISTS { ?b ex:booked true } """ ;
  lr:insert """ ?b ex:booked true """ .
'''

# The fine action proposers: each fills one open input. They read the compiled judge's fact.
FILLERS = PFX + '''
ex:fillTrain a lr:ActionProposer ; rdfs:label "fill: a train" ;
  lr:consideration [ lr:pattern "?b lr:openInput train:train" ; lr:hard true ] ;
  lr:combine lr:Sum ;
  lr:params "b train" ;
  lr:where """ ?b lr:openInput train:train . ?train a train:Train ; train:forTrip ?b . """ ;
  lr:insert """ ?b train:train ?train """ .

ex:fillSeat a lr:ActionProposer ; rdfs:label "fill: a seat" ;
  lr:consideration [ lr:pattern "?b lr:openInput train:seat" ; lr:hard true ] ;
  lr:combine lr:Sum ;
  lr:params "b seat" ;
  lr:where """ ?b lr:openInput train:seat . ?seat a train:Seat ; train:forTrip ?b . """ ;
  lr:insert """ ?b train:seat ?seat """ .
'''

SHEET = PFX + '''
ex:b1 a ex:Booking .
ex:t1 a train:Train ; train:forTrip ex:b1 .
ex:s1 a train:Seat ; train:forTrip ex:b1 .
'''


def make(tmp_path, model) -> Engine:
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "model.ttl").write_text(model)
    (tmp_path / "sheet.ttl").write_text(SHEET)
    return Engine(Project.load(tmp_path, persist=False))


def local(iri) -> str:
    return str(iri).rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def run() -> bool:
    with tempfile.TemporaryDirectory() as tmp:
        eng = make(Path(tmp), BOOK + FILLERS)

        print("Part 1 -- the declaration compiles: judges from the operation's shape\n")
        compiled = [d for d in eng.derivations if str(d.iri).endswith(tuple(
            f"-input-{s.param}" for s in eng.operations[0].inputs))]
        print(f"    ex:book declares {len(eng.operations[0].inputs)} inputs and no SPARQL "
              f"for them; the engine compiled {len(compiled)} judges:")
        for d in compiled:
            print(f"      {d.name!r}")
        print(f"    -> a judge per declared input, from structure: {len(compiled) == 2}\n")

        print("Part 2 -- the judges fire: the subject's open inputs\n")
        opens = sorted(local(o) for o in eng.view.objects(B1, OPEN))
        print(f"    the booking is missing: {opens}")
        print(f"    -> the declaration became a report of what is not yet built: {len(opens) == 2}\n")

        print("Part 3 -- the tick builds it, step by step\n")
        steps = []
        for _ in range(5):
            result = eng.step()
            steps.append((result.status, result.application.operation.name if result.application else ""))
            if result.status != "applied":
                break
        for status, name in steps:
            print(f"    {status:8} {name}")
        built = (B1, BOOKED, Literal(True)) in eng.sheet
        order = [n for _s, n in steps]
        print(f"    -> one slot per tick, then the operation ran when complete: {built}\n")

        print("Part 4 -- the control: with no fillers it is never built, so it never runs\n")
        eng2 = make(Path(tmp) / "nofill", BOOK)
        result2 = eng2.step()
        built2 = (B1, BOOKED, Literal(True)) in eng2.sheet
        print(f"    first tick: {result2.status}   booked: {built2}")
        print(f"    -> nothing fills the slots, so the operation cannot run: "
              f"{result2.status == 'done' and not built2}\n")

        ok = (len(compiled) == 2 and len(opens) == 2 and built
              and order.index("book the trip") == 2
              and result2.status == "done" and not built2)
        print("PASS: the operation's declared inputs compile into judges; the tick fills each open "
              "input with an\naction, one per tick; the operation runs when complete; and with no "
              "fillers it never runs."
              if ok else "FAIL: the reading does not hold.")
        return ok


def check() -> int:
    print("bench_assembly -- an operation is built step by step, then run (domino.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
