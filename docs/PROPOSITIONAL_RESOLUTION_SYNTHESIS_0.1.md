# Synthesize bounded propositional proof or refutation evidence

The [independent resolution kernel](PROPOSITIONAL_RESOLUTION_0.1.md) checks explicit evidence that a CNF is unsatisfiable, or directly evaluates a satisfying total Boolean assignment that refutes that claim. This tool searches for evidence in a narrower supported fragment using exact deterministic Davis–Putnam elimination; every decisive result is released only after the actual independent kernel checks the generated evidence.

## What the search does

1. Read the independently pinned `AXIOM-CNF-UNSAT/0.1` assertion. Validate the entire source with the existing kernel's structural parser. A source empty clause gives a zero-step candidate contradiction; an empty CNF can be refuted by a total assignment. Ignore tautological clauses for search because they are true under every assignment, but preserve all original source clauses for final independent verification. Deduplicate identical clauses without changing the source assertion.
2. Eliminate each Boolean variable in declaration order. Retain clauses that omit the variable and form every exact oriented resolvent between positive-pivot and negative-pivot clauses. Tautological resolvents may be omitted as logically true. Each newly generated clause has an explicit unique step ID, earlier parent IDs, named complementary pivot and exact canonical literal list. If the empty clause is derived, emit the candidate resolution proof.
3. Otherwise retain each full pre-elimination clause stage. Reconstruct variables in reverse: if the other literals in a clause are all false, its eliminated pivot must be true or false as specified by that literal; choose false for an unconstrained variable. A conflict or missing assignment is an invariant failure, not a SAT result. This yields a complete candidate satisfying assignment, never just a partial assignment to surviving variables.
4. Materialize the exact `AXIOM-CNF-UNSAT-EVIDENCE/0.1` and invoke the separate [existing kernel](PROPOSITIONAL_RESOLUTION_0.1.md) with the pinned source/schema bytes. Only its independently verified ACCEPTED empty-clause proof or REJECTED total satisfying assignment is returned. The synthesis report includes the exact evidence and native verification report, and both canonical byte digests.

This is a bounded proof/witness search for the explicitly declared Boolean CNF fragment. It is not a general SAT/SMT solver completeness guarantee. It needs no external solver at runtime, does not execute user proof code, and does not infer a scientific result or authenticate the producer.

## Bounds

At most eight variables and 24 original clauses in the synthesis profile (the independent checker remains wider). At most 128 active distinct clauses, 512 cumulative parent pairs and 512 derived steps; before each stage check the full prospective pair count, even if an early pair might discover a contradiction. Check active-clause and proof-step limits before insertion. The bounded search charges at most 65,536 literal operations: initial clause scans, both pivot membership checks per active clause, conservative parent sizes plus maximum clause length before each set union, and reverse reconstruction scans. Each assertion/evidence/schema is ≤256 KiB; report ≤512 KiB.

Any unsupported dimensions, resource exhaustion or nondecisive independent verification returns INCONCLUSIVE with **no** generated evidence or partial proof. The actual `default-cap.json` fixture is satisfiable by an independently enumerated total assignment, but the bounded search correctly returns INCONCLUSIVE after 421 examined pairs (peak active 37) because the next complete stage would exceed the pair cap; a direct supplied satisfying assignment still works in the wider independent checker. This is why a nondecision is not a proof of UNSAT or SAT.

## Reproduce actual generated evidence

Install `python -m pip install -e .`, choose a fresh output directory and keep the independently reviewed source/schema pins.

```sh
work=$(mktemp -d)
axiom-resolution-synthesize examples/resolution-synthesis/distributed-contradiction.json \
  --input-sha256 f52be15b5ec73f890eb8d40043e54f85ba58f4341f2c1f95da66f2cf3153601e \
  --schema-sha256 a36dd9db0bea8d8074af9e722557abdd7af14579e64a5a8482bf332d08f70c36 \
  --evidence-schema-sha256 f471eaf9cb1149c14c9111dd47f0cc4d612b04a2ff6a824a58acfa5fe2515270 \
  --expect-status ACCEPTED --evidence-output "$work/evidence.json" > "$work/synthesis.json"
axiom-resolution examples/resolution-synthesis/distributed-contradiction.json \
  --input-sha256 f52be15b5ec73f890eb8d40043e54f85ba58f4341f2c1f95da66f2cf3153601e \
  --schema-sha256 a36dd9db0bea8d8074af9e722557abdd7af14579e64a5a8482bf332d08f70c36 \
  --evidence-schema-sha256 f471eaf9cb1149c14c9111dd47f0cc4d612b04a2ff6a824a58acfa5fe2515270 \
  --evidence "$work/evidence.json" \
  --evidence-sha256 b6d6b2291029e17777e80d32a0175fa6474425878c8030a9c8b78e709f60cac6 \
  --expect-status ACCEPTED
```

Actual synthesis report SHA-256 `afe23730d3ded5254b9303344ed2ef580b41c5665819b9f9e5db9c8afd72727f`; independent verifier report SHA `52e721e7fe6445a7b9da22783b81a0f56874a2d36a3c360a0777c19e6a81eb06`. Generated three exact resolution steps derive y, ¬y and finally the empty clause. For raw report replay add `--compare-report "$work/synthesis.json" --report-sha256 afe23730d3ded5254b9303344ed2ef580b41c5665819b9f9e5db9c8afd72727f` to the synthesis command, omitting the evidence output option if that file already exists.

For the satisfiable `positive-and-negative-reconstruction.json` fixture, synthesis reconstructs x=true, y=false, z=true; the independent verifier checks all three source clauses and genuinely refutes the UNSAT claim. Source SHA `d58dd25cf9f41b708a58b9347cf126dea992b69bd939db5804a9c4cf45596838`, evidence SHA `84608c29ed3b238748132b4160fe00df529674e38908dbbe8d56e24f3b48f482`, verifier report SHA `b4efdcff0166192fdbd4961e75645ed3bff9e51e0634fa567c9c726d6c3d459e`.

Exit 0 means the independently expected scoped status and optional exact raw report match. REJECTED is a genuine SAT refutation, not proof of UNSAT; INCONCLUSIVE is no proof. Exit 2 means malformed input, bad pin/status, output collision or replay mismatch. The optional caller-selected output path is atomically published only for decisive independently verified evidence, never overwriting an existing file or symlink leaf.
