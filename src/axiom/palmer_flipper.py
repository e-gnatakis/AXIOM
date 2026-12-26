"""Map exact pinned recorded Palmer flipper-length sample means to rational checks."""
import argparse
import csv
from fractions import Fraction
import io
import json
from pathlib import Path
import re
import sys

from jsonschema import ValidationError
from axiom.exact import digest, encoded
from axiom.exact_cli import load_json
from axiom.palmer_claim import FIELDS, SPECIES, validate_csv_quotes, MAX_SOURCE, MAX_ROWS
from axiom.plan_receipt import pinned_bytes
from axiom.rational_check import RATIONAL_SCHEMA, check_assertion_bytes, rational, wire

FORMAT = "AXIOM-PALMER-FLIPPER-SAMPLE-CLAIM/0.1"
RESULT = "AXIOM-PALMER-FLIPPER-SAMPLE-RESULT/0.1"
SOURCE_SHA = "144f623143c9360fd77322a4f86acb06dc198814dbd2669724c63e6457b907bd"
SCHEMA_SHA = "7af8427855059ffa150dd057cf32e2198d0b5e9b6d8dcd29dccee7504c756e73"
MAX_CLAIM = 16 * 1024
SHA = re.compile(r"[a-f0-9]{64}")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,159}")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw, expected, limit):
    require(type(raw) is bytes and 0 < len(raw) <= limit and type(expected) is str
            and SHA.fullmatch(expected) is not None and digest(raw) == expected,
            "independent artifact pin or size mismatch")


def parse_samples(raw):
    """Strict shared CSV lexical validation, distinct flipper-only selection."""
    require(type(raw) is bytes and 0 < len(raw) <= MAX_SOURCE, "source byte limit")
    text = raw.decode("utf-8")
    require(not any(ord(c) < 32 and c not in "\r\n" for c in text), "unexpected control character")
    validate_csv_quotes(text)
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    require(tuple(next(reader, [])) == FIELDS, "unexpected raw Palmer header or unit")
    seen, seen_individual, rows = set(), set(), []
    for row in reader:
        require(len(row) == len(FIELDS) and len(rows) < MAX_ROWS, "invalid row width/budget")
        study, sample, species = row[:3]; individual = row[6]; flipper = row[11]; sex = row[13]
        require(study in ("PAL0708", "PAL0809", "PAL0910") and species in SPECIES
                and re.fullmatch(r"[1-9][0-9]{0,5}", sample) is not None
                and re.fullmatch(r"[A-Za-z0-9]{1,64}", individual) is not None,
                "invalid study/sample/species/individual identity")
        key, ikey = (study, species, sample), (study, species, individual)
        require(key not in seen and ikey not in seen_individual, "duplicate sample/individual identity")
        seen.add(key); seen_individual.add(ikey)
        require(sex in ("MALE", "FEMALE", "NA"), "unknown declared sex flag")
        require(flipper == "NA" or re.fullmatch(r"[1-9][0-9]{0,3}", flipper) is not None,
                "expected positive integer flipper mm or literal NA")
        rows.append((species, study, sample, individual, None if flipper == "NA" else int(flipper), sex))
    require(bool(rows), "empty source")
    return rows


def summarize(rows):
    groups = {s: {"species":s, "source_rows":0, "included_rows":0, "sum_mm":0,
                  "included_missing_sex_rows":0, "missing_keys":[], "min_mm":None, "max_mm":None} for s in SPECIES}
    for species, study, sample, individual, value, sex in rows:
        group=groups[species]; group["source_rows"]+=1
        if value is None:
            group["missing_keys"].append([study,sample,individual])
            continue
        group["included_rows"]+=1; group["sum_mm"]+=value
        group["included_missing_sex_rows"]+=int(sex=="NA")
        group["min_mm"]=value if group["min_mm"] is None else min(group["min_mm"],value)
        group["max_mm"]=value if group["max_mm"] is None else max(group["max_mm"],value)
    for group in groups.values():
        group["missing_flipper_rows"]=len(group["missing_keys"])
        require(group["included_rows"]>0 and group["included_rows"]+group["missing_flipper_rows"]==group["source_rows"], "empty/inconsistent species sample")
        group["mean_mm"]=str(Fraction(group["sum_mm"],group["included_rows"]))
    return {"source_rows":len(rows),"included_rows":sum(g["included_rows"] for g in groups.values()),
            "missing_flipper_rows":sum(g["missing_flipper_rows"] for g in groups.values()),
            "species":list(groups.values())}


