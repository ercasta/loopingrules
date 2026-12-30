"""bench_machine_flow -- the prompt assembles a machine, it runs, and the query is answered.

    engine/.venv/Scripts/python engine/benchmarks/bench_machine_flow.py --check

The experiment (doc/notes/assembly.md): a prompt describes a *machine network* -- A takes hydrogen and
oxygen and pours into B; C pours dirt into B -- and we ask **what comes out of B**. The system should
*assemble* the machine from the prompt, *run* it (the materials react and flow to a fixpoint), and
*answer* "mud".

The pack is the **flow/mix machine** -- two `when / then` rules over waists:

    reacts :  a machine holds a and b, and mix(a, b) gives p   ->  drop a, b and hold p
    flows  :  X pours into Y and holds m                       ->  ship m to Y

The prompt is the *instance*: the three machines, their feeds, the flows, and the **mix table** (water,
mud). The *run* is a fixpoint (flow is recursive, so it is not a judge -- D38 refuses `has` -> `has`);
the *query* reads what B holds. Controls: an unmixable pair stays unmixed (the honest partial answer),
and cutting a flow leaves B empty (the honest unknown).
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from rdflib import Namespace  # noqa: E402

from loopingrules import rules as R  # noqa: E402

FLOW = Namespace("urn:flow:")
PFX = ('@prefix rl: <https://loopingrules.org/rl#> . @prefix flow: <urn:flow:> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n')

# --- the pack: the flow/mix machine (the rules that run a machine network) ----------------------
PACK = PFX + """
flow:reacts a rl:Rule ; rl:law rl:Action ;
  rl:when ( [ rl:s rl:v:m ; rl:p flow:has ; rl:o rl:v:a ]
            [ rl:s rl:v:m ; rl:p flow:has ; rl:o rl:v:b ]
            [ rl:s rl:v:r ; rl:p flow:of ; rl:o rl:v:a ]
            [ rl:s rl:v:r ; rl:p flow:and ; rl:o rl:v:b ]
            [ rl:s rl:v:r ; rl:p flow:gives ; rl:o rl:v:p ] ) ;
  rl:then ( [ rl:remove [ rl:s rl:v:m ; rl:p flow:has ; rl:o rl:v:a ] ]
            [ rl:remove [ rl:s rl:v:m ; rl:p flow:has ; rl:o rl:v:b ] ]
            [ rl:add    [ rl:s rl:v:m ; rl:p flow:has ; rl:o rl:v:p ] ] ) .

flow:flows a rl:Rule ; rl:law rl:Action ;
  rl:when ( [ rl:s rl:v:x ; rl:p flow:poursInto ; rl:o rl:v:y ]
            [ rl:s rl:v:x ; rl:p flow:has ; rl:o rl:v:m ] ) ;
  rl:then ( [ rl:remove [ rl:s rl:v:x ; rl:p flow:has ; rl:o rl:v:m ] ]
            [ rl:add    [ rl:s rl:v:y ; rl:p flow:has ; rl:o rl:v:m ] ] ) .
"""

# --- the prompt: the machine network (the description) -----------------------------------------
PROMPT = PFX + """
flow:A flow:poursInto flow:B .
flow:C flow:poursInto flow:B .
flow:A flow:has flow:hydrogen .  flow:A flow:has flow:oxygen .
flow:C flow:has flow:dirt .

