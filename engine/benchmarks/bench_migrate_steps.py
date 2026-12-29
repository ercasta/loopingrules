"""bench_migrate_steps -- migrate an operation's ordered internal steps (`lr:steps`).

    engine/.venv/Scripts/python engine/benchmarks/bench_migrate_steps.py --check

The fifth migration (doc/notes/domino.md, order-of-work step 3). The design table puts
`lr:steps` ("operations' ordered internal steps") on the throw list -- "replaced by building the
phase with small actions". This bench asks what a step actually is, on the real `hello-channels`
model, where the idiom is stated in a comment: *"the main pattern answers once, and the step deletes
the message, one row per triple."*

The step is a **for-all cleanup**: delete every triple of a node (`lr:where "?m ?p ?o ." ;
lr:delete "?m ?p ?o ."`). It exists for two reasons the bench makes concrete:

  1. **the main pattern must not enumerate the message's triples.** Its `lr:where` binds only `?m`
     (and the name), so one application answers once; the step's own `lr:where` is where `?m ?p ?o`
     is enumerated. (`decisions.md` D22 spells this out: put `?m ?p ?o` in a step, never in the main
     pattern, or the answer repeats once per triple of the message.)
  2. **it rides with the answer atomically** -- the message is gone in the same tick it is answered.

The migration replaces each such step with **two small actions** -- the answer, then a **shared**
`ex:collect` -- and finds:

  - **no new atom is needed.** The answer already leaves `lr:replyTo` on its `lr:Say`, so the collect
    reads that fact; and each answer proposer gains a `FILTER NOT EXISTS { ?out lr:replyTo ?m }`
    guard so it does not answer the same message twice while the collect catches up. The reply *fact*
    is the marker.
  - **the cleanup is lifted to one shared move.** One `ex:collect` serves `greetNew`, `greetAgain`
    and `notUnderstood` alike -- the same "lift a recurring fragment to a name" move as a judge.
  - **the move is no longer atomic.** The old operation answered and consumed in one tick; the new
    model takes two (answer, then collect) -- interruptible, which is the point of a small step.

Falsifier, in ``--check``: the migrated model does not load or run; the final state differs from the
original; or the cleanup is idle -- moving it into the proposer's *own* `lr:delete` (the naive lift)
does **not** consume the message, because the main pattern never binds `?m`'s triples.
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from rdflib import BNode, Literal, Namespace, RDF

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
EXAMPLES = ENGINE.parent / "examples"
sys.path.insert(0, str(ENGINE))

from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402
from loopingrules.vocab import LR  # noqa: E402

EXAMPLE = EXAMPLES / "hello-channels"
EX = Namespace("https://example.org/hello/")
CMD = Namespace("https://example.org/hello/cmd#")

PFX = ("@prefix lr:   <https://loopingrules.org/ns#> .\n"
       "@prefix cmd:  <https://example.org/hello/cmd#> .\n"
       "@prefix ex:   <https://example.org/hello/> .\n"
       "@prefix sh:   <http://www.w3.org/ns/shacl#> .\n"
       "@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .\n"
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n\n")

SHAPES = '''
ex:PersonShape a sh:NodeShape ;
  sh:targetClass ex:Person ;
  sh:property [ sh:path ex:name ; sh:minCount 1 ; sh:maxCount 1 ; sh:datatype xsd:string ] ;
  sh:property [ sh:path ex:greetings ; sh:minCount 1 ; sh:maxCount 1 ; sh:datatype xsd:integer ] .
'''

# The reply guard: an answer must not fire while its own reply is still on the board -- the message
# has been answered, and ex:collect is about to consume it.
GUARD = 'FILTER NOT EXISTS { ?out lr:replyTo ?m }'


def migrated(*, naive: bool = False) -> str:
    """The migrated model: each operation becomes an action proposer; the step becomes a shared
    `ex:collect`. With `naive`, the cleanup is instead moved into the answer's own `lr:delete` (the
    false lift the bench rules out), and there is no collect and no reply guard."""
    guard = "" if naive else f"\n                {GUARD}"
    collect = "" if naive else '''
ex:collect a lr:ActionProposer ; rdfs:label "collect an answered message" ;
  lr:combine lr:Sum ;
  lr:params "m" ;
  lr:consideration [ lr:pattern """ ?m lr:channel lr:in .
                                ?m ?p ?o .
                                ?out lr:replyTo ?m . """ ; lr:hard true ] ;
  lr:delete "?m ?p ?o ." .
'''
    # The naive lift: append the cleanup to the proposer's *own* delete. There is one lr:delete per
    # proposer (like any RDF property), so it is *merged*, not added -- and the merged-in `?m ?p ?o`
    # is idle, because the anchor never binds `?p`/`?o`.
    new_delete = '\n  lr:delete "?m ?p ?o ." ;' if naive else ""
    again_delete = ('\n  lr:delete "?p ex:greetings ?k . ?m ?p ?o ." ;' if naive
                    else '\n  lr:delete "?p ex:greetings ?k ." ;')
    nu_delete = '\n  lr:delete "?m ?p ?o ." ;' if naive else ""
    return PFX + SHAPES + f'''
ex:greetNew a lr:ActionProposer ; rdfs:label "greet someone new" ;
  lr:combine lr:Sum ; lr:params "m" ;{new_delete}
  lr:consideration [ lr:pattern """ ?m lr:channel lr:in ; a cmd:Hello ; cmd:name ?n .
                FILTER NOT EXISTS {{ ?p a ex:Person ; ex:name ?n }}{guard}
                BIND(CONCAT("Hello, ", ?n, "! Nice to meet you.") AS ?text) """ ; lr:hard true ] ;
  lr:insert """ [] a ex:Person ; ex:name ?n ; ex:greetings 1 .
                [] lr:channel lr:out ; a lr:Say ; lr:text ?text ; lr:replyTo ?m . """ .

ex:greetAgain a lr:ActionProposer ; rdfs:label "greet someone again" ;
  lr:combine lr:Sum ; lr:params "m" ;
  lr:consideration [ lr:pattern """ ?m lr:channel lr:in ; a cmd:Hello ; cmd:name ?n .
                ?p a ex:Person ; ex:name ?n ; ex:greetings ?k .
                BIND(?k + 1 AS ?k2){guard}
                BIND(CONCAT("Hello again, ", ?n, "! That's ", STR(?k2), " times.") AS ?text) """ ; lr:hard true ] ;{again_delete}
  lr:insert """ ?p ex:greetings ?k2 .
                [] lr:channel lr:out ; a lr:Say ; lr:text ?text ; lr:replyTo ?m . """ .

ex:notUnderstood a lr:ActionProposer ; rdfs:label "answer: not understood" ;
  lr:combine lr:Sum ; lr:params "m" ;{nu_delete}
  lr:consideration [ lr:pattern """ ?m lr:channel lr:in .
                FILTER NOT EXISTS {{ ?m a cmd:Hello }}{guard} """ ; lr:hard true ] ;
  lr:insert """ [] lr:channel lr:out ; a lr:Say ; lr:replyTo ?m ;
                   lr:text "Sorry, I only understand cmd:Hello, e.g.  [] a cmd:Hello ; cmd:name \\\\"Ada\\\\" ." . """ .
{collect}'''


def project(tmp: Path, *, migrated_model: str | None) -> Project:
    proj = Path(tempfile.mkdtemp(dir=tmp)) / "hello-channels"
    shutil.copytree(EXAMPLE, proj, ignore=shutil.ignore_patterns(".lr"))
    if migrated_model is not None:
        (proj / "model.ttl").write_text(migrated_model)
    return Project.load(proj, persist=False)


def scenario(proj: Project, *, hello_times: int = 2, nonhello: int = 1) -> dict:
    eng = Engine(proj)
    trace = []

    def quiesce(limit: int = 30) -> None:
        for _ in range(limit):
            result = eng.step()
            if result.status != "applied":
                break
            trace.append(result.application.operation.name)

    def post(name, *, unknown: bool = False) -> None:
        m = BNode()
        triples = [(m, LR.channel, LR["in"])]
        if not unknown:
            triples += [(m, RDF.type, CMD.Hello), (m, CMD.name, Literal(name))]
        eng.edit(add=triples)
        quiesce()

    for _ in range(hello_times):
        post("Ada")
    for _ in range(nonhello):
        post(None, unknown=True)

    eng.refresh()
    g = eng.sheet
    people = sorted((str(g.value(p, EX.name)), int(g.value(p, EX.greetings, default=0)))
                    for p in g.subjects(RDF.type, EX.Person))
    says = sorted(str(t) for t in g.objects(None, LR.text))
    in_box = list(g.subjects(LR.channel, LR["in"]))
    return {"trace": trace, "people": people, "says": says, "in_box": len(in_box)}


def _show(tag: str, r: dict) -> None:
    print(f"    {tag:12} {len(r['trace'])} move(s)   people {r['people']}   "
          f"messages left {r['in_box']}")


def run() -> bool:
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)

        print("Part 1 -- the original: an operation answers, and a step deletes the message\n")
        old = scenario(project(tmp, migrated_model=None))
        _show("original", old)
        print("    -> the step is a for-all cleanup: lr:where \"?m ?p ?o\" ; lr:delete \"?m ?p ?o\"\n")

        print("Part 2 -- the migrated: the answer is a proposer, the cleanup a shared ex:collect\n")
        new = scenario(project(tmp, migrated_model=migrated()))
        _show("migrated", new)
        print(f"    -> the final state is unchanged: people {new['people'] == old['people']}, "
              f"says {new['says'] == old['says']}, inbox empty {new['in_box'] == 0 == old['in_box']}\n")

        print("Part 3 -- the finding: a step is a for-all cleanup, replaced by two small actions\n")
        print("    1. no new atom -- the answer leaves lr:replyTo on its Say; ex:collect reads it,")
        print("       and each answer gains a FILTER NOT EXISTS { ?out lr:replyTo ?m } guard so it")
        print("       does not answer twice while the collect catches up. The reply fact is the marker.")
        print("    2. the cleanup is one shared move -- a single ex:collect serves greetNew,")
        print("       greetAgain and notUnderstood, the same lift-to-a-name a judge gets.")
        print("    3. the move is no longer atomic -- the old operation answered and consumed in one")
        print("       tick; the new model takes two (answer, then collect) -- interruptible, the point.\n")

        print("Part 4 -- the naive lift is idle: the cleanup in the proposer's own delete does nothing\n")
        stalled = scenario(project(tmp, migrated_model=migrated(naive=True)))
        _show("naive", stalled)
        loops = stalled["people"] and stalled["people"][0][1] > 2
        print(f"    -> the message is never bound by the main pattern, so it is never deleted and the")
        print(f"       answer keeps firing (greetings climb past 2: {loops}); the step's own WHERE was")
        print(f"       doing the enumeration.\n")

        ok = (new["people"] == old["people"] and new["says"] == old["says"]
              and new["in_box"] == 0 == old["in_box"] and loops)
        print("PASS: an operation's ordered steps become small actions -- a shared collect driven by"
              "\n  the reply fact, final state unchanged; and the naive lift (the cleanup folded into"
              "\n  the proposer's own delete) is proven idle."
              if ok else "FAIL: the migration does not preserve the state, or the naive lift is not idle.")
        return ok


def check() -> int:
    print("bench_migrate_steps -- migrate lr:steps to small actions; the state must be unchanged (domino.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
