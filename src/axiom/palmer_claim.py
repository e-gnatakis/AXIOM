"""Map a pinned Palmer complete-case sample mean contrast to a rational assertion."""
import argparse
import csv
from fractions import Fraction
import io
import json
from pathlib import Path
import re
import sys

from jsonschema import Draft202012Validator, ValidationError

from axiom.exact import digest, encoded
from axiom.exact_cli import load_json
from axiom.plan_receipt import pinned_bytes
from axiom.rational_check import RATIONAL_SCHEMA, check_assertion_bytes, prepare, rational, wire

FORMAT = "AXIOM-PALMER-SAMPLE-MASS-DIFFERENCE/0.1"
MAPPING_SCHEMA = RATIONAL_SCHEMA.with_name("palmer-sample-mass-difference-0.1.schema.json")
MAX_SOURCE = 256 * 1024
MAX_CLAIM = 16 * 1024
MAX_ROWS = 1000
SPECIES = ("Adelie Penguin (Pygoscelis adeliae)", "Chinstrap penguin (Pygoscelis antarctica)",
           "Gentoo penguin (Pygoscelis papua)")
FIELDS = ("studyName", "Sample Number", "Species", "Region", "Island", "Stage", "Individual ID",
          "Clutch Completion", "Date Egg", "Culmen Length (mm)", "Culmen Depth (mm)", "Flipper Length (mm)",
          "Body Mass (g)", "Sex", "Delta 15 N (o/oo)", "Delta 13 C (o/oo)", "Comments")


def validate_csv_quotes(text):
    """Reject bare quotes and invalid closing syntax before stdlib CSV parsing."""
    # A finite-state pass covers each code point once. LF and CRLF are the
    # only accepted record terminators; quoted field newlines remain data.
    state = "start"
    i = 0
    while i < len(text):
        char = text[i]
        i += 1
        if char == "\r":
            if i == len(text) or text[i] != "\n":
                raise ValueError("bare CR is not a supported CSV terminator")
            i += 1
            char = "\n"
        if state == "quoted":
            if char == '"':
                state = "closed"
        elif state == "closed":
            if char == '"':
                state = "quoted"
            elif char in ",\n":
                state = "start"
            else:
                raise ValueError("unexpected data after closing CSV quote")
        elif char in ",\n":
            state = "start"
        elif char == '"':
            if state != "start":
                raise ValueError("bare quote inside unquoted CSV field")
            state = "quoted"
        else:
            state = "unquoted"
    if state == "quoted":
        raise ValueError("unterminated quoted CSV field")


def parse_samples(raw):
    if len(raw) > MAX_SOURCE:
        raise ValueError("source exceeds CSV byte limit")
    text = raw.decode("utf-8")
    if any(ord(c) < 32 and c not in "\r\n" for c in text):
        raise ValueError("unexpected CSV control character")
    validate_csv_quotes(text)
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    if tuple(next(reader, [])) != FIELDS:
        raise ValueError("unexpected raw Palmer CSV header")
    seen = set()
    rows = []
    for row in reader:
        if len(row) != len(FIELDS) or len(rows) >= MAX_ROWS:
            raise ValueError("malformed CSV row or row budget exceeded")
        study, sample, species = row[:3]
        if (species not in SPECIES or study not in ("PAL0708", "PAL0809", "PAL0910")
                or not re.fullmatch(r"[1-9][0-9]{0,5}", sample)):
            raise ValueError("invalid study/species/sample identity")
        key = (species, study, sample)
        if key in seen:
            raise ValueError("duplicate sample identity")
        seen.add(key)
        mass, sex = row[12:14]
        if sex not in ("MALE", "FEMALE", "NA"):
            raise ValueError("expected MALE, FEMALE or declared missing NA")
        if mass != "NA" and not re.fullmatch(r"[1-9][0-9]{0,5}", mass):
            raise ValueError("expected positive integer mass in grams or NA")
        rows.append((species, sex, None if mass == "NA" else int(mass)))
    if not rows:
        raise ValueError("empty Palmer source")
    return rows


