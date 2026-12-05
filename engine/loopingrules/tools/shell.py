"""Shell tool: executes lr:ShellCall resources found in the sheet.

    ?call a lr:ShellCall ; lr:command "ls -1" ; lr:status lr:Pending .

After execution the engine writes back:

    ?call lr:status lr:Done ; lr:exitCode 0 ;
          lr:stdoutLine [ lr:index 0 ; lr:text "a.txt" ] ;
          lr:stderrLine [ lr:index 0 ; lr:text "..." ] .

With `?call lr:stdoutFormat lr:Turtle` (D42), stdout is parsed as Turtle instead and its
triples are added to the sheet, with `?call lr:produced n` (how many were new). The
model's and the sheet's prefixes are declared before the output, blank nodes become
minted names, and the output is refused (the call lr:Failed, the reason in
lr:stderrLine, nothing added) if it doesn't parse, uses lr: terms or minted (gen:)
names that aren't in the sheet yet, has more than `max_triples` triples, or adds violations of the shapes.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from rdflib import RDF, BNode, Graph, Literal, URIRef
from rdflib.namespace import XSD

from ..project import GEN, mint
from ..vocab import DONE, FAILED, LR, PENDING, REJECTED

Executor = Callable[[str], tuple[int, str, str]]
# Checks triples a tool would add; returns the reasons to refuse them (empty: accepted).
Checker = Callable[[set], list[str]]

MAX_TRIPLES = 100_000


class ToolOutputError(ValueError):
    pass


def find_shell() -> str:
    if env := os.environ.get("LR_SHELL"):
        return env
    if os.name == "nt":
        for candidate in (r"C:\Program Files\Git\bin\bash.exe", r"C:\Program Files (x86)\Git\bin\bash.exe"):
            if Path(candidate).exists():
                return candidate
    return shutil.which("bash") or shutil.which("sh") or "sh"


def subprocess_executor(shell: str | None = None, timeout: float = 60,
                        variables: dict[str, str] | None = None) -> Executor:
    """`variables`: set in every command's environment."""
    sh = shell or find_shell()

    def run(command: str) -> tuple[int, str, str]:
        # `python` in a command is the engine's own Python, so the bundled tools
        # (python -m loopingrules.tools...) are found without activating anything.
        env = dict(os.environ, PATH=os.path.dirname(sys.executable) + os.pathsep + os.environ.get("PATH", ""),
                   PYTHONIOENCODING="utf-8", **(variables or {}))
        p = subprocess.run([sh, "-c", command], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout, env=env)
        return p.returncode, p.stdout, p.stderr

    return run


@dataclass
class PendingCall:
    iri: URIRef | BNode
    command: str
    format: URIRef = LR.Lines  # or LR.Turtle (D42)

    def as_dict(self) -> dict:
        return {"id": self.iri.n3(), "tool": "shell", "command": self.command,
                "format": "turtle" if self.format == LR.Turtle else "lines"}


class ShellTool:
    def __init__(self, executor: Executor | None = None, max_triples: int = MAX_TRIPLES):
        self.executor = executor or subprocess_executor()
        self.max_triples = max_triples

    def pending(self, g: Graph) -> list[PendingCall]:
        out = []
        for call in g.subjects(RDF.type, LR.ShellCall):
            if (call, LR.status, PENDING) in g:
                fmt = g.value(call, LR.stdoutFormat)
                out.append(PendingCall(call, str(g.value(call, LR.command) or ""),
                                       LR.Turtle if fmt == LR.Turtle else LR.Lines))
        return sorted(out, key=lambda c: c.iri.n3())

    def reject(self, g: Graph, call: PendingCall) -> None:
        g.set((call.iri, LR.status, REJECTED))

    def run(self, g: Graph, call: PendingCall, prefixes: tuple[Graph, ...] = (),
            check: Checker | None = None) -> None:
        """Run the call and write its results into g.

        `prefixes`: graphs whose prefixes Turtle output may use; `check`: the shapes'
        verdict on the triples Turtle output would add (the engine's, D42).
        """
        try:
            code, out, err = self.executor(call.command)
        except Exception as e:  # timeout, missing shell, ...
            g.set((call.iri, LR.status, FAILED))
            _lines(g, call.iri, LR.stderrLine, str(e))
            return
        g.set((call.iri, LR.exitCode, Literal(code, datatype=XSD.integer)))
        _lines(g, call.iri, LR.stderrLine, err)
        if call.format == LR.Turtle and code == 0:
            try:
                triples = parse_output(out, self.max_triples, *prefixes, g, existing=g)
                added = triples - set(g)
                reasons = check(added) if check and added else []
                if reasons:
                    raise ToolOutputError("the output breaks the model's shapes: " + "; ".join(reasons))
            except ToolOutputError as e:
                _lines(g, call.iri, LR.stderrLine, str(e), start=len(err.splitlines()))
                g.set((call.iri, LR.status, FAILED))
                return
            for t in added:
                g.add(t)
            g.set((call.iri, LR.produced, Literal(len(added), datatype=XSD.integer)))
        else:
            _lines(g, call.iri, LR.stdoutLine, out)
        g.set((call.iri, LR.status, DONE))


def parse_output(text: str, max_triples: int, *prefix_sources: Graph,
                 existing: Graph | None = None) -> set[tuple]:
    """A tool's Turtle output as triples, blank nodes minted (D42).

    Prefixes bound in the sources are declared first (the first binding of a prefix
    wins); the output's own @prefix lines redefine them. Minted (gen:) names may be
    referred to only if they are already in `existing`. Raises ToolOutputError.
    """
    known: dict[str, str] = {}
    for src in prefix_sources:
        for p, ns in src.namespaces():
            known.setdefault(p, str(ns))
    head = "".join(f"@prefix {p}: <{ns}> .\n" for p, ns in known.items() if p and p != "xml")
    g = Graph()
    try:
        g.parse(data=head + text, format="turtle")
    except Exception as e:
        raise ToolOutputError(f"the output does not parse as Turtle: {e}") from e
    if len(g) > max_triples:
        raise ToolOutputError(f"the output has {len(g)} triples, more than the limit of {max_triples}")
    names: dict[BNode, URIRef] = {}
    out = set()
    for t in g:
        for x in t:
            if isinstance(x, URIRef) and str(x).startswith(str(LR)):
                raise ToolOutputError(f"the output may not use {x.n3()}: lr: terms belong to the engine")
            if (isinstance(x, URIRef) and str(x).startswith(str(GEN)) and not
                    (existing is not None and ((x, None, None) in existing or (None, None, x) in existing))):
                raise ToolOutputError(f"the output may not use {x.n3()}: a tool may refer to minted names "
                                      "that exist, never mint its own")
        out.add(tuple(names.setdefault(x, mint()) if isinstance(x, BNode) else x for x in t))
    return out


def _lines(g: Graph, call, prop, text: str, start: int = 0) -> None:
    for i, line in enumerate(text.splitlines(), start):
        node = mint()
        g.add((call, prop, node))
        g.add((node, LR["index"], Literal(i, datatype=XSD.integer)))
        g.add((node, LR.text, Literal(line)))
