"""Map a pinned annual CO2 aggregate claim into an exact finite integer assertion."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import re
import sys

from jsonschema import Draft202012Validator, ValidationError

from axiom.exact import digest, encoded
from axiom.exact_cli import load_json
from axiom.finite_check import FINITE_SCHEMA, check_assertion_bytes, validate_assertion
from axiom.plan_receipt import pinned_bytes

FORMAT = "AXIOM-ANNUAL-MEAN-DIFFERENCE/0.1"
MAPPING_SCHEMA = FINITE_SCHEMA.with_name("annual-mean-difference-0.1.schema.json")
MAX_SOURCE = 256 * 1024
MAX_CLAIM = 16 * 1024
MAX_YEARS = 100
MAX_ROWS = 1000


def parse_annual(raw):
    """Fixed NOAA annual CSV dialect: three unquoted fields, exact decimals."""
    rows = {}
    header = False
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if "\r" in text or any(ord(c) < 32 and c != "\n" for c in text):
        raise ValueError("unexpected CSV control character")
    for line in text.removesuffix("\n").split("\n"):
        if line.startswith("#") and not header:
            continue
        if not header:
            if line != "year,mean,unc":
                raise ValueError("expected exact annual CSV header year,mean,unc")
            header = True
            continue
        fields = line.split(",")
        if (len(fields) != 3 or not re.fullmatch(r"[1-9][0-9]{3}", fields[0])
                or any(not re.fullmatch(r"(?:0|[1-9][0-9]{0,5})\.[0-9]{2}", x)
                       for x in fields[1:])):
            raise ValueError("invalid annual CSV row")
        year = int(fields[0])
        if year in rows or len(rows) >= MAX_ROWS:
            raise ValueError("duplicate year or row budget exceeded")
        if Fraction(fields[1]) <= 0:
            raise ValueError("expected positive published annual mean")
        rows[year] = Fraction(fields[1])
    if not header or not rows:
        raise ValueError("empty annual CSV")
    return rows


def compile_claim(claim, source, assertion_schema_raw=None):
    """Compile explicit period semantics; never trust supplied aggregate values."""
    for period in (claim["early"], claim["later"]):
        if any(type(period[k]) is not int for k in ("start", "end")):
            raise ValueError("period years must be JSON integers")
        if not 1 <= period["end"] - period["start"] + 1 <= MAX_YEARS:
            raise ValueError("invalid inclusive period or year budget")
    expected = claim["expected_difference_millippm"]
    if type(expected) is not int:
        raise ValueError("expected difference must be a JSON integer")
    if claim["early"]["end"] >= claim["later"]["start"]:
        raise ValueError("periods must be chronological and disjoint")
    records = parse_annual(source)
    extracted = []
    means = []
    for label in ("early", "later"):
        p = claim[label]
        years = range(p["start"], p["end"] + 1)
        if any(year not in records for year in years):
            raise ValueError("missing required annual observation")
        values = [records[year] for year in years]
        mean = sum(values) * 1000 / len(values)
        if mean.denominator != 1 or mean > 1_000_000_000:
            raise ValueError("exact period mean is not representable within integer millippm bound")
        means.append(mean.numerator)
        extracted.append({"period": label, "start": p["start"], "end": p["end"],
                          "observations": len(values),
                          "mean_millippm": mean.numerator})
    assertion = {"format":"AXIOM-FINITE-ASSERTION/0.1", "claim_id":claim["claim_id"],
                 "variables":[{"name":name,"min":mean,"max":mean}
                              for name,mean in zip(("early","later"), means)],
                 "assumptions":[],
                 "conclusion":{"terms":{"early":-1,"later":1},"op":"eq","rhs":expected}}
    raw = (json.dumps(assertion, sort_keys=True, indent=2) + "\n").encode()
    validate_assertion(raw, assertion_schema_raw)
    return raw, extracted


def verify(args):
    schema = pinned_bytes(MAPPING_SCHEMA,args.mapping_schema_sha256,MAX_SOURCE)
    assertion_schema = pinned_bytes(FINITE_SCHEMA,args.assertion_schema_sha256,MAX_SOURCE)
    claim_raw = pinned_bytes(args.claim,args.claim_sha256,MAX_CLAIM)
    source = pinned_bytes(args.source,args.source_sha256,MAX_SOURCE)
    archived = pinned_bytes(args.assertion,args.assertion_sha256,MAX_CLAIM)
    return verify_bytes(claim_raw, source, archived, schema, assertion_schema, args)


def verify_bytes(claim_raw, source, archived, schema, assertion_schema, args):
    """Pure mapping and native replay over independently pinned byte artifacts.

    args carries pins and optional expected status only; no paths are read.
    Schema bytes must be trusted local schemas, not received request data.
    """
    for raw, pin, limit in ((claim_raw,args.claim_sha256,MAX_CLAIM),
                            (source,args.source_sha256,MAX_SOURCE),
                            (archived,args.assertion_sha256,MAX_CLAIM),
                            (schema,args.mapping_schema_sha256,MAX_SOURCE),
                            (assertion_schema,args.assertion_schema_sha256,MAX_SOURCE)):
        if (type(raw) is not bytes or not 0 < len(raw) <= limit or
                type(pin) is not str or re.fullmatch(r"[a-f0-9]{64}",pin) is None or digest(raw) != pin):
            raise ValueError("invalid bounded byte artifact or independent pin")
    claim = load_json(claim_raw)
    Draft202012Validator(load_json(schema)).validate(claim)
    if claim["source_sha256"] != args.source_sha256:
        raise ValueError("claim source differs from independently reviewed source pin")
    generated, extracted = compile_claim(claim,source,assertion_schema)
    if generated != archived:
        raise ValueError("archived assertion differs from independently compiled source claim")
    result = check_assertion_bytes(archived,args.assertion_sha256,args.expect_status,schema_raw=assertion_schema)
    if result["schema_sha256"] != args.assertion_schema_sha256:
        raise ValueError("finite backend schema differs from independent pin")
    return {"format":"AXIOM-ANNUAL-MEAN-DIFFERENCE-RESULT/0.1",
            "claim_sha256":args.claim_sha256,"mapping_schema_sha256":args.mapping_schema_sha256,
            "source_sha256":args.source_sha256,"assertion_sha256":args.assertion_sha256,
            "assertion_schema_sha256":args.assertion_schema_sha256,"claim_id":claim["claim_id"],
            "periods":extracted,"unit":"millippm","assertion_byte_match":True,
            "actual_difference_millippm":extracted[1]["mean_millippm"]-extracted[0]["mean_millippm"],
            "expected_difference_millippm":claim["expected_difference_millippm"],
            "status":result["status"],"finite_result":result,
            "raw_measurement_replication":False,"scientific_truth_established":False,
            "causal_inference_performed":False,"canonical_promotion_authorized":False,
            "producer_authenticated":False}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("claim","source","assertion"):
        parser.add_argument("--"+name,type=Path,required=True)
        parser.add_argument("--"+name+"-sha256",required=True)
    parser.add_argument("--mapping-schema-sha256",required=True)
    parser.add_argument("--assertion-schema-sha256",required=True)
    parser.add_argument("--expect-status",required=True,choices=("ACCEPTED","REJECTED"))
    args=parser.parse_args(argv)
    try:
        report=verify(args)
    except ValidationError:
        parser.error("claim or generated assertion schema validation failed")
    except (OSError,ValueError,TypeError,KeyError,RecursionError) as exc:
        parser.error(f"claim mapping failed: {exc}")
    sys.stdout.buffer.write(encoded(report)+b"\n")
    return 0


if __name__=="__main__":
    raise SystemExit(main())
