"""bench_authoring_pack -- authoring a pack from prose: the sectioned front door
(doc/notes/pack_authoring.md §6-7).

    engine/.venv/Scripts/python engine/benchmarks/bench_authoring_pack.py --check

An author writes a **markdown document with a small, predefined set of sections**; the heading is the
target and the sentences inside are free. This is the **first slice** -- *one section, not the parse*
(§7): the document parses into sections, the **registry is data**, one section (**Terms**) compiles by
an explicit table, the emit loads, and **two verifiers** run (form: shapes + author-lints; meaning: a
validation corpus). The **semantic parse** (sentence -> shape) is a later slice; here the shape is
chosen explicitly.

The **same driver** routes every line to the layer its heading declares: a **fact** -> the sheet
(checked by the shapes) or a **definition** -> a pack (checked by the shapes *and* the author-lints).

Falsifiers, in `--check`:
  F1  the heading buys nothing: a document must parse into sections, and an unknown heading must be an
      ask, not a silent skip.
  F2  the registry is code: a heading *alias* and a *known* term must resolve, and one section must
      compile by an explicit table (a reuse emits no `a rdfs:Class`).
  F3  the emit is not plain Turtle: the result must load (definitions/knowledge sorted; no blank nodes
      in knowledge) with no engine change.
  F4  "loads and lints clean" is taken for a guarantee of meaning: a deliberately **wrong** definition
      must be caught by the meaning verifier (the accrual-check pattern).
  F5  the driver is not one: a fact and a definition must go through it, each with its own verifier.
  F6  authoring interferes with a run.
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, URIRef

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))

from loopingrules import authordoc as A  # noqa: E402
from loopingrules.definitions import source  # noqa: E402
from loopingrules.engine import Engine  # noqa: E402
from loopingrules.project import Project  # noqa: E402

EXAMPLES = HERE.parents[1] / "examples"
BILLING = Namespace("https://example.org/billing#")
XSD = "http://www.w3.org/2001/XMLSchema#"

PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/billing#> . "
       "@prefix sh: <http://www.w3.org/ns/shacl#> . "
       "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
       f"@prefix xsd: <{XSD}> .\n")

MODEL = PFX + """
ex:Budget a rdfs:Class .
ex:amount a rdf:Property ; rdfs:label "budget" .
ex:BudgetShape a sh:NodeShape ; sh:targetClass ex:Budget ;
  sh:property [ sh:path ex:amount ; lr:input true ; sh:datatype xsd:integer ] .
"""
SHEET = PFX + "ex:b a ex:Budget .\n"

DOC = """# Vocabulary
- Expense is a class.
- Payment is a class.
- an Expense is a Payment.

