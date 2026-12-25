"""Optional Z3 SMT-LIB adapter for AXIOM.

Results describe only the exact submitted formula. They are not automatically
mapped to AXIOM claim outcomes such as PROVED or DISPROVED.
"""
from __future__ import annotations

import hashlib
import re
from typing import Any

MAX_INPUT_BYTES = 1_000_000
MAX_MODEL_CHARS = 65_536


class Z3AdapterError(ValueError):
    """Raised when an SMT-LIB request is invalid or the backend is unavailable."""


# One assertion context. Z3's from_string loads persistent assertions, so a
# separate Solver.check() cannot replay queries, assumptions or state changes.
_COMMANDS = frozenset({
    "set-logic", "declare-sort", "define-sort", "declare-const", "declare-fun",
    "define-const", "define-fun", "define-fun-rec", "define-funs-rec",
    "declare-datatype", "declare-datatypes", "assert",
})
_TOKEN = re.compile(r'\s+|;[^\r\n]*|"(?:""|[^"])*"|\|[^|\\]*\||[()]|[^\s();"|]+')


def _check_commands(source: str) -> None:
    """Check command boundaries, leaving term syntax and types to Z3."""
    depth = position = 0
    head = terminal = False
    tokens = 0
    if "\x00" in source:
        raise Z3AdapterError("invalid SMT-LIB input: NUL character")
    while position < len(source):
        match = _TOKEN.match(source, position)
        if not match:
            raise Z3AdapterError("invalid SMT-LIB string or quoted symbol")
        token = match.group()
        position = match.end()
        if token.isspace() or token.startswith(";"):
            continue
        tokens += 1
        if tokens > 100_000:
            raise Z3AdapterError('SMT-LIB token limit exceeded')
        if terminal and depth == 0:
            raise Z3AdapterError("unsupported SMT-LIB script: check-sat must be last")
        if head:
            if token == "check-sat":
                terminal = True
            elif token not in _COMMANDS:
                raise Z3AdapterError(f"unsupported SMT-LIB command: {token[:80]}")
            head = False
        elif terminal and token != ")":
            raise Z3AdapterError("unsupported SMT-LIB check-sat arguments")
        elif token == "(":
            head = depth == 0
            depth += 1
            if depth > 256:
                raise Z3AdapterError('SMT-LIB nesting limit exceeded')
        elif token == ")" and depth:
            depth -= 1
        elif depth == 0:
            raise Z3AdapterError("invalid SMT-LIB command boundary")
    if depth:
        raise Z3AdapterError("invalid SMT-LIB input: unclosed command")


def solve_smt2(
    source: str,
    *,
    timeout_ms: int = 1_000,
    max_input_bytes: int = MAX_INPUT_BYTES,
    include_model: bool = True,
) -> dict[str, Any]:
    """Solve one SMT-LIB 2 document and return a provenance-bearing result.

    The timeout applies to solver checking, not to parsing or process startup.
    Do not expose this in-process API directly to hostile multi-tenant inputs;
    use an isolated worker with OS-level resource limits for that threat model.
    """
    if not isinstance(source, str):
        raise Z3AdapterError("SMT-LIB input must be a string")
    if not isinstance(timeout_ms, int) or isinstance(timeout_ms, bool) or not 1 <= timeout_ms <= 60_000:
        raise Z3AdapterError("timeout_ms must be an integer from 1 to 60000")
    if not isinstance(max_input_bytes, int) or isinstance(max_input_bytes, bool) or max_input_bytes < 1:
        raise Z3AdapterError("max_input_bytes must be a positive integer")
    try:
        payload = source.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise Z3AdapterError("SMT-LIB input must be valid UTF-8 text") from exc
    if len(payload) > max_input_bytes:
        raise Z3AdapterError(
            f"SMT-LIB input exceeds the {max_input_bytes}-byte limit"
        )

    _check_commands(source)

    try:
        import z3
    except ImportError as exc:
        raise Z3AdapterError(
            "Z3 backend is unavailable; install the optional 'z3' extra"
        ) from exc

    solver = z3.Solver()
    solver.set(timeout=timeout_ms)
    try:
        solver.from_string(source)
        checked = solver.check()
    except z3.Z3Exception as exc:
        raise Z3AdapterError(f"invalid SMT-LIB input: {exc}") from exc

    status = str(checked).upper()
    result: dict[str, Any] = {
        "format": "AXIOM-Z3-RESULT/0.1",
        "backend": "Z3",
        "backend_version": z3.get_version_string(),
        "status": status,
        "input_sha256": hashlib.sha256(payload).hexdigest(),
        "input_bytes": len(payload),
        "timeout_ms": timeout_ms,
        "model": None,
        "model_sha256": None,
        "model_truncated": False,
        "reason_unknown": None,
        "axiom_outcome": None,
        "semantics": (
            "Status applies only to the exact encoded SMT-LIB formula. "
            "UNSAT does not by itself prove a natural-language claim; SAT "
            "is a counterexample only when the submitted formula encodes "
            "the negation of that claim."
        ),
    }

    if status == "SAT" and include_model:
        model_text = str(solver.model())
        result["model_sha256"] = hashlib.sha256(model_text.encode("utf-8")).hexdigest()
        if len(model_text) <= MAX_MODEL_CHARS:
            result["model"] = model_text
        else:
            result["model_truncated"] = True
    elif status == "UNKNOWN":
        result["reason_unknown"] = solver.reason_unknown()
    elif status not in {"UNSAT", "SAT"}:
        raise Z3AdapterError(f"Z3 returned an unsupported status: {status}")

    return result
