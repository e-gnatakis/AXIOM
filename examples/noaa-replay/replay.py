"""Recompute the archived NOAA comparison locally with three trusted checkouts."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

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


def replay(library):
    require(annual_claim.MAPPING_SCHEMA.resolve().parent == ROOT / "src/axiom/schemas",
            "Use AXIOM from this checkout")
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
    try:
        report = replay(parser.parse_args().library.resolve(strict=True))
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Replay failed: {exc}\\n")
    print(json.dumps(report, indent=2, sort_keys=True))
