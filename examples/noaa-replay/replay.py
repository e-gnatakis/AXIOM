"""Recompute the archived NOAA comparison locally with three trusted checkouts."""
import argparse
import hashlib
import platform
import json
from importlib.metadata import version
from pathlib import Path
import subprocess
import sys
import sysconfig
from types import SimpleNamespace

import axiom
import koinon_commons
from axiom import annual_claim
from koinon_commons import evaluate

ROOT = Path(__file__).resolve().parents[2]
ANALYSIS = "8fc17f0a9b7d2c731012005747b35688af604c7cb3d9cc7273c87bcc169ae86c"
SOURCE = "7b40c6d4f208baa44259e6baafaaa3f878c6e51db3dd77b08055379f35ad0d7c"
RESULT = "21092c7eb3e503aec589a4e7628ebc47b2995d2d2f247e51d751ecef86290faa"
MAPPING = "d1ff13f2ef38a1fb79557de91764e8c7eba730654a7b481abb9500ffd2bb4035"
FINITE = "1af292a1c72d4835797201d6a86a4013ac63edf5ff5125ab8e6de82ab5117129"
# case, claim hash, archived assertion hash, proposed difference in millippm, expected verdict
CASES = (
    ("accepted", "5f71b62823486674aeabf0e5efa55c099b14deabcea92dc4252e2432ebac7a65",
     "eda2c0e3f5da54a91b1cd70dbdbfc633548a8eeb0f599c3a5e0c652bba154c81", 53878, "ACCEPTED"),
    ("negative", "99941f4f5541ed4ddaedda1fe51dc650b123a1558b426896474b955efa6e6729",
     "28e271845017f932a2c5dc523a434411eeb88046dbb948f8b1154cae9ee41219", 53879, "REJECTED"),
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def tool(name, **data):
    request = json.dumps({"tool": name, "input": data}).encode()
    response = json.loads(evaluate(request))
    require(response.get("ok") is True, f"KOINON rejected {name}")
    return response["result"]


def check_source(raw):
    result = tool("sha256.verify", text=raw.decode("utf-8"), expected_sha256=SOURCE)
    require(result["matches"] is True, "Annual CSV differs from the frozen source")


def check_difference(annual):
    # The archived means have exactly three decimal places. Keep them as integers.
    early, late = annual["means_ppm"]
    require([early, late] == ["345.161", "399.039"], "Unexpected decade means")

    def ppm(value):
        return {"num": int(value.replace(".", "")), "den": 1000}

    diff = tool("rational.calculate", op="subtract", left=ppm(late), right=ppm(early))
    require(diff == {"num": 26939, "den": 500} and annual["difference_ppm"] == "53.878",
            "Rational arithmetic disagrees with the Library")
    return diff


def payload_digest(directory):
    """Digest the sorted relative names and hashes of package code and fixtures."""
    hashes = {
        file.relative_to(directory).as_posix(): hashlib.sha256(file.read_bytes()).hexdigest()
        for file in directory.rglob("*")
        if file.is_file() and file.suffix in {".py", ".json", ".smt2"}
    }
    return hashlib.sha256(json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def check_installation():
    """Detect accidental version or import drift in a trusted, isolated environment."""
    require(sys.flags.isolated and sys.prefix != sys.base_prefix,
            "Installed replay requires a virtual environment and python -I")
    purelib = Path(sysconfig.get_path("purelib")).resolve()
    for package, distribution, expected_version, expected_digest in (
        (axiom, "axiom-verification", "0.1.0",
         "6e34e6f56ee3ee1e04fd3af92b60012e0d38bd6136653627d21a8bdccf90f8b4"),
        (koinon_commons, "koinon-agent-commons", "0.3.0",
         "d6a4f22fb560da31694b6c19dba65672f741c09a65eb00867d782e2f38a9af88"),
    ):
        directory = Path(package.__file__).resolve().parent
        require(directory == purelib / package.__name__, f"Unexpected import path for {distribution}")
        require(version(distribution) == expected_version, f"Unexpected version of {distribution}")
        require(payload_digest(directory) == expected_digest, f"Changed package files for {distribution}")


def check_sources():
    require(annual_claim.MAPPING_SCHEMA.resolve().parent == ROOT / "src/axiom/schemas",
            "Use AXIOM from this checkout or explicitly select --installed with python -I")
    expected = ROOT.parent / "KOINON/src/koinon_commons"
    require(Path(koinon_commons.__file__).resolve().parent == expected,
            "Use KOINON from the sibling source checkout for source replay")


def environment(installed, report_bytes):
    """Separate local observation so the scientific result stays portable."""
    return {"mode": "installed" if installed else "source", "isolated": bool(sys.flags.isolated),
            "python": platform.python_version(), "system": platform.system(), "machine": platform.machine(),
            "dependencies": {key: version(key) for key in ("jsonschema", "attrs", "referencing",
                             "rpds-py", "jsonschema-specifications")},
            "packages": {mod.__name__: {
                "origin": str(Path(mod.__file__).resolve()),
                "version": version(dist) if installed else None,
                "payload_sha256": payload_digest(Path(mod.__file__).resolve().parent)}
                for mod, dist in ((axiom, "axiom-verification"), (koinon_commons, "koinon-agent-commons"))},
            "report_sha256": hashlib.sha256(report_bytes).hexdigest(),
            "analysis_sha256": ANALYSIS, "annual_sha256": SOURCE, "archived_result_sha256": RESULT}


def replay(library, *, installed=False):
    if installed:
        check_installation()
    else:
        check_sources()
    data = library / "data/noaa-co2"
    source = data / "co2_annmean_gl.csv"
    check_source(source.read_bytes())
    saved = (data / "result.json").read_bytes()
    require(hashlib.sha256(saved).hexdigest() == RESULT, "Unexpected Library result archive")
    analysis = library / "scripts/analyze_noaa_co2_decades.py"
    require(hashlib.sha256(analysis.read_bytes()).hexdigest() == ANALYSIS,
            "Unexpected Library analysis script")
    # Only use a trusted Library checkout. This runs its code with the caller's permissions.
    fresh = subprocess.run(
        [sys.executable, "-I", "-B", str(analysis)],
        capture_output=True, check=True, timeout=30,
    )
    require(fresh.stdout == saved, "Library output differs from the archived result")
    record = json.loads(saved)
    ratio = check_difference(record["annual"])
    require(record["periods"] == ["1980-1989", "2010-2019"] and
            record["monthly"]["difference_ppm"] == "53.87775", "Unexpected aggregation")
    checks = []
    for case, claim_hash, assertion_hash, proposed, status in CASES:
        args = SimpleNamespace(
            source=source, source_sha256=SOURCE, claim_sha256=claim_hash,
            assertion_sha256=assertion_hash, expect_status=status,
            claim=ROOT / f"examples/library-plans/noaa-annual-claim-{case}.json",
            assertion=ROOT / f"examples/local-source-api/noaa-annual-{case}-assertion.json",
            mapping_schema_sha256=MAPPING, assertion_schema_sha256=FINITE,
        )
        result = annual_claim.verify(args)
        require(result["status"] == status and result["assertion_byte_match"] is True and
                result["actual_difference_millippm"] == 53878 and
                result["expected_difference_millippm"] == proposed and
                [x["mean_millippm"] for x in result["periods"]] == [345161, 399039],
                f"Unexpected AXIOM result for {case}")
        for key in ("raw_measurement_replication", "scientific_truth_established",
                    "causal_inference_performed", "canonical_promotion_authorized",
                    "producer_authenticated"):
            require(result[key] is False, f"Unexpected scope for {key}")
        checks.append({"proposed_millippm": proposed, "status": result["status"]})
    return {"periods": record["periods"], "annual": record["annual"],
            "annual_difference_rational_ppm": ratio, "annual_csv_sha256": SOURCE,
            "monthly_difference_ppm": record["monthly"]["difference_ppm"],
            "library_output_sha256": RESULT, "annual_checks": checks,
            "scope": "Published means only. No raw replication, attribution or registry promotion."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path, help="Trusted LibraryOfAlexandriAI source root")
    parser.add_argument("--installed", action="store_true", help="Check pinned packages in an isolated venv")
    parser.add_argument("--environment", action="store_true", help="Write local runtime metadata to stderr")
    args = parser.parse_args()
    try:
        report = replay(args.library.resolve(strict=True), installed=args.installed)
        raw = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
        if args.environment:
            print(json.dumps(environment(args.installed, raw), sort_keys=True), file=sys.stderr)
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or b"").decode(errors="replace").strip()[:500]
        parser.exit(1, f"Replay failed: {detail or exc}\n")
    except (ImportError, ValueError, KeyError, OSError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Replay failed: {exc}\n")
    sys.stdout.buffer.write(raw)
