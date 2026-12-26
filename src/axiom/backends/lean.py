"""Sandboxed Lean proof comparison through Lake's built-in comparator.

This adapter never invokes a shell and never disables Lake's sandbox. It requires
Linux + bubblewrap, a clean Lake workspace, a pinned Lean 4.37.0 toolchain, and
a trusted challenge/configuration. It reports comparator acceptance separately
from any AXIOM claim outcome.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

PINNED_LEAN_TOOLCHAIN = "leanprover/lean4:v4.37.0"
MAX_TIMEOUT_SECONDS = 86_400
MAX_OUTPUT_BYTES = 16 * 1024 * 1024
SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
MODULE_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*$")


class LeanAdapterError(ValueError):
    """Raised when a Lean project does not meet the adapter's safety contract."""


def _load_json(text: str):
    """Refuse ambiguous objects before a last-key-wins decoder loses evidence."""
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("duplicate JSON key")
        return obj

    def invalid(value):
        raise ValueError(f"invalid JSON number {value}")

    return json.loads(text, object_pairs_hook=unique, parse_constant=invalid)


def _sha256_file(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def _source_manifest(root: Path) -> list[dict[str, Any]]:
    """Hash local Lean sources and project/lock/config files deterministically."""
    records: list[dict[str, Any]] = []
    included_names = {
        "lean-toolchain",
        "lake-manifest.json",
        "comparator.json",
        "lakefile.toml",
        "lakefile.lean",
    }
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if any(part in {".git", ".lake"} for part in relative.parts):
            continue
        if path.is_symlink():
            raise LeanAdapterError(f"symlink in Lean project is not allowed: {relative.as_posix()}")
        if not path.is_file():
            continue
        if path.suffix != ".lean" and path.suffix not in {".json", ".toml"} and path.name not in included_names:
            continue
        digest, size = _sha256_file(path)
        records.append({"path": relative.as_posix(), "sha256": digest, "bytes": size})
    if not records:
        raise LeanAdapterError("Lean project contains no source or configuration files")
    return records


def _manifest_digest(records: list[dict[str, Any]]) -> str:
    payload = json.dumps(records, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _module_file(root: Path, module: str) -> Path:
    if not isinstance(module, str) or not MODULE_PATTERN.fullmatch(module):
        raise LeanAdapterError(f"invalid Lean module name: {module!r}")
    path = root.joinpath(*module.split(".")).with_suffix(".lean")
    if path.is_symlink() or not path.is_file():
        raise LeanAdapterError(f"Lean module source is missing or not a regular file: {path.relative_to(root)}")
    return path


def _canonical_config_path(config_file: str) -> PurePosixPath:
    relative = PurePosixPath(config_file)
    if (relative.is_absolute() or not relative.parts
            or relative.as_posix() != config_file
            or "\\" in config_file
            or any(part in {"", ".", "..", ".git", ".lake"} for part in relative.parts)):
        raise LeanAdapterError("config_file must be a canonical safe relative path inside the project")
    return relative


def _load_comparator_config(root: Path, config_file: str, *, expected_sha256: str | None = None) -> dict[str, Any]:
    relative = _canonical_config_path(config_file)
    path = root.joinpath(*relative.parts)
    if (any(root.joinpath(*relative.parts[:i]).is_symlink()
            for i in range(1, len(relative.parts) + 1)) or not path.is_file()):
        raise LeanAdapterError(f"comparator config is missing or unsafe: {config_file}")
    try:
        raw = path.read_bytes()
        if expected_sha256 is not None and hashlib.sha256(raw).hexdigest() != expected_sha256:
            raise LeanAdapterError("comparator configuration changed during preflight")
        config = _load_json(raw.decode("utf-8"))
    except (OSError, ValueError) as exc:
        raise LeanAdapterError(f"cannot read comparator config {config_file}: {exc}") from exc
    if not isinstance(config, dict):
        raise LeanAdapterError("comparator config must be a JSON object")
    required = ("challenge_module", "solution_module", "theorem_names", "permitted_axioms")
    missing = [key for key in required if key not in config]
    if missing:
        raise LeanAdapterError(f"comparator config is missing required fields: {', '.join(missing)}")
    _module_file(root, config["challenge_module"])
    _module_file(root, config["solution_module"])
    if not isinstance(config["theorem_names"], list) or not config["theorem_names"] or not all(
        isinstance(name, str) and name.strip() for name in config["theorem_names"]
    ):
        raise LeanAdapterError("theorem_names must be a non-empty array of non-empty strings")
    if not isinstance(config["permitted_axioms"], list) or not all(
        isinstance(name, str) and name.strip() for name in config["permitted_axioms"]
    ):
        raise LeanAdapterError("permitted_axioms must be an array of non-empty strings")
    if "sorryAx" in config["permitted_axioms"]:
        raise LeanAdapterError("sorryAx is never permitted for a submitted Lean solution")
    return config


def _project_inputs(
    project_path: Path, config_file: str, *, require_clean: bool
) -> tuple[Path, dict[str, Any], list[dict[str, Any]], str]:
    """Read project and selected config without calling Lake or any other executable."""
    _canonical_config_path(config_file)
    if project_path.is_symlink():
        raise LeanAdapterError("Lean project root must not be a symlink")
    try:
        root = project_path.resolve(strict=True)
    except OSError as exc:
        raise LeanAdapterError(f"Lean project directory cannot be resolved: {exc}") from exc
    if not root.is_dir():
        raise LeanAdapterError("Lean project path must be a directory")
    if require_clean and ((root / ".lake").exists() or (root / ".lake").is_symlink()):
        raise LeanAdapterError("Lake workspace must be clean: remove the existing .lake directory before verification")
    if not (root / "lean-toolchain").is_file() or (root / "lean-toolchain").is_symlink():
        raise LeanAdapterError("Lean project must contain a regular lean-toolchain file")
    toolchain = (root / "lean-toolchain").read_text(encoding="utf-8").strip()
    if toolchain != PINNED_LEAN_TOOLCHAIN:
        raise LeanAdapterError(
            f"unsupported Lean toolchain {toolchain!r}; AXIOM v0.1 requires {PINNED_LEAN_TOOLCHAIN!r}"
        )
    if not ((root / "lakefile.toml").is_file() or (root / "lakefile.lean").is_file()):
        raise LeanAdapterError("Lean project must contain lakefile.toml or lakefile.lean")
    if not (root / "lake-manifest.json").is_file() or (root / "lake-manifest.json").is_symlink():
        raise LeanAdapterError("Lean project must contain a generated lake-manifest.json")
    try:
        _load_json((root / "lake-manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise LeanAdapterError(f"lake-manifest.json is not valid JSON: {exc}") from exc
    records = _source_manifest(root)
    config_hash = next((entry["sha256"] for entry in records if entry["path"] == config_file), None)
    if config_hash is None:
        raise LeanAdapterError("selected comparator configuration is not covered by the source manifest")
    config = _load_comparator_config(root, config_file, expected_sha256=config_hash)
    return root, config, records, toolchain


def _preflight(
    project_path: Path, config_file: str, lake_executable: str
) -> tuple[Path, str, dict[str, Any], list[dict[str, Any]], str]:
    if platform.system() != "Linux":
        raise LeanAdapterError("Lean comparator v0.1 requires Linux for Lake's bubblewrap sandbox")
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        raise LeanAdapterError("refusing to run Lean comparator as root or another privileged user")
    root, config, records, toolchain = _project_inputs(project_path, config_file, require_clean=True)
    if shutil.which("bwrap") is None:
        raise LeanAdapterError("bubblewrap (bwrap) is required; the adapter never disables Lake's sandbox")
    lake_path = shutil.which(lake_executable)
    if lake_path is None:
        raise LeanAdapterError(f"Lake executable not found on PATH: {lake_executable}")
    return root, lake_path, config, records, toolchain


def inspect_lean_project(project_path: Path | str, *, config_file: str = "comparator.json") -> dict[str, Any]:
    """Measure inputs for review without executing a proof or checking environment availability."""
    root, config, records, toolchain = _project_inputs(Path(project_path), config_file, require_clean=False)
    hashes = {entry["path"]: entry["sha256"] for entry in records}
    _validate_pinnable_dependencies(root, hashes["lake-manifest.json"])
    return {
        "format": "AXIOM-LEAN-PROJECT-INSPECTION/0.1",
        "status": "INSPECTED",
        "project_source_manifest_sha256": _manifest_digest(records),
        "project_source_manifest": records,
        "comparator_config": {"path": config_file, "sha256": hashes[config_file],
                              **{k: config[k] for k in ("challenge_module", "solution_module",
                                                        "theorem_names", "permitted_axioms")}},
        "toolchain": toolchain,
        "workspace_clean": not ((root / ".lake").exists() or (root / ".lake").is_symlink()),
        "proofs_executed": False,
        "execution_environment_checked": False,
        "independent_pins_checked": False,
        "producer_authenticated": False,
        "truth_established": False,
        "scope": "Local source and configuration measurements only; review independently before supplying pins.",
    }


def _validate_input_pins(project_pin: str | None, config_pin: str | None) -> None:
    if (project_pin is None) != (config_pin is None):
        raise LeanAdapterError("expected project manifest and configuration SHA-256 pins must be supplied together")
    for pin in (project_pin, config_pin):
        if pin is not None and (not isinstance(pin, str) or not SHA256_PATTERN.fullmatch(pin)):
            raise LeanAdapterError("expected SHA-256 pins must be 64 lowercase hexadecimal characters")


def _validate_pinnable_dependencies(root: Path, expected_sha256: str) -> None:
    """Refuse dependency kinds the local source pin cannot bound."""
    path = root / "lake-manifest.json"
    if path.is_symlink() or not path.is_file():
        raise LeanAdapterError("pinned Lake manifest must be a regular file")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise LeanAdapterError("Lake manifest changed during pinned input validation")
    manifest = _load_json(raw.decode("utf-8"))
    packages = manifest.get("packages") if isinstance(manifest, dict) else None
    if not isinstance(packages, list):
        raise LeanAdapterError("pinned Lake manifest must contain a packages array")
    for package in packages:
        if not isinstance(package, dict):
            raise LeanAdapterError("malformed package in pinned Lake manifest")
        if package.get("type") == "path":
            raise LeanAdapterError("path dependencies are unsupported for paired input pins")
        if package.get("type") != "git":
            raise LeanAdapterError("unknown or malformed dependency type in pinned Lake manifest")
        revision = package.get("rev")
        if not isinstance(revision, str) or not re.fullmatch("[0-9a-f]{40}", revision):
            raise LeanAdapterError("pinned git dependency requires a full commit revision")


def _read_output(handle: Any) -> tuple[str, bool]:
    handle.seek(0)
    raw = handle.read(MAX_OUTPUT_BYTES + 1)
    truncated = len(raw) > MAX_OUTPUT_BYTES
    return raw[:MAX_OUTPUT_BYTES].decode("utf-8", errors="replace"), truncated


PARANOID_KERNELS = frozenset({
    "Lean default", "Lean paranoid", "nanoda", "lean4lean", "con-leche", "con-ron",
})
PREPARATION = ("resolve_dependencies", "build_challenge", "build_solution",
               "export_challenge", "export_solution")


def comparator_status(exit_code: int, result: dict[str, Any],
                      config: dict[str, Any] | None = None) -> str:
    """Fail closed for incomplete or contradictory Lake 4.37 paranoid reports."""
    unknown = "INCONCLUSIVE"
    if (type(exit_code) is not int or not isinstance(result, dict)
            or result.get("version") != "0.1.0" or result.get("sandboxed") is not True
            or not isinstance(config, dict)):
        return unknown
    stages = result.get("report")
    if not isinstance(stages, dict):
        return unknown
    actual = stages.get("config")
    keys = ("challenge_module", "solution_module", "theorem_names", "permitted_axioms")
    if (not isinstance(actual, dict) or actual.get("definition_names") not in (None, [])
            or any(key not in config or actual.get(key) != config[key] for key in keys)):
        return unknown

    def judgement(stage):
        return stage.get("judgement") if isinstance(stage, dict) else None

    if any(judgement(stages.get(name)) != "success" for name in PREPARATION):
        return unknown
    kernels = stages.get("kernel_reports")
    if not isinstance(kernels, dict) or kernels.keys() != PARANOID_KERNELS:
        return unknown
    outcomes = [judgement(item) for item in kernels.values()]
    statement = judgement(stages.get("compare_statements"))
    axioms = judgement(stages.get("check_axioms"))
    verdict = result.get("judgement")
    if (exit_code == 0 and verdict == "accepted" and statement == axioms == "success"
            and all(value == "success" for value in outcomes)):
        return "ACCEPTED"
    # Policy rejection can short-circuit the subsequent checks, never a build failure.
    rejected = ((statement == "failure" and axioms in ("skipped", "success", "failure"))
                or (statement == "success" and axioms == "failure"))
    if (exit_code == 1 and verdict in ("failure", "rejected") and rejected
            and all(value in ("success", "skipped") for value in outcomes)):
        return "REJECTED"
    return unknown


def verify_lean_project(
    project_path: Path | str,
    *,
    config_file: str = "comparator.json",
    timeout_seconds: int = 3_600,
    lake_executable: str = "lake",
    expected_project_manifest_sha256: str | None = None,
    expected_config_sha256: str | None = None,
) -> dict[str, Any]:
    """Run Lake comparator with paranoid external checkers inside its sandbox.

    The project must have a pinned Lean 4.37.0 toolchain, a generated
    lake-manifest.json, and no pre-existing .lake directory. The trusted
    challenge and its transitive imports must be reviewed separately.
    """
    if not isinstance(timeout_seconds, int) or isinstance(timeout_seconds, bool) or not 1 <= timeout_seconds <= MAX_TIMEOUT_SECONDS:
        raise LeanAdapterError(f"timeout_seconds must be an integer from 1 to {MAX_TIMEOUT_SECONDS}")
    _validate_input_pins(expected_project_manifest_sha256, expected_config_sha256)
    root, lake_path, config, before_manifest, toolchain = _preflight(
        Path(project_path), config_file, lake_executable
    )
    before_digest = _manifest_digest(before_manifest)
    source_hashes = {item["path"]: item["sha256"] for item in before_manifest}
    if expected_project_manifest_sha256 is not None:
        if before_digest != expected_project_manifest_sha256:
            raise LeanAdapterError(f"project source manifest differs from expected SHA-256 (observed {before_digest})")
        if source_hashes[config_file] != expected_config_sha256:
            raise LeanAdapterError(f"selected comparator configuration differs from expected SHA-256 (observed {source_hashes[config_file]})")
        _validate_pinnable_dependencies(root, source_hashes["lake-manifest.json"])
    challenge_source_path = "/".join(config["challenge_module"].split(".")) + ".lean"
    solution_source_path = "/".join(config["solution_module"].split(".")) + ".lean"
    command = [lake_path, "comparator", "--paranoid", "--json"]
    if config_file != "comparator.json":
        command.append(f"--config={config_file}")

    started_at = datetime.now(timezone.utc).isoformat()
    started_clock = time.monotonic()
    timed_out = False
    process_error: str | None = None
    exit_code = 2

    with tempfile.TemporaryFile() as stdout_file, tempfile.TemporaryFile() as stderr_file:
        try:
            process = subprocess.Popen(
                command,
                cwd=root,
                stdout=stdout_file,
                stderr=stderr_file,
                start_new_session=True,
            )
            try:
                exit_code = process.wait(timeout=timeout_seconds)
            except subprocess.TimeoutExpired:
                timed_out = True
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                exit_code = process.wait()
        except OSError as exc:
            process_error = f"could not start Lake comparator: {exc}"

        stdout, stdout_truncated = _read_output(stdout_file)
        stderr, stderr_truncated = _read_output(stderr_file)

    elapsed = round(time.monotonic() - started_clock, 3)
    completed_at = datetime.now(timezone.utc).isoformat()
    try:
        after_manifest = _source_manifest(root)
        after_digest = _manifest_digest(after_manifest)
    except LeanAdapterError as exc:
        after_digest = None
        process_error = process_error or str(exc)

    if after_digest != before_digest:
        process_error = process_error or "Lean project source/configuration files changed during verification"

    comparator_report: dict[str, Any] | None = None
    if not timed_out and not stdout_truncated:
        try:
            parsed = _load_json(stdout)
            if isinstance(parsed, dict):
                comparator_report = parsed
        except ValueError:
            pass

    status = "INCONCLUSIVE"
    if not (process_error or timed_out or stdout_truncated or comparator_report is None):
        status = comparator_status(exit_code, comparator_report, config)
        if status == "INCONCLUSIVE":
            process_error = "no reliable comparator verdict; inspect the individual stage reports"

    return {
        "format": "AXIOM-LEAN-COMPARATOR-RESULT/0.1",
        "backend": "Lean Lake comparator",
        "backend_version": toolchain,
        "mode": "paranoid",
        "status": status,
        "claim_outcome": None,
        "axiom_outcome": None,
        "scope": "The named solution theorems are compared with the trusted challenge statements, checked against the declared permitted-axiom list, and replayed by Lean's kernel and the paranoid external checkers bundled with this toolchain.",
        "project_source_manifest_sha256": before_digest,
        "project_source_manifest": before_manifest,
        **({"input_pins": {
            "expected_project_manifest_sha256": expected_project_manifest_sha256,
            "expected_config_sha256": expected_config_sha256,
            "matched_before_execution": True,
        }} if expected_project_manifest_sha256 is not None else {}),
        "toolchain": toolchain,
        "lake_executable_path": lake_path,
        "lake_manifest_sha256": source_hashes.get("lake-manifest.json"),
        "comparator_config": {
            "path": config_file,
            "sha256": source_hashes.get(config_file),
            "challenge_module": config["challenge_module"],
            "challenge_source_path": challenge_source_path,
            "challenge_source_sha256": source_hashes.get(challenge_source_path),
            "solution_source_path": solution_source_path,
            "solution_source_sha256": source_hashes.get(solution_source_path),
            "solution_module": config["solution_module"],
            "theorem_names": config["theorem_names"],
            "permitted_axioms": config["permitted_axioms"],
        },
        "sandbox": {"required": True, "available": True, "mechanism": "Lake comparator bubblewrap sandbox"},
        "command": ["lake", "comparator", "--paranoid", "--json"] + (
            [f"--config={config_file}"] if config_file != "comparator.json" else []
        ),
        "exit_code": exit_code,
        "timeout_seconds": timeout_seconds,
        "elapsed_seconds": elapsed,
        "started_at": started_at,
        "completed_at": completed_at,
        "comparator_report": comparator_report,
        "stderr": stderr[-16_384:],
        "stdout_truncated": stdout_truncated,
        "stderr_truncated": stderr_truncated,
        "error": (
            "verification timed out"
            if timed_out
            else process_error
            or ("comparator output was truncated" if stdout_truncated else None)
            or ("comparator did not return a valid JSON report" if comparator_report is None else None)
        ),
        "limitations": [
            "ACCEPTED means the named Lean statements match the trusted challenge and pass the declared axiom policy and configured kernels; it is not an AXIOM claim verdict.",
            "The challenge statements, lakefile, manifest, and all transitive challenge imports must be trusted and reviewed for intended meaning.",
            "The result does not establish that a formal theorem statement captures the intended informal or scientific claim.",
            "The adapter requires Linux, bubblewrap, a non-privileged user, a clean Lake workspace, and the pinned Lean toolchain.",
            "The timeout is a wall-clock bound; deployments handling hostile submissions should also enforce OS-level CPU and memory quotas.",
            "The local source manifest hashes Lean sources and project/lock/config files; dependency revisions are pinned by lake-manifest.json.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run sandboxed Lean proof comparison through AXIOM.")
    parser.add_argument("project", type=Path, help="Lake project containing challenge, solution, and comparator config")
    parser.add_argument("--config", default="comparator.json", help="trusted comparator JSON config path within project")
    parser.add_argument("--timeout-seconds", type=int, default=3_600, help="wall-clock timeout (1–86400 seconds)")
    parser.add_argument("--inspect", action="store_true", help="measure local inputs only; never execute Lake")
    parser.add_argument("--expected-project-manifest-sha256", help="independently reviewed project manifest SHA-256")
    parser.add_argument("--expected-config-sha256", help="independently reviewed active configuration SHA-256")
    args = parser.parse_args(argv)
    if args.inspect:
        if args.expected_project_manifest_sha256 is not None or args.expected_config_sha256 is not None:
            parser.error("--inspect measures local inputs only; use paired expected pins in execution mode")
        try:
            print(json.dumps(inspect_lean_project(args.project, config_file=args.config), indent=2))
        except (LeanAdapterError, OSError, ValueError) as exc:
            print(json.dumps({"format": "AXIOM-LEAN-PROJECT-INSPECTION/0.1", "status": "ERROR",
                              "proofs_executed": False, "error": str(exc)}, indent=2))
            return 2
        return 0
    try:
        report = verify_lean_project(
            args.project,
            config_file=args.config,
            timeout_seconds=args.timeout_seconds,
            expected_project_manifest_sha256=args.expected_project_manifest_sha256,
            expected_config_sha256=args.expected_config_sha256,
        )
    except (LeanAdapterError, OSError, ValueError) as exc:
        print(json.dumps({
            "format": "AXIOM-LEAN-COMPARATOR-RESULT/0.1",
            "backend": "Lean Lake comparator",
            "backend_version": PINNED_LEAN_TOOLCHAIN,
            "status": "INCONCLUSIVE",
            "error": str(exc),
            "claim_outcome": None,
            "axiom_outcome": None,
        }, indent=2))
        return 2
    print(json.dumps(report, indent=2))
    return {"ACCEPTED": 0, "REJECTED": 1, "INCONCLUSIVE": 2}[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
