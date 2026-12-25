"""Fixed, local Z3 worker; input is data only. Not a security sandbox."""
import json
import sys
from axiom.backends.z3 import MAX_INPUT_BYTES, solve_smt2


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
        if len(raw) > MAX_INPUT_BYTES:
            raise ValueError("SMT-LIB input exceeds byte limit")
        result = solve_smt2(raw.decode("utf-8"), timeout_ms=int(sys.argv[1]), include_model=False)
        # Expose only bounded descriptive fields; never a model or claim verdict.
        print(json.dumps({key: result[key] for key in
                          ("backend_version", "status", "input_sha256", "input_bytes",
                           "timeout_ms", "reason_unknown", "axiom_outcome", "semantics")}))
        return 0
    except (ValueError, OSError, IndexError, RecursionError) as exc:
        print(str(exc)[:2048], file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
