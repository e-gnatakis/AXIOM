"""Rerun an independently pinned, dependency-free Lean archive without network."""
import argparse
import json
from importlib.util import find_spec
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import signal
import subprocess
import sys
import tempfile

from jsonschema import ValidationError

from axiom.backends.lean import PINNED_LEAN_TOOLCHAIN, _manifest_digest, _load_json, PARANOID_KERNELS, PREPARATION
from axiom.exact import digest
from axiom.exact_cli import _read_local
from axiom.lean_record import export_record
from axiom.lean_recheck import recheck
from axiom.safe_read import open_regular

MAX_PROJECT_BYTES = 16 * 1024 * 1024
MAX_FILES = 256
MAX_TIMEOUT_SECONDS = 600


def require_pin(raw, pin, label):
    if not isinstance(pin, str) or not re.fullmatch(r"[a-f0-9]{64}", pin) or digest(raw) != pin:
        raise ValueError(f"{label} bytes differ from independent SHA-256 pin")


def portable(path):
    if (not isinstance(path, str) or not path or "\\" in path or ":" in path
            or any(ord(c) < 32 for c in path) or any(p in ("", ".", "..") for p in path.split("/"))):
        raise ValueError("unsafe archive source path")
    pure = PurePosixPath(path)
    if pure.is_absolute() or any(p == ".lake" or p == ".git" for p in pure.parts):
        raise ValueError("unsafe archive source path")
    return pure


def copy_snapshot(project, manifest, manifest_pin, target):
    """Materialize only independently pinned regular project files, never build state."""
    if project.is_symlink() or not project.is_dir():
        raise ValueError("expected local archive project directory")
    project = project.resolve(strict=True)
    if not isinstance(manifest, list) or not 1 <= len(manifest) <= MAX_FILES:
        raise ValueError("unsupported archive file count")
    entries, dirs, total = {}, set(), 0
    for item in manifest:
        if not isinstance(item, dict) or set(item) != {"path", "bytes", "sha256"}:
            raise ValueError("malformed source manifest entry")
        name, size, pin = item["path"], item["bytes"], item["sha256"]
        path = portable(name)
        if name in entries or type(size) is not int or size < 0 or not isinstance(pin, str) or not re.fullmatch(r"[a-f0-9]{64}", pin):
            raise ValueError("duplicate or malformed archive source entry")
        if not (path.suffix == ".lean" and path.name != "lakefile.lean"
                or path.as_posix() in ("lakefile.toml", "lake-manifest.json", "lean-toolchain")
                or re.fullmatch(r"comparator(?:-[A-Za-z0-9_-]+)?\.json", path.as_posix())):
            raise ValueError("unsupported project file; only dependency-free reviewed TOML, Lean source and comparator configs")
        total += size
        if total > MAX_PROJECT_BYTES:
            raise ValueError("archive source exceeds local byte bound")
        entries[name] = item
        dirs.update(p.as_posix() for p in path.parents if p != PurePosixPath("."))
    if not isinstance(manifest_pin, str) or _manifest_digest(manifest) != manifest_pin:
        raise ValueError("source manifest differs from independently reviewed digest")
    observed = set()
    for current, subdirs, files in os.walk(project, followlinks=False):
        for name in subdirs:
            child = Path(current) / name
            if child.is_symlink() or child.relative_to(project).as_posix() not in dirs:
                raise ValueError("archive contains unexpected directory or symlink")
        for name in files:
            child = Path(current) / name
            key = child.relative_to(project).as_posix()
            if key not in entries or child.is_symlink() or not child.is_file():
                raise ValueError("archive contains unexpected or nonregular file")
            observed.add(key)
    if observed != set(entries):
        raise ValueError("archive is missing pinned source files")
    target.mkdir(exist_ok=False)
    for name, item in entries.items():
        path = project / name
        with open_regular(path) as stream:
            raw = stream.read(item["bytes"] + 1)
        if len(raw) != item["bytes"]:
            raise ValueError("archive source size differs from manifest")
        require_pin(raw, item["sha256"], "archive source")
        output = target / name
        output.parent.mkdir(exist_ok=True, parents=True)
        output.write_bytes(raw)


