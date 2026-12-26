# Portable exact interval nonnegativity certificate 0.1

The Bernstein interval producer uses Fraction expansion and de Casteljau
subdivision. The independent certificate verifier uses the integer
common-denominator polynomial expansion from the independent symbolic
identity verifier, and computes every reported leaf's affine transform
and Bernstein conversion directly from that polynomial and exact leaf
endpoints, rather than replaying the producer normalization or splitter.
Scalar operations use reduced integer numerator/denominator pairs.

An accepted certificate must have exact root vector and a bounded sorted
closed dyadic partition: all lower/upper endpoints valid rational pairs,
depth 0–6, exact width (b−a)/2^depth, alignment to root lower endpoint,
no gaps or overlapping interiors, full [a,b] coverage, ≤64 leaves.
All coefficients of every leaf must match independent direct conversion
and be nonnegative. This is a sufficient proof on the whole interval,
not extrapolation from samples. A negative root coefficient is permitted,
but cannot establish a leaf proof.

A rejected certificate must have the exact root vector and a bounded
negative rational witness within the declared closed interval, independent
original AST evaluation must give the claimed negative value exactly.
A different valid rational witness is legitimate; false value, invalid
rational shape, outside interval or nonnegative evaluation fails.
No proof partition on rejected evidence. An INCONCLUSIVE outcome has no
certificate (creation exit 1), including if independent integer
computation exceeds its conservative budget. Verification of invalid or
uncheckable evidence exits 2 and issues no verdict. Exact canonical
certificate bytes, assertion/schema pins and independent certificate
schema/hash are required; no authenticity or canonical scientific
admission. Bounds match the assertion AST and integer verifier: bounded
degree 8, 256 terms, 4096-bit normalized and 8193-bit temporary integer
arithmetic, 65,536 integer operations and ≤512 KiB certificate.

## Actual independent certificates

From AXIOM root after installation:

```sh
S=ede1a57b7da8d7cf8d4736fb1fabdd2a4becb7d790c49a72da8cf9a498f0a9af
CS=9cf041aa918c3a7e2dffbc58e0eb5567725d9f21747ff7743905683b54848f23
CASE=square
P=9223e7d1a52349a629a715e98d8208e7d5f45b7a595f530ac97e2faa30fbecde
C=ab2fc01f27e8837007ff00fbd7a3b641935c729e58ae87292479038c9e9b09b8
STATUS=ACCEPTED
axiom-nonnegativity-certificate create "examples/polynomial-nonnegativity/$CASE.json" --input-sha256 "$P" --schema-sha256 "$S" --certificate-schema-sha256 "$CS" --expect-status "$STATUS" > certificate.json
axiom-nonnegativity-certificate verify "examples/polynomial-nonnegativity/$CASE.json" --input-sha256 "$P" --schema-sha256 "$S" --certificate-schema-sha256 "$CS" --certificate certificate.json --certificate-sha256 "$C"
```

Actual x² [-1,1] independently verified two closed dyadic halves, entire
interval proven, verification result CERTIFICATE_VALID / ACCEPTED,
423 integer operations.

For the negative example replace:
CASE=negative,
P=8337f4f936515f59cb8b1e0f3bb68bfd489ac36c7390781e8409f6713e78cc42,
C=be1d1ee2d49935b554e664bc9ec176e9a91cac10a0223e05d1a6404d22775546,
STATUS=REJECTED. Actual negative witness x=0, p(x)=-1/4; independent
verification CERTIFICATE_VALID / REJECTED, 180 integer operations.
The exact alternate x=-1/4, value=-3/16 is also a valid refutation.

For the unresolved example CASE=unresolved,
P=721da60e191468661382d397b99b76d970020aa6cb343a732dbb5347ca05cea6,
STATUS=INCONCLUSIVE. Creation exit1, no certificate. Non-proof result
SHA ac97350338cd2aabee11e2120bcb8b67afebde6bfb7c2cc8d138de9eee01e45c
cannot be used as evidence in verify.

This is exact scoped algebraic evidence, not a general positivity solver,
a scientific result or a common verification record. No external
dependency or source network access.
