# Markers, operations, and cause - effect maps

> *Folded into [`policy_engine.md`](policy_engine.md) §1.13–1.14 (P11–P12, Open 15–16); kept as the seed.
> First slices built: [`bench_effects_coding.py`](../../engine/benchmarks/bench_effects_coding.py) (the
> algebra), [`bench_effects_accrual.py`](../../engine/benchmarks/bench_effects_accrual.py) (the real
> substrate, through the engine), and [`bench_effects_scope.py`](../../engine/benchmarks/bench_effects_scope.py)
> (the effect as the scope).*

Markers need not be arbitrary things. They could just be used to "gradually" build operation applications, by identifying and resolving, over the course of multiple ticks, the possible operations, their params, etc. This could in turn require performing other operations (to e.g. resolve a param) effectively creating a stack of unbuilt operations; and this stack is "reified" in the sheet, so the engine could then apply it, much like it applies tool calling. 

To work on the software MVP, we could create a map of "effects" and their causing statements, and their interaction, supported by flow analysis ("what's the resulting effect of a sequence of statements, like "computing an accrual" - by tapping on a library of effects -> higher level name of the effect). Also this should be done in a way that supports distributional feature composition, like:

1) sort
2) reverse
=> "reverse sort"

1) sort
2) reverse
3) randomize
=> "randomized"

1) sort
2) randomized
3) reverse
=> "randomized"

because they all affect "ordering", thus they interact. This map should be authored, not learned.
This would actually allow to require no "intelligence" (e.g. agency i.e. opinability) at all to "solve" program analysis and synthesis, No program analysis tool does that, because they "lose" high level semantics by lowering effects to data manipulation.

And this giant "map" (which is data, not policy!) could be useful not only for coding; it is actually the same thing you need to make plans. A program is in fact a "plan", also with "contingency plans" (if... else) so if you can manipulate that, you can build plans, formulate hypotheses, etc. 
