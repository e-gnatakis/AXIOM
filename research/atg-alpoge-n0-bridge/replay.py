"""Exact reconstruction of the bounded N0 lattice illustration (not RH/GRH verification)."""
import json
import argparse
from math import prod
from hashlib import sha256
from itertools import product, permutations, combinations
from pathlib import Path
from axiom import matrix_rank, rank_synthesis
from axiom.exact import encoded

if not __debug__:
    raise RuntimeError("research replay requires assertions enabled")

ROOT = Path(__file__).resolve().parents[2] if "__file__" in globals() and __file__ != "<stdin>" else Path.cwd()
SCHEMAS = ROOT / "src/axiom/schemas"
Z, ONE, W, A = (0,0), (1,0), (0,1), (1,1)
BASIS = [(ONE,Z),(W,Z),(Z,ONE),(Z,W)]

def add(a,b): return (a[0]+b[0], a[1]+b[1])
def scale(a,k): return tuple(k*x for x in a)
def cj(a): return (a[0]+a[1],-a[1])
def mul(a,b):
    x,y=a; u,v=b
    return (x*u-6*y*v,x*v+y*u+y*v)
def norm(a): return a[0]**2+a[0]*a[1]+6*a[1]**2
def herm(u,v):
    x,y=u; s,t=v
    return add(scale(add(mul(cj(x),s),mul(cj(y),t)),3),
               add(mul(mul(cj(x),A),t),mul(mul(cj(y),cj(A)),s)))
def q(u):
    r,i=herm(u,u)
    assert i==0
    return r
def sub(u,v): return tuple(add(x,scale(y,-1)) for x,y in zip(u,v))
def tr(a): return 2*a[0]+a[1]
def determinant(m):
    n=len(m)
    return sum((-1)**sum(p[i]>p[j] for i in range(n) for j in range(i+1,n))
               * prod(m[i][p[i]] for i in range(n))
               for p in permutations(range(n)))

def rank_case(label,g,claim,expected):
    s=(SCHEMAS/"matrix-rank-0.1.schema.json").read_bytes()
    e=(SCHEMAS/"matrix-rank-evidence-0.1.schema.json").read_bytes()
    raw=encoded({"format":"AXIOM-MATRIX-RANK/0.1","claim_id":label,"field":"Q",
                 "matrix":[[{"num":v,"den":1} for v in row] for row in g],"claimed_rank":claim})+b"\n"
    result=rank_synthesis.synthesize(raw,s,e)
    assert result["status"]==expected
    cert=encoded(result["evidence"])+b"\n"
    check=matrix_rank.verify(raw,s,cert,e)
    assert check==result["verification_report"]
    assert check["certificate_status"]=="CERTIFICATE_VALID"
    corrupted=json.loads(cert)
    corrupted["left_factor"][0][0]["num"]+=1
    bad=matrix_rank.verify(raw,s,encoded(corrupted)+b"\n",e)
    assert bad["status"]=="INCONCLUSIVE" and bad["certificate_status"]=="INVALID_EVIDENCE"
    missing=matrix_rank.verify(raw,s,None,e)
    assert missing["status"]=="INCONCLUSIVE" and missing["certificate_status"]=="NO_EVIDENCE"
    return {"label":label,"assertion_sha256":sha256(raw).hexdigest(),
            "evidence_sha256":sha256(cert).hexdigest(),"report_sha256":sha256(encoded(result)+b"\n").hexdigest(),
            "verification_report_sha256":result["verification_report_sha256"],
            "schema_sha256":sha256(s).hexdigest(),"evidence_schema_sha256":sha256(e).hexdigest(),
            "status":check["status"],"verified_rank":check["verified_rank"],"minor":check["minor_determinant"],
            "tampered_status":bad["status"],"tampered_reason":bad["reason"],"missing_status":missing["status"]}

SOURCE_PIN = "d4eba295237093cb6f0906f641e81fa35f29082a9529d2b15be447c56743f34c"

def replay(metadata_raw):
    if sha256(metadata_raw).hexdigest()!=SOURCE_PIN:
        raise ValueError("metadata pin mismatch")
    metadata=json.loads(metadata_raw)
    expected=metadata["claims"]
    # 3*q= N(3*x+A*y)+N(y); swapping roles gives the other bound.
    # N(x), N(y)<=9 whenever q<=3. Since 4*N(a+b*w)=(2a+b)^2+23*b^2,
    # then |b|<=1, |a|<=3 (integer). Exhaustive bounded search, not an arbitrary grid.
    small=sorted((a,b) for a,b in product(range(-3,4),range(-1,2)) if norm((a,b))<=9)
    shell=[]
    for u in product(small,repeat=2):
        x,y=u
        Q=q(u)
        assert 3*Q==norm(add(scale(x,3),mul(A,y)))+norm(y)
        assert 3*Q==norm(add(scale(y,3),mul(cj(A),x)))+norm(x)
        if 0<Q<=3: shell.append((Q,u))
    assert {v for v,u in shell}=={3} and len(shell)==12
    reps=[u for v,u in shell if next(x for a in u for x in a if x)>0]
    assert len(reps)==6
    frame=[]
    for z in BASIS:
        r=[Z,Z]
        for u in reps:
            for j in range(2): r[j]=add(r[j],mul(u[j],herm(u,z)))
        assert tuple(r)==tuple(scale(x,9) for x in z)
        frame.append(r)
    ds=[add(mul(u[0],v[1]),scale(mul(u[1],v[0]),-1)) for u,v in combinations(reps,2)]
    assert len(ds)==15 and all(d!=Z for d in ds)
    G=[[tr(herm(u,v)) for v in BASIS] for u in BASIS]
    pts=[(Z,Z)]+BASIS
    D=[[q(sub(u,v)) for v in pts] for u in pts]
    assert G==[[D[0][i]+D[0][j]-D[i][j] for j in range(1,5)] for i in range(1,5)]
    assert determinant(G)==529
    planar=[row[:2] for row in G[:2]]
    split=[[2,1,0,0],[1,12,0,0],[0,0,2,1],[0,0,1,12]]
    assert G==expected["gram2"] and determinant(G)==expected["gram2_det"]
    assert len(reps)==expected["frame_pairs"] and len(shell)==2*expected["frame_pairs"]
    return {"source_metadata_sha256":SOURCE_PIN,"source_bytes_rechecked":False,"source_authenticated":False,
            "native_scope":"exact rational matrix rank only","rh_grh_verified":False,"full_atg_verified":False,
            "physics_derived":False,"canonical_promotion_authorized":False,"small_norm_elements":small,"enumerated_pairs":len(small)**2,"min_nonzero_squared_norm":3,
            "shell_count":len(shell),"frame_representatives":reps,"frame_images":frame,"nonzero_direction_determinants":ds,
            "distance_squared":D,"gram2":G,"leading_principal_minors":[determinant([row[:i] for row in G[:i]]) for i in range(1,5)],
            "failed_initial_min2_witness_q":q((ONE,(-1,0))),
            "native":[rank_case("n0-real-gram-rank4",G,4,"ACCEPTED"),rank_case("n0-false-rank2",G,2,"REJECTED"),
                      rank_case("n0-planar-restriction",planar,2,"ACCEPTED"),rank_case("split-rank2-hermitian-real-rank4",split,4,"ACCEPTED")]}
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-metadata",type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(replay(args.source_metadata.read_bytes()),sort_keys=True,indent=2))
