"""The journal must read back whatever the sheet can hold."""

from rdflib import Literal, URIRef

from loopingrules.project import Project, Transaction, _write_tx, read_journal

S, P = URIRef("urn:s"), URIRef("urn:p")
TEXTS = [Literal('two\nlines, "quoted" \\ and """tripled"""'), Literal("due\nrighe", lang="it"), Literal("plain")]


def test_a_snapshot_keeps_a_multi_line_literal(tmp_path):
    # snapshot.ttl is Turtle, and a multi-line literal keeps its raw newlines; a Windows
    # text-mode write would turn them into CRLF and corrupt the literal on the next load
    (tmp_path / "sheet.ttl").write_bytes(
        b'@prefix ex: <https://example.org/> .\nex:s ex:p "first\\nsecond" .\n')
    Project.load(tmp_path).snapshot()
    again = Project.load(tmp_path)
    assert again.sheet.value(URIRef("https://example.org/s"), URIRef("https://example.org/p")) \
        == Literal("first\nsecond")


def test_multiline_text_round_trips(tmp_path):
    path = tmp_path / "history.rdfp"
    with open(path, "w", encoding="utf-8") as f:
        _write_tx(f, Transaction(0, added=[(S, P, t) for t in TEXTS]))
    assert [t[2] for t in read_journal(path)[0].added] == TEXTS


def test_older_journals_load(tmp_path):
    # multi-line strings spread over lines, and a string as subject
    path = tmp_path / "history.rdfp"
    old = Literal('Lesson 0\n\n[] a tut:Next .\nsay "hi"')
    path.write_text(f'TX .\nA <urn:s> <urn:p> {old.n3()} .\nA "[]" <urn:p> <urn:o> .\n'
                    'D <urn:s> <urn:p> "x" .\nTC .\n', encoding="utf-8")
    [tx] = read_journal(path)
    assert [t[2] for t in tx.added] == [old]
    assert [t[2] for t in tx.deleted] == [Literal("x")]
