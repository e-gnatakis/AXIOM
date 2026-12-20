"""Exercise both CLIs using two original AXIOM adapter reports and a Library checkout."""
import argparse
import hashlib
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
        audit = ["axiom-lean-recheck", record, report, project, "--bindings",
                 fixture / "lean-bindings.json", "--library-claim", "claim-fixture-nat-add-zero"]
        checked = json.loads(subprocess.check_output(audit + ["--expect-status", status]))
        wrong = "REJECTED" if status == "ACCEPTED" else "ACCEPTED"
        mismatch = subprocess.run(audit + ["--expect-status", wrong], capture_output=True)
        if mismatch.returncode != 2 or mismatch.stdout or f"recorded {status}".encode() not in mismatch.stderr:
            raise ValueError(f"status mismatch should fail for {status}")
        if (checked["recorded_status"] != status or not checked["consistent"]
                or checked["proofs_executed"] or checked["truth_established"]):
            raise ValueError("offline recheck must preserve the recorded outcome and scope")
        print(f"Offline recheck consistent for {status}", flush=True)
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

        # A matching hash cannot compensate for a missing checker. Both sides
        # must independently refuse the original verdict on the altered input.
        run = json.loads(report.read_bytes())
        del run["comparator_report"]["report"]["kernel_reports"]["nanoda"]
        raw = json.dumps(run).encode()
        altered.write_bytes(raw)
        digest = hashlib.sha256(raw).hexdigest()
        original["record_id"] = "cvr:lean:" + digest
        original["verification"]["report"]["sha256"] = digest
        incomplete = output / f"{status.lower()}.incomplete.cvr.json"
        incomplete.write_text(json.dumps(original), encoding="utf-8")
        command[3] = altered
        ingest[2] = incomplete
        audit[1:3] = [incomplete, altered]
        for invocation, reason in ((audit, b"status conflicts"),
                                   (command, b"status conflicts"),
                                   (ingest, b"inconsistent comparator judgement")):
            refusal = subprocess.run(invocation, capture_output=True)
            if refusal.returncode != 2 or refusal.stdout or reason not in refusal.stderr:
                raise ValueError(f"missing checker must invalidate {status}: {refusal.stderr!r}")
        print(f"Rehashed incomplete {status} refused by producer and importer", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    parser.add_argument("reports", type=Path)
    parser.add_argument("--project", type=Path, default=Path("examples/lean-comparator"))
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        bridge(args.library, args.project, args.reports, Path(tmp))
