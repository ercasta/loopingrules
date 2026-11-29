"""Proposer code declared by a project (design D37).

    rs:solver a lr:Proposer ; lr:implementation "proposer.py#Solver" ; lr:reads [ ... ] .

The file sits in the folder of the .ttl that declares the proposer (the project's, or
a pack's under layers/). The engine loads it only if the host says it's trusted: the
approval is per project, stored by the user (trust.py), and pinned to the file's
SHA-256, so a changed file needs a new approval. It covers the file, not what it imports.
"""

from __future__ import annotations

import hashlib
import importlib.util
import sys
from dataclasses import dataclass
from pathlib import Path

from rdflib import URIRef

from .proposers import IMPLEMENTATION, Proposer


@dataclass(frozen=True)
class CodeRef:
    proposer: URIRef
    name: str        # the proposer's label
    file: Path
    attr: str
    sha256: str      # "" when the file is missing

    @property
    def spec(self) -> str:
        return f"{self.file.name}#{self.attr}"


def code_ref(pr: Proposer) -> CodeRef | None:
    if pr.implementation is None or pr.folder is None:
        return None
    fname, attr = IMPLEMENTATION.match(pr.implementation).groups()
    f = (Path(pr.folder) / fname).resolve()
    sha = hashlib.sha256(f.read_bytes()).hexdigest() if f.is_file() else ""
    return CodeRef(pr.iri, pr.name, f, attr, sha)


_loaded: dict = {}  # (file, sha256) -> module


def load(ref: CodeRef):
    """The implementation: a class is instantiated, anything else is used as it is."""
    if not ref.sha256:
        raise FileNotFoundError(f"{ref.file} doesn't exist")
    key = (str(ref.file), ref.sha256)
    module = _loaded.get(key)
    if module is None:
        name = "lr_proposer_" + ref.sha256[:16]
        spec = importlib.util.spec_from_file_location(name, ref.file)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        try:
            spec.loader.exec_module(module)
        except BaseException:
            sys.modules.pop(name, None)
            raise
        _loaded[key] = module
    obj = getattr(module, ref.attr, None)
    if obj is None:
        raise AttributeError(f"{ref.file.name} has no {ref.attr}")
    return obj() if isinstance(obj, type) else obj
