"""Export a complete Lean adapter execution as a Common Verification Record."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from jsonschema import Draft202012Validator, ValidationError

from axiom import __version__
from axiom.timestamps import parse_timestamp
from axiom.backends.lean import (
    PINNED_LEAN_TOOLCHAIN, _load_comparator_config, _load_json, _manifest_digest, _source_manifest, comparator_status,
)

SCHEMA = Path(__file__).with_name("schemas") / "verification-record-0.1.schema.json"


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _check_execution(run):
    _require(run["format"] == "AXIOM-LEAN-COMPARATOR-RESULT/0.1"
             and run["backend"] == "Lean Lake comparator"
             and run["toolchain"] == run["backend_version"] == PINNED_LEAN_TOOLCHAIN
             and run["mode"] == "paranoid"
             and run["sandbox"] == {"required": True, "available": True,
                                    "mechanism": "Lake comparator bubblewrap sandbox"},
             "unsupported Lean execution")
    _require(run["claim_outcome"] is None and run["axiom_outcome"] is None,
             "unexpected claim verdict")
    start, end = (parse_timestamp(run[k])
                  for k in ("started_at", "completed_at"))
    _require(start.tzinfo and end.tzinfo and start <= end, "invalid execution times")
    status = "INCONCLUSIVE"
    if run["error"] is None and run["stdout_truncated"] is False and run["comparator_report"] is not None:
        status = comparator_status(run["exit_code"], run["comparator_report"], run["comparator_config"])
    _require(run["status"] == status, "status conflicts with comparator execution")


def export_record(raw: bytes, project: Path, claim_id: str, *, source_commit=None):
    """Hash the original adapter JSON bytes, never a re-serialization."""
    run = _load_json(raw.decode("utf-8"))
    _check_execution(run)
    manifest = _source_manifest(project)
    _require(manifest == run["project_source_manifest"]
             and _manifest_digest(manifest) == run["project_source_manifest_sha256"],
             "project does not match the recorded source manifest")
    hashes = {entry["path"]: entry["sha256"] for entry in manifest}
    config = run["comparator_config"]
    path = config["path"]
    _require(path in hashes and hashes[path] == config["sha256"]
             and hashes["lake-manifest.json"] == run["lake_manifest_sha256"]
             and (project / "lean-toolchain").read_text().strip() == PINNED_LEAN_TOOLCHAIN,
             "configuration digest or toolchain mismatch")
    if "input_pins" in run:
        pins = run["input_pins"]
        _require(isinstance(pins, dict)
                 and set(pins) == {"expected_project_manifest_sha256", "expected_config_sha256",
                                   "matched_before_execution"}
                 and pins["expected_project_manifest_sha256"] == run["project_source_manifest_sha256"]
                 and pins["expected_config_sha256"] == config["sha256"]
                 and pins["matched_before_execution"] is True,
                 "input pin metadata conflicts with the recorded source and configuration")
    expected = _load_comparator_config(project, path)
    command = ["lake", "comparator", "--paranoid", "--json"]
    if path != "comparator.json":
        command.append(f"--config={path}")
    _require(run["command"] == command and all(config[k] == expected[k] for k in
             ("challenge_module", "solution_module", "theorem_names", "permitted_axioms")),
             "comparator configuration mismatch")
    roles = {}
    for role in ("challenge", "solution"):
        name = config[role + "_module"].replace(".", "/") + ".lean"
        _require(name not in roles and name == config[role + "_source_path"]
                 and hashes[name] == config[role + "_source_sha256"], "invalid " + role)
        roles[name] = role

    subjects, configuration = [], []
    for name, digest in hashes.items():
        item = {"path": name, "sha256": digest}
        if name.endswith(".lean") and name != "lakefile.lean":
            subjects.append(dict(item, role=roles.get(name, "source")))
        else:
            configuration.append(item)
    report_hash = hashlib.sha256(raw).hexdigest()
    provenance = {"producer": "AXIOM", "producer_version": __version__}
    if source_commit is not None:
        _require(re.fullmatch("[0-9a-f]{40}", source_commit), "expected full AXIOM commit SHA")
        provenance.update(source_repository="https://github.com/e-gnatakis/AXIOM",
                          source_commit=source_commit)
    execution = {k: run[k] for k in ("timeout_seconds", "elapsed_seconds", "exit_code")}
    execution["sandbox"] = run["sandbox"]["mechanism"]
    record = {
        "format": "AXIOM-VERIFICATION-RECORD/0.1",
        "record_id": "cvr:lean:" + report_hash,
        "created_at": run["completed_at"],
        "claim": {
            "reference": {"kind": "library_entity", "value": claim_id},
            "statement_digest": config["challenge_source_sha256"],
            "statement_media_type": "text/x-lean",
        },
        "verification": {
            "method": "formal_proof",
            "backend": {"name": run["backend"], "version": run["backend_version"]},
            "status": run["status"], "started_at": run["started_at"],
            "completed_at": run["completed_at"], "execution": execution,
            "subject": subjects, "configuration": configuration,
            "report": {"media_type": "application/json", "sha256": report_hash},
        },
        "provenance": provenance,
        "trust_assumptions": [
            "Review the complete challenge module, selected theorem names, imports, "
            "project configuration, toolchain and permitted axioms.",
            "The supplied adapter report and its origin must be trusted independently.",
        ],
        "limitations": run["limitations"],
    }
    Draft202012Validator(json.loads(SCHEMA.read_text())).validate(record)
    return record


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("project", type=Path)
    parser.add_argument("--library-claim", required=True)
    parser.add_argument("--source-commit", help="full AXIOM producer revision, if known")
    args = parser.parse_args(argv)
    try:
        record = export_record(args.report.read_bytes(), args.project, args.library_claim,
                               source_commit=args.source_commit)
        print(json.dumps(record, indent=2, allow_nan=False))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, ValidationError) as exc:
        parser.error(f"cannot export Lean result: {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