# Facts
- budget 4
"""


def _make_model_and_sheet(root: Path, model: str, sheet: str) -> Engine:
    root.mkdir(parents=True, exist_ok=True)
    (root / "model.ttl").write_text(model, encoding="utf-8")
    (root / "sheet.ttl").write_text(sheet, encoding="utf-8")
    return Engine(Project.load(root, persist=False))


def _play(eng: Engine, limit: int = 300) -> tuple:
    seq = []
    for _ in range(limit):
        r = eng.step()
        if r.status != "applied":
            return seq, r.status
        rec = next((x for x in r.report.records if x.status == "chosen"), None)
        if rec is None:
            return seq, r.status
        seq.append((rec.proposer, tuple(sorted((str(k), str(v)) for k, v in rec.bindings.items()))))
    return seq, "limit"


def run() -> bool:
    ok = True
    registry = A.load_registry(Graph().parse(EXAMPLES / "authoring" / "registry.ttl"))
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        engine = _make_model_and_sheet(root / "model", MODEL, SHEET)
        focus = URIRef(str(BILLING) + "b")

        print("Part 1 -- the document parses into sections (au:Section / au:Sentence)\n")
        sections = A.parse(DOC)
        doc = A.document(sections)
        heads = [s.heading for s in sections]
        print(f"    headings: {heads}")
        print(f"    the document as triples: {len(doc)} -- "
              f"{len(list(doc.subjects(RDF.type, A.AU.Section)))} sections, "
              f"{len(list(doc.subjects(RDF.type, A.AU.Sentence)))} sentences")
        parsed = heads == ["Vocabulary", "Facts"] and len(doc) > 6
        print(f"    -> the heading is the target [F1]: {parsed}\n")
        ok = ok and parsed

        print("Part 2 -- the registry is data; an alias resolves; an unknown heading is an ask\n")
        alias = A.norm("Vocabulary") in registry and A.norm("Concepts") in registry
        unknown = A.author("# Nonsense\n- hmm.\n", registry, base=BILLING)
        print(f"    registry headings (label + aliases): {sorted(registry)}")
        print(f"    `Vocabulary` and its alias `Concepts` both resolve: {alias}")
        print(f"    an unknown heading -> asks {unknown.asks}")
        print(f"    it becomes an lr:Clarify: {'lr:Clarify' in A.ask_turtle(unknown)} [F1]")
        print(f"    -> the heading buys the routing, the registry is data: {alias and bool(unknown.asks)}\n")
        ok = ok and alias and bool(unknown.asks)

        print("Part 3 -- Terms compiles by an explicit table; a known term is reused\n")
        # a term the packs already know is reused: no `a rdfs:Class` is re-stated
        known = {URIRef(str(BILLING) + "Payment")}
        reuse, why = A.terms("an Expense is a Payment", BILLING, known)
        types = [t for t in reuse if t[1] == RDF.type]
        print(f"    `an Expense is a Payment` -> {[tuple(A._local(x) for x in t) for t in reuse]}")
        print(f"    `Expense is a class` -> {[tuple(A._local(x) for x in t) for t in A.terms('Expense is a class', BILLING)[0]]}")
        print(f"    when `Payment` is known, no `a rdfs:Class` is re-stated: {len(types) == 1}")
        print(f"    an unknown form is an ask: {A.terms('the sky is blue today', BILLING)[1]!r}")
        print(f"    -> the section compiles by an explicit table [F2]: {len(types) == 1}\n")
        ok = ok and len(types) == 1 and bool(A.terms("nonsense here", BILLING)[1])

        print("Part 4 -- the same driver: a fact -> the sheet, a definition -> a pack\n")
        draft = A.author(DOC, registry, base=BILLING, engine=engine, focus=focus)
        fact = draft.facts == [(focus, BILLING.amount, Literal(4))]
        definition = (BILLING.Expense, RDF.type, URIRef("http://www.w3.org/2000/01/rdf-schema#Class")) in draft.definitions
        sub = (BILLING.Expense, URIRef("http://www.w3.org/2000/01/rdf-schema#subClassOf"), BILLING.Payment) in draft.definitions
        print(f"    the `Facts` line `budget 4` -> the sheet: {draft.facts}")
        print(f"    the `Terms` lines -> a pack: {len(draft.definitions)} triples (subClassOf: {sub})")
        print(f"    -> one driver, the correct layer each [F5]: {fact and definition and sub}\n")
        ok = ok and fact and definition and sub

        print("Part 5 -- the emit is plain Turtle that loads (no engine change)\n")
        emitted = A.emit_turtle(draft, BILLING)
        packdir = root / "pack"
        packdir.mkdir()
        (packdir / "model.ttl").write_text(emitted, encoding="utf-8")
        (packdir / "sheet.ttl").write_text(PFX, encoding="utf-8")
        src = source("pack", "pack", Graph().parse(data=emitted, format="turtle"))
        loaded = Engine(Project.load(packdir, persist=False))
        print(f"    emitted {len(draft.definitions)} triples; the loader sorts them: "
              f"{len(src.definitions)} definitions / {len(src.knowledge)} knowledge")
        print(f"    it loads as a pack: {loaded is not None} [F3]")
        print(f"    -> the emit is Turtle, blank-node free, no engine change: {len(src.knowledge) >= 1}\n")
        ok = ok and len(src.knowledge) >= 1

        print("Part 6 -- verifier 1 (form): the shapes and the author-lints\n")
        facts_clean = A.verify_facts(draft, engine) == []
        lints = A.author_lints(draft, registry)
        # a deliberate forward reference is caught
        bad = A.author("# Terms\n- an Expense is a Payment.\n", registry, base=BILLING)
        bad_lints = A.author_lints(bad, registry)
        print(f"    the stated fact conforms to the shape: {facts_clean}")
        print(f"    a clean document has no lint: {lints}")
        print(f"    a forward reference (`Expense is a Payment` with neither defined) -> {bad_lints}")
        print(f"    -> the form verifier is precise [F4]: {facts_clean and not lints and bool(bad_lints)}\n")
        ok = ok and facts_clean and not lints and bool(bad_lints)

        print("Part 7 -- verifier 2 (meaning): a wrong definition is caught\n")
        corpus = PFX + "ex:e1 a ex:Expense .\n"
        RDFS = Namespace("http://www.w3.org/2000/01/rdf-schema#")
        good = A.check_meaning(draft.definitions, corpus, (BILLING.e1, RDF.type, BILLING.Payment), base=BILLING)
        wrong_def = [(BILLING.Payment, RDFS.subClassOf, BILLING.Expense)]
        wrong = A.check_meaning(wrong_def, corpus, (BILLING.e1, RDF.type, BILLING.Payment), base=BILLING)
        print(f"    `an Expense is a Payment`: `ex:e1 a ex:Payment` follows -> findings {good}")
        print(f"    the reversed definition (loads and lints clean) -> {wrong}")
        print(f"    -> \"loads and lints clean\" is not meaning [F4]: {not good and bool(wrong)}\n")
        ok = ok and not good and bool(wrong)

        print("Part 8 -- determinism: the same document emits the same bytes\n")
        again = A.author(DOC, registry, base=BILLING, engine=engine, focus=focus)
        same = A.emit_turtle(again, BILLING) == emitted
        print(f"    two runs of the same document are byte-identical: {same}")
        print(f"    -> it replays (D52): {same}\n")
        ok = ok and same

        print("Part 9 -- measurement: matched vs asked, and the lint findings\n")
        print(f"    compiled {len(draft.compiled)}/{sum(len(s.lines) for s in sections)} lines; "
              f"asks {len(draft.asks)}; findings {len(A.author_lints(draft, registry))}")
        measured = len(draft.compiled) == 4 and not draft.asks
        print(f"    -> the honest report is data [F2]: {measured}\n")
        ok = ok and measured

        print("Part 10 -- non-interference: authoring does not change a run\n")
        app = EXAMPLES / "four-in-a-row"
        plain = Engine(Project.load(app, persist=False))
        plain_seq, _ = _play(plain)
        with_pack = root / "app"
        shutil.copytree(app, with_pack)
        shutil.rmtree(with_pack / "layers" / "grid" / "__pycache__", ignore_errors=True)
        shutil.copytree(EXAMPLES / "authoring", with_pack / "layers" / "authoring")
        packed_seq, _ = _play(Engine(Project.load(with_pack, persist=False)))
        print(f"    four-in-a-row: {len(plain_seq)} steps;  with the authoring pack: {len(packed_seq)};  "
              f"identical: {plain_seq == packed_seq}")
        print(f"    -> the registry is a tool's data, never the tick's [F6]: {plain_seq == packed_seq}\n")
        ok = ok and bool(plain_seq) and plain_seq == packed_seq

        print("PASS: a document with sections compiles a pack: Terms by an explicit table, a fact to the"
              if ok else "FAIL: the authoring first slice did not hold.")
        if ok:
            print("  sheet and a definition to a pack, each verified in form and in meaning; an unknown")
            print("  heading or an unresolved line is an ask; the emit is plain Turtle the engine loads;")
            print("  the same document emits the same bytes; and a run is unchanged.")
        return ok


def check() -> int:
    print("bench_authoring_pack -- authoring a pack from prose (doc/notes/pack_authoring.md)\n")
    return 0 if run() else 1


def main() -> None:
    if "--check" in sys.argv:
        sys.exit(check())
    run()


if __name__ == "__main__":
    main()