def review_layout(project, config):
    """Reject project build scripts, dependencies, custom checker paths and other configs."""
    try:
        import tomllib
    except ImportError as exc:
        raise ValueError("Lean archive replay requires Python 3.11+ for strict TOML parsing") from exc
    layout = tomllib.loads((project / "lakefile.toml").read_text())
    ident = r"[A-Za-z_][A-Za-z0-9_]*"
    if (set(layout) != {"name", "version", "defaultTargets", "lean_lib"}
            or not isinstance(layout["name"], str) or not re.fullmatch(ident, layout["name"])
            or not isinstance(layout["version"], str) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", layout["version"])
            or not isinstance(layout["lean_lib"], list) or not layout["lean_lib"]):
        raise ValueError("unsupported Lake TOML configuration")
    libraries = []
    for lib in layout["lean_lib"]:
        if (not isinstance(lib, dict) or set(lib) != {"name"} or not isinstance(lib["name"], str)
                or not re.fullmatch(ident, lib["name"]) or lib["name"] in libraries):
            raise ValueError("unsupported Lake library configuration")
        libraries.append(lib["name"])
    targets = layout["defaultTargets"]
    if not isinstance(targets, list) or any(not isinstance(x, str) for x in targets) or set(targets) != set(libraries) or len(targets) != len(libraries):
        raise ValueError("unsupported Lake targets")
    lock = _load_json((project / "lake-manifest.json").read_text())
    # Lean 4.37's Manifest.version is 1.3.0 (adds only a path-dependency
    # entry field); the reviewed historical archive has 1.2.0. Both are
    # accepted only with the same exact dependency-free six-field shape.
    # https://github.com/leanprover/lean4/blob/v4.37.0/src/lake/Lake/Load/Manifest.lean
    if (not isinstance(lock, dict) or lock.get("fixedToolchain") is not False
            or lock.get("version") not in ("1.2.0", "1.3.0")
            or lock != {"version": lock["version"], "packagesDir": ".lake/packages", "packages": [],
                        "name": layout["name"], "lakeDir": ".lake", "fixedToolchain": False}):
        raise ValueError("expected dependency-free pinned Lake manifest")
    settings = _load_json((project / portable(config)).read_text())
    if (not isinstance(settings, dict) or set(settings) !=
            {"challenge_module", "solution_module", "theorem_names", "permitted_axioms"}
            or any(settings[k] not in libraries for k in ("challenge_module", "solution_module"))):
        raise ValueError("unsupported comparator configuration")


def prepare_archive(args, target):
    if args.expect_status not in ("ACCEPTED", "REJECTED"):
        raise ValueError("expect a decisive archived comparator outcome")
    record, report, bindings = [_read_local(getattr(args, name)) for name in ("record", "report", "bindings")]
    for raw, name in ((record, "record"), (report, "report"), (bindings, "bindings")):
        require_pin(raw, getattr(args, name + "_sha256"), name)
    archived = _load_json(report.decode("utf-8"))
    copy_snapshot(args.project, archived["project_source_manifest"], args.project_manifest_sha256, target)
    review_layout(target, archived["comparator_config"]["path"])
    offline = recheck(record, report, target, bindings, args.library_claim,
                      source_commit=args.source_commit, report_sha256=args.report_sha256)
    if offline["recorded_status"] != args.expect_status:
        raise ValueError("archived outcome differs from independent expectation")
    return archived, offline


def trusted_worker_pythonpath():
    """Use only the resolved parent interpreter's installed AXIOM/dependency roots."""
    roots = [Path(__file__).resolve().parent.parent]
    # The caller already trusts the installed Python runtime and package dependencies;
    # clearing HOME hides a pip user-site install in the isolated worker.
    for name in ("jsonschema", "attr", "attrs", "referencing", "rpds",
                 "jsonschema_specifications", "typing_extensions"):
        spec = find_spec(name)
        if spec is None or spec.origin in (None, "built-in", "frozen"):
            continue
        origin = Path(spec.origin).resolve(strict=True)
        root = origin.parent.parent if spec.submodule_search_locations is not None else origin.parent
        if root not in roots:
            roots.append(root)
    return os.pathsep.join(map(str, roots))


