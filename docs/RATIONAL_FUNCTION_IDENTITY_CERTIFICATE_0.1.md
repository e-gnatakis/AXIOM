# Independent common-domain rational-function certificate

A certificate records exact arithmetic that a separate checker can verify without trusting the original normalization. For p/q=r/s the domain is **only rational points where both original denominators are nonzero**. It does not imply equality of the two domains or assign values at poles. See [the assertion language](RATIONAL_FUNCTION_IDENTITY_0.1.md).

## Checking the evidence

`AXIOM-RATIONAL-FUNCTION-IDENTITY-CERTIFICATE/0.1` binds the assertion, assertion schema, certificate schema, variables and claim ID. It contains four exact operand coefficient maps, cross difference D=p·s−r·q, denominator product Q=q·s, an explicit bounded integer witness and every original operand and ratio at that point.

The verifier uses the independent [integer common-denominator polynomial expansion](POLYNOMIAL_IDENTITY_CERTIFICATE_0.1.md), not the producer's Fraction-based normalizer, witness search, convolution or direct evaluator. It computes all four maps, D and Q again and compares canonical coefficients. It rejects identically zero denominators. A zero D proves equality at every point of the explicitly restricted common rational domain; a direct witness with both denominators nonzero establishes nonemptiness. For nonzero D, a witness must also yield two **different** exact ratios by independently evaluating the original ASTs with integer numerator/denominator arithmetic. Negative denominator signs are normalized only when forming the ratio; they remain nonzero. A valid alternate bounded integer witness is permitted, not merely the producer's chosen point.

The same assertion bounds apply. The integer checker additionally enforces its own 65,536 arithmetic operations, 4096-bit reduced integers (bounded temporary products ≤8193 bits), ≤256 sparse terms/degree ≤8, and at most 512 KiB canonical certificate. The witness assignment consists of exactly the declared variables with integer coordinates in [-8,8]; the producer's deterministic specialization ensures that this interval suffices for supported decisive results. No certificate is issued if either producer or independent verifier exhausts bounds, or if the original common domain is empty.

## Reproduce

Install with `python -m pip install -e .`. Keep the expected source and schema pins independently.

```sh
axiom-rational-function-certificate create examples/rational-function-identity/removable-pole.json \
  --input-sha256 b73c1aa7f14ef5ff89d88f88fe799317cc552d70efb26cba6422292f6d56ad4c \
  --schema-sha256 8fcac43800aa237b3d04b53ec2734b6e1cd4af77b1ec7ec0ca8e886355853799 \
  --certificate-schema-sha256 c1ebae91ba2a4890a0c37d652654bebd9d601e1920d07db584a0301ccb700249 \
  --expect-status ACCEPTED > removable-pole-cert.json
axiom-rational-function-certificate verify examples/rational-function-identity/removable-pole.json \
  --input-sha256 b73c1aa7f14ef5ff89d88f88fe799317cc552d70efb26cba6422292f6d56ad4c \
  --schema-sha256 8fcac43800aa237b3d04b53ec2734b6e1cd4af77b1ec7ec0ca8e886355853799 \
  --certificate-schema-sha256 c1ebae91ba2a4890a0c37d652654bebd9d601e1920d07db584a0301ccb700249 \
  --certificate removable-pole-cert.json \
  --certificate-sha256 80a59fc6b771f555f8465e6c813638fbb08d576bd6932236da9cf8480ca4244d \
  --expect-status ACCEPTED
```

Actual independent report SHA-256: `06bd1e2784d00d0a93f67f852a1cea24b3ce393048acf096046f509d599d6ae2`. Actual off-by-one refutation certificate: `c52ff0b0f407b917e9ed60bcf67dffc93dc17e82db4387687e3d821643c50c60`, verifier report `b522b194cd761a2c7051cb80f502afe98c24813096ac89f6763674fd2369dca6`.

Exit 0 from create means a certificate was independently checked and issued. Exit 0 from verify means independently valid certificate with the expected recorded mathematical outcome; a valid REJECTED certificate is a refutation, not proof of the original equality. Exit 1 from create produces an explicit nonproof report, not a certificate. Malformed inputs, mismatched pins or a false witness produce exit 2 and no successful report. Verifier resource exhaustion also fails closed. No producer authentication, scientific truth or canonical promotion is implied.
