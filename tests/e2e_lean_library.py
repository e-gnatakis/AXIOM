"""Exercise both CLIs using two original AXIOM adapter reports and a Library checkout."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def bridge(library, project, reports, output):
    importer = library / "scripts/import_lean_record.py"
    fixture = library / "tests/fixtures/lean"
    for status in ("ACCEPTED", "REJECTED"):
        report = reports / f"lean-{status.lower()}.json"
        record = output / f"{status.lower()}.cvr.json"
        command = [sys.executable, "-m", "axiom.lean_record", report, project,
                   "--library-claim", "claim-fixture-nat-add-zero"]
        with record.open("xb") as stream:
            subprocess.run(command, stdout=stream, check=True)
        ingest = [sys.executable, importer, record, report, project, "--registry", fixture]
        candidate = json.loads(subprocess.check_output(ingest))
        original = json.loads(record.read_bytes())
        if (candidate["verification_records"] != [original]
                or original["verification"]["status"] != status):
            raise ValueError(f"{status} did not survive the round trip")
        print(f"{status} preserved: {original['record_id']}", flush=True)

        altered = output / f"{status.lower()}.modified.json"
        altered.write_bytes(report.read_bytes() + b" ")
        ingest[3] = altered
        failure = subprocess.run(ingest, capture_output=True)
        if failure.returncode == 0 or failure.stdout or b"wrong report bytes" not in failure.stderr:
            raise ValueError("expected refusal of altered report bytes")
        print("Altered report rejected", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    parser.add_argument("reports", type=Path)
    parser.add_argument("--project", type=Path, default=Path("examples/lean-comparator"))
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        bridge(args.library, args.project, args.reports, Path(tmp))
