# Private CPython 3.12 Linux x86_64 build observation

**Observed:** 26 December 2026 UTC. This is a bounded private research build
and installed receiver acceptance record, not a published release or a
complete security/rights audit. Reviewed source commit
`769298f1f62d152e0a15272c619dd417f3be1e3d`, tree
`dbbb53bbe39dccc9de2c0e22b0d349ffa9443f48` (#87).
The original source `pyproject.toml` SHA-256 is
`479180aae4160d5de425752382e049c787c15588cd79c9f33b4a3bee3c75a675`.
The [machine-readable observation](observation.json) has SHA-256
`32beeb11b554f1bf2c3b482f9f69eb96500bf587874e0888ee3b4766e929efa4`.

The exact environment was CPython 3.12.16 on Linux x86_64 with glibc 2.41.
This does **not** change AXIOM's declared project dependency ranges or
Python >=3.10 requirement; the selected rpds-py wheel requires Python >=3.12.
The locks below are intentionally **specific to this observation target**,
not universal installation locks or recommended future versions:

| File | SHA-256 | Observed scope |
|---|---|---|
| [builder.txt](builder.txt) | `0168e0fedabb7649d6dc815386fe180711d2ed1f46256924e9a30d75e7eee3df` | pip installer + setuptools, wheel, packaging; actually installed in two fresh venvs |
| [receiver-base.txt](receiver-base.txt) | `1fc67f82c4ddf033d2e46b0c1ab4011c8f75c20154b7517ad938507a98e5bea4` | pip installer + six base runtime distributions; actually installed in a separate fresh receiver venv |
| [receiver-z3.txt](receiver-z3.txt) | `0287f0c9e4219c48413e0579f30dcacbf849924191c33e97711922df988b6abd` | same base plus Z3; all exact wheel hashes verified, **not installed or executed in this private observation** |

All eleven selected wheel artifacts were obtained from the official
version-specific PyPI metadata and downloaded from its listed
`files.pythonhosted.org` HTTPS URLs. Their actual byte lengths and
SHA-256 hashes matched that metadata, then matched again during acquisition
into the private build wheelhouse. The observation records the exact
filenames, artifact URLs, wheel and embedded root METADATA hashes, and
declared Python/license fields. These declarations are not signatures,
producer authentication, a complete inventory of native code or vendored
dependencies, or legal clearance. In particular, setuptools includes
vendored distributions and Z3's selected wheel metadata had no
License-Expression or License-File declaration; source and transitive terms
remain separately reviewable. No wheel files, upstream dependency code,
secrets or raw private runner logs are archived here.

## Actual bounded result

Two separate freshly archived copies of the exact source were built in two
fresh builder virtual environments with only the four locked installer/build
distributions. Both `pip check` calls succeeded. The command used
`SOURCE_DATE_EPOCH=315532800`, `pip wheel --no-build-isolation --no-deps
--no-index`, and the separately pinned builder environment. This deliberately
disables pip's own build-isolation resolver while isolating the builders in
separate venvs. The no-index flag is not an OS-level network sandbox.

Both actual output files were
`axiom_verification-0.1.0-py3-none-any.whl`, 247705 bytes, SHA-256
`719ec5fa34dbc568a2dcc279696d711cc30150eb4b5fe23c877acbde4228784b`.
A byte-for-byte `cmp` of the two files succeeded. This also matches the
three previously reported wheel hashes in exact #87 ordinary CI:
[base](https://github.com/e-gnatakis/AXIOM/actions/runs/51931336246/job/160560830287),
[Z3](https://github.com/e-gnatakis/AXIOM/actions/runs/51931336246/job/160560830434),
[Lean comparator](https://github.com/e-gnatakis/AXIOM/actions/runs/51931336301/job/160560830203).
Those CI hashes are logs, not independently retained wheel bytes.

A third, fresh receiver venv installed the exact base/installer lock and one
actual output wheel with its SHA-256 enforced; `pip check` succeeded. Its
installed `axiom-plan-receipt` command, run from outside the source checkout,
recomputed the existing plan 0.7/receipt 0.2 Longley workflow: CONSISTENT,
3 executed, 0 NOT_RUN, exit 0. Exact result SHA-256
`72eff40f408c0d20126474a8ce0d509489d2a3c49c2768cae2d78c3bf3ab1831`.
This is an installed native receipt replay, not a native regression solve,
measurement replication or independent scientific validation.

The private temporary workspace and both wheel outputs were removed at
completion, with removal subsequently checked. No release, upload,
publication, signing, project license assignment or paid service occurred.

## Reproduction recipe for an authorized development environment

The following is intentionally local/private. Obtain an authorized source
checkout, current reviewed package security/rights context, and a writable
temporary workspace first. Use CPython 3.12.16 Linux x86_64 and bootstrap pip
26.3 for comparable results. Do not use this as a distribution instruction
or assume URL availability or source rights are permanent.

From a checkout containing this observation set `L` to its absolute
`release/cpython312-linux-x86_64` directory, and `A` to an authorized Git
checkout containing the reviewed source commit.

```sh
set -eu
W=$(mktemp -d)
trap 'rm -rf -- "$W"' EXIT
export W L A
export PIP_CONFIG_FILE=/dev/null PIP_DISABLE_PIP_VERSION_CHECK=1
export PYTHONDONTWRITEBYTECODE=1 SOURCE_DATE_EPOCH=315532800
test "$(git -C "$A" rev-parse 769298f1f62d152e0a15272c619dd417f3be1e3d^{tree})" \
  = dbbb53bbe39dccc9de2c0e22b0d349ffa9443f48
python -B - <<'PY'
import os, json, pathlib, hashlib, urllib.request
l = pathlib.Path(os.environ["L"])
w = pathlib.Path(os.environ["W"])
manifest = json.loads((l/"observation.json").read_bytes())
for name, entry in manifest["lock_files"].items():
    assert hashlib.sha256((l/name).read_bytes()).hexdigest() == entry["sha256"]
house = w/"wheelhouse"
house.mkdir()
for item in manifest["wheels"]:
    data = urllib.request.urlopen(item["url"], timeout=45).read(item["bytes"]+1)
    assert (len(data), hashlib.sha256(data).hexdigest()) == (item["bytes"], item["sha256"])
    (house/item["filename"]).write_bytes(data)
PY
for n in 1 2; do
  mkdir "$W/source$n" "$W/dist$n"
  git -C "$A" archive 769298f1f62d152e0a15272c619dd417f3be1e3d | tar -xf - -C "$W/source$n"
  python -m venv --without-pip "$W/build$n"
  python -m pip --python "$W/build$n/bin/python" install --no-index \
    --find-links "$W/wheelhouse" --require-hashes -r "$L/builder.txt"
  "$W/build$n/bin/python" -m pip check
  "$W/build$n/bin/python" -m pip wheel --no-build-isolation --no-deps --no-index \
    --wheel-dir "$W/dist$n" "$W/source$n"
done
w1="$W/dist1/axiom_verification-0.1.0-py3-none-any.whl"
w2="$W/dist2/axiom_verification-0.1.0-py3-none-any.whl"
cmp "$w1" "$w2"
test "$(sha256sum "$w1" | cut -d' ' -f1)" = 719ec5fa34dbc568a2dcc279696d711cc30150eb4b5fe23c877acbde4228784b
python -m venv --without-pip "$W/receive"
python -m pip --python "$W/receive/bin/python" install --no-index \
  --find-links "$W/wheelhouse" --require-hashes -r "$L/receiver-base.txt"
printf '%s --hash=sha256:%s\n' "$w1" "$(sha256sum "$w1" | cut -d' ' -f1)" > "$W/axiom.txt"
"$W/receive/bin/python" -m pip install --no-index --no-deps --require-hashes -r "$W/axiom.txt"
"$W/receive/bin/python" -m pip check
cd "$W"
E="$W/source1/examples"
D="$E/longley-native-rounding"
"$W/receive/bin/axiom-plan-receipt" verify --receipt-version 0.2 \
  --root "$E" --plan "$D/receipt-plan-v07.json" \
  --plan-sha256 c70d6ff889454fdde0ea57ed6dee1e8510d600c64f062376a3a01ca2f9af9cb2 \
  --plan-schema-sha256 d2bd2d6fa358babc382bb8c215df21cb078548168e18b1b4d7a2f01073b49982 \
  --report "$D/receipt-plan-report-v07.json" \
  --report-sha256 920fa3644cdf9120ce50d8c9471363e6772ca204f22d87aad5dff782467c76c1 \
  --receipt "$D/receipt-v02.json" \
  --receipt-sha256 bfe6c54e83794a77acf4f26f4650879f550e3e686e0f6d64a009e1ea1154c649 \
  --receipt-schema-sha256 5efc61b52d24c6dfdeb52c02b8ad6ffd405662101c9a7c8635f75c5d2077b52b > "$W/result.json"
test "$(sha256sum "$W/result.json" | cut -d' ' -f1)" = 72eff40f408c0d20126474a8ce0d509489d2a3c49c2768cae2d78c3bf3ab1831
```

As a static consistency check, ordinary CI verifies the archived observation
and lock bytes. It does not repeat this private build or retrieve artifacts.
The observed result is limited to two same-environment byte-identical builds,
with an actual installed base receiver and matched CI log hashes. Cross-
environment reproducibility, full supply-chain security, other Python/OS
versions, optional Z3 in this lock-based receiver, complete third-party rights,
and an owner-approved project license remain separate gates.
