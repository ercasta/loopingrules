# The choice's home: engineer it, or tune it?

> **Probe built and green** — [`engine/benchmarks/bench_conflict.py`](../../engine/benchmarks/bench_conflict.py)
> (`--check`). **Discussion, not a decision.** Written 2026-12-31, out of the conversation about
> "assemble and configure machines": in most machines most action proposers are **silent**, because they
> do not hold the token that would make them move — so the question is not how to *tune* the ones that
> compete, but how to *engineer* the machine so that few of them ever compete at all. Read it with
> [`assembly.md`](assembly.md) §5 and §7 (a machine is a Petri net; the substrate is uniform and open),
> [`domino.md`](domino.md) (action proposers, the override bucket, "a gate is a match that must fire"),
> [`policy_engine.md`](policy_engine.md) §1.19 (a judge never competes — only a move does),
> [`interpretations.md`](interpretations.md) §5 (the search runs on **commuting** readings), and
> [`judges.md`](judges.md) (a judge is a view: it reports, it never decides).

## 1. The claim

A machine's run decides far less than its shape suggests. At each tick one of two things happens:

- the enabling structure already settles it — one proposer holds the token, or a **bucket**, a **gate**,
  or a **tie that cannot matter** keeps the rest silent; or
- two proposers are genuinely both able to move and their scores must be compared — a **preference**.

The claim is that the first is the rule and the second is the exception, and that the exception should
be kept small **on purpose**. Where the requirement already determines the choice, state it in the
structure (a gate, a token) at **assembly** time; leave a score to run only where the requirement does
not determine the choice. In one line: **prefer engineering to tuning, because the choice is more
controllable before the run than during it.**

## 2. What a "collision" is, exactly

The Petri-net reading ([`assembly.md`](assembly.md) §5) makes the words precise. A **place** is a
predicate, a **token** is a triple, a **transition** is a rule or a move, and a transition is
**enabled** when its input places hold the right tokens. Then:

- a proposer is **silent** when it is not enabled — it lacks the token. This is already the engine's
  behaviour: a proposer is only asked about the judges it names (`lr:listensTo`), a judge that finds
  nothing wakes nobody, and a judge whose read set was not touched is never computed.
- a **collision** (a conflict in the Petri-net sense) is two enabled transitions that **share a token**:
  firing one consumes it and the other goes dark.

There is a subtlety worth writing down, because it changes how a collision is measured. A move here
does **not** consume its token directly — the turn is *derived* ([`assembly.md`](assembly.md) §5,
[`bench_machine_flow.py`](../../engine/benchmarks/bench_machine_flow.py) Part 6). So a collision is not
"two moves whose edits do not commute"; *placing at cell X* and *placing at cell Y* commute. It is
**"after you fire, is the other still enabled?"** — firing one changes the facts the judges read, the
derived turn flips, and the other goes dark. That is the measure the probe uses.

## 3. What the probe measured

On the **real tic-tac-toe machine** (the m,n,k packs — `turn`, `grid`, `game`, `requests`), on two
crafted single-game positions so every fact is deterministic, every tick of the run is put in one of
four kinds:

| kind | what it is | is it a choice? |
|---|---|---|
| **single** | one applicable action | no — structure decides |
| **rank** | one proposer ranking its **own** candidates | a preference, but *internal* to one heuristic |
| **compete-tied** | two proposers, **equal** scores | no — the order cannot matter (concurrency) |
| **compete-scored** | two proposers, **different** scores | **yes** — a real preference, computed at run time |

The result on the `PREF` position (Alice one move from being blocked; the tick where block and develop
both apply):

```
ticks 9   single 3   rank 1   compete-tied 4   compete-scored 1
decided without comparing proposers: 8/9
a real preference had to be computed: 1/9
```

So the run is *almost entirely* decided before it starts. The four `compete-tied` ticks are the two
**requests** (who-is-winning / how-many-turns) answered before any move: their scores tie at 0.5, and
the probe checks that the tied proposers **write disjoint triples** — the order among them cannot change
the result. An equal score there is not a missing preference; it is a choice that does not matter. The
one real preference (tick 6) is **block** (0.5) against **develop** (0.31): a cautious mover against a
central cell, decided by a score.

## 4. The two widths are not the same thing

A caution for the intuition "silence = a smaller search". The probe separates two widths, and they move
independently:

- **the competition** — how many *proposers* are enabled: at most 3 in the run, and never more than 2
  in one bucket;
- **the branching** — how many *candidates* (concrete moves) one proposer emits: up to 6 here (`develop`
  enumerating its cells), and larger on a full board.

Engineering proposers silent shrinks the first. It does **not** shrink the second: a wide tick is usually
*one* proposer enumerating its own candidates, and only a gate on the **cells** (a hard consideration)
would narrow that. Both are assembly-time moves, but they are different knobs.

## 5. The engineering move, measured

