"""Design D42: a tool's stdout as Turtle, added to the sheet."""

import shutil
from pathlib import Path

from rdflib import Literal, URIRef
from rdflib.namespace import RDF, XSD

from loopingrules.engine import Engine
from loopingrules.project import GEN, Project
from loopingrules.tools.shell import ShellTool
from loopingrules.vocab import DONE, FAILED, LR

EX = "https://example.org/"
PFX = ("@prefix lr: <https://loopingrules.org/ns#> . @prefix ex: <https://example.org/> . "
       "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix sh: <http://www.w3.org/ns/shacl#> .\n")

# One operation asks a tool about ex:t, with Turtle output; a shape limits ex:size.
MODEL = PFX + '''
ex:ask a lr:Operation ; rdfs:label "ask" ;
  lr:where "ex:t ex:command ?cmd . FILTER NOT EXISTS { ex:t ex:asked true }" ;
  lr:insert """ex:t ex:asked true . [] a lr:ShellCall ; lr:command ?cmd ; lr:status lr:Pending ;
                                         lr:stdoutFormat lr:Turtle ; ex:about ex:t .""" .
ex:sizeShape a sh:NodeShape ; sh:targetSubjectsOf ex:size ;
  sh:property [ sh:path ex:size ; sh:maxInclusive 10 ; sh:message "at most 10" ] .
'''


def ex(name):
    return URIRef(EX + name)


def make(tmp_path, command, out, code=0, max_triples=100_000, err=""):
    (tmp_path / "model.ttl").write_text(MODEL)
    (tmp_path / "sheet.ttl").write_text(PFX + f'ex:t ex:command "{command}" .')
    shell = ShellTool(lambda cmd: (code, out, err), max_triples=max_triples)
    eng = Engine(Project.load(tmp_path, persist=False), shell=shell, approver=lambda c: True)
    eng.run(max_ticks=10)
    call = next(eng.sheet.subjects(RDF.type, LR.ShellCall))
    return eng, call


def stderr(eng, call):
    lines = [eng.sheet.value(n, LR.text) for n in eng.sheet.objects(call, LR.stderrLine)]
    return " ".join(str(x) for x in lines)


def test_turtle_output_is_added_with_the_model_s_prefixes(tmp_path):
    eng, call = make(tmp_path, "facts", "ex:t ex:size 3 ; ex:part [ ex:name \"a\" ] .")
    assert eng.sheet.value(call, LR.status) == DONE
    assert eng.sheet.value(ex("t"), ex("size")) == Literal(3)
    part = eng.sheet.value(ex("t"), ex("part"))
    assert str(part).startswith(str(GEN))  # blank nodes are minted
    assert eng.sheet.value(part, ex("name")) == Literal("a")
    assert eng.sheet.value(call, LR.produced) == Literal(3, datatype=XSD.integer)
    assert not list(eng.sheet.objects(call, LR.stdoutLine))
    # one journaled transaction for the call, which undo reverts
    tx = eng.project.journal[-1]
    assert tx.headers.get("kind") == "tool" and (ex("t"), ex("size"), Literal(3)) in tx.added


def test_the_output_s_own_prefixes_win(tmp_path):
    out = "@prefix ex: <https://other.org/> .\nex:t ex:size 3 ."
    eng, call = make(tmp_path, "facts", out)
    assert (URIRef("https://other.org/t"), URIRef("https://other.org/size"), Literal(3)) in eng.sheet


def test_produced_counts_only_new_triples(tmp_path):
    eng, call = make(tmp_path, "facts", "ex:t ex:asked true .")  # already in the sheet
    assert eng.sheet.value(call, LR.status) == DONE
    assert eng.sheet.value(call, LR.produced) == Literal(0, datatype=XSD.integer)


def test_empty_output_is_an_answer(tmp_path):
    eng, call = make(tmp_path, "facts", "")
    assert eng.sheet.value(call, LR.status) == DONE
    assert eng.sheet.value(call, LR.produced) == Literal(0, datatype=XSD.integer)


def refused(eng, call, *words):
    assert eng.sheet.value(call, LR.status) == FAILED
    assert eng.sheet.value(call, LR.produced) is None
    assert (ex("t"), ex("size"), None) not in eng.sheet  # nothing of the output was added
    text = stderr(eng, call)
    assert all(w in text for w in words), text


