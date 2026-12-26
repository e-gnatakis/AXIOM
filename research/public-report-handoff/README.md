# Fixed public AXIOM / Library report handoff

This demonstration joins the public Library candidate-report-reference resolver
([Library #122](https://github.com/e-gnatakis/LibraryOfAlexandriAI/pull/122))
to the existing native AXIOM N0 rank replay. It is an isolated research fixture,
not a new verifier profile, an API for arbitrary references, or a canonical record.

The Library result identified the declared predecessor report of
`alpoge-n0-planar-distortion-01` and the archived evidence of
`alpoge-n0-planar-obstruction-01`. The match concerns the already archived report
only. Both candidate review and calculation states remain UNREVIEWED /
NOT_PERFORMED in Library.

## Reproduce

Run the script from this directory, supplying two **separate clean Git
checkouts**, not the checkout containing this demonstration. Required:
Python 3.10+ and jsonschema (the existing project dependency). No network
requests or writes are made by the script; acquisition of the public
checkouts and dependencies is a separate step.

| Input | Exact commit |
| --- | --- |
| [AXIOM execution source](https://github.com/e-gnatakis/AXIOM/commit/b0cb3ba999374df543868e87cad49f4fbf9003a3) | `b0cb3ba999374df543868e87cad49f4fbf9003a3` |
| [Library resolver source](https://github.com/e-gnatakis/LibraryOfAlexandriAI/commit/8c8acb570310a9d86fb3813ef269057c6243e9b7) | `8c8acb570310a9d86fb3813ef269057c6243e9b7` |
| [Original archived AXIOM report](https://github.com/e-gnatakis/AXIOM/blob/96af1ba9774158ae03ee2ee2cfad27008aa82675/research/atg-alpoge-n0-bridge/report.json) | `96af1ba9774158ae03ee2ee2cfad27008aa82675` |

The expected report SHA-256 is
`4950e201dd7ba93a5f64ce119da602c6af7d998ee5d6536d909a1318c8670983`;
the archived Library copy and the AXIOM execution-source copy must have
exactly those bytes. The fixed report URL, digest, candidate identities and roles,
catalog pin, source-code digest and metadata digest are explicitly checked before
native execution. Independently pinned resolver stdout must have exactly 3832
bytes and SHA-256
`80c6c43d19e32520c9af82c727d4ee181f325883e072d6d5504b8ea18a85adfd`
before JSON parsing. The validator also requires all seven resolver authority
flags to be literal false and the exact fixed candidate digests and scope-text
digests. Extra or missing reference/role fields, malformed structures, forged
scope, or candidate digest drift fail closed.

For example, after preparing the two checkouts at the commits above:

```sh
set -euo pipefail
actual_result_sha="$(python -B public_report_handoff.py /path/to/axiom-pinned /path/to/library-pinned | sha256sum | cut -d' ' -f1)"
test "$actual_result_sha" = 213cbcf7dce8064e2ddf7fa5cb6bb49a43026aee0fbdba38afc2dd7064edf71b
sha256sum public_report_handoff.py
```

Expected hashes:

- Script: `3b6f1ca6e5a09913065253c72001e1ab391075060131394116a58ef8f90a0ec5`
- Result: `213cbcf7dce8064e2ddf7fa5cb6bb49a43026aee0fbdba38afc2dd7064edf71b`

Run the offline unit regressions from the demonstration's own AXIOM checkout:

```sh
PYTHONPATH=src python -B -m unittest discover -s tests -p test_public_report_handoff.py -v
```

These regressions test the fixed reference projection with synthetic local scope
prose and run the actual native rank replay from the current checkout. The two
scope-text digest constants are patched only in the isolated unit test module;
the full demo does not patch any expected digest and invokes the actual Library
checkout. The full script above additionally invokes the pinned Library CLI. Compare its
whole-receipt SHA-256 with the expected digest. The generated receipt is not
committed; keep it locally if needed.

## Observed outcome and limits

One actual replay reproduced the archived JSON byte-for-byte, with rank results
ACCEPTED 4, REJECTED 4 (false rank-2 assertion), ACCEPTED 2, ACCEPTED 4.
Five negative controls changed the expected digest, URL, report commit while
keeping the bytes, source bytes, or archive bytes. All five refused before
native replay; the actual replay launch count was one.

The report's native scope is **exact rational matrix rank only**. This is
not the Lean comparator launched by `axiom-lean-verify` and does not check the
Alpöge RH/GRH proof, ATG generally, physical claims, scientific dependency,
or source identity. The result does not authenticate the producer, establish
scientific truth, mutate Library's registry, authorize canonical promotion, or
grant additional rights. The fixed pins and stable clean checkouts are not a
sandbox or protection against concurrent mutation; do not execute untrusted
checkouts using this script. No generated or source-derived report is redistributed by this demonstration.
These newly authored files are outside the existing [limited scope](../../LICENSE-SCOPE.md);
no additional license grant is made.
