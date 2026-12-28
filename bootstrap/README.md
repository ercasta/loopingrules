# Our bootstrap circles

The seed of **our** circles: a small base of **themes** derived once from an external source. A
**bridge, not a dependency** — nothing here runs at run time, and the source is not required to use it.

## What it is

`circles.ttl` — the base, picked by hand (**29 nodes**):

- **Computing** — 3 strands, 6 sub-strands
- **Design and technology** — just two *doing* strands: *Approaches to design decisions, problem framing
  and impact*; *Evaluative and critiquing processes*
- **Mathematics** — 3 strands, 12 sub-strands

Each node is a `boot:Node`:

```
boot:kind          "concept" | "procedure"   (a descriptor that names an action is a *procedure*)
boot:level         the circle — depth in the taxonomy (0 = a discipline)
boot:parent        the broader node (the inner circle)
boot:subject       the holding subject
skos:prefLabel     the source's own words (attributed, OGL)
```

## This is the base — domain packs extend it

We keep only a few innermost circles as a **reference**. As a domain needs more, we **author** it: a
domain pack that hangs its own outer nodes on these circles. Bootstrap the inner, author the outer
(`waists.md` §16). The full curriculum is **not** imported — that would be the CYC trap.

## Where it comes from, and the licence

Derived from the **National Curriculum in England (draft 2028)**, Department for Education, published as
machine-readable RDF by Oak National Academy
([`oaknational/national-curriculum-dataset`](https://github.com/oaknational/national-curriculum-dataset)).

> Contains public sector information licensed under the **Open Government Licence v3.0**.

Data © Crown copyright. Not affiliated with, or endorsed by, the Department for Education or Oak
National Academy. OGL permits copy, adaptation and commercial use **with this attribution** and no
endorsement; OGL is compatible with CC BY 4.0.

## Regenerating

One-time, offline (needs the release file, not a package):

```
curl -L -O https://github.com/oaknational/national-curriculum-dataset/releases/latest/download/national-curriculum-2028.ttl
python bootstrap/make.py national-curriculum-2028.ttl bootstrap/circles.ttl \
    --kinds discipline,strand,substrand \
    --keep "Computing;Mathematics;Approaches to design decisions, problem framing and impact;Evaluative and critiquing processes"
```

`--keep` takes `;`-separated labels and keeps each with its ancestors and descendants (an intact
subtree). With no `--keep`, every node of the chosen `--kinds` is emitted (the full taxonomy — large).
