"""Declared tools (`lr:Tool`): a named command a pack ships, and whether it is side-effect free.

A tool is the engine's escape hatch (design D7/D59): an external process whose Turtle output joins the
sheet (D42). A pack declares one as data, so it can be named, shared and run by a search:

```turtle
gd:genBoard a lr:Tool ; rdfs:label "the board generator" ;
  lr:command "python gen_board.py --cols '{}' --rows '{}'" ;  # a template: '{}' is an argument
  lr:stdoutFormat lr:Turtle ;                                 # its output is triples
  lr:pure true .                                              # side-effect free: safe to roll back
```

The load-bearing flag is **`lr:pure`**. It says the tool's **only** effect is the triples it writes --
nothing else in the world changes -- so the whole run is **safe to roll back and execute**: a search
may run it *speculatively* (`Engine.run_tool`, never committed), keep the triples if the branch wins,
and discard them if it loses, exactly like any other speculative delta
([`assemble.md`](../../../doc/notes/assemble.md) §8). An effectful tool (the default: `lr:pure` absent
means false) is **refused** a speculative run -- the honest outcome is the ask, or a committed run
through the tool phase.

**The engine does not verify the claim.** A tool is an external process; nothing here inspects what it
does. The declaration is **trusted**, like the command allowlist (D10) -- a pack that lies about
`lr:pure` lies about its own tool (the D42 rules still bound the *output*: no `lr:` terms, no minted
names, the shapes).

The template reuses the command allowlist's convention (`trust.py`): every `{}` inside single quotes,
and an argument may not contain a quote or a newline, so a rendered command can never break out of its
quoted argument.
"""

from __future__ import annotations

from dataclasses import dataclass

from rdflib import RDF, RDFS, Graph, URIRef

from ..trust import PLACEHOLDER, compile_template
from ..vocab import LR


class ToolEffectError(RuntimeError):
    """A tool that is not declared side-effect free (`lr:pure`) was asked to run speculatively."""


def local(term) -> str:
    return str(term).rsplit("#", 1)[-1].rsplit("/", 1)[-1]


@dataclass(frozen=True)
class Tool:
    """A declared tool: how to run it (`command`) and whether its only effect is its triples (`pure`)."""

    iri: URIRef
    label: str
    command: str
    pure: bool = False
    format: URIRef = LR.Turtle

    def render(self, args=()) -> str:
        """The command with `'{}'` filled from `args`, in order (the allowlist's quoting rule)."""
        args = [str(a) for a in args]
        compile_template(self.command)                       # every {} must sit inside '…'
        parts = self.command.split(PLACEHOLDER)
        if len(parts) - 1 != len(args):
            raise ValueError(f"{self.label} takes {len(parts) - 1} argument(s), got {len(args)}: "
                             f"{self.command!r}")
        out = []
        for part, a in zip(parts, args):
            if "'" in a or "\n" in a:
                raise ValueError("a tool argument may not contain a single quote or a newline")
            out.append(part + "'" + a + "'")
        return "".join(out) + parts[-1]


def load_tools(graph: Graph) -> list[Tool]:
    """The tools a model (or a pack) declares, in a stable order."""
    out: list[Tool] = []
    for iri in sorted(set(graph.subjects(RDF.type, LR.Tool)), key=str):
        command = graph.value(iri, LR.command)
        if command is None:
            continue
        fmt = graph.value(iri, LR.stdoutFormat)
        pure = str(graph.value(iri, LR.pure, default="false")).lower() == "true"
        label = graph.value(iri, RDFS.label)
        out.append(Tool(iri, str(label) if label is not None else local(iri),
                        str(command), pure,
                        LR.Turtle if fmt == LR.Turtle else LR.Lines))
    return out
