# CPython 3.11 base installed compatibility smoke

This is a narrow additional interpreter target in the existing ordinary
validation workflow, not an expansion to a comprehensive compatibility
matrix or a promise to maintain every Python version allowed by project
metadata. The existing CPython 3.12 base and Z3 tests remain unchanged.

- Target: CPython **3.11.18** Linux x86_64 on the standard Ubuntu 26.04
  GitHub-hosted runner. The existing pinned setup-python action is reused.
  The [official CPython release](https://www.python.org/downloads/release/python-31118/)
  is a security update. The
  [official Actions interpreter release](https://github.com/actions/python-versions/releases/tag/3.11.18-40260280589)
  lists the Ubuntu 26.04 x64 archive, asset ID 676813321,
  size 93476873 bytes, reported SHA-256
  `0a446ea4a20256d83f10c38f05707e6028a8ecd462abcf2e89ee48fc0c3e32e7`.
  These are upstream asset metadata, not our rehash of the interpreter archive;
  setup-python may use its tool cache. The job checks the actual exact
  interpreter version/implementation/platform before testing.
- [Python 3.10.22](https://www.python.org/downloads/release/python-31022/)
  is the final release of the 3.10 branch; upstream security support has
  ended. Python 3.10 remains **NOT_RUN** here and is not recommended as a
  security-supported runtime. AXIOM's current `requires-python = ">=3.10"`
  is unchanged; compatibility and a deliberate supported-version policy
  are separate decisions. Python 3.11 receives upstream security fixes until
  October 2027, according to its release schedule.
- Build uses the four pure-Python wheel pins from the
  [3.12 private observation builder lock](../cpython312-linux-x86_64/builder.txt).
  Their declared Python requirements also cover the target 3.11.
  Reusing these compatible artifact pins does not reuse the 3.12 receiver
  environment.
- Receiver uses this target-specific [base lock](receiver-base.txt),
  SHA-256 `df77cd92a8d20a081b0f4983930a1231b3094727a21cf96c8c1875320aecce54`.
  It contains the same installer and base runtime versions except rpds-py.
  The 3.12 observation's rpds-py 2026.12.2 requires Python >=3.12 and cannot
  serve as a 3.11 runtime lock. The latest non-yanked stable compatible
  cp311 x86_64 manylinux wheel observed in official PyPI release metadata
  was [rpds-py 2026.9.1](https://pypi.org/pypi/rpds-py/2026.9.1/json):
  `rpds_py-2026.9.1-cp311-cp311-manylinux_2_17_x86_64.manylinux2014_x86_64.whl`,
  375426 bytes, SHA-256
  `136a1c3fe4402b7008bc81cb62ee538481795b61a7e83df88dff3b3f02b726ff`.
  Its exact downloaded bytes were independently rehashed against the
  official metadata; the root wheel METADATA SHA-256 was
  `5d72dca2e387c8d2b4180b68ee87c15b64751e059100a6db58891ec9995445c3`,
  Requires-Python >=3.11, License-Expression MIT, no Requires-Dist.
  PyPI's vulnerability list and exact reviewed/unreviewed/malware GitHub
  advisory queries returned empty arrays at this inspection (26 December
  2026); this is not a comprehensive vulnerability audit.

The extra ordinary job `compatibility311-base` downloads only exact
hash-checked official PyPI artifacts, then creates separate builder/receiver
venvs. It installs the specific build and receiver locks without index
access, checks requirements, builds and hashes an AXIOM wheel, hash-checks
the installed wheel, performs the package discovery and fixed native CLI
doctor, then replays the pinned Longley formal receipt 0.2 with exact
expected raw verification result SHA-256
`72eff40f408c0d20126474a8ce0d509489d2a3c49c2768cae2d78c3bf3ab1831`.
The job fails on disagreement. It prints actual environment, wheel and
installation versions and receipt result. Temporary files are cleaned; no
retained wheel or public release is created.

**Execution evidence:** before the first exact job completes, 3.11
compatibility is unestablished. Review the actual job logs at the exact
source revision before treating this smoke as passed. This is intentionally
not a full unit suite for 3.11, optional Z3, Lean, external scientific
verification, 3.10, other operating systems, security audit, or unrestricted
future runtime support. Project dependency ranges, project license status,
production readiness and distribution rights are unchanged.
