"""A project is a folder of authored files plus runtime state.

Authored (rewritten only by an explicit model edit, and then only the edited
statements: design D39):
    sheet.ttl         the seed state
    *.ttl             everything else: operations, shapes, controllers, the manifest
                      (package.ttl) and knowledge, sorted by type (design D28). The
                      usual files are model.ttl, controllers.ttl and knowledge.ttl.

Packs (layers), each in layers/<name>/ with any *.ttl files (design D28):
    their definitions and knowledge are added to the project's (see package.add_layer)

Runtime state, in .lr/ (delete it to reset the project):
    history.rdfp      append-only journal, one transaction per change (RDF Patch style)
    snapshot.ttl      the sheet after the first N transactions; first line "# lr:snapshot-tx N"

Loading = snapshot (or seed) + replay of the journal transactions after it.
"""

from __future__ import annotations

import re
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from rdflib import BNode, Graph, Literal, Namespace
from rdflib.plugins.serializers.nt import _quoteLiteral

from .vocab import LR

STATE_DIR = ".lr"
SNAPSHOT_EVERY = 100

# Minted names for things the engine creates (instead of blank nodes, whose
# labels do not survive a reload and so cannot be referenced by the journal).
GEN = Namespace("urn:lr:gen:")


def mint():
    return GEN[secrets.token_hex(4)]


def skolemize(g: Graph) -> None:
    """Replace every blank node in g with a minted IRI, in place."""
    mapping: dict[BNode, object] = {}
    sub = lambda t: mapping.setdefault(t, mint()) if isinstance(t, BNode) else t  # noqa: E731
    for t in [t for t in g if any(isinstance(x, BNode) for x in t)]:
        g.remove(t)
        g.add(tuple(sub(x) for x in t))


def _load(path: Path) -> Graph:
    g = Graph()
    g.bind("lr", LR)
    if path.exists():
        g.parse(path, format="turtle")
    return g


@dataclass
class Transaction:
    n: int
    added: list = field(default_factory=list)
    deleted: list = field(default_factory=list)
    headers: dict[str, str] = field(default_factory=dict)


def _write_tx(f, tx: Transaction) -> None:
    f.write("TX .\n")
    for k, v in tx.headers.items():
        f.write(f'H {k} "{_esc(v)}" .\n')
    for t in tx.deleted:
        f.write("D " + " ".join(map(_term, t)) + " .\n")
    for t in tx.added:
        f.write("A " + " ".join(map(_term, t)) + " .\n")
    f.write("TC .\n")


def _term(x) -> str:
    """A term on one line: n3() writes multi-line text as a multi-line Turtle string."""
    return _quoteLiteral(x) if isinstance(x, Literal) else x.n3()


def _esc(s: str) -> str:
    return str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def _unesc(s: str) -> str:
    return s.replace("\\n", "\n").replace('\\"', '"').replace("\\\\", "\\")


def _parse_triple(rest: str):
    # rest is "<s> <p> <o> ." written by _write_tx; parse it as one N-Triples line.
    # Older journals spread multi-line text over several lines, as Turtle.
    g = Graph()
    g.parse(data=rest, format="turtle" if '"""' in rest else "nt")
    return next(iter(g))


def read_journal(path: Path) -> list[Transaction]:
    txs: list[Transaction] = []
    if not path.exists():
        return txs
    cur: Transaction | None = None
    lines = iter(path.read_text(encoding="utf-8").split("\n"))
    for line in lines:
        if line.startswith("TX"):
            cur = Transaction(len(txs))
        elif line.startswith("TC") and cur is not None:
            txs.append(cur)
            cur = None
        elif cur is None:
            continue  # incomplete transaction at the end (crash mid-write): ignored
        elif line.startswith("H "):
            key, _, val = line[2:].partition(" ")
            cur.headers[key] = _unesc(val.rstrip(" .").strip('"'))
        elif line.startswith(("A ", "D ")):
            rest = line[2:]
            if rest.startswith('"'):
                continue  # a string as subject, which older versions let the sheet's add row write
            if ' """' in rest:  # an older multi-line string: read on to where it closes
                while not re.search(r'"""(@[A-Za-z0-9-]+|\^\^\S+)? [.]$', rest):
                    more = next(lines, None)
                    if more is None:
                        return txs  # cut off mid-write
                    rest += "\n" + more
            t = _parse_triple(rest)
            (cur.added if line[0] == "A" else cur.deleted).append(t)
    return txs


def _load_all(folder: Path, skip: tuple[str, ...] = ()) -> Graph:
    """Every *.ttl in a folder (except `skip`), as one graph."""
    g = Graph()
    g.bind("lr", LR)
    for f in sorted(folder.glob("*.ttl")):
        if f.name not in skip:
            g.parse(f, format="turtle")
    return g


@dataclass
class Layer:
    """An installed pack: layers/<name>/*.ttl (design D28)."""
    name: str
    path: Path
    graph: Graph


