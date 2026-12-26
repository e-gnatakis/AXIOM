# Independent propositional resolution proof kernel

A SAT or SMT solver can report that a formula is unsatisfiable. This small, separate proof kernel checks explicit propositional resolution evidence without trusting a solver's verdict or executing supplied proof code.

## Typed assertion and evidence

`AXIOM-CNF-UNSAT/0.1` asserts that no total Boolean assignment satisfies the declared conjunction of clauses (CNF). Declare one to 32 distinct Boolean variable names, and zero to 64 uniquely identified source clauses. Literal +i is variable i in declaration order; −i is its negation. Each clause is a **strictly numerically sorted, unique** list of nonzero signed variable indices within the declared range. Tautologies (both signs of a variable) are legal. An empty clause is a false disjunction, but an empty CNF, with no clauses, is true and satisfiable.

Separately pinned `AXIOM-CNF-UNSAT-EVIDENCE/0.1` has exactly one evidence kind.

- **resolution_proof**: at most 512 explicitly identified steps, referring only to actual source clauses or previously checked derived steps. Each names a declared pivot variable. Orientation is explicit: left parent contains +pivot, right parent contains −pivot. The checker removes only those two complementary literals, takes the exact sorted union of all remaining literals and compares it to the supplied resolvent. Any other opposite sign already in a parent is retained; this correctly handles tautological parents. Because a satisfying assignment of both parents satisfies the resolvent, checked derivation of an empty clause proves the original CNF unsatisfiable. ACCEPTED requires that the explicitly referenced conclusion is an actual checked empty source or derived clause, and that **all** supplied steps checked; a valid empty source clause can be referenced with zero proof steps.
- **satisfying_assignment**: a complete exact Boolean map over the declared names. Directly evaluate every original clause. Only a total assignment satisfying every clause genuinely **REJECTS** the UNSAT claim; it is not a failed proof. An empty CNF is refutable with any complete assignment.

Wrong or forward (including self/cyclic) references, wrong complementary orientation, invented resolvents, nonempty/missing conclusion, non-satisfying assignment and absent evidence produce **INCONCLUSIVE**, not a proof or a refutation. Malformed schema, undeclared indices or pivot, noncanonical literals, duplicate/colliding identifiers, incomplete/non-Boolean assignment and wrong independently reviewed digests are hard errors. All supplied evidence structure is checked, including unused trailing steps. No partial proof is published after a failed step.

## Bounds

Assertion, schemas and evidence are each ≤256 KiB; report ≤512 KiB. At most 64 literals per clause and 512 resolution steps. A shared bound of 65,536 charged literal operations counts the sizes of both parents and declared resolvent per checked step (or the full source clause length per assignment check), before constructing the next set union. This is a conservative bounded work measure, not CPU timing. Exhaustion emits no proof or satisfying assignment. The tool verifies submitted evidence only; it does not search for it, decide general SAT, support arbitrary SMT/theorem languages, authenticate producers or establish scientific truth/canonical admission.

## Run a real proof and a real refutation

Install `python -m pip install -e .`. Keep independently reviewed source, evidence and both schema pins.

```sh
axiom-resolution examples/resolution/distributed-contradiction.json \
  --input-sha256 f52be15b5ec73f890eb8d40043e54f85ba58f4341f2c1f95da66f2cf3153601e \
  --schema-sha256 a36dd9db0bea8d8074af9e722557abdd7af14579e64a5a8482bf332d08f70c36 \
  --evidence examples/resolution/distributed-contradiction.evidence.json \
  --evidence-sha256 87bf3dabc4a84b15428457412814740a10c1c34744b9373b6b3313b52309f90a \
  --evidence-schema-sha256 f471eaf9cb1149c14c9111dd47f0cc4d612b04a2ff6a824a58acfa5fe2515270 \
  --expect-status ACCEPTED > proof-report.json
```

Actual report SHA-256 `b15ec2b065e0152f9d39fb94f5d445a4026dbf6c751da348e8b0976cc831e4d1`. The two pairs of clauses derive y and ¬y, then derive the empty clause in three checked resolution steps. Add `--compare-report proof-report.json --report-sha256 b15ec2b065e0152f9d39fb94f5d445a4026dbf6c751da348e8b0976cc831e4d1` to independently replay exact bytes.

```sh
axiom-resolution examples/resolution/satisfiable.json \
  --input-sha256 e54969d670b4fe4d67a83d31af988ea911c69e56bc8fc778f9de3038299ff901 \
  --schema-sha256 a36dd9db0bea8d8074af9e722557abdd7af14579e64a5a8482bf332d08f70c36 \
  --evidence examples/resolution/satisfiable.evidence.json \
  --evidence-sha256 43bf151e2cbac6f2283a3728193a5f0fe88f8199f1b1add2ce9c054fc40be440 \
  --evidence-schema-sha256 f471eaf9cb1149c14c9111dd47f0cc4d612b04a2ff6a824a58acfa5fe2515270 \
  --expect-status REJECTED
```

Actual report SHA `d3ccf161220ad245340e414904ef8afd9f3455a0b877c2d469c4640aca0bd1fe`; complete assignment x=false, y=true satisfies both clauses. A successful expected REJECTED or INCONCLUSIVE run is not proof of UNSAT. In all supported statuses exit 0 means the independently expected decision and optional raw report matched; malformed or mismatched inputs exit 2 without a success report.
