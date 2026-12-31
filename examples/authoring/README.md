# authoring — the registry of section kinds

The shared meta-pack behind **authoring a pack from prose** (doc/notes/[pack_authoring.md](../../doc/notes/pack_authoring.md)).
An author writes a markdown document with a small, predefined set of **sections**; `registry.ttl` is the
closed list of headings, and each declares:

- **`au:kind`** — the element kind the section compiles to (`au:Vocabulary`, `au:Fact`, …);
- **`au:target`** — the layer it lands in (`au:Pack` or `au:Sheet`);
- **`au:verifier`** — how it is checked (`au:ShapesAndLints` or `au:Shapes`);
- **`au:alias`** — the headings that resolve to it.

The registry is **data**, shared by every domain, and kept **outside the query graphs** — no runtime
rule reads it, so loading it changes no run. A *domain-specific* section lives with the domain pack
that owns the class, and is promoted here only on a second consumer (*extract, don't invent*).

The driver is `engine/loopingrules/authordoc.py`; the probe is
`engine/benchmarks/bench_authoring_pack.py`.
