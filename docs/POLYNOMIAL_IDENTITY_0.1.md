# Exact symbolic polynomial identity 0.1

The finite polynomial checker verifies an explicit finite grid. This
separate formal checker proves equality of two polynomial expressions over
the rational polynomial ring Q[X1,...,Xn] by symbolic normalization.

Typed expressions: reduced rational constants, declared variables, addition,
multiplication and nonnegative integer powers 0–8. Formal exponent zero
means multiplicative identity, including 0^0 in this expression language.
All nodes are validated, including power-zero bases. No division by an
expression, roots, transcendental functions, inequalities, assumptions,
floating point or arbitrary code. Formal substitution is over rationals,
not a scientific claim or general proof assistant.

Each polynomial is expanded into a sparse map from complete exponent vectors
to exact Fraction coefficients. Addition combines like vectors, multiplication
adds exponent vectors and multiplies coefficients, and powers repeat
multiplication. Induction on the expression tree proves the sparse
representation equals the original polynomial. Distinct formal monomials
are linearly independent; a zero difference coefficient map establishes
the identity for every rational substitution. A nonzero difference is not
a formal identity. To provide a concrete witness, specialize each variable
in order: for degree d in that variable a nonzero polynomial cannot have
d+1 distinct roots over the integral domain of remaining polynomials.
Try integers 0,...,d, keeping the first nonzero remaining polynomial,
then continue to the next variable. The final nonzero constant gives a
witness; independently evaluate each original AST at that assignment
using exact arithmetic and require unequal values.

Bounds: 1–4 declared variables, 64 KiB input, ≤128 expression nodes total,
depth ≤12, 2–8 operands per add/mul, reduced numerator/denominator literals
bounded by 10^9, intermediate degree ≤8, ≤256 nonzero monomials, ≤65,536
exact arithmetic operations, ≤4096-bit normalized numerator/denominator,
512 KiB result. Check bounds before inserting additional terms or
performing excessive operations. Invalid syntax/pins fail exit 2. A
well-formed expression exceeding an intermediate computational limit
returns INCONCLUSIVE with explicit limit and no partial coefficients or
counterexample. An identity may exceed the implementation's limits even
if it has a simple final form. No conclusion in that case.

## Actual examples

After installing AXIOM, from repository root:

```sh
S=90570c13b8f23206efb35671e95f3d021575b8513a6598793356777fa5a3beb2
axiom-polynomial-identity examples/polynomial-identity/distributive.json --input-sha256 fd6b3d13461d6e30e7561f9ea56188b03f65f4661fba6bd515c1a52286292fc8 --schema-sha256 "$S" --expect-status ACCEPTED
axiom-polynomial-identity examples/polynomial-identity/binomial.json --input-sha256 1752f7cd12cc51b34e95da6b140a16536f948d89eb298770eac7acd762b10eb0 --schema-sha256 "$S" --expect-status ACCEPTED
axiom-polynomial-identity examples/polynomial-identity/off-by-one.json --input-sha256 b1e9006e8de73b19c956c31ac624317e97b113bc1ca3b4bd9f5e1c7b7d4d9e61 --schema-sha256 "$S" --expect-status REJECTED
axiom-polynomial-identity examples/polynomial-identity/resource.json --input-sha256 4527e2da1e49f7347ae2e322a968f71bf63d2b01a6584c19a63658cdcb9f78b8 --schema-sha256 "$S" --expect-status INCONCLUSIVE
```

Actual distributive and cubic binomial expansion: empty difference
coefficient maps, ACCEPTED. Altered x²y coefficient from 3 to 4:
difference -x²y, REJECTED with x=y=1, actual AST values 8 and 9.
Degree-nine product: INCONCLUSIVE (degree_limit), no false conclusion.

Exact expected report SHA-256 values in command order:
- fb420fd7bb8be05f5933faae356ad62acf64efbfb3764cad7a012794b847dead
- 6a09e26f02a0794d384f0e3b3d5133b950d7b6e0115edee26f9d487fb57bea79
- 761e40ba37697777572589471b3f5be126a646aebda8c0eb70a8965ebe150864
- 6c0b21b5b400e9d69b36d91c323fb30c0a2164607a0ccab00f2c107b5a635515

Independent saved-report verification requires both --compare-report and
--report-sha256, recomputes identity and compares exact bytes.
Exit 0 means actual scoped outcome equals independently expected status
(including expected negative or resource limit), not a universal proof
engine. No canonical claim admission or authentication.
