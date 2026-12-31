"""Algorithm code: a Python function declared as data (design D59).

An **algorithm judge** names a function beside the `.ttl` that declares it:

    ex:reach a lr:Judge ;
      lr:algorithm "graph.py#reachable" ;   # file#name, in the folder of the .ttl
      lr:reads  [ lr:predicate ex:link ] ;  # the slice it may see
      lr:derives ex:reachable .             # the predicates it writes (ordering, staleness)

The engine hands the function its declared read slice -- a set of three-part facts -- and takes
back a set of facts; it never parses a string and never runs a query for it. The file is the
author's own: exports carry no `.py`, so code arrives only by a copy or a clone, and it runs only
once the user approves it (hash-pinned, per project -- see `trust.TrustStore`).

This is **not a sandbox**: it isolates the *effect* (the output is a set of facts the engine
accepts), not the *compute*. A declarative, shareable substrate is the later direction
([`algorithm_tools.md`](../../../doc/notes/algorithm_tools.md) §9).
"""

from __future__ import annotations

import hashlib
import importlib.util
import sys
from pathlib import Path

_CACHE: dict = {}


def parse(spec: str) -> tuple[str, str]:
    """`"file.py#name"` -> `("file.py", "name")`."""
    if "#" not in spec:
        raise ValueError(f"an algorithm names a function as file.py#name, not {spec!r}")
    file, name = spec.split("#", 1)
    if not file or not name:
        raise ValueError(f"an algorithm names a function as file.py#name, not {spec!r}")
    return file, name


def digest(path: Path) -> str:
    """The SHA-256 of the file's bytes (the pin the approval is stored against)."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path, name: str) -> object:
    """The object `name` in the Python file at `path` (a function, or any attribute).
    Imported once per (path, digest); a `name` may be dotted (`Class.method`)."""
    d = digest(path)
    key = (str(path), d, name)
    if key in _CACHE:
        return _CACHE[key]
    modname = f"lr_algo_{d[:16]}"
    if modname not in sys.modules:
        spec = importlib.util.spec_from_file_location(modname, path)
        if spec is None or spec.loader is None:
            raise ImportError(f"can't load {path}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[modname] = module
        spec.loader.exec_module(module)
    obj: object = sys.modules[modname]
    for part in name.split("."):
        obj = getattr(obj, part)
    _CACHE[key] = obj
    return obj
