"""Offset-aware timestamp validation without optional JSON Schema extras."""
from datetime import datetime
import re

_TIMESTAMP = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}[Tt][0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]+)?(?:[Zz]|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
)


def parse_timestamp(value: str) -> datetime:
    if not isinstance(value, str) or not _TIMESTAMP.fullmatch(value):
        raise ValueError("expected an ISO date-time with a UTC offset")
    return datetime.fromisoformat(value.upper().replace("Z", "+00:00"))
