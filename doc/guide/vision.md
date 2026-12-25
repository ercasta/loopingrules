# Vision: a "semantic spreadsheet"

LoopingRules is a **semantic spreadsheet**. Instead of arbitrary rows and columns, you work with a
list of RDF triples (SPO), and you perform operations on them either manually, automatically, or
mixed.

*This is the original vision. What is actually built today is in [`system.md`](system.md).*

## Models

A model is made of:

- a set of SHACL shapes, describing what a **valid state** is;
- a set of **operations** — preconditions → effects, i.e. the triple delta.

## Controllers

From the triples in the sheet, the engine computes all the possible **applications** of the
operations. In manual mode the user picks one; on autopilot the engine uses **controllers** —
scoring rules over the possible applications. At each **tick** the active controllers score the
applications; the highest-scoring one wins and is executed. Several controllers can be active at
once. As a model grows, the selection is organized as **proposers** that generate candidates and a
**net of rescorers** that weighs them (D34–D36, D49).

## Environment interaction

LoopingRules interacts with the environment through **tools**:

1. the user or an operation writes a set of triples conforming to a tool-calling model;
2. the engine recognizes it and calls the tool;
3. the engine adds the tool's result as triples.

## Learning (a direction, not built)

Controllers can be authored or **learned from the user's choices**: what the user looks at (to find
the relevant elements) and what they choose (to define the scoring). This is being worked out, not
built — see [`../notes/agent_net.md`](../notes/agent_net.md) and D49–D52.
