"""The state tally, as an **algorithm judge**'s code (design D59): a state's events in, its count out.

This file sits beside `model.ttl`, and the model declares a judge that runs it **in process**:

    st:tallies a lr:Judge ;
      lr:algorithm "state_tally.py#tally" ;
      lr:reads [ lr:predicate st:event ] , [ lr:predicate st:cycle ] ;
      lr:derives st:count , st:index .

So the aggregate is computed **during derive**, per tick, with **no subprocess and no sheet write** --
the same machine as the external `lr:Tool` form, run in process (doc/notes/algorithm_tools.md section 4:
the substrate). The engine hands `tally` its declared **slice** (the `st:event` and `st:cycle` triples)
and takes back facts; the file runs only once the user approves its bytes (D59).

The **count** needs no cycle -- only the **position** does -- so a state with events and no cycle still
has a count, and `st:index` appears only when there is a cycle.
"""

from rdflib import Literal, URIRef

ST = "https://loopingrules.org/state#"
EVENT, CYCLE, COUNT, INDEX = (URIRef(ST + name) for name in ("event", "cycle", "count", "index"))


def tally(triples):
    """The slice's `st:event` / `st:cycle` triples in; `?state st:count N` and (with a cycle)
    `?state st:index I` out."""
    events: dict = {}
    cycles: dict = {}
    for s, p, _o in triples:
        if p == EVENT:
            events[s] = events.get(s, 0) + 1
        elif p == CYCLE:
            cycles[s] = cycles.get(s, 0) + 1
    out = set()
    for state in set(events) | set(cycles):
        count = events.get(state, 0)
        out.add((state, COUNT, Literal(count)))
        length = cycles.get(state, 0)
        if length:
            out.add((state, INDEX, Literal(count % length)))
    return out
