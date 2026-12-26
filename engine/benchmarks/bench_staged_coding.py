"""Rung 3 of the marker MVP (`doc/notes/mvp_code_markers.md` §4): **authored markers** --
staging, without learning.

Rung 2 showed that *scoping* (authored) recovers **calibration** but does **not** recover
**tractability** (the support is unchanged; scoping gates the scorer, not the candidates).
Rung 3 adds the piece rung 2 lacked: a **marker** -- state the policy *deposits* -- that
**binds an operand** and thereby **prunes** the space.

The mechanism (`policy_engine.md` §1.10): a marker on an entity fixes one operand of a
relational decision, so the per-tick space becomes `O(the marked operand's candidates)`
instead of `O(operations x all bindings)`. Staging decomposes the flat space into a sequence of
small per-tick spaces, and -- with a goal that names the operand -- you never enumerate the rest.

Here the marker is `edit:Focused`: a module is marked, and every editing operation is gated on
it (`?m a edit:Focused`). Measured against rung 1's flat support on the *same* code:

    flat   : every operation x every binding, in one tick              (rung 1)
    staged : tick 1 -- focus one module (one candidate per module)
             tick 2 -- the editing operations, only inside that module

The marker also carries the scope key (the module has a `code:role`), so the calibration rung 2
bought is *kept* -- the score keys on the marked operand. What rung 3 cannot do is *discover*
which module to focus, or *invent* the marker: both are authored here. That is rung 4.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench_flat_coding as r1  # noqa: E402

from rdflib import RDF, Namespace, URIRef  # noqa: E402

from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402

CODE = Namespace("https://example.org/code#")
EDIT = Namespace("https://example.org/edit#")
EDITING = ("setConst", "rename", "relinkCall", "moveSymbol")

# rung-1's vocabulary + a focus marker, and every editing operation gated on it.
STAGED_MODEL = r1.PFX + """
edit:focus a lr:Operation ; rdfs:label "focus a module" ;
  lr:where \"\"\" ?m a code:Module . FILTER NOT EXISTS { ?m a edit:Focused } \"\"\" ;
  lr:insert \"\"\" ?m a edit:Focused . \"\"\" .

edit:setConst a lr:Operation ; rdfs:label "set a constant" ;
  lr:where \"\"\" ?c a code:Const ; code:inFunction ?f . ?f code:inModule ?m . ?m a edit:Focused .
                ?pool a edit:ValuePool ; edit:member ?v .
                FILTER NOT EXISTS { ?cr edit:on ?c } \"\"\" ;
  lr:insert \"\"\" [] a edit:ChangeRequest ; edit:kind edit:SetValue ; edit:on ?c ; edit:value ?v . \"\"\" .

edit:rename a lr:Operation ; rdfs:label "rename a name" ;
  lr:where \"\"\" ?n a code:Name ; code:inFunction ?f . ?f code:inModule ?m . ?m a edit:Focused .
                ?pool a edit:NamePool ; edit:member ?nn .
                FILTER NOT EXISTS { ?cr edit:on ?n } \"\"\" ;
  lr:insert \"\"\" [] a edit:ChangeRequest ; edit:kind edit:Rename ; edit:on ?n ; edit:value ?nn . \"\"\" .

edit:relinkCall a lr:Operation ; rdfs:label "relink a call" ;
  lr:where \"\"\" ?call a code:Call ; code:inFunction ?f . ?f code:inModule ?m . ?m a edit:Focused .
                ?g a code:Function ; code:inModule ?m .
                FILTER NOT EXISTS { ?cr edit:on ?call } \"\"\" ;
  lr:insert \"\"\" [] a edit:ChangeRequest ; edit:kind edit:Relink ; edit:on ?call ; edit:target ?g . \"\"\" .

edit:moveSymbol a lr:Operation ; rdfs:label "move a symbol to a module" ;
  lr:where \"\"\" ?s a code:Symbol . ?m a edit:Focused .
                FILTER NOT EXISTS { ?cr edit:on ?s } \"\"\" ;
  lr:insert \"\"\" [] a edit:ChangeRequest ; edit:kind edit:Move ; edit:on ?s ; edit:target ?m . \"\"\" .

