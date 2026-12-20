# Z3 SMT Adapter 0.1

The optional Z3 adapter provides a deliberately narrow first solver integration.

## Install

```sh
python -m pip install -e '.[z3]'
```

## Use

```python
from axiom.backends.z3 import solve_smt2

result = solve_smt2(
    """
    (declare-const x Int)
    (assert (> x 4))
    """,
    timeout_ms=1000,
)
print(result)
```

## Input contract

Supply one assertion context with declarations, definitions, optional set-logic,
and assertions. A single argument-free check-sat is allowed at the end.
The adapter performs one solver check. It rejects check-sat-assuming, multiple
queries, state changes such as push/pop, solver options and output commands.
An unsupported command raises Z3AdapterError before solving. For example,
asserting x and checking under the temporary assumption (not x) is unsatisfiable
even though x alone is satisfiable. Discarding that assumption would change
the question.

## Result semantics

- `SAT`: the exact encoded constraints have at least one model. A model is included when it is within the output limit.
- `UNSAT`: the exact encoded constraints have no model.
- `UNKNOWN`: the solver did not settle the query; `reason_unknown` is retained.
- Invalid SMT-LIB, unavailable Z3, invalid limits, and oversized input raise `Z3AdapterError`.

No status is automatically mapped to AXIOM's `PROVED`, `DISPROVED`, or other claim outcomes. `UNSAT` is only a solver result about the submitted formula. It proves a claim only if a separate, reviewed encoding establishes that the formula is the relevant negation under the declared assumptions. `SAT` is a counterexample only under the corresponding reviewed encoding.

Each result records the exact input SHA-256, byte length, Z3 version, timeout, and status. SAT models are hashed; models longer than 65,536 characters are omitted and marked truncated.

## Resource and trust boundary

The adapter caps SMT-LIB input at 1,000,000 UTF-8 bytes and solver checking at 60 seconds. The solver timeout does not bound parsing or process startup. Z3 is native solver code and SMT-LIB is an untrusted computational input; the in-process adapter is not a security sandbox. For unknown or multi-tenant inputs, invoke it in an isolated worker with OS-level CPU, memory, and wall-clock limits.

The adapter does not execute submitted programs, establish source provenance, authenticate a submitter, or establish scientific truth.