@dataclass
class Project:
    path: Path
    sheet: Graph
    model: Graph  # every authored *.ttl but sheet.ttl: definitions and knowledge (D28)
    controllers: Graph  # the same graph as `model`, kept for older callers
    journal: list[Transaction] = field(default_factory=list)
    layers: list[Layer] = field(default_factory=list)
    snapshot_tx: int = 0
    persist: bool = True
    files: dict = field(default_factory=dict)  # D39: each project *.ttl but sheet.ttl, parsed on its own

    def model_files(self) -> list[Path]:
        return sorted(f for f in self.path.glob("*.ttl") if f.name != "sheet.ttl")

    def read_files(self) -> None:
        """Parse each authored file on its own (D39: edits go back to the file they came
        from) and rebuild `model` from them. Blank nodes keep their identity as long as a
        file isn't parsed again."""
        self.files = {}
        for f in self.model_files():
            g = Graph()
            g.parse(f, format="turtle")
            self.files[f] = g
        self.rebuild_model()

    def rebuild_model(self) -> None:
        model = Graph()
        model.bind("lr", LR)
        for g in self.files.values():
            for prefix, ns in g.namespaces():
                model.bind(prefix, ns, override=False)
            model += g
        self.model = self.controllers = model

    def reload_layers(self) -> None:
        self.layers = []
        layers_dir = self.path / "layers"
        if layers_dir.is_dir():
            for d in sorted(x for x in layers_dir.iterdir() if x.is_dir() and any(x.glob("*.ttl"))):
                self.layers.append(Layer(d.name, d, _load_all(d)))

    # --- loading ---------------------------------------------------------
    @classmethod
    def load(cls, path: str | Path, persist: bool = True) -> "Project":
        p = Path(path)
        proj = cls(p, _load(p / "sheet.ttl"), Graph(), Graph(), persist=persist)
        proj.read_files()
        proj.reload_layers()
        proj._restore()
        return proj

    @property
    def state_dir(self) -> Path:
        return self.path / STATE_DIR

    def sheet_at(self, tx: int) -> Graph:
        """A read-only rebuild of the sheet as it was after the first `tx` transactions
        (snapshot + journal replay, never the live sheet), for reconstructing a past decision
        (`activity.reconstruct`). Assumes the journal names are stable -- true when the seed
        has no blank nodes, since the engine skolemises once and journals the minted names."""
        g = _load(self.path / "sheet.ttl")
        g.bind("gen", GEN)
        start = 0
        snap = self.state_dir / "snapshot.ttl"
        if self.persist and snap.exists():
            first = snap.read_text(encoding="utf-8").split("\n", 1)[0]
            if first.startswith("# lr:snapshot-tx "):
                at = int(first.split()[-1])
                if at <= tx:  # a snapshot newer than tx can't help: replay from the seed
                    snap_g = _load(snap)
                    for prefix, ns in g.namespaces():
                        snap_g.bind(prefix, ns, override=False)
                    g = snap_g
                    start = at
        skolemize(g)
        for t in self.journal[start:tx]:
            for deleted in t.deleted:
                g.remove(deleted)
            for added in t.added:
                g.add(added)
        return g

    def _restore(self) -> None:
        self.sheet.bind("gen", GEN)
        snap = self.state_dir / "snapshot.ttl"
        if self.persist and snap.exists():
            first = snap.read_text(encoding="utf-8").split("\n", 1)[0]
            if first.startswith("# lr:snapshot-tx "):
                g = _load(snap)
                for prefix, ns in self.sheet.namespaces():
                    g.bind(prefix, ns, override=False)
                self.sheet = g
                self.snapshot_tx = int(first.split()[-1])
        skolemize(self.sheet)
        if not self.persist:
            return
        self.journal = read_journal(self.state_dir / "history.rdfp")
        for tx in self.journal[self.snapshot_tx:]:
            for t in tx.deleted:
                self.sheet.remove(t)
            for t in tx.added:
                self.sheet.add(t)

    # --- recording -------------------------------------------------------
    def record(self, added, deleted, **headers) -> Transaction | None:
        """Append one transaction to the journal (autosave)."""
        added, deleted = list(added), list(deleted)
        if not added and not deleted:
            return None
        tx = Transaction(len(self.journal), added, deleted,
                         {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), **headers})
        self.journal.append(tx)
        if self.persist:
            self.state_dir.mkdir(parents=True, exist_ok=True)
            with open(self.state_dir / "history.rdfp", "a", encoding="utf-8") as f:
                _write_tx(f, tx)
            if len(self.journal) - self.snapshot_tx >= SNAPSHOT_EVERY:
                self.snapshot()
        return tx

    def snapshot(self) -> Path | None:
        """Write the current sheet to .lr/snapshot.ttl (authored files are never touched)."""
        if not self.persist:
            return None
        self.state_dir.mkdir(parents=True, exist_ok=True)
        body = self.sheet.serialize(format="turtle")
        target = self.state_dir / "snapshot.ttl"
        tmp = target.with_suffix(".tmp")
        # bytes, LF only: text mode on Windows turns a newline inside a multi-line literal
        # into CRLF, which corrupts it on the next load (see the handoff's Windows gotchas)
        tmp.write_bytes(f"# lr:snapshot-tx {len(self.journal)}\n{body}".encode("utf-8"))
        tmp.replace(target)
        self.snapshot_tx = len(self.journal)
        return target

    # --- undo ------------------------------------------------------------
    def last_undoable(self) -> Transaction | None:
        undone = {int(tx.headers["undoes"]) for tx in self.journal if "undoes" in tx.headers}
        for tx in reversed(self.journal):
            if "undoes" in tx.headers or tx.n in undone:
                continue
            return tx
        return None

    def undo(self) -> Transaction | None:
        """Revert the latest change by appending its inverse (the journal stays append-only)."""
        tx = self.last_undoable()
        if tx is None:
            return None
        for t in tx.added:
            self.sheet.remove(t)
        for t in tx.deleted:
            self.sheet.add(t)
        return self.record(tx.deleted, tx.added, kind="undo", undoes=str(tx.n),
                           label=tx.headers.get("label", ""))

