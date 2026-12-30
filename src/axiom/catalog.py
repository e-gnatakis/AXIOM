"""Discover native AXIOM profiles and diagnose a local installation without executing user artifacts."""
import argparse
from importlib import metadata
from pathlib import Path
import subprocess
import sys
import tempfile

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError

from axiom.exact import digest, encoded
from axiom.exact_cli import load_json
from axiom.plan_receipt import pinned_bytes

ROOT = Path(__file__).parent
CATALOG = ROOT / "profile_catalog.json"
SCHEMAS = ROOT / "schemas"
SMOKE = ROOT / "smoke"
MAX_INSPECT = 1024 * 1024
MAX_OUTPUT = 512 * 1024
SCHEMA_PINS = {
    "finite-assertion-0.1.schema.json": "1af292a1c72d4835797201d6a86a4013ac63edf5ff5125ab8e6de82ab5117129",
    "polynomial-identity-0.1.schema.json": "90570c13b8f23206efb35671e95f3d021575b8513a6598793356777fa5a3beb2",
    "polynomial-nonnegativity-0.1.schema.json": "ede1a57b7da8d7cf8d4736fb1fabdd2a4becb7d790c49a72da8cf9a498f0a9af",
    "bivariate-nonnegativity-0.1.schema.json": "fe1e5286267f7c3ddc34248f8d6a2030f56f8f5dcf821dbd256eda3ecef7735f",
    "rational-function-identity-0.1.schema.json": "8fcac43800aa237b3d04b53ec2734b6e1cd4af77b1ec7ec0ca8e886355853799",
    "rational-function-identity-certificate-0.1.schema.json": "c1ebae91ba2a4890a0c37d652654bebd9d601e1920d07db584a0301ccb700249",
}
# Trusted fixed examples, copied byte-for-byte from named public examples.
# The list, hashes, expected outcomes and modules are code-owned; never from
# the catalog JSON or a received artifact.
SMOKES = (
    ("finite-accepted.json", "d61202d4f4b768893d75e570a1686221a9270ca2100a120acb48f831735ba1a4", "finite_check", "finite-assertion-0.1.schema.json", "ACCEPTED"),
    ("finite-rejected.json", "37a70604070857aa110e83bf8a3792d35538502f3df9df55fc656d210f0befb7", "finite_check", "finite-assertion-0.1.schema.json", "REJECTED"),
    ("finite-inconclusive.json", "83ec10d074030171e93a821237e68303b1115b93d6ad4ca84139696782ea96c5", "finite_check", "finite-assertion-0.1.schema.json", "INCONCLUSIVE"),
    ("identity-distributive.json", "fd6b3d13461d6e30e7561f9ea56188b03f65f4661fba6bd515c1a52286292fc8", "polynomial_identity", "polynomial-identity-0.1.schema.json", "ACCEPTED"),
    ("identity-off-by-one.json", "b1e9006e8de73b19c956c31ac624317e97b113bc1ca3b4bd9f5e1c7b7d4d9e61", "polynomial_identity", "polynomial-identity-0.1.schema.json", "REJECTED"),
    ("interval-square.json", "9223e7d1a52349a629a715e98d8208e7d5f45b7a595f530ac97e2faa30fbecde", "bernstein_interval", "polynomial-nonnegativity-0.1.schema.json", "ACCEPTED"),
    ("box-sum-squares.json", "70f4211d9f277b4abccae4ef32f27cfd8d4c944e5c3591a243dba40719181326", "bernstein_box", "bivariate-nonnegativity-0.1.schema.json", "ACCEPTED"),
    ("function-removable-pole.json", "b73c1aa7f14ef5ff89d88f88fe799317cc552d70efb26cba6422292f6d56ad4c", "rational_function_identity", "rational-function-identity-0.1.schema.json", "ACCEPTED"),
    ("function-off-by-one.json", "c1cee19d6366d314da0cb02af457f1f17c3d9bc8abec7b4e79aac16b18e53b4e", "rational_function_identity", "rational-function-identity-0.1.schema.json", "REJECTED"),
    ("function-empty-domain.json", "84f5b76da2634caac7dfa9ce179ee4e77b5091a5f32052177bcdb4a6aa02d43e", "rational_function_identity", "rational-function-identity-0.1.schema.json", "INCONCLUSIVE"),
)
SMT_PIN = "9520194747a0b1ce0ee0d8c2c99ef73acfbd59638c9ac4cab1883c38039ad9f8"