def test_output_that_does_not_parse_is_refused(tmp_path):
    refused(*make(tmp_path, "facts", "ex:t ex:size 3 ; ex:size"), "does not parse")


def test_lr_terms_are_refused(tmp_path):
    out = "ex:t ex:size 3 . ex:t lr:status lr:Done ."
    refused(*make(tmp_path, "facts", out), "lr:", "belong to the engine")


def test_new_minted_names_are_refused(tmp_path):
    out = f"ex:t ex:size 3 . ex:t ex:part <{GEN}0001> ."
    refused(*make(tmp_path, "facts", out), "never mint its own")


def test_existing_minted_names_may_be_referred_to(tmp_path):
    """A tool given a task's minted IRI (e.g. a scope) may state facts about it."""
    (tmp_path / "model.ttl").write_text(MODEL)
    (tmp_path / "sheet.ttl").write_text(PFX + 'ex:t ex:command "facts" .')
    task = URIRef(f"{GEN}feed")
    p = Project.load(tmp_path, persist=False)
    p.sheet.add((task, RDF.type, ex("Task")))
    eng = Engine(p, shell=ShellTool(lambda c: (0, f"[] ex:scope <{task}> .", "")), approver=lambda c: True)
    eng.run(max_ticks=10)
    assert len(list(eng.sheet.subjects(ex("scope"), task))) == 1


def test_oversized_output_is_refused(tmp_path):
    out = "ex:t ex:size 3 ; ex:a 1 ; ex:b 2 ."
    refused(*make(tmp_path, "facts", out, max_triples=2), "3 triples", "limit of 2")


def test_output_that_breaks_the_shapes_is_refused(tmp_path):
    eng, call = make(tmp_path, "facts", "ex:t ex:size 30 .", err="warning: big\n")
    refused(eng, call, "at most 10")
    lines = sorted(int(eng.sheet.value(n, LR["index"])) for n in eng.sheet.objects(call, LR.stderrLine))
    assert lines == [0, 1]  # the tool's own stderr first, then the reason


def test_with_validation_off_the_shapes_don_t_refuse(tmp_path):
    (tmp_path / "model.ttl").write_text(MODEL)
    (tmp_path / "sheet.ttl").write_text(PFX + 'ex:t ex:command "facts" .')
    eng = Engine(Project.load(tmp_path, persist=False), shell=ShellTool(lambda c: (0, "ex:t ex:size 30 .", "")),
                 approver=lambda c: True)
    eng.set_validation(False)
    eng.run(max_ticks=10)
    assert eng.sheet.value(ex("t"), ex("size")) == Literal(30)


def test_a_failing_tool_s_output_stays_lines(tmp_path):
    eng, call = make(tmp_path, "facts", "not turtle at all\n", code=2)
    assert eng.sheet.value(call, LR.status) == DONE
    assert eng.sheet.value(call, LR.exitCode) == Literal(2, datatype=XSD.integer)
    assert eng.sheet.value(call, LR.produced) is None
    [line] = list(eng.sheet.objects(call, LR.stdoutLine))
    assert eng.sheet.value(line, LR.text) == Literal("not turtle at all")


def test_pending_calls_say_their_format(tmp_path):
    (tmp_path / "model.ttl").write_text(MODEL)
    (tmp_path / "sheet.ttl").write_text(PFX + 'ex:t ex:command "facts" .')
    eng = Engine(Project.load(tmp_path, persist=False))
    eng.step()
    [call] = eng.pending_calls()
    assert call.as_dict()["format"] == "turtle"


ARCH = Path(__file__).resolve().parents[2] / "examples" / "arch-check"


def test_line_output_is_unchanged(tmp_path):
    """arch-check reads lr:stdoutLine; it must run as before."""
    shutil.copytree(ARCH, tmp_path / "a", ignore=shutil.ignore_patterns(".lr"))
    p = Project.load(tmp_path / "a", persist=False)
    calls = []

    def run(cmd):
        calls.append(cmd)
        return 0, "", ""
    eng = Engine(p, shell=ShellTool(run), approver=lambda c: True)
    eng.run(max_ticks=50)
    assert calls  # it asked for listings
    for call in eng.sheet.subjects(RDF.type, LR.ShellCall):
        assert eng.sheet.value(call, LR.status) == DONE
        assert eng.sheet.value(call, LR.produced) is None
