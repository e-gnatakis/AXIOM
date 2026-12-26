"""Exact bounded displayed-rounding consistency for three CODATA numeric rows."""
import argparse
from fractions import Fraction
import re
from pathlib import Path
import sys

from axiom.exact import digest, encoded
from axiom.exact_cli import load_json
from axiom.plan_receipt import pinned_bytes

FORMAT = "AXIOM-DISPLAYED-ROUNDING-QUOTIENT/0.1"
RESULT = "AXIOM-DISPLAYED-ROUNDING-QUOTIENT-RESULT/0.1"
SOURCE_FORMAT = "LIBRARY-CODATA-NUMERIC-ROWS/0.1"
MAX_BYTES = 64 * 1024
SHA = re.compile(r"[0-9a-f]{64}")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,159}")
DECIMAL = re.compile(r"(0|[1-9][0-9]*)(?:\.([0-9]+))?(?:e([+-]?(?:0|[1-9][0-9]*)))?")
QUANTITIES = {"electron mass": "kg", "proton mass": "kg", "proton-electron mass ratio": "1"}
SOURCE_URL = "https://physics.nist.gov/cuu/Constants/Table/allascii.txt"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def closed(doc, fields):
    require(type(doc) is dict and set(doc) == set(fields), "unexpected field or incomplete object")


def match(value, pattern):
    return type(value) is str and pattern.fullmatch(value) is not None


def _decimal(value, positive=True):
    """Return exact value and the last *displayed* decimal quantum.

    No normalization erases trailing zeros. Bound string/digits/exponent before
    any power of ten or integer conversion. Decimal tokens are never floats.
    """
    require(type(value) is str and 0 < len(value) <= 64, "decimal token size")
    m = DECIMAL.fullmatch(value)
    require(m is not None, "expected unsigned plain/scientific decimal token")
    whole, fractional, exponent = m.groups(); fractional = fractional or ""; exponent = exponent or "0"
    require(len(whole) + len(fractional) <= 24 and len(exponent) <= 3,
            "decimal digit/exponent bound")
    power = int(exponent) - len(fractional)
    require(abs(int(exponent)) <= 60 and abs(power) <= 84, "decimal exponent bound")
    quantum = Fraction(10**power) if power >= 0 else Fraction(1, 10**(-power))
    number = int(whole + fractional) * quantum
    require(number > 0 if positive else number >= 0, "expected positive displayed value")
    return number, quantum


def _interval(number, quantum):
    return number - quantum / 2, number + quantum / 2


def quotient_intervals(proton, electron, ratio):
    """Exact monotonic quotient on strictly positive closed rounding intervals."""
    p, e, r = (_decimal(s) for s in (proton, electron, ratio))
    pl, ph = _interval(*p); el, eh = _interval(*e); rl, rh = _interval(*r)
    require(pl > 0 and el > 0 and rl > 0, "positive complete rounding intervals required")
    ql, qh = pl / eh, ph / el
    lo, hi = max(ql, rl), min(qh, rh)
    relation = "OVERLAP" if lo <= hi else "DISJOINT"
    overlap = lo if relation == "OVERLAP" else None
    gap = lo - hi if relation == "DISJOINT" else None
    return {"quotient_interval": [str(ql), str(qh)], "reported_interval": [str(rl), str(rh)],
            "relation": relation, "overlap_witness": None if overlap is None else str(overlap),
            "disjoint_gap": None if gap is None else str(gap),
            "central_ratio": str(p[0]/e[0]), "central_minus_reported": str(p[0]/e[0]-r[0])}


def _source(raw):
    require(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES, "source byte limit")
    doc = load_json(raw)
    closed(doc, ("format", "edition", "publisher", "retrieved_utc_date", "source_url", "source_sha256",
                 "source_bytes", "source_lines", "edition_line", "edition_line_sha256", "catalog_url",
                 "terms_url", "terms_note", "rows"))
    require(doc["format"] == SOURCE_FORMAT and doc["edition"] == "2022 CODATA adjustment"
            and doc["publisher"] == "NIST / CODATA" and doc["source_url"] == SOURCE_URL,
            "unsupported numeric source declaration")
    require(match(doc["source_sha256"], SHA) and match(doc["edition_line_sha256"], SHA), "source hash syntax")
    for key in ("retrieved_utc_date", "catalog_url", "terms_url", "terms_note"):
        require(type(doc[key]) is str and 0 < len(doc[key]) <= 2048, "source declaration size")
        doc[key].encode("utf-8")
    require(all(type(doc[k]) is int and 0 < doc[k] <= 1_000_000 for k in ("source_bytes", "source_lines", "edition_line"))
            and doc["edition_line"] <= doc["source_lines"], "source locator bounds")
    require(type(doc["rows"]) is list and len(doc["rows"]) == 3, "expected exact three numeric rows")
    rows = {}
    locators = set()
    row_hashes = set()
    for row in doc["rows"]:
        closed(row, ("quantity", "value", "standard_uncertainty", "unit", "last_printed_unit", "line", "line_sha256"))
        q = row["quantity"]
        require(type(q) is str and q in QUANTITIES and q not in rows and row["unit"] == QUANTITIES[q],
                "exact quantity and kg/dimensionless unit required")
        require(type(row["line"]) is int and 1 <= row["line"] <= doc["source_lines"]
                and row["line"] != doc["edition_line"] and row["line"] not in locators
                and match(row["line_sha256"], SHA) and row["line_sha256"] not in row_hashes, "distinct source row locator")
        locators.add(row["line"]); row_hashes.add(row["line_sha256"])
        _, quantum = _decimal(row["value"])
        declared, _ = _decimal(row["last_printed_unit"])
        require(declared == quantum, "declared quantum differs from exact displayed precision")
        # Validate the recorded metadata lexical shape only; it is not a bound.
        _decimal(row["standard_uncertainty"], positive=False)
        rows[q] = row
    return doc, rows