def catalog():
    """Package-owned descriptive inventory; not executable configuration."""
    return load_json(CATALOG.read_bytes())


def inspect_artifact(path, expected):
    raw = pinned_bytes(path, expected, MAX_INSPECT)
    doc = load_json(raw)
    if not isinstance(doc, dict) or type(doc.get("format")) is not str:
        raise ValueError("expected an explicit string format in a JSON object")
    matches = [item for item in catalog()["artifacts"] if item["format"] == doc["format"]]
    if len(matches) != 1:
        raise ValueError("unrecognized or unsupported artifact format")
    item = matches[0]
    profiles = {p["command"]: p for p in catalog()["profiles"]}
    return {"format": "AXIOM-ARTIFACT-IDENTIFICATION/0.1", "status": "IDENTIFIED_FORMAT_ONLY",
            "artifact_sha256": expected, "declared_format": item["format"], "role": item["role"],
            "packaged_schema": item["schema"],
            "candidate_profiles": [profiles[command] for command in item["candidate_commands"]],
            "schema_validation_performed": False, "artifact_files_followed": False, "backend_executed": False,
            "execution_authorized": False, "scientific_truth_established": False,
            "next_step": "Review the complete artifact, choose the explicit native method, and supply independently reviewed required source, schema and evidence pins. Identification is not validation."}


def z3_status():
    try:
        import z3
        return {"status": "AVAILABLE_IMPORT_ONLY", "version": z3.get_version_string()}
    except ModuleNotFoundError as exc:
        return {"status": "NOT_INSTALLED" if exc.name == "z3" else "IMPORT_FAILED", "version": None}
    except (ImportError, OSError, AttributeError):
        return {"status": "IMPORT_FAILED", "version": None}


def installation(data):
    """Compare packaged catalog claims with actual distribution metadata and schemas."""
    expected = {p["command"]: p["entrypoint"] for p in data["profiles"]}
    try:
        dist = metadata.distribution("axiom-verification")
        installed = {ep.name: ep.value for ep in dist.entry_points if ep.group == "console_scripts"}
        version = dist.version
    except metadata.PackageNotFoundError:
        installed, version = {}, None
    entries = [{"command": name, "expected_entrypoint": target, "installed_entrypoint": installed.get(name),
                "status": "MATCH" if installed.get(name) == target else "MISSING_OR_MISMATCH"}
               for name, target in sorted(expected.items())]
    extra = sorted(set(installed) - set(expected))
    schemas = []
    known = {a["schema"] for a in data["artifacts"] if a["schema"] is not None}
    for item in data["artifacts"]:
        name = item["schema"]
        if name is None:
            continue
        try:
            raw = (SCHEMAS / name).read_bytes()
            schema = load_json(raw)
            Draft202012Validator.check_schema(schema)
            match = schema["properties"]["format"]["const"] == item["format"]
            schemas.append({"schema": name, "declared_format": item["format"], "local_sha256": digest(raw),
                            "status": "SCHEMA_PRESENT" if match else "FORMAT_MISMATCH"})
        except (OSError, ValueError, TypeError, KeyError, RecursionError, SchemaError):
            schemas.append({"schema": name, "declared_format": item["format"], "local_sha256": None,
                            "status": "INVALID_OR_MISSING"})
    extra_schemas = sorted(p.name for p in SCHEMAS.glob("*.json") if p.name not in known)
    ok = (version is not None and not extra and not extra_schemas
          and all(e["status"] == "MATCH" for e in entries)
          and all(s["status"] == "SCHEMA_PRESENT" for s in schemas))
    return {"distribution_version": version, "entrypoints": entries, "unlisted_entrypoints": extra,
            "schemas": schemas, "unlisted_schemas": extra_schemas, "installation_metadata_matches": ok,
            "schema_digests_are_local_measurements_not_independent_trust": True}


