"""Verify two literal reported NOEMA quantity projections against typed source claims."""
import argparse
import csv
from fractions import Fraction
import json
from pathlib import Path
import re
import sys
from types import SimpleNamespace

from jsonschema import ValidationError

from axiom import annual_claim, palmer_claim
from axiom.exact import encoded
from axiom.exact_cli import load_json
from axiom.plan_receipt import pinned_bytes

FORMAT = "AXIOM-NOEMA-QUANTITY-BRIDGE-RESULT/0.1"
BASE = "https://raw.githubusercontent.com/e-gnatakis/LibraryOfAlexandriAI/"
PALMER_URL = BASE+"1efe8a604721ebebbf52550a5b05a233077bb992/data/palmer-penguins/result.json"
NOAA_URL = BASE+"316dc369c02c07de4a0d498aca473c4f4c714724/data/noaa-co2/result.json"
PALMER_REPORT = "561ad242c3a9ddca36c864307bea7f1a0fd03afea3a9ca9092f3a98243de45fb"
NOAA_REPORT = "21092c7eb3e503aec589a4e7628ebc47b2995d2d2f247e51d751ecef86290faa"
MAX_PROJECTION = 16 * 1024
MAX_REPORT = 256 * 1024
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,159}")
PROFILES = {
    "palmer": ("palmer-adelie-complete-male-female", PALMER_URL, "sample-mean-body-mass-difference",
               "Adelie complete male minus female", "g", PALMER_REPORT),
    "noaa": ("noaa-annual-1980-1989-vs-2010-2019", NOAA_URL, "annual-mean-co2-difference",
             "2010-2019 minus 1980-1989 equal-weight published annual means", "ppm", NOAA_REPORT),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def fields(obj, names):
    require(isinstance(obj,dict) and set(obj)==set(names),"unexpected normalized projection fields")


def token(value):
    return isinstance(value,str) and ID.fullmatch(value) is not None


def projection_semantics(document):
    """Fixed three-record subset, not a general NOEMA decoder or ledger reducer."""
    fields(document,("profile","context","participants","records"))
    context=document["context"]
    require(document["profile"]=="NOEMA-DISCOURSE/0.2" and isinstance(context,str)
            and context in PROFILES,"unsupported normalized profile/context")
    people=document["participants"]
    require(isinstance(people,list) and 2<=len(people)<=16 and all(token(x) for x in people)
            and len(set(people))==len(people),"invalid participants")
    records=document["records"]
    require(isinstance(records,list) and len(records)==3,"exact scope/source/claim projection required")
    scope,source,claim=records
    fields(scope,("type","id","speaker","dimension","target"))
    fields(source,("type","id","speaker","url"))
    fields(claim,("type","id","speaker","actor","mode","scope","certainty","statement","evidence"))
    require([r["type"] for r in records]==["scope","source","claim"] and
            all(token(r["id"]) and r["speaker"] in people for r in records) and
            len({r["id"] for r in records})==3,"invalid order, identity or speaker")
    target,url,metric,subject,unit,report_pin=PROFILES[context]
    require(scope["dimension"]=="sample" and scope["target"]==target and source["url"]==url,
            "unsupported scope or source identity")
    require(claim["actor"]=="Library" and claim["mode"]=="reported" and claim["certainty"]=="certain"
            and claim["scope"]==scope["id"] and claim["evidence"]==[source["id"]],
            "require exact reported claim with one matching evidence reference")
    statement=claim["statement"]
    fields(statement,("kind","metric","subject","unit","value","uncertainty"))
    require((statement["kind"],statement["metric"],statement["subject"],statement["unit"])==
            ("quantity",metric,subject,unit),"unsupported metric, subject or unit")
    require(statement["uncertainty"]=={"kind":"not-stated"},"unsupported uncertainty semantics")
    exact=statement["value"]
    fields(exact,("numerator","denominator"))
    n,d=exact["numerator"],exact["denominator"]
    require(isinstance(n,str) and re.fullmatch(r"0|-?[1-9][0-9]{0,17}",n) is not None
            and isinstance(d,str) and re.fullmatch(r"[1-9][0-9]{0,17}",d) is not None,
            "expected exact rational decimal tokens")
    value=Fraction(int(n),int(d))
    require((str(value.numerator),str(value.denominator))==(n,d),"expected reduced rational")
    return context,value,report_pin,claim["id"]


def map_claim(context, value, report, raw_pin):
    """Literal mapping to existing typed specs; published result checked separately."""
    if context=="palmer":
        require(report["format"]=="LIBRARY-PALMER-PENGUINS-BODY-MASS/0.1" and report["mass_unit"]=="g"
                and report["source_sha256"]==raw_pin,"reported Palmer source or unit mismatch")
        rows=[r for r in report["species"] if r["species"]==palmer_claim.SPECIES[0]]
        require(len(rows)==1 and rows[0]["male_minus_female_mean_g"]==str(value),
                "reported Adelie field differs from quantity")
        typed={"format":palmer_claim.FORMAT,"claim_id":"palmer-adelie-accepted","source_sha256":raw_pin,
               "source_profile":"PALMER-RAW-CSV-0.1","species":palmer_claim.SPECIES[0],
               "measurement":"Body Mass (g)","statistic":"male_minus_female_arithmetic_sample_mean",
               "missing_policy":"exclude_if_sex_or_mass_NA_no_imputation","unit":"g",
               "expected_difference_g":{"num":value.numerator,"den":value.denominator}}
        return palmer_claim,typed
    require(report["format"]=="LIBRARY-NOAA-CO2-DECADE-CONTRAST/0.1"
            and report["periods"]==["1980-1989","2010-2019"]
            and report["source_sha256"]["co2_annmean_gl.csv"]==raw_pin,
            "reported NOAA scope or raw source mismatch")
    require(Fraction(report["annual"]["difference_ppm"])==value,"reported annual field differs from quantity")
    scaled=value*1000
    require(scaled.denominator==1,"unsupported nonintegral millippm conversion")
    typed={"format":annual_claim.FORMAT,"claim_id":"noaa-annual-difference-millippm-accepted",
           "source_sha256":raw_pin,"source_profile":"NOAA-ANNUAL-CSV-0.1",
           "measurement":"published_annual_co2_mean",
           "statistic":"equal_weight_arithmetic_mean_difference_later_minus_early",
           "unit":"millippm","early":{"start":1980,"end":1989},"later":{"start":2010,"end":2019},
           "expected_difference_millippm":scaled.numerator}
    return annual_claim,typed


def verify(args):
    projection=load_json(pinned_bytes(args.normalized,args.normalized_sha256,MAX_PROJECTION))
    context,value,expected_report,claim_id=projection_semantics(projection)
    require(args.reported_source_sha256==expected_report,"reported snapshot differs from reviewed source URL pin")
    report=load_json(pinned_bytes(args.reported_source,args.reported_source_sha256,MAX_REPORT))
    module,typed=map_claim(context,value,report,args.source_sha256)
    generated=(json.dumps(typed,indent=2)+"\n").encode()
    archived=pinned_bytes(args.claim,args.claim_sha256,module.MAX_CLAIM)
    require(generated==archived,"generated typed claim differs from independently reviewed claim bytes")
    # Execute the existing actual source-to-assertion verifier. No new
    # evaluator, source URL retrieval, or acceptance from NOEMA certainty.
    result=module.verify(SimpleNamespace(claim=args.claim,claim_sha256=args.claim_sha256,
        source=args.source,source_sha256=args.source_sha256,assertion=args.assertion,
        assertion_sha256=args.assertion_sha256,mapping_schema_sha256=args.mapping_schema_sha256,
        assertion_schema_sha256=args.assertion_schema_sha256,expect_status="ACCEPTED"))
    return {"format":FORMAT,"normalized_sha256":args.normalized_sha256,
            "profile":projection["profile"],"context":context,"reported_claim_id":claim_id,
            "reported_actor":"Library","reported_source_sha256":args.reported_source_sha256,
            "reported_source_url":PROFILES[context][1],"reported_quantity":projection["records"][2]["statement"],
            "typed_claim_sha256":args.claim_sha256,"typed_claim_byte_match":True,
            "raw_source_mapping":result,"status":result["status"],"reported_actor_authenticated":False,
            "scientific_truth_established":False,"canonical_promotion_authorized":False,
            "authorization_established":False}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("normalized","reported-source","claim","source","assertion"):
        parser.add_argument("--"+name,type=Path,required=True)
        parser.add_argument("--"+name+"-sha256",required=True)
    parser.add_argument("--mapping-schema-sha256",required=True)
    parser.add_argument("--assertion-schema-sha256",required=True)
    args=parser.parse_args(argv)
    try: result=verify(args)
    except ValidationError: parser.error("typed claim or assertion schema validation failed")
    except (OSError,ValueError,TypeError,KeyError,RecursionError,csv.Error) as exc:
        parser.error(f"NOEMA claim bridge failed: {exc}")
    sys.stdout.buffer.write(encoded(result)+b"\n")
    return 0


if __name__=="__main__":
    raise SystemExit(main())
