"""Private subprocess entrypoint for the network-isolated archive replay caller."""
import json
from pathlib import Path
import re
import subprocess
import sys

from axiom.backends.lean import verify_lean_project


def main():
    project, lake, config, timeout = sys.argv[1:]
    lean = Path(lake).with_name("lean")
    lean_version = subprocess.check_output([str(lean), "--version"], text=True, timeout=10)
    lake_version = subprocess.check_output([lake, "--version"], text=True, timeout=10)
    if not re.search(r"\bversion 4\.37\.0(?=[, )]|$)", lean_version) or not re.search(
            r"\bLean version 4\.37\.0(?=[, )]|$)", lake_version):
        raise ValueError("actual installed Lean/Lake binaries are not pinned 4.37.0")
    result = verify_lean_project(project, config_file=config, timeout_seconds=int(timeout),
                                 lake_executable=lake)
    print(json.dumps({"format": "AXIOM-LEAN-ARCHIVE-WORKER/0.1",
                      "lean_version": lean_version.strip(), "lake_version": lake_version.strip(),
                      "adapter_report": result}, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
