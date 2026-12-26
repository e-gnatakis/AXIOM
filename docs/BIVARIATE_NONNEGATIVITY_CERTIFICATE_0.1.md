# Portable exact bivariate Bernstein box evidence 0.1

The certificate verifier independently expands the original two-variable
AST as a sparse integer common-denominator polynomial. For each original
monomial x^i y^j on a declared leaf rectangle, calculate its exact
univariate Bernstein vector on each coordinate using the direct formula

    B_k(x^i) = sum_{h=0}^{min(k,i)} C(i,h) a^(i-h) (b-a)^h C(k,h)/C(n,h).

Multiply the two monomial vectors' entries, multiply by that monomial's
original rational coefficient, and sum over all monomials. This direct
tensor reconstruction does not construct the producer's transformed
power matrix or use its separable conversion or de Casteljau traversal.
Arithmetic uses reduced integer pairs and the independent integer
polynomial expansion. Root and each leaf coefficient matrix must match
exactly.

An accepted certificate requires sorted distinct binary paths (depth≤8,
≤256 leaves), a prefix-free tree with both children of every internal
prefix. Recover each leaf's two exact coordinate bounds directly from its
path bits: even-indexed bits select coordinate one, odd-indexed bits
coordinate two; for each coordinate the bit string gives index i and
depth d, so bounds are lower+i·width/2^d and lower+(i+1)·width/2^d.
Exact matching endpoints and full prefix completeness establish no gaps or
overlapping interiors. Every leaf tensor coefficient must be nonnegative.
Area alone is not a proof, negative root coefficients cannot refute it.

A refutation must contain an exact negative original AST evaluation at
a rational point in the declared box; assignment must have both declared
variables, and a different genuinely negative bounded point is valid.
An unresolved box has no proof certificate. Independently pin assertion,
assertion schema, certificate schema and exact canonical certificate
bytes. Verify within the same bounded AST, degree≤8, tensor≤9×9, bounded
integer common-denominator terms≤256, 4096-bit normalized/8193-bit temporary
integer bounds, 65,536 integer operations and 512 KiB certificate. The
independent checker may exhaust its own conservative budget: no proof
certificate issued (creation exit1); invalid/uncheckable verification
fails closed exit2. No general theorem, scientific claim, actor
authentication or canonical registry admission.

## Actual independent certificates

From AXIOM root after installation:

```sh
S=fe1e5286267f7c3ddc34248f8d6a2030f56f8f5dcf821dbd256eda3ecef7735f
CS=d7c59997ca50f0fb5883e4fcc2f1a9052a780f1f9c21f663fd2545cbde0f3fd2
CASE=sum-squares
P=70f4211d9f277b4abccae4ef32f27cfd8d4c944e5c3591a243dba40719181326
C=6c02398bdc8d26c503fb3233a960f2887e6f5110f2ebd1bf7d90dcedf60b8367
STATUS=ACCEPTED
axiom-box-certificate create "examples/bivariate-nonnegativity/$CASE.json" --input-sha256 "$P" --schema-sha256 "$S" --certificate-schema-sha256 "$CS" --expect-status "$STATUS" > certificate.json
axiom-box-certificate verify "examples/bivariate-nonnegativity/$CASE.json" --input-sha256 "$P" --schema-sha256 "$S" --certificate-schema-sha256 "$CS" --certificate certificate.json --certificate-sha256 "$C"
```

Actual four quadrant proof independently verified, 3055 integer operations,
CERTIFICATE_VALID/ACCEPTED for x²+y² over [-1,1]².

Other actual verified certificates:

| CASE | Assertion SHA (P) | Certificate SHA (C) | STATUS | Integer operations |
| --- | --- | --- | --- | --- |
| negative | ecd27721d0789bfb6da9dc888ca91c71239ad04b96b8a8fd0e4deae1cf4aa5cf | 9f15375c4e960c203588b33b43e29b1c223e47d481cd765449721e8e78207b36 | REJECTED | 741 |
| asymmetric | c29cb72e3eaa1c2f7e08b3fc79f3be09fa4550c8b975092982f858b4d2dc6eb8 | d464842f0ef782347da2e07cf74738e7adb90275702a40e5d84f53ce0f3c0193 | ACCEPTED | 5570 |

Negative has actual original expression value -1/4 at (0,0). An alternate
(-1/4,0) giving -3/16 is valid, false reported values are not.
Asymmetric rational rectangle has all four exact leaves verified.

Unresolved example CASE=unresolved,
P=a751086601e25021f629fd5cd8b0f1ae590051b977447f2d5636ed2eb2f1851a,
STATUS=INCONCLUSIVE. Creation exit1, no certificate. Non-proof result SHA
17327a2aec9842690963f49789ccf498676ef874da09da50891738eaeb2198ca
cannot be imported as a proof. No CVR export or external network access.
