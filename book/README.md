# The LoopingRules book

An **explanation** of how the machine works and **why it is shaped the way it is** — the forces it
tames — plus a **review instrument**: what is hardcoded, what actually works, what scales, and what
cannot yet. Built with [MkDocs Material](https://squidfunk.github.io/mkdocs-material/) and published
to GitHub Pages, so it reads on a phone.

**Live site:** https://ercasta.github.io/loopingrules/

## The house rule

> Every number in the book is a **real run**, pasted verbatim. A claim with no run behind it is an
> opinion, and it is **marked** as one.

This is what keeps it maintainable: the evidence is executable, so it cannot silently rot.

## Structure

```
book/
  mkdocs.yml      # site config + nav
  requirements.txt
  generate.py     # writes docs/state-of-the-machine.md (the generated audit)
  docs/
    index.md                      # landing (grid cards)
    forces.md                     # the matrix — the spreadsheet TOC
    pilot-binding-combinatorics.md# F3, the template applied end to end
    state-of-the-machine.md       # GENERATED — do not edit by hand
```

## Preview locally

From the repo root:

```bash
python -m pip install -r book/requirements.txt   # mkdocs-material

# regenerate the audit half (needs the engine's venv: rdflib)
python book/generate.py

# serve with live reload, then open http://127.0.0.1:8000/
cd book && mkdocs serve
```

To check it as the CI will (broken links fail the build):

```bash
cd book && mkdocs build --strict
```

## Publishing

`.github/workflows/book.yml` builds the site and deploys it to GitHub Pages on every push to `main`
that touches `book/`. **One-time setup:** in the GitHub repo, **Settings → Pages → Build and
deployment → Source** = **GitHub Actions**.

## The unit: a force, not a feature

A chapter is one **force the design tames**, with the same stops:

> **force → why the obvious fix fails → what we do → read the code → audit → references**

| stop | source (single) |
|---|---|
| the force | the ceiling ([`patterns.md`](../doc/notes/patterns.md) §6) |
| why the obvious fix fails | the **antipattern** ([`patterns.md`](../doc/notes/patterns.md) §2) |
| what we do | the **pattern** + the **decision** (ADR `Dn`) |
| read the code | `file:function` stops |
| audit | hardcoded / working / scales / cannot — each anchored |
| references | the lineage |

## The three layers

| layer | source of truth | in the book |
|---|---|---|
| **the machine** | [`README.md`](../README.md), [`guide/system.md`](../doc/guide/system.md) | taught, with real runs |
| **the ideas** | [`patterns.md`](../doc/notes/patterns.md), [`adr/`](../doc/adr/README.md), [`notes/`](../doc/notes/) | explained *why*, linked |
| **the frontier** | [`handoff.md`](../doc/handoff.md), [`notes/`](../doc/notes/) | an honest "where the line is" — **living** |

**Rule:** the book **synthesises and links**; the ADRs and notes stay canonical.

## Maintenance mechanics

1. **Single-source the atoms** — a pattern/decision is edited once, in place.
2. **Generate what aggregates** — `generate.py` writes the audit page.
3. **Anchor or mark** — every *why* claim carries a rationale link **and** a measurement, or is marked
   a hypothesis.
4. **Strict links** — `mkdocs build --strict` fails on a broken link.
5. **Snapshot per release**, dated, so staleness is bounded.

## How to grow it

Pick a row from [`docs/forces.md`](docs/forces.md) and write its chapter with the template; keep the
audit anchored; paste real runs. Start with **F1–F3** (what the machine *is*).
