# Portable formal polynomial evidence 0.1

The symbolic identity checker normalizes polynomials using separate
rational Fraction coefficients. The certificate verifier independently
reconstructs the same formal polynomials by an integer common-denominator
representation: one sparse map of integer monomial numerators and one
positive denominator. Addition scales to a common denominator;
multiplication performs integer convolution and multiplies denominators;
global gcd reduction normalizes each intermediate. This verifier never
calls the producer's Fraction normalization or direct witness evaluator.
The syntax/AST validator is shared to keep the exact supported language.

Both canonical coefficient maps and their difference are required.
Independent expansion must reproduce their complete ordered monomial
maps and reduced coefficients exactly. Zero difference establishes a
formal identity; nonzero difference requires a counterexample whose
original two AST expressions evaluate independently to unequal exact
integer-rational pairs. Assignment may be any valid integer vector in
[-8,8] for the declared variables; another genuine witness is legitimate,
not a forgery. An invalid claimed value, missing variable, zero difference
at witness or out-of-bound coordinate fails. This is no general proof
assistant or finite-grid extrapolation.

Source assertion, assertion schema, certificate schema and certificate
bytes must have independent pins. Certificate is canonical compact JSON
plus LF with closed schema. Both implementations have conservative degree,
term, AST, bit and operation limits. Independent verifier uses a common
denominator capped at 4096 bits and bounded temporary arithmetic (8193
bits), at most 256 sparse terms and 65,536 integer operations. The
certificate size is at most 512 KiB. Independent computation may hit
a different limit from the producer. No certificate is issued if either
cannot complete: explicit non-proof INCONCLUSIVE with exit 1. Independent
verification with malformed, forged or uncheckable evidence exits 2 and
publishes no proof verdict. Certificate validation does not authenticate
producer or historical execution, establish scientific truth or
authorize canonical admission.

## Actual formal examples

Use the existing pinned assertion fixtures. From AXIOM root after installation:

```sh
S=90570c13b8f23206efb35671e95f3d021575b8513a6598793356777fa5a3beb2
CS=a32cf479c230963f7e0ec8d3c9d5f280ba2aebe33538b7cbf49e4699bdffa4cb
CASE=distributive
P=fd6b3d13461d6e30e7561f9ea56188b03f65f4661fba6bd515c1a52286292fc8
STATUS=ACCEPTED
C=a67857a4126ce46de7c3bf8b458886a4aa8e520cb618b5f37b640f2295faae8a
axiom-identity-certificate create "examples/polynomial-identity/$CASE.json" --input-sha256 "$P" --schema-sha256 "$S" --certificate-schema-sha256 "$CS" --expect-status "$STATUS" > certificate.json
axiom-identity-certificate verify "examples/polynomial-identity/$CASE.json" --input-sha256 "$P" --schema-sha256 "$S" --certificate-schema-sha256 "$CS" --certificate certificate.json --certificate-sha256 "$C"
```

Actual distributive: CERTIFICATE_VALID, ACCEPTED, independent integer
operations 134. For the other two certificates use:

| CASE | P assertion SHA | STATUS | C certificate SHA |
| --- | --- | --- | --- |
| binomial | 1752f7cd12cc51b34e95da6b140a16536f948d89eb298770eac7acd762b10eb0 | ACCEPTED | 0c7f997b643d7e2668436207881bb4d3bb42cd9dffdedeb8ae63461e40e21462 |
| off-by-one | b1e9006e8de73b19c956c31ac624317e97b113bc1ca3b4bd9f5e1c7b7d4d9e61 | REJECTED | 4332f91451e12d07e0beb1a256d7b0ca158fead42bb77cca1d41d492469c5348 |

Actual binomial independently verified 177 integer operations; altered
mixed coefficient negative 266 operations, exact witness x=y=1 left 8
right 9. Both CERTIFICATE_VALID, but the latter refutes equality.
A certificate with alternative x=2,y=1 and actual values 27/31 is
also valid; a forged coefficient or false witness is not.

Resource case: CASE=resource, P=4527e2da1e49f7347ae2e322a968f71bf63d2b01a6584c19a63658cdcb9f78b8,
STATUS=INCONCLUSIVE. Creation exits 1 with non-proof result
(certificate_issued=false), no certificate. That result cannot be
passed off as a proof certificate. Original degree-limit reason preserved.