def run_fixed(module, args, work, expected_code, observed_field, expected_value):
    command = [sys.executable, "-m", "axiom." + module, *args]
    child = subprocess.run(command, cwd=work, capture_output=True, timeout=20, check=False)
    if child.returncode != expected_code:
        raise ValueError("native CLI unexpected exit " + str(child.returncode))
    if not child.stdout or len(child.stdout) > MAX_OUTPUT:
        raise ValueError("native CLI output missing or too large")
    result = load_json(child.stdout)
    if result[observed_field] != expected_value:
        raise ValueError("native CLI outcome differs from fixed expectation")
    return child.stdout


def smoke(z3):
    results = []
    with tempfile.TemporaryDirectory(prefix="axiom-doctor-") as directory:
        work = Path(directory)
        for name, pin, module, schema, status in SMOKES:
            row = {"case": name, "module": module, "input_sha256": pin, "expected_outcome": status,
                   "status": "FAILED", "actual_outcome": None, "report_sha256": None}
            try:
                raw = pinned_bytes(SMOKE / name, pin, MAX_INSPECT)
                pinned_bytes(SCHEMAS / schema, SCHEMA_PINS[schema], MAX_INSPECT)
                source = work / name
                source.write_bytes(raw)
                args = [str(source), "--input-sha256", pin, "--expect-status", status]
                if module != "finite_check":
                    args += ["--schema-sha256", SCHEMA_PINS[schema]]
                report = run_fixed(module, args, work, 0, "status", status)
                row.update(status="PASSED", actual_outcome=status, report_sha256=digest(report))
            except (OSError, ValueError, TypeError, KeyError, RecursionError, subprocess.TimeoutExpired) as exc:
                row["reason"] = str(exc)[:240]
            results.append(row)
        # Actual create and independent verify (not an inferred success from
        # the previous rational-function producer check).
        cert_schema = "rational-function-identity-certificate-0.1.schema.json"
        fn_schema = "rational-function-identity-0.1.schema.json"
        for name, pin, module, _, status in SMOKES:
            if module != "rational_function_identity":
                continue
            row = {"case": "certificate:" + name, "module": "rational_function_certificate",
                   "input_sha256": pin, "expected_outcome": status, "status": "FAILED",
                   "actual_outcome": None, "report_sha256": None}
            try:
                pinned_bytes(SCHEMAS / cert_schema, SCHEMA_PINS[cert_schema], MAX_INSPECT)
                pinned_bytes(SCHEMAS / fn_schema, SCHEMA_PINS[fn_schema], MAX_INSPECT)
                source = work / name
                pinned_bytes(source, pin, MAX_INSPECT)
                args = [str(source), "--input-sha256", pin, "--schema-sha256", SCHEMA_PINS[fn_schema],
                        "--certificate-schema-sha256", SCHEMA_PINS[cert_schema], "--expect-status", status]
                cert = run_fixed("rational_function_certificate", ["create", *args], work,
                                 1 if status == "INCONCLUSIVE" else 0, "status", status)
                if status == "INCONCLUSIVE":
                    if load_json(cert)["certificate_issued"] is not False:
                        raise ValueError("nonproof unexpectedly issued certificate")
                    report = cert
                else:
                    path = work / (name + ".cert")
                    path.write_bytes(cert)
                    report = run_fixed("rational_function_certificate",
                                       ["verify", *args, "--certificate", str(path),
                                        "--certificate-sha256", digest(cert)], work, 0, "verified_outcome", status)
                    verified = load_json(report)
                    if verified["status"] != "CERTIFICATE_VALID" or verified["certificate_sha256"] != digest(cert):
                        raise ValueError("independent certificate replay not valid")
                    row["certificate_sha256"] = digest(cert)
                row.update(status="PASSED", actual_outcome=status, report_sha256=digest(report))
            except (OSError, ValueError, TypeError, KeyError, RecursionError, subprocess.TimeoutExpired) as exc:
                row["reason"] = str(exc)[:240]
            results.append(row)
        row = {"case": "contradiction.smt2", "module": "local_check", "input_sha256": SMT_PIN,
               "expected_outcome": "UNSAT", "actual_outcome": None, "report_sha256": None}
        if z3["status"] == "AVAILABLE_IMPORT_ONLY":
            try:
                source = work / "contradiction.smt2"
                source.write_bytes(pinned_bytes(SMOKE / source.name, SMT_PIN, MAX_INSPECT))
                report = run_fixed("local_check", ["check-smt2", str(source), "--input-sha256", SMT_PIN,
                                  "--timeout-ms", "1000", "--expect-status", "UNSAT",
                                  "--expect-solver-version", z3["version"]], work, 0, "status", "UNSAT")
                row.update(status="PASSED", actual_outcome="UNSAT", report_sha256=digest(report))
            except (OSError, ValueError, TypeError, KeyError, RecursionError, subprocess.TimeoutExpired) as exc:
                row.update(status="FAILED", reason=str(exc)[:240])
        else:
            row.update(status="NOT_RUN_OPTIONAL_UNAVAILABLE", reason=z3["status"])
        results.append(row)
    return results


