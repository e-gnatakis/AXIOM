from __future__ import annotations

import argparse
import json
import sys
from .validator import PackageError, validate_file


def main() -> int:
    parser = argparse.ArgumentParser(prog="axiom", description="Validate an AXIOM v0.1 package")
    sub = parser.add_subparsers(dest="command", required=True)
    validate = sub.add_parser("validate", help="validate package structure and artifact hashes")
    validate.add_argument("package")
    validate.add_argument("--no-artifact-check", action="store_true")
    args = parser.parse_args()
    try:
        report = validate_file(args.package, verify_artifacts=not args.no_artifact_check)
    except PackageError as exc:
        print(json.dumps({"valid": False, "error": str(exc)}, indent=2), file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
