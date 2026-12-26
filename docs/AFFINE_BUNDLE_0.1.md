# Independent decisive affine bundle verification (0.1)

The [affine synthesis tool](AFFINE_SYNTHESIS_0.1.md) can publish a single decisive bundle containing an exact derived affine family or a verified inconsistency dual. A receiver must not assume the producer ran correctly or that a valid proof for a different matrix proves their original claim. This standalone read-only verifier takes the **original raw system from the receiver** and a separately pinned bundle, and rechecks the native proof directly rather than running synthesis again.

## What the verifier does

- Require the complete canonical decisive `AXIOM-AFFINE-BASIS-SYNTHESIS/0.1` bundle structure, original source SHA-256, claim ID, field, shape and literal claim, plus the six independently reviewed fixed schema digests. Source and bundle paths are caller inputs; artifact references are raw canonical embedded objects, not arbitrary receiver-provided paths.
- For `BASIS_VERIFIED`, require exact original A,b bytes in the generated assertion and the deterministic `generated-affine-basis-<original raw SHA>` identifier. A different valid mathematical system, even an equivalent row-scaled representation, is not the literal original source. Independently validate the embedded assertion/evidence/report raw pins, execute the actual [affine basis checker](AFFINE_BASIS_0.1.md), require its complete-family ACCEPTED result, and compare the entire canonical native report with the saved embedded report. Independently derive the original source claim disposition from the verified nullity.
- For `INCONSISTENT_VERIFIED`, require the basis artifact fields to be null; independently evaluate the exact original-system dual using the [linear-system checker](LINEAR_SYSTEM_0.1.md), require verified inconsistency, and compare the exact native report with the embedded saved one. No family proof is inferred from inconsistency.
- A valid alternate basis of the **same literal original source** can legitimately verify; it need not equal the deterministic producer's chosen coordinates. Historical producer operation counts and synthesis metadata are structurally checked but not replayed or trusted. `producer_execution_replayed=false`, `producer_authenticated=false` remain explicit. This is proof verification, not execution attestation or source authority.

The result `VERIFIED_DECISIVE_BUNDLE` is separate from the original claim status. A complete family can legitimately refute the original UNIQUE claim. An inconsistent source may legitimately refute a CONSISTENT claim. A producer's `INCONCLUSIVE` report, malformed/partial/mixed bundle, mismatched source, incorrect native report, or actual nonproof does not become a verified bundle. All such inputs fail closed.

## Actual reproducible workflow

This verifies the literal original rank2 3×4 system whose original UNIQUE claim was refuted, even though its complete two-parameter affine family is established. Use independently reviewed pins and both expected outcomes:

```sh
axiom-affine-bundle-verify \
  examples/affine-synthesis/nullity-two-refutes-unique.json \
  examples/affine-synthesis/nullity-two-refutes-unique-report.json \
  --input-sha256 721cfe46bb0b2b3a33c9bc8f54bbcbba3e6e6ab44736a5055eb2ee8d60e85a13 \
  --bundle-sha256 9aec9bec551a1d42ab1cfc342d28b6ba38d082f452c6663635e1faa706a1b485 \
  --schema-sha256 3eb8cf51045e31a80f4185990076ffeca7d5bf2462ad8f968b5e77be5f87b54d \
  --system-evidence-schema-sha256 34b04e525d1ac2808fb899ddc855e65c8d5a3b61c44034610e4ad7f60fa0e7f6 \
  --basis-schema-sha256 5147555c78ab7b14f206afe064b36e117ce48eb51ef3eb27c1e0b65d4d2090f9 \
  --basis-evidence-schema-sha256 a331f8e713c061bc8be4e5ee974c4060557afc4940658bc024333852d8f08dae \
  --rank-schema-sha256 0bf32813fa82374ac7287b86586f44a2e911f01bb4f1b566bf54162d46f21088 \
  --rank-evidence-schema-sha256 e28cbd4dd75b70a7fc5a03b49e0ab39a12310784f899469b24a8d7fce9f168f3 \
  --expect-family-status BASIS_VERIFIED --expect-source-status REJECTED \
  --compare-report examples/affine-bundle/nullity-two-refutes-unique-verification.json \
  --report-sha256 300599cb2b70d510a62348f53e604dcd49e973fc79a0a1f2558990a15869cfd5
```

A successful verification emits canonical `AXIOM-AFFINE-BUNDLE-VERIFICATION/0.1` report bytes and exits zero. It records exact original source, bundle, all six schema and embedded artifact pins, actual native report byte-match, original claim disposition and the independently established fact. A failed check exits 2 with no report. A saved verification report is optional, but when supplied requires an independently reviewed raw digest and exact recomputation. No file is written by the verifier. Switching the caller's expected original-source outcome to an incorrect value fails even if the native family proof succeeds.

The source, all schema/artifact pins and bundle must be independently reviewed; neither a received digest nor capability metadata establishes trust in its holder. This is not a signature, canonical scientific admission, hostile-input multi-tenant service or general-purpose claim interpreter.

## Actual frozen cases and negative controls

[The independent pre-implementation manifest](../examples/affine-bundle/frozen-oracle.json) (SHA-256 `806066d445f44250b6b87ea31d3567918d5bc26b9b6a661a539a969223e92bd9`) records the original 13 decisive and five nonproof bundles from the stable affine synthesis revision `3545fc3e92d0764227008d0eac9a641d33bc1130`. All 13 decisive native proofs were independently rechecked before implementing the standalone verifier; saved native reports were exact. The five nonproofs are actual limits, not decisive bundles.

Three additional controls were independently constructed before implementation, without running synthesis:

| Control | Actual native proof | Standalone outcome | Bundle SHA-256 |
|---|---|---|---|
| Valid alternate basis, exact original source | ACCEPTED | VERIFIED | `5c131a652792cb3b1ac60359b3bdb54e1928e3b6964171eadd7dca45762548d7` |
| Equivalent row-scaled A,b, valid proof and all repinned hashes | ACCEPTED | REJECT (not literal source) | `50c16d3e07ed398e32025940d5b1e0bb2a2458b810748fb388f895a3b955880f` |
| Same A,b but valid proof for different original source claim, outer source metadata repinned | ACCEPTED | REJECT (wrong generated ID) | `3d4d2c38db370425732bdf67c36c76197801d2e05c1357baeca6d2233f1b7815` |

Fourteen actual standalone verification reports are archived in `examples/affine-bundle/` (13 original decisive bundles plus the alternate basis). Seven prefrozen rejected controls have no verification report. Tests also coordinate rehashes of altered native reports and invalid certificates, confirm actual nonproof cannot become decisive, verify incomplete/forged metadata and source changes fail, and exercise exact native CLI function replay. The actual pure verifier is tested with all producer functions, file-open and subprocess functions forbidden; no separately launched process or new API is claimed.

Scope is the exact existing bounded 1–8 rational system and affine/dual profiles; source/schema/evidence ≤64 KiB, bundle ≤256 KiB, output ≤64 KiB. Nested native rank and direct checkers retain their own exact arithmetic budgets. No automatic scientific or canonical authority, producer authentication or replay, numerical conditioning, empirical claim or general-purpose proof engine is established.