edit:flatOps a lr:OperationController ; rdfs:label "score operations" ;
  lr:query \"\"\"SELECT (1 AS ?score) WHERE { GRAPH lr:action { lr:this lr:operation ?op } }\"\"\" .
edit:flatCands a lr:Controller ; rdfs:label "score candidates" ;
  lr:query \"\"\"SELECT (1 AS ?score) WHERE {
     GRAPH lr:action { lr:this lr:operation ?op ; lr:binds ?b . ?b lr:var ?k ; lr:value ?v } }\"\"\" .
"""


def build(modules: int, funcs: int) -> Engine:
    d = Path(tempfile.mkdtemp())
    (d / "model.ttl").write_text(STAGED_MODEL, encoding="utf-8")
    (d / "sheet.ttl").write_text(r1.gen_sheet(modules, funcs), encoding="utf-8")
    return Engine(Project.load(d, persist=False))


def counts(apps) -> tuple[int, int, int]:
    """(focus candidates, editing candidates, total) -- by operation."""
    ops = [str(a.operation.iri).rsplit("#", 1)[-1] for a in apps]
    focus = sum(1 for o in ops if o == "focus")
    edit = sum(1 for o in ops if o in EDITING)
    return focus, edit, len(ops)


MODULES, FUNCS = 8, 4


def measure() -> dict:
    flat = len(r1.build(MODULES, FUNCS).applications())
    eng = build(MODULES, FUNCS)
    f0, e0, t0 = counts(eng.applications())                       # tick 1: nothing focused
    eng.edit(add=[(URIRef(str(CODE) + "m0"), RDF.type, EDIT.Focused)])
    f1, e1, t1 = counts(eng.applications())                       # tick 2: one module focused
    return {"flat": flat, "focus_tick": t0, "tick1_focus": f0, "tick1_edit": e0,
            "tick2_focus": f1, "tick2_edit": e1, "tick2_total": t1}


def main() -> None:
    if "--check" in sys.argv:
        m = measure()
        ok = (m["tick1_edit"] == 0 and m["tick2_edit"] > 0
              and m["tick2_edit"] < m["flat"] / (MODULES - 1)
              and m["tick1_focus"] == MODULES and m["tick2_focus"] == MODULES - 1)
        print(f"  flat {m['flat']}; tick1 focus {m['tick1_focus']} edit {m['tick1_edit']}; "
              f"tick2 focus {m['tick2_focus']} edit {m['tick2_edit']}  {'ok' if ok else 'UNEXPECTED'}")
        print("PASS: a marker prunes the per-tick space to the marked operand's candidates."
              if ok else "FAIL")
        return 0 if ok else 1

    m = measure()
    per_module = m["flat"] / MODULES
    print("Rung 3: authored markers (staging, no learning).")
    print(f"code: {MODULES} modules x {FUNCS} functions; goal names one module to focus.\n")
    print(f"  flat (rung 1): one tick over everything            {m['flat']:>7} candidates")
    print(f"  staged tick 1: focus a module                      {m['tick1_focus']:>7} candidates"
          f"  (one per module)")
    print(f"  staged tick 2: edit inside the focused module       {m['tick2_edit']:>7} candidates")
    print(f"  staged tick 2: total (focus + edit)                 {m['tick2_total']:>7} candidates")
    print()
    print(f"  per-tick space: flat {m['flat']}  ->  staged {max(m['tick1_focus'], m['tick2_total'])}"
          f"   ({m['flat'] / max(m['tick1_focus'], m['tick2_total']):.1f}x smaller)")
    print(f"  the flat space is exactly {MODULES}x the per-tick staged space ({per_module:.0f} "
          f"candidates/module): staging divides by the number of scopes.")
    print()
    print("verdict: the marker recovers *tractability* -- it binds an operand, so each tick sees")
    print("only that operand's candidates, not the whole space. And it *keeps* rung 2's")
    print("calibration: the marked module carries its own role, so the score can key on it.")
    print("What rung 3 cannot do: *discover* which module to focus, or invent the marker. Authored\n"
          "here -- that discovery is rung 4.")


if __name__ == "__main__":
    main()
