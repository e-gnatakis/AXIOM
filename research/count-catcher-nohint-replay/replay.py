"""Bounded nohint fixture count from separately pinned author files, offline."""
import argparse
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import re

from axiom.finite_check import check_assertion_bytes

REPO="https://github.com/leansolving/count-catcher"
COMMIT="d2f6db13e111292fb5f9981f4d4b4184ab6bfcb8"
CNF_PATH="lean/test/data/nohint.cnf"
CNF_SHA="057234d33bca330de7bcb272010633a339159fc178177d541f6b1f579fe9d4be"
EXPECTED_PATH="lean/test/expected/CountValid.out"
EXPECTED_SHA="e61901b87cebd6a494c9ec3ee239eef1af9a465d7f20a920fb73d4f2cdd582a6"

def digest(raw):
    return sha256(raw).hexdigest()

def encode(doc):
    return (json.dumps(doc,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()

def parse_cnf(raw):
    # Narrow explicit subset, not a general DIMACS reader. No comments,
    # split clauses, duplicate variables, tautologies or zero-variable input.
    if len(raw)>4096 or not raw.endswith(b"\n"):
        raise ValueError("invalid bounded DIMACS bytes")
    lines=raw.decode("ascii").splitlines()
    header=re.fullmatch(r"p cnf ([1-8]) ([1-9]|10)",lines[0] if lines else "")
    if header is None:
        raise ValueError("unsupported DIMACS header")
    n,k=map(int,header.groups())
    if len(lines)!=k+1:
        raise ValueError("clause count mismatch")
    clauses=[]
    for line in lines[1:]:
        if not re.fullmatch(r"(?:-?[1-8] )+0",line):
            raise ValueError("unsupported clause syntax")
        clause=tuple(map(int,line.split()[:-1]))
        if any(abs(x)>n for x in clause) or len({abs(x) for x in clause})!=len(clause):
            raise ValueError("invalid or duplicate clause variable")
        clauses.append(clause)
    return n,clauses

def bitmask_count(n,clauses):
    return sum(all(any(bool(mask & (1<<(abs(lit)-1)))==(lit>0)
                       for lit in clause) for clause in clauses)
               for mask in range(1<<n))

def inclusion_exclusion(n,clauses):
    # Independently count the union of falsifying assignment subcubes.
    # Intersection of falsification conditions is empty when fixed bits clash.
    total_bad=0
    by_order=[]
    for size in range(1,len(clauses)+1):
        contribution=0
        for subs in combinations(clauses,size):
            fixed={}
            conflict=False
            for clause in subs:
                for lit in clause:
                    i=abs(lit)
                    bit=int(lit<0)
                    if i in fixed and fixed[i]!=bit:
                        conflict=True
                    fixed[i]=bit
            if not conflict:
                contribution+=1<<(n-len(fixed))
        by_order.append(contribution)
        total_bad+=contribution if size%2 else -contribution
    return (1<<n)-total_bad,by_order

def assertion(claim,variables,assumptions,conclusion):
    return {"format":"AXIOM-FINITE-ASSERTION/0.1",
            "claim_id":"count-catcher-nohint-"+claim,
            "variables":[{"name":k,"min":lo,"max":hi} for k,lo,hi in variables],
            "assumptions":assumptions,"conclusion":conclusion}

def checked(doc,status=None):
    raw=encode(doc)
    report=check_assertion_bytes(raw,digest(raw),status)
    return {"assertion_sha256":digest(raw),"native_report":report,
            "native_report_sha256":digest(encode(report))}

def native_count(n,clauses):
    # A Boolean clause is true iff sum(x for positive literals) +
    # sum(1-x for negative literals) >= 1. The conclusion x1 >= 0
    # is intentionally tautological, so applicable assignments count models.
    constraints=[{"terms":{f"x{abs(lit)}":1 if lit>0 else -1 for lit in clause},
                  "op":"ge","rhs":1-sum(lit<0 for lit in clause)}
                 for clause in clauses]
    doc=assertion("domain",[(f"x{i}",0,1) for i in range(1,n+1)],constraints,
                  {"terms":{"x1":1},"op":"ge","rhs":0})
    result=checked(doc)
    counts=result["native_report"]["counts"]
    if counts["domain"]!=1<<n or counts["applicable"]!=counts["satisfying"] or counts["violating"]!=0:
        raise ValueError("native count mapping mismatch")
    return result

def compare_count(actual,expected,status):
    doc=assertion("expected-"+str(expected),[("count",actual,actual)],[],
                  {"terms":{"count":1},"op":"eq","rhs":expected})
    return checked(doc,status)

def replay(cnf,expected):
    if digest(cnf)!=CNF_SHA or digest(expected)!=EXPECTED_SHA or len(cnf)!=41 or len(expected)!=1679:
        raise ValueError("independently pinned source or expected file mismatch")
    n,clauses=parse_cnf(cnf)
    declared=re.findall(r"^count_models nohint: ([0-9]+) models over Fin ([0-9]+),",expected.decode("ascii"),re.M)
    if declared!=[("196","8")] or (n,len(clauses))!=(8,3):
        raise ValueError("unexpected author count statement")
    reported=int(declared[0][0])
    direct=bitmask_count(n,clauses)
    ie,by_order=inclusion_exclusion(n,clauses)
    native=native_count(n,clauses)
    count=native["native_report"]["counts"]["applicable"]
    if not direct==ie==count==reported:
        raise ValueError("count disagreement")
    positive=compare_count(count,reported,"ACCEPTED")
    negative=compare_count(count,reported+1,"REJECTED")
    return {"format":"AXIOM-COUNT-CATCHER-NOHINT-REPLAY/0.1",
            "source":{"repository":REPO,"commit":COMMIT,
                      "cnf":{"path":CNF_PATH,"sha256":digest(cnf),"bytes":len(cnf)},
                      "expected":{"path":EXPECTED_PATH,"sha256":digest(expected),"bytes":len(expected)}},
            "fixture":"nohint","variables":n,"clauses":len(clauses),"domain":1<<n,
            "author_reported_models":reported,"direct_bitmask_models":direct,
            "independent_inclusion_exclusion_models":ie,
            "falsifying_intersection_sums_by_order":by_order,
            "native_finite_grid":native,
            "native_comparison_against_author_expected":positive,
            "native_comparison_against_adjacent_false_expected":negative,
            "adjacent_false_expected":reported+1,
            "scope":{"whole_paper_verification":False,"upstream_tool_executed":False,
                     "cpog_lrat_certificate_checked":False,"lean_theorem_replayed":False,
                     "native_conclusion_is_tautology":True,
                     "native_model_count_is_applicable_count":True,
                     "raw_upstream_files_redistributed":False,
                     "producer_authenticated":False,"scientific_truth_established":False,
                     "canonical_promotion_authorized":False}}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cnf",required=True,type=Path)
    parser.add_argument("--expected",required=True,type=Path)
    args=parser.parse_args()
    try:
        with args.cnf.open("rb") as stream:
            cnf=stream.read(4097)
        with args.expected.open("rb") as stream:
            expected=stream.read(4097)
        print(encode(replay(cnf,expected)).decode(),end="")
    except (OSError,ValueError,TypeError) as exc:
        parser.exit(2,"nohint replay refused: "+str(exc)+"\n")

if __name__=="__main__":
    main()
