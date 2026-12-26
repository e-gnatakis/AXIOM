"""Actual Lean CI integration: repeat pinned proof executions, not a mock backend."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from axiom.lean_record import export_record


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(project):
    return {p.relative_to(project).as_posix():p.read_bytes() for p in project.rglob("*") if p.is_file()}


def args_for(project, record, report, bindings, claim, producer, status, lake, output,
             pins=None):
    if pins is None:
        # Only for actual locally generated reports from this reviewed CI fixture.
        pins = [sha(record), sha(report), sha(bindings),
                json.loads(report.read_bytes())["project_source_manifest_sha256"]]
    return [sys.executable,"-m","axiom.lean_archive_replay",str(record),str(report),str(project),
            "--record-sha256",pins[0],"--report-sha256",pins[1],"--bindings",str(bindings),
            "--bindings-sha256",pins[2],"--project-manifest-sha256",pins[3],
            "--library-claim",claim,"--source-commit",producer,"--expect-status",status,
            "--lake-executable",str(lake),"--timeout-seconds","300","--output-dir",str(output)]


def actual(args, project, status, output):
    before=snapshot(project)
    result=subprocess.run(args,capture_output=True,text=True,timeout=350)
    if result.returncode != 0:
        raise RuntimeError(f"real network-isolated replay failed: {result.stderr}")
    observed=json.loads(result.stdout)
    assert observed["actual_comparator_executed"] and observed["outer_network_isolation_required"]
    assert set(observed["preparation_judgements"].values())=={"success"} and len(observed["preparation_judgements"])==5
    assert "4.37.0" in observed["installed_toolchain_versions"]["lean"] and "4.37.0" in observed["installed_toolchain_versions"]["lake"]
    assert observed["historical_recheck_consistent"] and observed["historical_recorded_status"] == observed["fresh_status"] == status
    assert observed["canonical_promotion_authorized"] is False and observed["producer_authenticated"] is False and observed["truth_established"] is False
    assert sha(output/"adapter.json")==observed["fresh_report_sha256"] and sha(output/"record.json")==observed["fresh_record_sha256"]
    assert snapshot(project)==before and not (project/".lake").exists()
    if status=="ACCEPTED":
        assert observed["all_six_kernels_accepted"] and len(observed["kernel_judgements"])==6
        assert set(observed["kernel_judgements"].values())=={"success"} and not observed["policy_rejection"]
    else:
        assert not observed["all_six_kernels_accepted"] and observed["policy_rejection"]
        assert "failure" in (observed["statement_judgement"],observed["axiom_judgement"])
    print(json.dumps(observed,sort_keys=True))


def rejected(args, wanted=None):
    result=subprocess.run(args,capture_output=True,text=True,timeout=30)
    assert result.returncode==2 and not result.stdout,(result.returncode,result.stdout,result.stderr)
    if wanted:assert wanted in result.stderr,result.stderr


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library",type=Path)
    parser.add_argument("reports",type=Path)
    parser.add_argument("lake",type=Path)
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[1]
    source=subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()
    with tempfile.TemporaryDirectory() as work:
        work=Path(work)
        # Both adapter reports above were produced by actual comparator CI from this
        # reviewed fixture; only the clean source copy is archived for fresh replay.
        for status in ("ACCEPTED","REJECTED"):
            target=work/status.lower()
            target.mkdir()
            project=shutil.copytree(root/"examples/lean-comparator",target/"project",ignore=shutil.ignore_patterns(".lake"))
            report=args.reports/f"lean-{status.lower()}.json"
            raw=report.read_bytes()
            claim="claim-fixture-nat-add-zero"
            record=target/"record.json";record.write_text(json.dumps(export_record(raw,project,claim,source_commit=source)))
            config=json.loads(raw)["comparator_config"]
            bindings=target/"bindings.json"
            bindings.write_text(json.dumps({claim:{"statement_digest":config["challenge_source_sha256"],
                                                  "config_sha256":[config["sha256"]]}}))
            output=target/"fresh";command=args_for(project,record,report,bindings,claim,source,status,args.lake,output)
            actual(command,project,status,output)
            if status=="ACCEPTED":
                missing=list(command);missing[missing.index("--lake-executable")+1]=str(work/"missing-lake")
                missing[missing.index("--output-dir")+1]=str(target/"unavailable")
                rejected(missing,"INCONCLUSIVE")
                assert not (target/"unavailable").exists()
                changed=project/"Solution.lean";raw_source=changed.read_bytes()
                changed.write_bytes(raw_source+b"\n-- tamper\n")
                bad=list(command);bad[bad.index("--output-dir")+1]=str(target/"tampered")
                rejected(bad);assert not (target/"tampered").exists()
                changed.write_bytes(raw_source)
        # Archived, actual EXP-020-E basis proof at existing pinned Library commit.
        exp=args.library/"experiments/exp020-lean"
        basis=exp/"evidence/50606046735/basis";project=basis/"project"
        pins=["3d517fde100dc47491872c606dbcb41932092cc6b12a0ef0653f333ca4a11237",
              "61e43607457cd2eaca9d0620fa1b74db747b006e94dc2dbb4c3b5ce380a",
              "245695693f09267f9331330ed4373aea4dcbf4cdc8260b149ef075d8f028801d",
              "3d0e5fa5a61f18392df11644828822522947014495b4857e3e852aafd7d428a4"]
        output=work/"basis-fresh"
        command=args_for(project,basis/"record.json",basis/"adapter.json",exp/"basis/lean-bindings.json",
                         "claim-exp020-e-basis-f2","86db0ef009029729c1f26d3a644a207151c3ca40",
                         "ACCEPTED",args.lake,output,pins)
        actual(command,project,"ACCEPTED",output)
if __name__=="__main__":
    main()
