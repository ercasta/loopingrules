# accrual-check

Does the code compute what the business says it should? This example checks Python functions against a business definition, accrued interest (ACT/360), which ordinary tools (types, linters) can't do (`doc/code_manipulation.md`, step 3).

- `knowledge.ttl`: **the definition**, as read-only facts: `math:formula "principal * rate * days / 360"`, and its variables (`math:uses`), named by `rdfs:label`. `chk:codeName` says what the code calls a variable when the name differs (`annual_rate`).
- `code/loans.py`: **the code under check**, written for the example. `Loan.accrued_interest` has a deliberate bug: its helper `_daily_rate` divides by 365. `accrual_360` is correct.
- `sheet.ttl`: **what to check**: one `chk:Conformance` task per function.
- `model.ttl`: **the operations**. Tools do what operations are bad at, and operations do the structure:
  1. **load:** `pyast` prints the function as triples (D43). Its body is scoped to the task (`py:scope`).
  2. **resolve names:** a name points at the last assignment before it, at a parameter, or, in an inlined helper, at the call's argument. A call to a helper of the same module loads the helper for that call site, and the call points at the helper's return value.
  3. **map:** parameters and fields are linked to the definition's variables (`chk:maps`) by label or `chk:codeName`. An authored `chk:maps` wins.
  4. **write out:** bottom-up, each node gets its `math:text`, with mapped leaves written as the variable's label and the others as `code_<name>`.
  5. **compare:** `sympy_eq` says whether the code's formula equals the definition's, and gives the ratio when they differ by a constant.
  6. **report:** an `lr:Finding` when they differ (so `lr check` fails), an `lr:Say` when they conform, and "can't check yet" for code the check doesn't handle (`if`, loops, calls outside the module). Nothing is guessed.
  7. **clean up:** the task's AST is deleted. The result, the mappings and the code entities stay.

Run it from the repository root (it needs sympy: `pip install -e "engine[code]"`):

```bash
lr check examples/accrual-check --trust-declared
```

```
lr check examples/accrual-check: ✗ failed (42 ticks)
  finding Loan.accrued_interest does not compute accrued interest (ACT/360): it computes
          ((principal * (rate / 365)) * days), the definition is principal * rate * days / 360
          (the code gives 72/73 of it)
  note accrual_360 computes accrued interest (ACT/360).
```

To check another function, add a task to the sheet (and a `py:Module` with its `py:file`, if it's in another module).

**Cost** (measured on this example): the sheet peaks at 291 triples while the ASTs are loaded and ends at 125; about 9 ms per tick for the engine. The five tool runs take most of the time, about 0.9 s each, which is mostly Python starting.
