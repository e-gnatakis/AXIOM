# Exact bivariate polynomial nonnegativity on a closed rational box 0.1

This separate profile checks p(x,y) ≥ 0 throughout [a,b]×[c,d], with
exact reduced rational a<b and c<d. Exactly two ordered distinct declared
variables, and the same bounded polynomial AST (rational constants,
variables, addition, multiplication, nonnegative powers). No arbitrary
code, assumptions, division, transcendental functions or general
multivariate solver.

Normalize exact polynomial coefficients. Substitute x=a+(b−a)t,
y=c+(d−c)u for t,u in [0,1]. Convert the resulting power coefficients
to the tensor Bernstein basis: for degree n in t and m in u,

    b_kl = Σ_{i≤k,j≤l} q_ij · C(k,i)/C(n,i) · C(l,j)/C(m,j).

The conversion is separable by axis. Each tensor basis function is a
product of Bernstein basis functions; each is nonnegative and their
sum is one across the entire box, including boundaries. Therefore all
tensor coefficients nonnegative is sufficient proof. A negative
coefficient is NOT a negative evaluation.

If a box does not certify, independently evaluate the original AST exactly
at its center and four corners. Only an actual negative rational value
yields REJECTED. Otherwise split at exact midpoint using de Casteljau
half subdivision along the chosen axis; alternate x then y, maximum
binary depth8 (at most 511 visited boxes, 256 leaves). Each child path
adds 0 (lower) or 1 (upper). Check the sorted leaves form a complete
prefix-free binary tree and reconstruct every exact box from root
endpoints and path. A proof requires all leaves certified, no missing or
unreachable branches, and exact endpoints. Area equality alone is not
a cover test. Coverage_complete refers to partition coverage, not proof
when some leaves remain unresolved.

Input ≤64 KiB, AST ≤127 expression nodes (one shared synthetic preflight
zero), depth≤12, intermediate total degree≤8, tensor dimensions ≤9×9,
max 4096-bit normalized exact coefficients, 65,536 arithmetic operations,
512 KiB report. Exceeded computation limit gives INCONCLUSIVE with null
partial evidence. Malformed input, invalid interval or pins exits 2.
Saved report verification independently requires both raw report digest
and exact byte replay. No scientific truth or canonical admission.

## Actual examples

```sh
S=fe1e5286267f7c3ddc34248f8d6a2030f56f8f5dcf821dbd256eda3ecef7735f
axiom-box-nonnegativity examples/bivariate-nonnegativity/sum-squares.json --input-sha256 70f4211d9f277b4abccae4ef32f27cfd8d4c944e5c3591a243dba40719181326 --schema-sha256 "$S" --expect-status ACCEPTED
axiom-box-nonnegativity examples/bivariate-nonnegativity/negative.json --input-sha256 ecd27721d0789bfb6da9dc888ca91c71239ad04b96b8a8fd0e4deae1cf4aa5cf --schema-sha256 "$S" --expect-status REJECTED
axiom-box-nonnegativity examples/bivariate-nonnegativity/unresolved.json --input-sha256 a751086601e25021f629fd5cd8b0f1ae590051b977447f2d5636ed2eb2f1851a --schema-sha256 "$S" --expect-status INCONCLUSIVE
axiom-box-nonnegativity examples/bivariate-nonnegativity/asymmetric.json --input-sha256 c29cb72e3eaa1c2f7e08b3fc79f3be09fa4550c8b975092982f858b4d2dc6eb8 --schema-sha256 "$S" --expect-status ACCEPTED
```

Actual x²+y² over [-1,1]²: four certified quadrants 00/01/10/11,
ACCEPTED. Shift by -1/4: exact witness x=y=0, value -1/4, REJECTED.
(3x−1)²+(3y−1)² on [0,1]²: 22 partition leaves, three unresolved at
depth8, no negative witness; INCONCLUSIVE. Asymmetric rational box
[1/3,5/3]×[-3/2,1/2], (x−1)²+(y+1/2)²: four certified halves per axes,
ACCEPTED. No finite-sampling proof or false rejection from insufficient
bounds.

Exact expected report SHA-256:
- a48b4ac4c5e15a89c9a3a80dbac972d861390efac2e928be1e7723ccf3a0ddbb
- c68a5728f1e55b32bda1286e92b27f6a8002e49ba28dfe25d23a13f9f6a541a8
- 2e6fffa7b772cae1ade5bb9a980ab27dbb97e3a3d9419816fb591a1b55a2cfd9
- 8b91711cbff96044bc449fd5605b0800b737f91c7cf368fc1400bff78876c70a

Exit 0 means actual scoped outcome agrees with independent expected
status, including expected refutation or inconclusive. This is a bounded
sufficient proof checker, not a general positivity decision algorithm.
