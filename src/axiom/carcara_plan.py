"""Candidate opt-in single-check Carcara plan, separate from AXIOM plans 0.1–0.7."""
import argparse, re
from pathlib import Path
from axiom.exact import digest, encoded
from axiom.exact_cli import load_json
from axiom.safe_read import open_regular
from axiom.verification_plan import rooted_path
from axiom.carcara_adapter import check, EXPECTED_EXECUTABLE_SHA256, EXECUTABLE_SIZE, MAX_INPUT
PLAN = "AXIOM-CARCARA-LOCAL-PLAN/0.1"
REPORT = "AXIOM-CARCARA-LOCAL-REPORT/0.1"
REPORT_V2 = "AXIOM-CARCARA-LOCAL-REPORT/0.2"
MAX_PLAN = 4096
MAX_REPORT = 8192
METHOD = "check-carcara-1.2.0-linux-amd64"
VERDICTS = frozenset(("VALID","INVALID","HOLEY","INCONCLUSIVE"))
ROLES = ("executable","problem","proof")

def require(condition, message):
    if not condition: raise ValueError(message)

def valid_pin(value):
    return type(value) is str and re.fullmatch(r"[a-f0-9]{64}",value) is not None

def pin(raw, expected, limit):
    require(type(raw) is bytes and 0 < len(raw) <= limit, "invalid bytes or size")
    require(valid_pin(expected) and digest(raw)==expected, "independent SHA256 pin mismatch")
    return raw

def parse(raw, expected):
    doc=load_json(pin(raw,expected,MAX_PLAN))
    require(type(doc) is dict and set(doc)=={"format","plan_id","method","expected_verdict","artifacts"}, "invalid plan fields")
    require(doc["format"]==PLAN and doc["method"]==METHOD, "unsupported plan or method")
    require(type(doc["plan_id"]) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}",doc["plan_id"]) is not None, "invalid plan id")
    require(type(doc["expected_verdict"]) is str and doc["expected_verdict"] in VERDICTS,"invalid expected verdict")
    artifacts=doc["artifacts"]
    require(type(artifacts) is dict and set(artifacts)==set(ROLES),"invalid artifact roles")
    for role in ROLES:
        spec=artifacts[role]
        require(type(spec) is dict and set(spec)=={"path","sha256"} and type(spec["path"]) is str and 0<len(spec["path"])<=512 and valid_pin(spec["sha256"]), "invalid artifact reference")
    require(artifacts["executable"]["sha256"]==EXPECTED_EXECUTABLE_SHA256,"unsupported executable pin")
    return doc

def read(path, limit):
    with open_regular(path) as file:
        raw=file.read(limit+1)
    require(0<len(raw)<=limit,"artifact size limit")
    return raw

def prepare(raw, expected, root):
    doc=parse(raw,expected)
    require(not root.is_symlink() and root.is_dir(),"expected trusted local directory")
    root=root.resolve(strict=True)
    data={}
    for role in ROLES:
        spec=doc["artifacts"][role]
        limit=EXECUTABLE_SIZE if role=="executable" else MAX_INPUT
        data[role]=pin(read(rooted_path(root,spec["path"]),limit),spec["sha256"],limit)
    require(len(data["executable"])==EXECUTABLE_SIZE,"executable size mismatch")
    return doc,data

def execute(plan_raw, plan_sha256, root, *, allow_carcara=False, report_raw=None, report_sha256=None, report_version="0.1"):
    require(type(report_version) is str and report_version in ("0.1","0.2"), "unsupported report version")
    require(allow_carcara is True, "explicit local Carcara execution opt-in required")
    require((report_raw is None)==(report_sha256 is None),"saved report pin must be paired")
    if report_raw is not None:
        pin(report_raw,report_sha256,MAX_REPORT)
    doc,data=prepare(plan_raw,plan_sha256,root)
    refs=doc["artifacts"]
    result=check(data["executable"],data["problem"],data["proof"],refs["problem"]["sha256"],refs["proof"]["sha256"])
    require(result["verdict"] in VERDICTS and result["accepted"] is (result["verdict"]=="VALID"),"unexpected backend result")
    require(all(result[role+"_sha256"]==refs[role]["sha256"] for role in ROLES),"backend pin mismatch")
    require(all(result[k] is False for k in ("scientific_truth_established","source_authenticated","canonical_promotion_authorized")),"backend authority drift")
    report={"format":REPORT,"plan_id":doc["plan_id"],"plan_sha256":plan_sha256,"method":METHOD,
            "artifact_sha256":{role:refs[role]["sha256"] for role in ROLES},
            "expected_verdict":doc["expected_verdict"],"checker_verdict":result["verdict"],
            "checker_accepted":result["accepted"],"expectation_matched":result["verdict"]==doc["expected_verdict"],
            "returncode":result["returncode"],"stdout_sha256":result["stdout_sha256"],
            "scientific_truth_established":False,"producer_authenticated":False,
            "canonical_promotion_authorized":False,"source_authenticated":False}
    if report_version=="0.2":
        report.update(format=REPORT_V2, stderr_sha256=result["stderr_sha256"],
                      stderr_empty=result["stderr_empty"], inconclusive_reason=result["inconclusive_reason"])
    raw=encoded(report)+b"\n"
    require(len(raw)<=MAX_REPORT,"report byte limit")
    if report_raw is not None:
        require(raw==report_raw,"saved report differs from independently recomputed projection")
    return raw

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--allow-carcara",action="store_true")
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--plan",type=Path,required=True)
    p.add_argument("--plan-sha256",required=True)
    p.add_argument("--report-version", choices=("0.1","0.2"), default="0.1")
    p.add_argument("--report",type=Path)
    p.add_argument("--report-sha256")
    a=p.parse_args(argv)
    try:
        require(a.allow_carcara,"explicit local Carcara execution opt-in required")
        saved=read(a.report,MAX_REPORT) if a.report is not None else None
        raw=execute(read(a.plan,MAX_PLAN),a.plan_sha256,a.root,allow_carcara=a.allow_carcara,report_raw=saved,report_sha256=a.report_sha256,report_version=a.report_version)
        if saved is not None:
            require(read(a.report,MAX_REPORT)==saved,"saved report changed during replay")
        report=load_json(raw)
        import sys
        sys.stdout.buffer.write(raw)
        return 0 if report["checker_accepted"] and report["expectation_matched"] else 1
    except (OSError,ValueError,TypeError,KeyError) as exc:
        p.exit(2, f"Carcara local plan refused: {exc}\n")

if __name__=="__main__":
    raise SystemExit(main())