The `WIN` position (Alice can complete a line this move) has `winNow` in the **override** bucket, with
`block` and `develop` in the normal bucket. The bucket already silences the competition: the highest
bucket with an applicable action wins, so `winNow` cannot be outbid. The probe then states that same
priority **structurally** — one data edit, a `FILTER` on `block` and `develop`:

```sparql
FILTER NOT EXISTS { ?g gm:winningCell ?wc }
```

so while the mover can win, only `winNow` is *enabled* — blocking and developing are not even in the
competition. The probe checks:

```
decision sequence identical   True   (same run)
first tick: proposers for that game   before 3   after 1
real preferences in the WIN run   0
```

The run is **byte-identical**, and the competition on that tick is gone. That is the whole move: a
**priority made into a veto** — `domino.md`'s "a bucket is a priority, not a veto", turned around on
purpose. The gate is not a new mechanism; it is a match that must fire, which is what a gate already
was.

## 6. The honest limit: do not engineer a guess

The same edit must **not** touch a real preference. The probe re-runs `PREF` with the gate on, and the
block-vs-develop tick survives unchanged. It is a genuine preference — a cautious mover against a
central cell — and engineering it away would bake a *guess* into structure, the confident-wrong the
project refuses ([`assembly.md`](assembly.md) §11, [`matching.md`](matching.md) §4). A real preference
stays a score, or moves to **configuration** (a value set before the run — `gm:caution`, `gm:likes`,
`gd:degree` in the m,n,k machine are exactly that). What it never becomes is a hard-coded branch.

## 7. Where a choice can live

So a choice has four homes, and the guidance is to prefer the earliest one the requirement allows:

| home | who decides | when | what it costs |
|---|---|---|---|
| **assemble** | a gate, a token, the structure | before the run | the extra vocabulary (a phase or a coordinate) |
| **configure** | a value set per instance | before the run | a named parameter to set or override |
| **score** | a weight compared with another's | **during** the run | tuning, and the tuning it invites forever |
| **ask** | a person, when nothing determines it | at the boundary | an interruption — the honest fallback, never a guess |

The probe's number is the **tuning surface**: how many ticks fell in the `score` row. Here, one in nine.
The design goal is to keep that row small and **named**, and to push down to `assemble` and `configure`
whenever the requirement already makes the decision — which is what the m,n,k machine does at every
level: the turn alternation, the board, the win and the draw are never decisions; only *which move* is,
and only in the one genuine contest.

And the homes are **relative to a level**. "Assembly time" is some parent machine's run
([`assembly.md`](assembly.md) §4, §8): a submachine is configured while the machine above it runs. So
there is no bottom level of pure run-time preference — only, at the top, a person or an **ask**.

## 8. Why prefer engineering (and where it stops)

Three reasons the earlier home is better:

- **Controllable.** A gate, a token and a configuration value are **inspectable before the run** and
  checkable by the two verifiers (form and meaning). A score is a number whose effect you see only after
  many runs.
- **Shareable and cached.** Structure is part of the pack — written once, reused by every run, versioned
  and diffed. A tuned score is a property of a run's fit.
- **Explained.** "This proposer was not enabled" is a reason you can point at; "this score was 0.31 and
  that one 0.30" is a reason you can only report.

It stops where the requirement under-determines the choice. Engineering a preference you do not know is
a bridge where a lift was needed. So the rule is not "never tune"; it is **state the choice as early as
the requirement allows, and no earlier** — and where it cannot be stated or configured, ask.

## 9. Open

1. **The meter as a lint.** The classification (single / rank / tied / scored) is a per-tick read; make
   it a load-time or run-time **report** over a model — *the tuning surface is X ticks in Y* — the
   sibling of the read-set lint (D57) and the "the net is bounded" lint
   ([`assembly.md`](assembly.md) Open 6). The prompt's requirement is the thing that should drive it
   down.
2. **`tied` is a smell to read, not to fix.** A tie whose proposers commute is harmless (the requests
   here); a tie whose proposers **conflict** is a latent collision — a decision the model forgot to
   state. The probe tells the two apart by disjoint deltas; a lint could say *"these two tie and their
   moves conflict: state the order, or prove they commute."*
3. **The gate's vocabulary.** Here the gate was a raw `FILTER`. The named form — a coordinate the pack
   maintains and a proposer matches — is the [`assembly.md`](assembly.md) §8 composition-as-data, and
   is what would let the choice be turned off and re-tuned by a user ([`judges.md`](judges.md) §3).
4. **The benchmark is one position.** `bench_conflict.py` is deterministic and non-vacuous, but it is two
   crafted positions, not a corpus. The next measurement is the meter over the shipping packs and over
   [`waists.md`](waists.md) §14's corpus, to see whether the tuning surface really is small across
   machines — the falsifier being that it is not, and the choice is structural after all.

## 10. Falsifiers (in the probe)

The probe fails (and the note is wrong) if: a real preference is **not** rare (`compete-scored` spread
over the run); the gate **changes** the decision sequence (the choice was real, not a priority); the gate
**removes** the block-vs-develop preference (it over-reached, engineering a guess); or the measurement
**disagrees** with the tick's own decision (it is not measuring the tick).