def inconclusive_diagnostic(report, scratch):
    """Bound and redact failure diagnostics; never create a success envelope."""
    def clipped(value, limit=500):
        text = str(value)[:limit]
        for path, replacement in ((str(scratch), "<scratch>"),
                                  (str(report.get("lake_executable_path", "")), "<lake>")):
            if path:
                text = text.replace(path, replacement)
        text = re.sub(r"https?://[^\s\"]+", "<url>", text)
        text = re.sub(r"(?i)(authorization|token|password|secret)([=:]\s*)[^\s,;]+",
                      r"\1\2<redacted>", text)
        return text
    data = {"error": clipped(report.get("error")),
            "exit_code": report.get("exit_code"),
            "stderr": clipped(report.get("stderr"), 1600)}
    comparator = report.get("comparator_report")
    stages = comparator.get("report") if isinstance(comparator, dict) else None
    if isinstance(stages, dict):
        marks, failed = {}, {}
        for name in (*PREPARATION, "compare_statements", "check_axioms"):
            stage = stages.get(name)
            if isinstance(stage, dict):
                marks[name] = stage.get("judgement")
                if stage.get("judgement") not in ("success", "skipped"):
                    failed[name] = clipped(json.dumps(stage, ensure_ascii=True), 1200)
        kernels = stages.get("kernel_reports")
        if isinstance(kernels, dict):
            marks["kernel_reports"] = {name: kernels[name].get("judgement")
                for name in sorted(PARANOID_KERNELS) if isinstance(kernels.get(name), dict)}
        data.update(judgements=marks, failed_stages=failed)
    return json.dumps(data, ensure_ascii=True)[:6500]


def run_isolated(args, project, config):
    """Run an actual comparator inside a network-isolated outer bubblewrap process."""
    if type(args.timeout_seconds) is not int or not 1 <= args.timeout_seconds <= MAX_TIMEOUT_SECONDS:
        raise ValueError("expected timeout between 1 and 600 seconds")
    lake = Path(args.lake_executable)
    if not lake.is_absolute() or not lake.is_file():
        raise ValueError("INCONCLUSIVE: trusted installed Lake binary unavailable")
    lake = lake.resolve(strict=True)
    lean = lake.with_name("lean")
    if not lean.is_file() or not os.access(lean, os.X_OK) or not os.access(lake, os.X_OK):
        raise ValueError("INCONCLUSIVE: trusted installed Lean toolchain unavailable")
    bwrap = shutil.which("bwrap")
    if bwrap is None or os.geteuid() == 0:
        raise ValueError("INCONCLUSIVE: nonprivileged bubblewrap sandbox unavailable")
    scratch = project.parent.resolve(strict=True)
    command = [bwrap, "--unshare-net", "--unshare-pid", "--die-with-parent",
               "--ro-bind", "/", "/", "--bind", str(scratch), str(scratch),
               "--proc", "/proc", "--dev", "/dev", "--clearenv",
               "--setenv", "PATH", str(lake.parent) + ":/usr/bin:/bin",
               "--setenv", "HOME", str(scratch), "--setenv", "TMPDIR", str(scratch),
               "--setenv", "LANG", "C.UTF-8", "--setenv", "PYTHONDONTWRITEBYTECODE", "1",
               "--setenv", "PYTHONNOUSERSITE", "1", "--setenv", "PYTHONPATH", trusted_worker_pythonpath()]
    command += ["--chdir", str(project), sys.executable, "-m", "axiom.lean_archive_worker",
                str(project), str(lake), config, str(args.timeout_seconds)]
    with tempfile.TemporaryFile(dir=scratch) as out, tempfile.TemporaryFile(dir=scratch) as err:
        try:
            process = subprocess.Popen(command, stdout=out, stderr=err, start_new_session=True)
            try:
                code = process.wait(timeout=args.timeout_seconds + 30)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
                raise ValueError("INCONCLUSIVE: isolated comparator deadline exceeded")
        except OSError as exc:
            raise ValueError(f"INCONCLUSIVE: isolated comparator unavailable: {exc}") from exc
        out.seek(0)
        raw = out.read(MAX_PROJECT_BYTES + 1)
        err.seek(0)
        diagnostic = err.read(2048).decode("utf-8", errors="replace")
    if code != 0 or len(raw) > MAX_PROJECT_BYTES:
        raise ValueError(f"INCONCLUSIVE: required network-isolated replay failed: {diagnostic.strip()}")
    worker = _load_json(raw.decode("utf-8"))
    if (not isinstance(worker, dict)
            or set(worker) != {"format", "lean_version", "lake_version", "adapter_report"}
            or worker["format"] != "AXIOM-LEAN-ARCHIVE-WORKER/0.1"
            or not isinstance(worker["lean_version"], str)
            or not isinstance(worker["lake_version"], str)
            or not re.search(r"\bversion 4\.37\.0(?=[, )]|$)", worker["lean_version"])
            or not re.search(r"\bLean version 4\.37\.0(?=[, )]|$)", worker["lake_version"])):
        raise ValueError("INCONCLUSIVE: invalid installed toolchain version report from isolated worker")
    report = worker["adapter_report"]
    if report["status"] not in ("ACCEPTED", "REJECTED"):
        raise ValueError("INCONCLUSIVE: no decisive live comparator result: " + inconclusive_diagnostic(report, scratch))
    return report, {"lean": worker["lean_version"], "lake": worker["lake_version"]}


