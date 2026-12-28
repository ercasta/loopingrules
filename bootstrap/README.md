# Our bootstrap

The seed of **our** circles, derived **once** from an external source. This is a **bridge, not a
dependency**: nothing here runs at run time, and the source is not required to use the pack.

## What it is

`pack.ttl` — our vocabulary (RDF), holding the circles and their members:

```
boot:Node
    boot:kind          "concept" | "procedure"   (a descriptor that names an action is a *procedure*)
    boot:level         the circle — depth in the taxonomy (0 = a discipline)
    boot:parent        the broader node (the inner circle)
    boot:subject       the holding subject
    skos:prefLabel     the source's own words (attributed, OGL)
```

Counts: **3 843 nodes** (2 985 concepts, 858 procedures), 26 875 triples.

It is a *proposer* (waists.md §16), not the truth: keep only what earns its place (rent, transfer, no
low fork). The full curriculum is large — importing it wholesale is close to the CYC trap; the honest
bootstrap is the part we can justify.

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
python bootstrap/make.py national-curriculum-2028.ttl bootstrap/pack.ttl
```

`make.py` maps the curriculum's SKOS taxonomy (discipline → strand → sub-strand → content descriptor →
sub-content descriptor) onto our nodes. A descriptor that names an action is a **procedure**; the rest
are **concepts** — the point being that the circles hold **doings** as well as **things**.
