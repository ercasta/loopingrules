# rubik-solver

A pack for [`examples/rubik`](../rubik): a solver as an **external proposer** (design D35 in [`doc/design.md`](../../doc/design.md)). It's how the cube gets solved. Until D36 a solver written in SPARQL, following the planning pack (D31), did the same job, 6x slower.

| File | What |
|---|---|
| `solver.ttl` | The proposer's declaration (`rs:solver`: its trigger, temperature and weight), and the operations: `rs:start`, `rs:move`, `rs:done`. |
| `proposer.py` | The proposer's code. The model never loads it: whoever runs the engine registers it (D9). |
| `package.ttl` | The manifest. |

## How it works
1. **A command starts a job.** `[] a rs:Solve` on `lr:in` makes `rs:start` add `rs:job a rs:Solving`.
2. **The engine consults the solver.** While `rs:job a rs:Solving` holds, its state trigger fires on every tick.
3. **The solver proposes.** Without SPARQL, it reads the 54 `rk:colour` triples straight from the store. It plans the whole solve once with the beginner method (`examples/rubik/method.py`, followed by `simulate.py`), then proposes one `rs:move` per tick. When the cube is solved, it proposes `rs:done`.
4. **The engine checks every proposal** like any application: `lr:where` with the bindings, the guards, the effects and the shapes. `rs:done`'s guard checks that the cube really is solved.
5. **Only the solver proposes `rs:move` and `rs:done`.** The built-in matching skips them.

## Run it
```python
import sys; sys.path.insert(0, "examples/rubik-solver")
from proposer import IRI, Solver
eng = Engine(Project.load("path/to/rubik with this pack in layers/"), proposers={IRI: Solver()})
eng.post("[] a rk:Scramble ; rk:moves ( mv:R mv:U2 mv:Fi ) ."); eng.run()
eng.post("[] a rs:Solve ."); eng.run()
```

`engine/benchmarks/bench_rubik_solve.py` times solves with it. Without the code registered, `lr check` warns that nothing proposes `rs:move` and `rs:done`.
