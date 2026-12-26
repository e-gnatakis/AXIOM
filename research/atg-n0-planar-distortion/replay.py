"""Exact bounded planar squared-distance distortion for the #94 five-point fixture."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
from fractions import Fraction
from itertools import permutations
from math import prod
from axiom import matrix_rank, rank_synthesis
from axiom.exact import encoded

if not __debug__:
    raise RuntimeError("research replay requires assertions enabled")
SOURCE_REPORT_SHA = "4950e201dd7ba93a5f64ce119da602c6af7d998ee5d6536d909a1318c8670983"
BASE = "96af1ba9774158ae03ee2ee2cfad27008aa82675"
POINTS = [[0,0],[-123,111],[221,365],[33,161],[422,-8]]

def det(a):
    n=len(a)
    return sum((-1)**sum(p[i]>p[j] for i in range(n) for j in range(i+1,n))
               *prod(a[i][p[i]] for i in range(n)) for p in permutations(range(n)))

def rank_case(a,label,schemas,claim=None):
    s=(schemas/"matrix-rank-0.1.schema.json").read_bytes()
    e=(schemas/"matrix-rank-evidence-0.1.schema.json").read_bytes()
    n=len(a)
    raw=encoded({"format":"AXIOM-MATRIX-RANK/0.1","claim_id":label,"field":"Q",
                 "matrix":[[{"num":v,"den":1} for v in row] for row in a],
                 "claimed_rank":n if claim is None else claim})+b"\n"
    result=rank_synthesis.synthesize(raw,s,e)
    cert=encoded(result["evidence"])+b"\n"
    check=matrix_rank.verify(raw,s,cert,e)
    assert check==result["verification_report"]
    assert check["status"]==("ACCEPTED" if claim is None else "REJECTED")
    assert check["certificate_status"]=="CERTIFICATE_VALID" and check["verified_rank"]==n
    assert check["minor_determinant"]=={"num":det(a),"den":1}
    corrupt=json.loads(cert)
    corrupt["left_factor"][0][0]["num"]+=1
    bad=matrix_rank.verify(raw,s,encoded(corrupt)+b"\n",e)
    missing=matrix_rank.verify(raw,s,None,e)
    assert bad["status"]=="INCONCLUSIVE" and bad["certificate_status"]=="INVALID_EVIDENCE"
    assert missing["status"]=="INCONCLUSIVE" and missing["certificate_status"]=="NO_EVIDENCE"
    return {"label":label,"status":check["status"],"verified_rank":n,
            "signed_minor":check["minor_determinant"],"assertion_sha256":sha256(raw).hexdigest(),
            "evidence_sha256":sha256(cert).hexdigest(),"verification_report_sha256":result["verification_report_sha256"],
            "tampered_status":bad["status"],"tampered_reason":bad["reason"],"missing_status":missing["status"]}

def replay(source_raw,schemas):
    if sha256(source_raw).hexdigest()!=SOURCE_REPORT_SHA:
        raise ValueError("source report pin mismatch")
    src=json.loads(source_raw)
    d=src["distance_squared"]
    g=[[d[0][i]+d[0][j]-d[i][j] for j in range(1,5)] for i in range(1,5)]
    assert g==src["gram2"] and det(g)==529
    signed=[]
    native=[]
    for factor,shift,expected in [(250,127,[1246,10509387,-28025032,-110328795]),
                                  (500,157,[2686,45700947,5666917428,69937132005])]:
        a=[[factor*g[i][j]-shift*(1+int(i==j)) for j in range(4)] for i in range(4)]
        blocks=[[row[:k] for row in a[:k]] for k in range(1,5)]
        minors=[det(b) for b in blocks]
        assert minors==expected
        pivots=[Fraction(minors[i],1 if i==0 else minors[i-1]) for i in range(4)]
        signs=[1 if p>0 else -1 for p in pivots]
        signed.append({"matrix":a,"minors":minors,"ldl_pivots":[[v.numerator,v.denominator] for v in pivots],"pivot_signs":signs})
        for i,b in enumerate(blocks,1):
            native.append(rank_case(b,f"n0-distortion-{shift}-minor-{i}",schemas))
    assert signed[0]["pivot_signs"]==[1,1,-1,1] and signed[1]["pivot_signs"]==[1,1,1,1]
    native.append(rank_case(signed[0]["matrix"],"n0-distortion-false-rank3",schemas,3))
    # Rational squared inequality (411/1000)/sqrt(6)>1/6.
    assert 6*411**2>1000**2
    assert 6*400**2<=1000**2   # false numeric comparison control
    # Reversed sign of the first negative minor is not a valid exact signature.
    false_minors=signed[0]["minors"][:]
    false_minors[2]*=-1
    assert false_minors!=[det([row[:k] for row in signed[0]["matrix"][:k]]) for k in range(1,5)]
    p=POINTS
    numer=[[sum((a-b)**2 for a,b in zip(u,v)) for v in p] for u in p]
    residual=[[numer[i][j]-10000*d[i][j] for j in range(5)] for i in range(5)]
    maximum=max(abs(v) for row in residual for v in row)
    assert maximum==3164
    assert Fraction(maximum,10000)==Fraction(791,2500)
    assert Fraction(maximum,10000)>Fraction(31,100) # this witness does not certify 0.31
    return {"source_report_sha256":SOURCE_REPORT_SHA,"source_base":BASE,
            "metric":"max absolute additive squared-distance error among ten labelled pairs",
            "source_distance_squared":d,"source_twice_gram":g,"signed_minor_checks":signed,
            "native":native,"planar_points_numerator":p,"point_denominator":100,
            "planar_squared_distance_numerator":numer,"squared_distance_denominator":10000,
            "residual_numerator":residual,"max_residual_numerator":maximum,
            "strict_lower":[1,6],"upper":[791,2500],
            "controls":{"reversed_minor_sign_rejected":True,"false_numeric_comparison_rejected":True,
                        "witness_fails_upper_31_over_100":True},
            "native_scope":"exact rational matrix rank and signed full-rank minor determinant only",
            "inertia_trace_and_compactness_native_verified":False,
            "optimality_claimed":False,"source_authenticated":False,"rh_grh_verified":False,
            "full_atg_verified":False,"physics_derived":False,"canonical_promotion_authorized":False}

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-report",required=True,type=Path)
    parser.add_argument("--schemas",required=True,type=Path)
    args=parser.parse_args()
    print(json.dumps(replay(args.source_report.read_bytes(),args.schemas),indent=2,sort_keys=True))
