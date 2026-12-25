# rubik-solver

A pack for [`examples/rubik`](../rubik): a solver as an **external proposer** (design D35 in [`decisions.md`](../../doc/adr/decisions.md)). It's how the cube gets solved. Until D36 a solver written in SPARQL, following the planning pack (D31), did the same job, 6x slower.

| File | What |
|---|---|
| `solver.ttl` | The proposer's declaration (`rs:solver`: its trigger, temperature and weight), and the operations: `rs:start`, `rs:move`, `rs:done`. |
| `proposer.py` | The proposer's code, declared by `lr:implementation`. It runs only once you approve it for your project (D37). |
| `package.ttl` | The manifest. |

## How it works
1. **A command starts a job.** `[] a rs:Solve` on `lr:in` makes `rs:start` add `rs:job a rs:Solving`.
2. **The engine consults the solver.** While `rs:job a rs:Solving` holds, its state trigger fires on every tick.
3. **The solver proposes.** Without SPARQL, it reads the 54 `rk:colour` triples straight from the store. It plans the whole solve once with the beginner method (`examples/rubik/method.py`, followed by `simulate.py`), then proposes one `rs:move` per tick. When the cube is solved, it proposes `rs:done`.
4. **The engine checks every proposal** like any application: `lr:where` with the bindings, the guards, the effects and the shapes. `rs:done`'s guard checks that the cube really is solved.
5. **Only the solver proposes `rs:move` and `rs:done`.** The built-in matching skips them.

## Run it
Packs installed from a `.lr.zip` never carry code, so copy the whole folder, `proposer.py` included, into the project's `layers/`:

```bash
cp -r examples/rubik my-cube && cp -r examples/rubik-solver my-cube/layers/
lr serve my-cube        # Proposers panel: Allow the solver's code (once per project; asked again if the file changes)
```

Post `[] a rk:Scramble ; rk:moves ( mv:R mv:U2 mv:Fi ) .`, run, then post `[] a rs:Solve .`. From the command line, `lr run my-cube` asks for the approval at start, and `lr check my-cube --trust-code` runs it without storing one.

The code finds `simulate.py` and `method.py` in the project folder (or in `examples/rubik` next to this folder). It's given only what `solver.ttl` declares it reads: the colours and the faces' home colours (design D37). A Python caller can register it directly instead, with no approval:

```python
import sys; sys.path.insert(0, "examples/rubik-solver")
from proposer import IRI, Solver
eng = Engine(Project.load("my-cube"), proposers={IRI: Solver()})
```

`engine/benchmarks/bench_rubik_solve.py` times solves with it. Until the code is approved, `lr check` says it's incomplete, and warns that nothing proposes `rs:move` and `rs:done`.
