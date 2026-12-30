"""bench_machine_energy -- a resource-constrained flow: the flow + a *tool* + a gate.

    engine/.venv/Scripts/python engine/benchmarks/bench_machine_energy.py --check

The same water/machine/mud network, now with an energy budget. A consumes 1 kW, B 2 kW, C 0.5 kW; a
battery holds 2 kW. **Do we get mud?** The machine does not know about lattices -- it has:

    a *tool*  that does the arithmetic (does the budget cover the machines?),
    a *gate*  (the tool's verdict is a fact the rules read: a machine runs only if `flow:powered`).

So a resource-constrained machine is the flow rules **plus a tool plus a gate**: the tool writes facts,
the rules compose around them (doc/notes/assembly.md -- a tool is a leaf with a coordinate it writes).
The battery's *law* is a choice (a depleting budget here, greedy in machine order); a different law
gives a different verdict, and the arithmetic is always the tool's.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from rdflib import Graph, Literal, Namespace  # noqa: E402

from loopingrules import rules as R  # noqa: E402

FLOW = Namespace("urn:flow:")
PFX = ('@prefix rl: <https://loopingrules.org/rl#> . @prefix flow: <urn:flow:> . '
       '@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n')

# --- the pack: the flow machine, *gated* on `flow:powered` --------------------------------------
PACK = PFX + """
flow:reacts a rl:Rule ; rl:law rl:Action ;
  rl:when ( [ rl:s rl:v:m ; rl:p flow:has ; rl:o rl:v:a ]
            [ rl:s rl:v:m ; rl:p flow:has ; rl:o rl:v:b ]
            [ rl:s rl:v:m ; rl:p flow:powered ; rl:o true ]
            [ rl:s rl:v:r ; rl:p flow:of ; rl:o rl:v:a ]
            [ rl:s rl:v:r ; rl:p flow:and ; rl:o rl:v:b ]
            [ rl:s rl:v:r ; rl:p flow:gives ; rl:o rl:v:p ] ) ;
  rl:then ( [ rl:remove [ rl:s rl:v:m ; rl:p flow:has ; rl:o rl:v:a ] ]
            [ rl:remove [ rl:s rl:v:m ; rl:p flow:has ; rl:o rl:v:b ] ]
            [ rl:add    [ rl:s rl:v:m ; rl:p flow:has ; rl:o rl:v:p ] ] ) .

flow:flows a rl:Rule ; rl:law rl:Action ;
  rl:when ( [ rl:s rl:v:x ; rl:p flow:poursInto ; rl:o rl:v:y ]
            [ rl:s rl:v:x ; rl:p flow:has ; rl:o rl:v:m ]
            [ rl:s rl:v:x ; rl:p flow:powered ; rl:o true ] ) ;
  rl:then ( [ rl:remove [ rl:s rl:v:x ; rl:p flow:has ; rl:o rl:v:m ] ]
            [ rl:add    [ rl:s rl:v:y ; rl:p flow:has ; rl:o rl:v:m ] ] ) .
"""

# --- the prompt: the network, the draws, and the battery ---------------------------------------
PROMPT = PFX + """
flow:A flow:poursInto flow:B .  flow:C flow:poursInto flow:B .
flow:A flow:has flow:hydrogen .  flow:A flow:has flow:oxygen .
flow:C flow:has flow:dirt .
flow:r1 flow:of flow:hydrogen ; flow:and flow:oxygen ; flow:gives flow:water .
flow:r2 flow:of flow:water    ; flow:and flow:dirt   ; flow:gives flow:mud .

flow:A flow:draw 1 .  flow:B flow:draw 2 .  flow:C flow:draw 0.5 .
"""

ORDER = [FLOW.A, FLOW.C, FLOW.B]   # the order the battery is allocated in


# --- the tool: the arithmetic (a D59 tool's work, as a function) --------------------------------
def power(base, capacity: float, order) -> set:
    """The **tool**: a depleting battery, greedy in `order`. A machine runs only if the budget still
    covers its draw. It returns the machines to mark `flow:powered` -- the gate the rules read."""
    left = capacity
    on = set()
    for machine in order:
        draw = float(next(o for s, p, o in base if s == machine and p == FLOW.draw))
        if draw <= left:
            on.add(machine)
            left -= draw
    return on


def _load(ttl: str) -> list:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return R.load_rules(g)


def _graph(ttl: str):
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return set(g)


def _short(t) -> str:
    return str(t).rsplit(":", 1)[-1].rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def _mud(base, rules, capacity: float):
    base = set(base)
    on = power(base, capacity, ORDER)
    base |= {(m, FLOW.powered, Literal(True)) for m in on}
    derived = R.run(rules, base)
    out = sorted({_short(o) for s, p, o in base | derived if s == FLOW.B and p == FLOW.has})
    return on, out


def run() -> bool:
    rules = _load(PACK)
    reacts = next(r for r in rules if _short(r.iri) == "reacts")
    flows = next(r for r in rules if _short(r.iri) == "flows")
    base = _graph(PROMPT)

    print("A resource-constrained flow: the flow machine + a *tool* + a gate.\n")
    print("    A consumes 1 kW, B 2 kW, C 0.5 kW; the battery holds 2 kW.")
    print("    The tool does the arithmetic and writes `flow:powered`; the rules gate on it.\n")

    print("Part 1 -- the battery holds 2 kW: do we get mud?\n")
    on2, out2 = _mud(base, [reacts, flows], 2.0)
    print(f"    the tool powers: {sorted(_short(m) for m in on2)}   (B needs 2 kW, only 0.5 kW left)")
    print(f"    B holds: {out2 or 'nothing'}")
    print(f"    answer: {'mud' if out2 == ['mud'] else 'NO mud -- the battery runs out before B'}\n")

    print("Part 2 -- the same machine, a bigger battery (4 kW):\n")
    on4, out4 = _mud(base, [reacts, flows], 4.0)
    print(f"    the tool powers: {sorted(_short(m) for m in on4)}")
    print(f"    B holds: {out4}")
    print(f"    answer: {'mud' if out4 == ['mud'] else 'NO mud'}\n")

    print("Part 3 -- the finding\n")
    print("    The machine never knew about lattices. It is the **flow rules + a tool + a gate**: the")
    print("    tool computes (the arithmetic is opaque), its verdict is a fact, and a rule *reads* that")
    print("    fact to gate a move. The battery's *law* (here: a depleting budget, greedy in machine")
    print("    order) is a choice -- a different law gives a different verdict, and the arithmetic is")
    print("    always the tool's. That is the whole of a resource-constrained machine.\n")

    ok = (out2 == ["dirt", "water"] and out4 == ["mud"]
          and on2 == {FLOW.A, FLOW.C} and on4 == set(ORDER))
    print("PASS: the flow plus a tool plus a gate answered the resource question -- 2 kW gives no mud"
          if ok else "FAIL: the resource machine did not assemble, run, or answer as expected.")
    print("  (B is unpowered), 4 kW gives mud -- and the machine itself only ever composed facts.")
    return ok


def check() -> int:
    print("bench_machine_energy -- a resource-constrained flow: the flow + a tool + a gate "
          "(doc/notes/assembly.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
