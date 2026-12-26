# Independently replay NOEMA's bound CNF report projection (0.1)

NOEMA's [existing CNF report contract](https://github.com/e-gnatakis/Noema/blob/413270487310634c2c24d9b63a0551e69674e589/experiments/cnf-report-contract-01/SPECIFICATION.md) v0.1 checks native/ordinary report fields and attribution, and optionally compares recorded raw report bytes. It does not check the mathematical assertion. This AXIOM receiver closes that specific gap for explicit-evidence propositional CNF UNSAT reports: it actually runs the existing bounded independent resolution verifier against independently reviewed original assertion, evidence, and schema bytes, then checks the exact saved report and every one of the 17 communicated literal fields.

This is a Python byte-only interface, not a second NOEMA codec, a general translator, a new service, or a proof synthesizer. It consumes the **bound JSON envelope**, not native SX or NOEMA's `VALID` status. The envelope's source and actor declarations must exactly match a separately pinned caller-reviewed manifest. The receiver checks the manifest/entry structure and source/scope/actor/ID/pin equality, but uses its own deliberately bounded ASCII HTTPS literal URL subset (no credentials or backslash, no fetching). It does not claim general NOEMA contract conformance or validate the native prior/row-schema bytes. NOEMA's native codec is independently executed in the actual interop audit below, not bundled or imported by this AXIOM module. No source identity, actual speaker/actor identity, authorization, endorsement, scientific interpretation or canonical admission is established. If a caller changes its independently reviewed attribution expectations, they are different declarations, not authenticated identity.

## Call with caller-owned bytes

`axiom.noema_cnf.verify_bound(manifest_raw, bound_raw, *, manifest_sha256, bound_sha256, source_artifacts, source_pins, assertion_schema, evidence_schema, assertion_schema_sha256, evidence_schema_sha256)`.

The manifest and envelope must be independently pinned raw bytes of the exact `NOEMA-CNF-REPORT-BINDING/0.1` and `NOEMA-CNF-BOUND-REPORTS/0.1` formats. They contain 1–7 ordered distinct reports. `source_artifacts` is a caller-owned mapping from each exact claim ID to a closed object with `assertion`, `evidence`, and `report` **bytes**, and `source_pins` independently supplies the three corresponding `assertion_sha256`, `evidence_sha256`, `report_sha256` pins. All cases are preflighted for raw pins and exact identity before native verification. No path is read from the received carrier. Both schema pins must match the reviewed native CNF profile exactly. No-evidence reports are outside this NOEMA profile. All validation and replays are bounded by 512 KiB per manifest/carrier, 256 KiB assertion/evidence/schema, 512 KiB per native report, at most seven cases, bounded JSON depth and the native checker limits. Malformed input, missing/extra records, duplicate members, noncanonical numeric tokens, changed actor/scope/source against caller manifest, a mismatched report or changed literal projections produce no successful result. Native validation errors also fail closed. No files are written and no external processes, network fetch, solver or producer are invoked.

`REPLAY_MATCH` means all three layers (supplied raw report pin, exact replayed native report bytes, communicated 17-field projection) match. Its ordered case records preserve the actual native `ACCEPTED` (proof of stated UNSAT), `REJECTED` (direct satisfying assignment refutes stated UNSAT), and `INCONCLUSIVE` (no proof or refutation established) separately; recorded nonproof is not a proof of anything. `native_codec_validated=false` explicitly prevents claiming native wire validation by this receiver. The source attribution agreement refers only to the independently pinned manifest, not identity or provenance authentication.

## Reproducible public case set

The public stable NOEMA #84 authored fixture is at `experiments/cnf-report-contract-01/author-cases.json`, revision `413270487310634c2c24d9b63a0551e69674e589`, tree `489bce59d3b784d5d69203d29830c024a310d223`. Its exact manifest and explicit bound JSON carrier and three raw AXIOM reports are preserved under [examples/noema-cnf](../examples/noema-cnf/). The [preimplementation frozen oracle](../examples/noema-cnf/frozen-oracle.json) SHA-256 `2e58311dd1f99fe5d43a866b03d20569b1e608e9e0c528fa6d4a7f313ba9c189` records the raw public artifact pins, exact schema pins and existing AXIOM source/evidence paths. No private trial data, new fictional claim or synthetic source replacement.