def doctor(run_smoke=False):
    data = catalog()
    installed = installation(data)
    z3 = z3_status()
    # Do not exercise any backend if the package inventory itself disagrees.
    rows = smoke(z3) if run_smoke and installed["installation_metadata_matches"] else []
    ok = installed["installation_metadata_matches"] and all(row["status"] != "FAILED" for row in rows)
    return {"format": "AXIOM-LOCAL-DOCTOR/0.1", "status": "LOCAL_CHECKS_PASSED" if ok else "LOCAL_CHECKS_FAILED",
            "installation": installed, "optional_backends": {"Z3": z3,
                "Lean": {"status": "NOT_EXECUTED", "note": "live isolated archive replay blocked in tested CI"},
                "Carcara": {"status": "NOT_EXECUTED", "note": "explicit local opt-in, externally provided pinned executable"},
                "AnTT": {"status": "NOT_IMPLEMENTED"}, "Rocq": {"status": "NOT_IMPLEMENTED"}},
            "smoke_requested": run_smoke, "smoke_executed": bool(rows), "smoke_results": rows,
            "all_profiles_executed": False, "user_artifacts_executed": False, "production_readiness_established": False,
            "producer_authenticated": False, "scientific_truth_established": False}


def output(data):
    sys.stdout.buffer.write(encoded(data) + b"\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    profiles = commands.add_parser("profiles", help="list explicit native commands and their scopes")
    profiles.add_argument("--json", action="store_true", help="emit full machine-readable catalog")
    inspect = commands.add_parser("inspect", help="identify only a pinned JSON format (not validation)")
    inspect.add_argument("artifact", type=Path)
    inspect.add_argument("--input-sha256", required=True)
    diagnostic = commands.add_parser("doctor", help="check the local installation (no external service)")
    diagnostic.add_argument("--smoke", action="store_true", help="run only fixed package-owned examples")
    diagnostic.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "profiles":
            data = catalog()
            if args.json:
                output(data)
            else:
                for p in data["profiles"]:
                    print(f"{p['command']} — {p['purpose']}\n  {p['scope_and_requirements']}")
                print("\nUse axiom inspect FILE --input-sha256 SHA for format identification only.")
            return 0
        if args.command == "inspect":
            output(inspect_artifact(args.artifact, args.input_sha256))
            return 0
        result = doctor(args.smoke)
        if args.json:
            output(result)
        else:
            installed = result["installation"]
            print(result["status"])
            print(f"Distribution: {installed['distribution_version']}; "
                  f"{sum(x['status']=='MATCH' for x in installed['entrypoints'])}/{len(installed['entrypoints'])} entrypoint metadata matches; "
                  f"{sum(x['status']=='SCHEMA_PRESENT' for x in installed['schemas'])}/{len(installed['schemas'])} packaged schemas present.")
            for name, backend in result["optional_backends"].items():
                print(f"{name}: {backend['status']}")
            for row in result["smoke_results"]:
                print(f"{row['case']}: {row['status']} — {row['actual_outcome'] or row.get('reason', 'not executed')}")
            print("Local installation/fixture checks only; no production readiness or scientific truth claim.")
        return 0 if result["status"] == "LOCAL_CHECKS_PASSED" else 2
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as exc:
        parser.error(f"AXIOM discovery failed: {exc}")


if __name__ == "__main__":
    raise SystemExit(main())
