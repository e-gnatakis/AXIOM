# Exact rational-function identity on a common rational domain

**Example.** The expressions (x²−1)/(x−1) and x+1 agree where both original denominators are nonzero. They do not have the same defined domain: the first is undefined at x=1. AXIOM checks only equality on their **common** domain and does not fill holes, cancel away domain constraints or assert equality over all reals.

`AXIOM-RATIONAL-FUNCTION-IDENTITY/0.1` accepts four explicit polynomial expressions p,q,r,s representing p/q and r/s, one to three distinct named formal variables, and the literal domain `common_rational_nonzero_denominators`. This is the set of rational assignments where original q and s are both nonzero. No arbitrary division inside an expression, transcendental functions, numerical tolerance or inferred assumptions.

## Exact decision

- Normalize each expression to a sparse exact polynomial over Q. If q or s is the zero polynomial the common domain is empty; deliberately return **INCONCLUSIVE** rather than a vacuous proof.
- Compute D=p·s−r·q and Q=q·s. The ring Q[X] has no zero divisors, so Q is nonzero. If D is zero, the fractions agree at every rational point of the common domain. Also produce a concrete defined point by specializing Q to a nonzero value.
- If D is nonzero, D·Q is nonzero. For each variable, a nonzero polynomial of degree d in that variable can have at most d distinct rational roots over the integral domain of the remaining polynomial variables. Select an integer in 0..d preserving nonzero, and repeat. This constructs a rational point with both denominators nonzero and D nonzero. Directly evaluate the four original ASTs using exact fractions and verify the two ratios differ. **REJECTED** is a genuine counterexample; **ACCEPTED** follows from exact coefficient equality, not the example point.
- If bounded resources prevent completion, return **INCONCLUSIVE** with no partial verdict or witness. Invalid syntax, unexpected domain or pin mismatch is a hard error.

## Bounds

Input and packaged schema at most 64 KiB each; combined four ASTs at most 126 nodes, depth at most 11 (the existing structural preflight reserves two synthetic add nodes and one depth level). The existing AST uses reduced rational literals with numerator magnitude/denominator at most 10⁹, 2–8 operands for add/mul, nonnegative powers 0–8. Per normalized operand degree at most 2; intermediate degree ≤8, ≤256 sparse terms, ≤65,536 arithmetic operations, ≤4096-bit reduced numerator/denominator and report at most 512 KiB. Direct witness evaluation shares the budget. A syntactically valid higher-degree operand may be inconclusive. The checker is not a hostile-input service, general theorem prover, real-domain equivalence checker, certificate verifier, scientific claim validator or authentication mechanism.

## Reproduce

Install with `python -m pip install -e .`. Keep source and schema pins independently. The command exits zero only when the independently expected status and optional report bytes match; it does not mean every status is a proof.

```sh
axiom-rational-function-identity examples/rational-function-identity/removable-pole.json \
  --input-sha256 b73c1aa7f14ef5ff89d88f88fe799317cc552d70efb26cba6422292f6d56ad4c \
  --schema-sha256 8fcac43800aa237b3d04b53ec2734b6e1cd4af77b1ec7ec0ca8e886355853799 \
  --expect-status ACCEPTED > removable-pole-report.json
```

Actual report: SHA-256 `0843ce03fd21d260b181f2418fa8281df5287f29700d6113a19ad51b27f76fe2`. For rechecking, include `--compare-report removable-pole-report.json --report-sha256 0843ce03fd21d260b181f2418fa8281df5287f29700d6113a19ad51b27f76fe2`. The output binds source and schema digests, exact coefficient maps, common-domain witness and scope. No claim of canonical admission, producer authentication or scientific truth.