Before implementing the receiver, actual stable NOEMA `validate_native(manifest,prior,schema,wire)` and `validate_bound_json(manifest,bound_json)` were run in-process against that public fixture. Their complete normalized objects were equal and `compare_reports` returned MATCH for all three recorded reports. Independently, native AXIOM `resolution.verify` re-ran all three caller-owned exact source/evidence inputs and reproduced the exact existing raw reports. Direct exhaustive truth-table enumeration separately established the distributed contradiction has zero satisfying assignments, the satisfiable example has one and the invented-resolvent example also has one, despite its **failed** proof being INCONCLUSIVE. This last distinction guards against importing a false verdict from a report's mere label. The actual NOEMA codec audit uses the exact separate checkout; routine AXIOM tests need no NOEMA runtime dependency or checkout.

| Actual case | Native result | Raw report SHA-256 |
|---|---|---|
| distributed-contradiction | ACCEPTED, three-step resolution | `b15ec2b065e0152f9d39fb94f5d445a4026dbf6c751da348e8b0976cc831e4d1` |
| satisfiable | REJECTED, direct assignment | `d3ccf161220ad245340e414904ef8afd9f3455a0b877c2d469c4640aca0bd1fe` |
| invented-resolvent | INCONCLUSIVE, invalid resolvent | `23d42b6e320a016a728c81fdd9ef4aeb1dce6e5a6df68dc68892ab62545bdef8` |

From the repository root in an environment where AXIOM is installed, an independently reviewed caller may reproduce the exact fixture (the fixture's known SHA values must be independently trusted; never trust a received oracle file solely because it contains hashes):

```python
import json
from pathlib import Path
from axiom import resolution
from axiom.noema_cnf import verify_bound
from axiom.exact import encoded, digest

root = Path('examples/noema-cnf')
observed = (root / 'frozen-oracle.json').read_bytes()
assert digest(observed) == '2e58311dd1f99fe5d43a866b03d20569b1e608e9e0c528fa6d4a7f313ba9c189'
oracle = json.loads(observed)
roles = ('assertion_sha256', 'evidence_sha256', 'report_sha256')
source_pins = {name: {k: item[k] for k in roles}
               for name, item in oracle['source_pins'].items()}
source_artifacts = {name: {
    'assertion': Path(item['assertion_path']).read_bytes(),
    'evidence': Path(item['evidence_path']).read_bytes(),
    'report': (root / (name + '-report.json')).read_bytes(),
} for name, item in oracle['source_pins'].items()}
result = verify_bound(
    (root / 'manifest.json').read_bytes(), (root / 'bound.json').read_bytes(),
    manifest_sha256=oracle['fixture_pins']['manifest'],
    bound_sha256=oracle['fixture_pins']['bound_json'],
    source_pins=source_pins, source_artifacts=source_artifacts,
    assertion_schema=resolution.ASSERTION_SCHEMA.read_bytes(),
    evidence_schema=resolution.EVIDENCE_SCHEMA.read_bytes(),
    assertion_schema_sha256=oracle['source_schema_pins']['assertion'],
    evidence_schema_sha256=oracle['source_schema_pins']['evidence'],
)
assert digest(encoded(result) + b'\n') == 'eecc64daf955b12bc1206694782f3165b7dd9e375e840e0cf02eff09fe56cf7b'
```

This establishes cross-project literal report transmission and independent scoped proof evidence replay for these public cases, not language superiority, scientific truth, or any automatic approval of a claim. The actual checker runs in-process, with file-open and process functions forbidden in the test after the caller reads the inputs.
