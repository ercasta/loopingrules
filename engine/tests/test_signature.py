"""The pack signature: provides / requires, and the fit/rent lint (doc/notes/assemble.md §9).

A signature is a **convention on the packages** (D16), never a gate: the lint warns about a
**requires** nobody provides (an unanswerable request) and a **provides** nobody requires (no rent).
The assembler's inventory reads the same declarations.
"""

from __future__ import annotations

from pathlib import Path

from rdflib import Graph, Namespace

from loopingrules.engine import Engine
from loopingrules.lint import lint_signature
from loopingrules.project import Project

D = Namespace("urn:d:")
PFX = ('@prefix lr: <https://loopingrules.org/ns#> . @prefix d: <urn:d:> .\n')
EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
SHIPPING_PACKS = ("turn", "grid", "game", "requests", "boolean")


def _graph(ttl: str) -> Graph:
    g = Graph()
    g.parse(data=ttl, format="turtle")
    return g


def test_a_requires_nobody_provides_is_an_unanswerable_request():
    out = lint_signature(_graph(PFX + "d:a a lr:Package ; lr:requires d:x ."))
    assert len(out) == 1 and "requires" in out[0] and "unanswerable" in out[0]


def test_a_provides_nobody_requires_has_no_rent():
    out = lint_signature(_graph(PFX + "d:a a lr:Package ; lr:provides d:y ."))
    assert len(out) == 1 and "provides" in out[0] and "no rent" in out[0]


def test_a_matched_pair_is_clean():
    g = _graph(PFX + "d:a a lr:Package ; lr:provides d:x . "
                    "d:b a lr:Package ; lr:requires d:x .")
    assert lint_signature(g) == []


def test_a_model_with_no_signature_is_clean():
    assert lint_signature(_graph(PFX)) == []


def test_the_lint_is_reported_through_the_engine(tmp_path):
    (tmp_path / "package.ttl").write_text(PFX + "d:app a lr:Package ; lr:requires d:absent .",
                                          encoding="utf-8")
    (tmp_path / "model.ttl").write_text(PFX, encoding="utf-8")
    (tmp_path / "sheet.ttl").write_text(PFX, encoding="utf-8")
    engine = Engine(Project.load(tmp_path, persist=False))
    assert any("unanswerable" in w for w in engine.lint)


# --- the shipping packs adopt the signature ------------------------------------------------

def test_the_shipping_apps_carry_a_clean_signature():
    """The packs and the apps that install them declare what they offer and need, so the fit/rent
    lint is clean (doc/notes/waists.md §14): no requires is unanswerable and no provides is orphan."""
    for app in ("tic-tac-toe", "four-in-a-row"):
        engine = Engine(Project.load(EXAMPLES / app, persist=False))
        assert lint_signature(engine.model) == []


def test_the_installed_packs_carry_the_same_signature_as_the_source():
    """A layer *is* its pack, installed byte for byte, so the signature the app is checked against is
    the one the source declares -- this is what gives the copy-paste a home."""
    for app in ("tic-tac-toe", "four-in-a-row"):
        for pack in SHIPPING_PACKS:
            source = (EXAMPLES / pack / "package.ttl").read_bytes()
            installed = (EXAMPLES / app / "layers" / pack / "package.ttl").read_bytes()
            assert installed == source, (f"{app}/layers/{pack}/package.ttl is not the source "
                                         f"examples/{pack}/package.ttl")


def test_the_signature_is_load_bearing(tmp_path):
    """`game` requires the one coordinate no pack can guess (`gm:playable`) and the app provides it:
    strip the app's declaration and the requirement surfaces as an unanswerable request."""
    import shutil

    dst = tmp_path / "app"
    shutil.copytree(EXAMPLES / "tic-tac-toe", dst)
    (dst / "package.ttl").write_text(
        "@prefix lr: <https://loopingrules.org/ns#> .\n<urn:lr:package:app> a lr:Package .\n",
        encoding="utf-8")
    out = lint_signature(Engine(Project.load(dst, persist=False)).model)
    assert any("gm:playable" in w and "unanswerable" in w for w in out)
