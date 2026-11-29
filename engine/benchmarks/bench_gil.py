"""Does a query run in parallel threads? (D35: parallel proposers)

    .venv/Scripts/python benchmarks/bench_gil.py [threads]   (default 4)

Runs the same SPARQL query N times serially, then in N threads, on pyoxigraph (Rust)
and on rdflib (pure Python). If the library releases the GIL while it queries, the
threaded run takes about 1/N of the serial time (on N free cores); if not, about the same.
"""

from __future__ import annotations

import sys
import sysconfig
import time
from concurrent.futures import ThreadPoolExecutor

import pyoxigraph as ox
import rdflib

EX = "https://example.org/"
QUERY = f"""SELECT (COUNT(*) AS ?n) WHERE {{
  ?a <{EX}p> ?x . ?b <{EX}p> ?x . FILTER (?a != ?b) }}"""


def ox_store(n: int) -> ox.Store:
    s = ox.Store()
    p = ox.NamedNode(EX + "p")
    s.bulk_extend(ox.Quad(ox.NamedNode(f"{EX}s{i}"), p, ox.Literal(str(i % (n // 20))))
                  for i in range(n))
    return s


def rdf_graph(n: int) -> rdflib.Graph:
    g = rdflib.Graph()
    p = rdflib.URIRef(EX + "p")
    for i in range(n):
        g.add((rdflib.URIRef(f"{EX}s{i}"), p, rdflib.Literal(str(i % (n // 20)))))
    return g


def measure(name: str, run, threads: int) -> None:
    run()  # warm up
    t = time.perf_counter()
    for _ in range(threads):
        run()
    serial = time.perf_counter() - t
    t = time.perf_counter()
    with ThreadPoolExecutor(threads) as pool:
        list(pool.map(lambda _: run(), range(threads)))
    parallel = time.perf_counter() - t
    print(f"  {name:12} serial {serial:6.2f} s   {threads} threads {parallel:6.2f} s   "
          f"speed-up x{serial / parallel:.1f}")


def main() -> None:
    threads = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    print(f"Python {sys.version.split()[0]}, free-threaded build: "
          f"{bool(sysconfig.get_config_var('Py_GIL_DISABLED'))}, {threads} threads")
    store = ox_store(200_000)
    measure("pyoxigraph", lambda: list(store.query(QUERY)), threads)
    g = rdf_graph(4_000)
    measure("rdflib", lambda: list(g.query(QUERY)), threads)


if __name__ == "__main__":
    main()