def replay(args):
    if args.output_dir.exists() or args.output_dir.is_symlink():
        raise ValueError("choose a new output directory")
    with tempfile.TemporaryDirectory(prefix="axiom-lean-replay-") as work:
        project = Path(work) / "project"
        archived, offline = prepare_archive(args, project)
        fresh, versions = run_isolated(args, project, archived["comparator_config"]["path"])
        if (fresh["status"] != args.expect_status
                or fresh["project_source_manifest_sha256"] != args.project_manifest_sha256
                or fresh["comparator_config"] != archived["comparator_config"]):
            raise ValueError("live comparator outcome or source/config differs from reviewed archive")
        report = (json.dumps(fresh, indent=2, allow_nan=False) + "\n").encode()
        record = export_record(report, project, args.library_claim, source_commit=args.replay_source_commit)
        record_raw = (json.dumps(record, indent=2, allow_nan=False) + "\n").encode()
        stages = fresh["comparator_report"]["report"]
        # The existing exporter validates the complete fresh comparator report including all six kernels.
        kernels = {name: stages["kernel_reports"][name]["judgement"] for name in sorted(PARANOID_KERNELS)}
        args.output_dir.mkdir(exist_ok=False)
        (args.output_dir / "adapter.json").write_bytes(report)
        (args.output_dir / "record.json").write_bytes(record_raw)
    return {
        "format": "AXIOM-LEAN-ARCHIVE-REPLAY/0.1",
        "historical_recheck_consistent": offline["consistent"],
        "historical_recorded_status": offline["recorded_status"],
        "fresh_status": fresh["status"],
        "actual_comparator_executed": True,
        "outer_network_isolation_required": True,
        "installed_toolchain_versions": versions,
        "preparation_judgements": {name: stages[name]["judgement"] for name in PREPARATION},
        "statement_judgement": stages["compare_statements"]["judgement"],
        "axiom_judgement": stages["check_axioms"]["judgement"],
        "kernel_judgements": kernels,
        "all_six_kernels_accepted": fresh["status"] == "ACCEPTED",
        "policy_rejection": fresh["status"] == "REJECTED",
        "archived_record_sha256": args.record_sha256,
        "archived_report_sha256": args.report_sha256,
        "bindings_sha256": args.bindings_sha256,
        "project_manifest_sha256": args.project_manifest_sha256,
        "fresh_report_sha256": digest(report),
        "fresh_record_sha256": digest(record_raw),
        "fresh_record_id": record["record_id"],
        "producer_authenticated": False,
        "truth_established": False,
        "canonical_promotion_authorized": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("project", type=Path)
    parser.add_argument("--bindings", type=Path, required=True)
    for name in ("record-sha256", "report-sha256", "bindings-sha256", "project-manifest-sha256", "library-claim"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--source-commit")
    parser.add_argument("--replay-source-commit")
    parser.add_argument("--expect-status", choices=("ACCEPTED", "REJECTED"), required=True)
    parser.add_argument("--lake-executable", type=Path, required=True, help="trusted installed direct Lake binary")
    parser.add_argument("--timeout-seconds", type=int, default=300)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = replay(args)
        output = json.dumps(result, indent=2, allow_nan=False)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, ValidationError, RecursionError) as exc:
        parser.error(f"Lean archive replay failed: {exc}")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
