"""Pinned R Project source replay; no network and no raw data redistribution."""
import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import re

from axiom.rational_check import check_assertion_bytes

SOURCE_URL = "https://svn.r-project.org/R/trunk/src/library/datasets/data/morley.tab?p=90766"
SOURCE_SHA256 = "6247b3d5551d71e2fb882d36a8803c497397a3c0e2ca05448d2b667f537b80b2"
SOURCE_BYTES = 2122
NIST_CERTIFIED = "https://itl.nist.gov/div898/strd/univ/certvalues/michelso.html"
MEAN = F("299.852400000000")
STD = F("0.0790105478190518")
LAG = F("0.535199668621283")
STD_ULP = F(1,10**16)
LAG_ULP = F(1,10**15)

def digest(raw):
    return sha256(raw).hexdigest()

def encoded(doc):
    return (json.dumps(doc, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()

def wire(x):
    x=F(x)
    return {"num":x.numerator,"den":x.denominator}

def parse(raw):
    lines=raw.decode("ascii").splitlines()
    if len(lines)!=102 or lines[0].split()!=["Expt","Run","Speed"] or lines[-1]!="":
        raise ValueError("unexpected fixed R table layout")
    rows=[]
    for i,line in enumerate(lines[1:-1]):
        if not re.fullmatch(r" *[0-9]+ +[0-9]+ +[0-9]+ +[0-9]+ *",line):
            raise ValueError("invalid row")
        row,expt,run,speed=map(int,line.split())
        if (row,expt,run)!=(i+1,i//20+1,i%20+1) or speed>100000:
            raise ValueError("row order/experiment/run or speed invalid")
        rows.append(speed)
    if len(rows)!=100:
        raise ValueError("expected 100 measurements")
    return rows

def aggregates(speeds):
    n=len(speeds)
    if n<2:
        raise ValueError("need two observations")
    s=sum(speeds)
    mean=F(s,n)
    # Centered exact rational sums on the integer-coded data.
    ss=sum((x-mean)**2 for x in speeds)
    lag=sum((x-mean)*(y-mean) for x,y in zip(speeds[1:],speeds[:-1]))
    if ss<=0:
        raise ValueError("zero centered sum")
    # Independent integer expansion of the centered sums, including endpoints
    # for the lag calculation; no use of per-row fractional centered values.
    ss2=F(n*sum(x*x for x in speeds)-s*s,n)
    lag2=F(n*n*sum(x*y for x,y in zip(speeds[1:],speeds[:-1]))
           -n*s*(2*s-speeds[0]-speeds[-1])+(n-1)*s*s,n*n)
    if (ss,lag)!=(ss2,lag2):
        raise ValueError("independent aggregate disagreement")
    return n,s,ss,lag

def assertion(claim,variables,coefficients,op,rhs):
    return {"format":"AXIOM-FINITE-RATIONAL-ASSERTION/0.1",
            "claim_id":"michelson-r-"+claim,
            "variables":[{"name":k,"min":wire(v),"max":wire(v),"step":wire(1)}
                         for k,v in variables.items()],
            "assumptions":[],
            "conclusion":{"terms":{k:wire(v) for k,v in coefficients.items()},
                          "op":op,"rhs":wire(rhs)}}

def run_case(doc,status):
    raw=encoded(doc)
    out=check_assertion_bytes(raw,digest(raw),status)
    return {"assertion":doc,"assertion_sha256":digest(raw),
            "native_report":out,"native_report_sha256":digest(encoded(out)),
            "expected_status":status}

def midpoint_case(name,ss,lag,bound,op,status):
    # A finite decimal midpoint has at most 16 digits after decimal.
    # Split into two eight-place limbs so all wire literals stay within
    # native rational schema bounds (no tolerance and no rounding).
    scaled=bound*10**16
    if scaled.denominator!=1:
        raise ValueError("unsupported midpoint")
    hi,lo=divmod(scaled.numerator,10**8)
    if F(hi,10**8)+F(lo,10**16)!=bound:
        raise ValueError("midpoint reconstruction mismatch")
    doc=assertion(name,{"lag":lag,"hi":F(hi,10**8),"lo":F(lo,10**8)},
                  {"lag":1/ss,"hi":-1,"lo":F(-1,10**8)},op,0)
    return run_case(doc,status)

def replay(raw):
    if len(raw)!=SOURCE_BYTES or digest(raw)!=SOURCE_SHA256:
        raise ValueError("R source bytes differ from independent pin")
    n,s,ss,lag=aggregates(parse(raw))
    mean=299+F(s,1000*n)
    variance=ss/((n-1)*10**6)
    rho=lag/ss
    std_rounds=(STD-STD_ULP/2)**2<variance<(STD+STD_ULP/2)**2
    lag_rounds=LAG-LAG_ULP/2<rho<LAG+LAG_ULP/2
    adjacent=LAG+LAG_ULP
    adjacent_rounds=adjacent-LAG_ULP/2<rho<adjacent+LAG_ULP/2
    if (mean!=MEAN or variance!=F(2341,375000) or rho!=F(2067289,3862650)
            or not std_rounds or not lag_rounds or adjacent_rounds):
        raise ValueError("scoped published arithmetic or negative outcome mismatch")
    cases=[
        run_case(assertion("mean",{"total":s,"offset":299},{"total":F(1,1000*n),"offset":1},
                           "eq",MEAN),"ACCEPTED"),
        run_case(assertion("sample-variance",{"ss":ss},{"ss":F(1,(n-1)*10**6)},
                           "eq",F(2341,375000)),"ACCEPTED"),
        midpoint_case("lag-lower",ss,lag,LAG-LAG_ULP/2,"gt","ACCEPTED"),
        midpoint_case("lag-upper",ss,lag,LAG+LAG_ULP/2,"lt","ACCEPTED"),
        midpoint_case("adjacent-false-lag-lower",ss,lag,adjacent-LAG_ULP/2,"gt","REJECTED"),
    ]
    return {"format":"AXIOM-MICHELSON-R-CROSS-SOURCE-REPLAY/0.1",
            "source":{"url":SOURCE_URL,"revision":90766,"bytes":len(raw),"sha256":digest(raw),
                      "scope":"R morley table; NIST raw bytes not obtained"},
            "certified_metadata":{"url":NIST_CERTIFIED,
                "mean":"299.852400000000","sample_standard_deviation":"0.0790105478190518",
                "lag1_autocorrelation":"0.535199668621283"},
            "row_count":n,"row_order":"five experiments in order, twenty runs in order per experiment",
            "units":"millions of meters per second; (299000 + Speed)/1000",
            "integer_coded_aggregates":{"sum":s,"centered_ss":wire(ss),"centered_lag1":wire(lag)},
            "independent_integer_expansion_agrees":True,
            "mean":wire(mean),"sample_variance":wire(variance),"lag1_autocorrelation":wire(rho),
            "standalone_exact_squared_standard_deviation_midpoint_match":std_rounds,
            "standalone_exact_lag1_midpoint_match":lag_rounds,
            "adjacent_false_lag1":"0.535199668621284","adjacent_false_matches":adjacent_rounds,
            "native_cases":cases,
            "scope":{"native_raw_row_reconstruction":False,"nist_raw_source_replayed":False,
                     "nist_raw_source_identity_established":False,"raw_data_redistributed":False,
                     "measurement_replication":False,"whole_paper_verification":False,
                     "scientific_truth_established":False,"producer_authenticated":False,
                     "canonical_promotion_authorized":False}}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,required=True,help="independently acquired exact R table")
    args=parser.parse_args()
    try:
        with args.source.open("rb") as stream:
            raw=stream.read(SOURCE_BYTES+1)
        print(encoded(replay(raw)).decode(),end="")
    except (OSError,ValueError,TypeError) as exc:
        parser.exit(2,"Michelson replay refused: "+str(exc)+"\n")

if __name__=="__main__":
    main()