def compile_claim(claim, source):
    require(type(claim) is dict and set(claim)=={"format","claim_id","metric","unit","minuend_species","subtrahend_species","source_sha256","expected_mm"}, "closed typed flipper claim required")
    require(claim["format"]==FORMAT and type(claim["claim_id"]) is str and ID.fullmatch(claim["claim_id"])
            and claim["unit"]=="mm" and claim["source_sha256"]==SOURCE_SHA, "claim scope or source mismatch")
    a,b=claim["minuend_species"],claim["subtrahend_species"]
    require(a in SPECIES and ((claim["metric"]=="mean" and b is None) or
            (claim["metric"]=="contrast" and b in SPECIES and a!=b)), "invalid species mean/ordered contrast")
    e=claim["expected_mm"]
    require(type(e) is dict and set(e)=={"num","den"} and type(e["num"]) is int and type(e["den"]) is int
            and abs(e["num"])<=1_000_000_000 and 1<=e["den"]<=1_000_000_000, "rational literal bound")
    expected=rational(e)
    stats=summarize(parse_samples(source)); groups={g["species"]:g for g in stats["species"]}
    terms={}; variables=[]; actual=Fraction(0)
    for name,species,sign in (("minuend_sum",a,1),("subtrahend_sum",b,-1)):
        if species is None: continue
        g=groups[species]; coefficient=Fraction(sign,g["included_rows"]); total=Fraction(g["sum_mm"])
        terms[name]=wire(coefficient); variables.append({"name":name,"min":wire(total),"max":wire(total),"step":wire(Fraction(1))})
        actual+=coefficient*total
    doc={"format":"AXIOM-FINITE-RATIONAL-ASSERTION/0.1","claim_id":claim["claim_id"],"assumptions":[],"variables":variables,
         "conclusion":{"op":"eq","terms":terms,"rhs":wire(expected)}}
    return (json.dumps(doc,sort_keys=True,indent=2)+"\n").encode(),stats,actual


def verify_bytes(claim_raw, source, assertion, schema, *, claim_sha256, source_sha256, assertion_sha256, assertion_schema_sha256, expect_status):
    require(source_sha256==SOURCE_SHA and assertion_schema_sha256==SCHEMA_SHA, "fixed source revision or native schema mismatch")
    for raw,expected,limit in ((claim_raw,claim_sha256,MAX_CLAIM),(source,source_sha256,MAX_SOURCE),
                               (assertion,assertion_sha256,MAX_CLAIM),(schema,assertion_schema_sha256,MAX_SOURCE)):
        pin(raw,expected,limit)
    require(expect_status in ("ACCEPTED","REJECTED"), "explicit expected status required")
    claim=load_json(claim_raw); compiled,stats,actual=compile_claim(claim,source)
    require(compiled==assertion,"archived rational assertion differs from independently compiled source claim")
    result=check_assertion_bytes(assertion,assertion_sha256,expect_status,schema_raw=schema)
    require(result["schema_sha256"]==assertion_schema_sha256,"native schema mismatch")
    return {"format":RESULT,"claim_id":claim["claim_id"],"claim_sha256":claim_sha256,"source_sha256":source_sha256,
            "source_commit":"8957207b78d6ccd1b4654a9dd9c9041b657478ab","assertion_sha256":assertion_sha256,
            "assertion_schema_sha256":assertion_schema_sha256,"assertion_byte_match":True,
            "metric":claim["metric"],"minuend_species":claim["minuend_species"],"subtrahend_species":claim["subtrahend_species"],
            "unit":"mm","sample":stats,"actual_mm":wire(actual),"expected_mm":claim["expected_mm"],"status":result["status"],
            "rational_result":result,"population_inference_performed":False,"statistical_significance_established":False,
            "causal_inference_performed":False,"raw_measurement_replication":False,"scientific_truth_established":False,
            "canonical_promotion_authorized":False,"producer_authenticated":False}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    for n in ("claim","source","assertion"):
        parser.add_argument("--"+n,type=Path,required=True);parser.add_argument("--"+n+"-sha256",required=True)
    parser.add_argument("--assertion-schema-sha256",required=True);parser.add_argument("--expect-status",required=True,choices=("ACCEPTED","REJECTED"))
    parser.add_argument("--compare-report",type=Path);parser.add_argument("--report-sha256")
    a=parser.parse_args(argv)
    try:
        require((a.compare_report is None)==(a.report_sha256 is None),"saved report requires independent pin")
        result=verify_bytes(pinned_bytes(a.claim,a.claim_sha256,MAX_CLAIM),pinned_bytes(a.source,a.source_sha256,MAX_SOURCE),
                            pinned_bytes(a.assertion,a.assertion_sha256,MAX_CLAIM),pinned_bytes(RATIONAL_SCHEMA,a.assertion_schema_sha256,MAX_SOURCE),
                            claim_sha256=a.claim_sha256,source_sha256=a.source_sha256,assertion_sha256=a.assertion_sha256,
                            assertion_schema_sha256=a.assertion_schema_sha256,expect_status=a.expect_status)
        raw=encoded(result)+b"\n"
        if a.compare_report: require(pinned_bytes(a.compare_report,a.report_sha256,MAX_SOURCE)==raw,"saved report differs")
        print(raw.decode(),end="");return 0
    except (ValueError,TypeError,KeyError,RecursionError,csv.Error,ValidationError,OSError) as exc:
        print("invalid or mismatched flipper sample claim",file=sys.stderr);return 2


if __name__=="__main__":
    raise SystemExit(main())