def compile_claim(claim, source, assertion_schema_raw=None):
    rows = parse_samples(source)
    expected = rational(claim["expected_difference_g"])
    sample = [(sex, mass) for species, sex, mass in rows if species == claim["species"]]
    groups = {"MALE": [], "FEMALE": []}
    missing_sex = missing_mass = missing_both = excluded = 0
    for sex, mass in sample:
        a, b = sex == "NA", mass is None
        missing_sex += a
        missing_mass += b
        missing_both += a and b
        excluded += a or b
        if not (a or b):
            groups[sex].append(mass)
    if not all(groups.values()):
        raise ValueError("empty complete-case sex group")
    male, female = groups["MALE"], groups["FEMALE"]
    n_m, n_f = len(male), len(female)
    s_m, s_f = sum(male), sum(female)
    if excluded != missing_sex + missing_mass - missing_both or len(sample) != n_m + n_f + excluded:
        raise ValueError("complete-case counts inconsistent")
    stats = {"source_rows":len(rows),"species_rows":len(sample),"included_rows":n_m+n_f,
             "excluded_rows":excluded,"missing_sex":missing_sex,"missing_mass":missing_mass,
             "missing_both":missing_both,
             "male":{"n":n_m,"sum_g":s_m,"mean_g":wire(Fraction(s_m,n_m))},
             "female":{"n":n_f,"sum_g":s_f,"mean_g":wire(Fraction(s_f,n_f))},
             "actual_difference_g":wire(Fraction(s_m,n_m)-Fraction(s_f,n_f))}
    assertion = {"format":"AXIOM-FINITE-RATIONAL-ASSERTION/0.1","claim_id":claim["claim_id"],
                 "assumptions":[],
                 "variables":[{"name":name,"min":wire(Fraction(total)),"max":wire(Fraction(total)),"step":wire(Fraction(1))}
                              for name,total in (("male_sum",s_m),("female_sum",s_f))],
                 "conclusion":{"op":"eq","rhs":wire(expected),
                               "terms":{"male_sum":wire(Fraction(1,n_m)),"female_sum":wire(Fraction(-1,n_f))}}}
    raw = (json.dumps(assertion, sort_keys=True, indent=2)+"\n").encode()
    prepare(raw, assertion_schema_raw)
    return raw, stats


def verify(args):
    schema = pinned_bytes(MAPPING_SCHEMA,args.mapping_schema_sha256,MAX_SOURCE)
    assertion_schema = pinned_bytes(RATIONAL_SCHEMA,args.assertion_schema_sha256,MAX_SOURCE)
    claim_raw = pinned_bytes(args.claim,args.claim_sha256,MAX_CLAIM)
    source = pinned_bytes(args.source,args.source_sha256,MAX_SOURCE)
    archive = pinned_bytes(args.assertion,args.assertion_sha256,MAX_CLAIM)
    return verify_bytes(claim_raw, source, archive, schema, assertion_schema, args)


def verify_bytes(claim_raw, source, archive, schema, assertion_schema, args):
    """Pure mapping and native replay over independently pinned byte artifacts.

    args carries pins and optional expected status only; no paths are read.
    Schema bytes must be trusted local schemas, not received request data.
    """
    for raw, pin, limit in ((claim_raw,args.claim_sha256,MAX_CLAIM),
                            (source,args.source_sha256,MAX_SOURCE),
                            (archive,args.assertion_sha256,MAX_CLAIM),
                            (schema,args.mapping_schema_sha256,MAX_SOURCE),
                            (assertion_schema,args.assertion_schema_sha256,MAX_SOURCE)):
        if (type(raw) is not bytes or not 0 < len(raw) <= limit or
                type(pin) is not str or re.fullmatch(r"[a-f0-9]{64}",pin) is None or digest(raw) != pin):
            raise ValueError("invalid bounded byte artifact or independent pin")
    claim = load_json(claim_raw)
    Draft202012Validator(load_json(schema)).validate(claim)
    if claim["source_sha256"] != args.source_sha256:
        raise ValueError("claim source differs from independent source pin")
    generated, stats = compile_claim(claim,source,assertion_schema)
    if generated != archive:
        raise ValueError("archived assertion differs from independently compiled source claim")
    result = check_assertion_bytes(archive,args.assertion_sha256,args.expect_status,schema_raw=assertion_schema)
    if result["schema_sha256"] != args.assertion_schema_sha256:
        raise ValueError("rational backend schema differs from independent pin")
    return {"format":"AXIOM-PALMER-SAMPLE-MASS-DIFFERENCE-RESULT/0.1","claim_id":claim["claim_id"],
            "claim_sha256":args.claim_sha256,"mapping_schema_sha256":args.mapping_schema_sha256,
            "source_sha256":args.source_sha256,"assertion_sha256":args.assertion_sha256,
            "assertion_schema_sha256":args.assertion_schema_sha256,"species":claim["species"],
            "unit":"g","assertion_byte_match":True,"sample":stats,
            "expected_difference_g":claim["expected_difference_g"],"status":result["status"],
            "rational_result":result,"raw_measurement_replication":False,"population_inference_performed":False,
            "statistical_significance_established":False,"causal_inference_performed":False,
            "scientific_truth_established":False,"canonical_promotion_authorized":False,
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
    except (OSError,ValueError,TypeError,KeyError,RecursionError,csv.Error) as exc:
        parser.error(f"sample claim mapping failed: {exc}")
    sys.stdout.buffer.write(encoded(report)+b"\n")
    return 0


if __name__=="__main__":
    raise SystemExit(main())