flow:r1 flow:of flow:hydrogen ; flow:and flow:oxygen ; flow:gives flow:water .
flow:r2 flow:of flow:water    ; flow:and flow:dirt   ; flow:gives flow:mud .
"""

# a control: C pours *sand* (water does not mix with sand), and a control with the flow to B cut
PROMPT_UNMIXABLE = PROMPT.replace("flow:C flow:has flow:dirt .", "flow:C flow:has flow:sand .")
PROMPT_CUT = PROMPT.replace("flow:A flow:poursInto flow:B .", "")


def _load(ttl: str) -> list:
    from rdflib import Graph
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return R.load_rules(g)


def _short(t) -> str:
    return str(t).rsplit(":", 1)[-1].rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def _graph(ttl: str):
    from rdflib import Graph
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return set(g)


def run() -> bool:
    pack = _load(PACK)
    reacts = next(r for r in pack if _short(r.iri) == "reacts")
    flows = next(r for r in pack if _short(r.iri) == "flows")

    print("A prompt describes a machine network; the system assembles it, runs it, answers the query.\n")
    print("Part 0 -- the pack: the flow/mix *machine* (two `when / then` rules, no SPARQL)\n")
    print("    reacts : holds ?m ?a, ?m ?b, and mix ?a+?b -> ?p   ==>  drop ?a, ?b ; hold ?p")
    print("    flows  : ?x poursInto ?y and ?x holds ?m           ==>  ship ?m to ?y\n")

    print("Part 1 -- the prompt: the machine network (the description)\n")
    print("    A takes hydrogen and oxygen, pours into B;  C pours dirt into B.")
    print("    mix: hydrogen + oxygen -> water ;  water + dirt -> mud.\n")

    print("Part 2 -- assemble + run: the *instance* is the prompt's facts; the pack is its type\n")
    base = _graph(PROMPT)
    derived = R.run([reacts, flows], base)
    state = base | derived
    for t in sorted(derived, key=str):
        print(f"    derived: {_short(t[0])} {_short(t[1])} {_short(t[2])}")

    print("\nPart 3 -- the query: what comes out of B?\n")
    out = sorted({_short(o) for s, p, o in state if s == FLOW.B and p == FLOW.has})
    print(f"    B holds: {out}")
    print(f"    answer: {' + '.join(out)}\n")

    print("Part 4 -- the controls (the answer is not vacuous)\n")
    base_u = _graph(PROMPT_UNMIXABLE)
    state_u = base_u | R.run([reacts, flows], base_u)
    out_u = sorted({_short(o) for s, p, o in state_u if s == FLOW.B and p == FLOW.has})
    print(f"    C pours *sand* (no mix with water): B holds {out_u} -- unmixed, the honest partial answer")
    base_c = _graph(PROMPT_CUT)
    state_c = base_c | R.run([reacts, flows], base_c)
    out_c = sorted({_short(o) for s, p, o in state_c if s == FLOW.B and p == FLOW.has})
    print(f"    the flow A -> B cut:                B holds {out_c or 'nothing'} -- no water, so no mud\n")

    print("Part 5 -- time: the same rules, run *step-wise* (an hour = one pass)\n")
    print("    Say each machine produces after 1 hour. Then a *step* is the hour, and the run is **N")
    print("    steps**, not a fixpoint. Order inside a step is the schedule (reacts before flows).\n")
    for hours in (1, 4):
        state_h = base
        for _ in range(hours):
            state_h = R.step([reacts, flows], state_h)
        held = sorted({_short(o) for s, p, o in state_h if s == FLOW.B and p == FLOW.has})
        when = "mid-process (received, not yet reacted)" if hours == 1 else "settled"
        print(f"    after {hours} hour(s): B holds {held}  -- {when}")
    print()

    print("Part 6 -- the finding\n")
    print("    `flows` reads `flow:has` and writes `flow:has` -- it reads what it makes, so it is NOT a")
    print("    judge (D38 refuses the cycle): a flow is a **fixpoint**, so the *run* is a saturation, and")
    print("    where it must be exact and unbounded it is a **tool**. And **time is a different machine**:")
    print("    adding a delay changes the *run* from *settle* to *step* (the control), not just a value --")
    print("    which is why a timed version is assembled, not configured. A discrete clock (a step order +")
    print("    a delay) decomposes; a continuous *period* is where time was refused (waists.md section 13).\n")

    ok = (out == ["mud"]
          and out_u == ["sand", "water"]
          and out_c == ["dirt"]
          and _holds(base, [reacts, flows], 1) == ["dirt", "water"]
          and _holds(base, [reacts, flows], 4) == ["mud"])
    print("PASS: the prompt assembled the machine, the run carried the materials to a fixpoint, and the"
          if ok else "FAIL: the machine did not assemble, run, or answer as expected.")
    print("  query answered -- water + dirt = mud; an unmixable pair stays unmixed; a cut flow is unknown;")
    print("  and with time, one hour is one step (after 1 hour B is mid-process; after 4 it is mud).")
    return ok


def _holds(base, rules, hours) -> list:
    state = set(base)
    for _ in range(hours):
        state = R.step(rules, state)
    return sorted({_short(o) for s, p, o in state if s == FLOW.B and p == FLOW.has})


def check() -> int:
    print("bench_machine_flow -- the prompt assembles a machine, it runs, the query is answered "
          "(doc/notes/assembly.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
