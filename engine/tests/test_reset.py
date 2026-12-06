"""D17: clearing the runtime state (the UI's Clear button) goes back to the seed."""

from fastapi.testclient import TestClient

from loopingrules.api import create_app

SHEET = "@prefix ex: <https://example.org/> .\nex:a ex:done true .\n"


def test_clear_goes_back_to_the_seed(tmp_path):
    (tmp_path / "sheet.ttl").write_text(SHEET)
    with TestClient(create_app(tmp_path, trust_path=tmp_path / "trust.ttl")) as c:
        added = c.post("/api/sheet/triples", json={"s": "ex:b", "p": "ex:done", "o": "true"})
        assert added.status_code == 200
        assert "ex:b" in {t["s"]["short"] for t in c.get("/api/sheet").json()["triples"]}

        assert c.post("/api/reset").status_code == 200
        subjects = {t["s"]["short"] for t in c.get("/api/sheet").json()["triples"]}
    assert subjects == {"ex:a"}  # the edit is gone, the seed is back