def verify(claim_raw, source_raw, *, claim_sha256, source_values_sha256):
    require(type(claim_raw) is bytes and 0 < len(claim_raw) <= MAX_BYTES and match(claim_sha256, SHA)
            and digest(claim_raw) == claim_sha256, "claim bytes differ from independent pin")
    require(type(source_raw) is bytes and 0 < len(source_raw) <= MAX_BYTES and match(source_values_sha256, SHA)
            and digest(source_raw) == source_values_sha256, "source bytes differ from independent pin")
    claim = load_json(claim_raw)
    closed(claim, ("format", "claim_id", "source_values_sha256", "mode", "synthetic_ratio", "expected_relation"))
    require(claim["format"] == FORMAT and match(claim["claim_id"], ID) and claim["source_values_sha256"] == source_values_sha256
            and claim["expected_relation"] in ("OVERLAP", "DISJOINT"), "unsupported or mismatched claim")
    doc, rows = _source(source_raw)
    r = rows["proton-electron mass ratio"]["value"]
    if claim["mode"] == "PUBLISHED_DISPLAY":
        require(claim["synthetic_ratio"] is None, "published display cannot override ratio")
        ratio = r
    elif claim["mode"] == "SYNTHETIC_RATIO_CONTROL":
        ratio = claim["synthetic_ratio"]
        actual, quantum = _decimal(ratio); original, original_quantum = _decimal(r)
        require(actual != original and quantum == original_quantum, "synthetic ratio must change value at same quantum")
    else:
        raise ValueError("unsupported comparison mode")
    result = quotient_intervals(rows["proton mass"]["value"], rows["electron mass"]["value"], ratio)
    return {"format": RESULT, "claim_id": claim["claim_id"], "claim_sha256": claim_sha256,
            "source_values_sha256": source_values_sha256, "source_table_sha256_declared": doc["source_sha256"],
            "mode": claim["mode"], "expected_relation": claim["expected_relation"], "ratio_display_used": ratio,
            "status": "ACCEPTED" if claim["expected_relation"] == result["relation"] else "REJECTED",
            "rounding_model": "closed_half_last_displayed_decimal_quantum", "published_rows": doc["rows"],
            **result, "source_table_rechecked": False, "source_identity_authenticated": False,
            "measurement_uncertainty_propagated": False, "covariance_used": False,
            "measurement_replication": False, "scientific_truth_established": False,
            "canonical_promotion_authorized": False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("claim", type=Path); parser.add_argument("source_values", type=Path)
    parser.add_argument("--claim-sha256", required=True); parser.add_argument("--source-values-sha256", required=True)
    parser.add_argument("--expect-status", choices=("ACCEPTED", "REJECTED"), required=True)
    parser.add_argument("--compare-report", type=Path); parser.add_argument("--report-sha256")
    args = parser.parse_args(argv)
    try:
        require((args.compare_report is None) == (args.report_sha256 is None), "saved report requires independent pin")
        claim = pinned_bytes(args.claim, args.claim_sha256, MAX_BYTES)
        source = pinned_bytes(args.source_values, args.source_values_sha256, MAX_BYTES)
        result = verify(claim, source, claim_sha256=args.claim_sha256, source_values_sha256=args.source_values_sha256)
        require(result["status"] == args.expect_status, "independent expected status differs")
        raw = encoded(result) + b"\n"
        require(len(raw) <= MAX_BYTES, "report size")
        if args.compare_report is not None:
            require(pinned_bytes(args.compare_report, args.report_sha256, MAX_BYTES) == raw, "saved report differs")
        print(raw.decode("utf-8"), end="")
        return 0
    except (OSError, ValueError, UnicodeError, TypeError, RecursionError):
        print("invalid or mismatched exact rounding quotient inputs", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
