#!/usr/bin/env python3
"""Public fixed-fixture AXIOM/Library handoff; report pin is not claim truth."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit

AXIOM_HEAD = "b0cb3ba999374df543868e87cad49f4fbf9003a3"
LIBRARY_HEAD = "8c8acb570310a9d86fb3813ef269057c6243e9b7"
REPORT_COMMIT = "96af1ba9774158ae03ee2ee2cfad27008aa82675"
REPORT_PATH = "research/atg-alpoge-n0-bridge/report.json"
REPORT_URL = "https://github.com/e-gnatakis/AXIOM/blob/" + REPORT_COMMIT + "/" + REPORT_PATH
REPORT_SHA = "4950e201dd7ba93a5f64ce119da602c6af7d998ee5d6536d909a1318c8670983"
REPLAY_SHA = "c5677d29baba57738dfacf429348e5e62dbd036bc406ea17b51bbaab3ff0dcb9"
METADATA_SHA = "d4eba295237093cb6f0906f641e81fa35f29082a9529d2b15be447c56743f34c"
CATALOG_SHA = "05b2b31e081ddf01d3060383371f216c1c2334212208692372592e5fc9371973"
RESOLVER_STDOUT_LEN = 3832
RESOLVER_STDOUT_SHA = "80c6c43d19e32520c9af82c727d4ee181f325883e072d6d5504b8ea18a85adfd"
CONSUMER_SHA = "8fd5d38ed7894509909be9835173592917d5a802f040fa2c07167a7e5a0b43df"
PROVIDER_SHA = "d43cf5c79beb2059782c4d7365b6d8a73b84b87c2dba871ea69da634fb366534"
CONSUMER_SCOPE_SHA = "466743623839028f910a6bb25ac2dd2123b204718cf6e8cd9102c52257103a49"
PROVIDER_SCOPE_SHA = "a00a738110917ce33258312dd845c026966d6b4aa258f7896ab10306f22bb8be"
AUTHORITY_FLAGS = ("canonical_promotion_authorized", "network_used", "registry_mutated",
                   "report_replay_performed", "scientific_dependency_inferred",
                   "scientific_truth_established", "source_identity_authenticated")
ROLE_KEYS = {"calculation_status", "candidate_id", "candidate_sha256", "review_status"}
REF_KEYS = {"archived_reports", "artifact_sha256", "declared_reference", "match_status", "source_url"}
CONSUMER_KEYS = ROLE_KEYS | {"evidence_id", "evidence_type", "recorded_scope", "role"}
PROVIDER_KEYS = ROLE_KEYS | {"evidence_id", "recorded_scope", "replayed_by_view", "role", "status"}
RESOLVER_KEYS = set(AUTHORITY_FLAGS) | {
    "format", "incoming_report_references", "limitations", "manifest_sha256",
    "outgoing_declared_evidence", "selected_candidate", "status"
}
CONSUMER = "alpoge-n0-planar-distortion-01"
PROVIDER = "alpoge-n0-planar-obstruction-01"
ARCHIVE_PATH = "examples/manual-bibliography/alpoge-n0-planar-obstruction-report.json"
ENV = dict(os.environ, GIT_OPTIONAL_LOCKS="0", PYTHONDONTWRITEBYTECODE="1")

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def require(condition, reason):
    if not condition:
        raise ValueError(reason)

def checkout(root, expected):
    def git(*args):
        return subprocess.run(["git", "-C", str(root), *args], env=ENV,
                              check=True, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, timeout=15).stdout
    require(git("rev-parse", "HEAD").decode().strip() == expected, "CHECKOUT_VERSION_MISMATCH")
    require(not git("status", "--porcelain", "--untracked-files=all"), "CHECKOUT_NOT_CLEAN")

def exact_keys(obj, keys, reason):
    require(type(obj) is dict and set(obj) == keys, reason)

def valid_scope(text, expected, reason):
    require(type(text) is str, reason)
    try:
        actual = digest(text.encode("utf-8"))
    except UnicodeError:
        raise ValueError(reason) from None
    require(actual == expected, reason)

def validate_resolver_result(view):
    """Check structure/authority explicitly; the raw stdout pin is checked separately."""
    exact_keys(view, RESOLVER_KEYS, "RESOLVER_SHAPE_MISMATCH")
    require(all(view[flag] is False for flag in AUTHORITY_FLAGS), "RESOLVER_AUTHORITY_FLAG_MISMATCH")
    require(view["format"] == "LIBRARY-CANDIDATE-REPORT-REFERENCES/0.1" and
            view["manifest_sha256"] == CATALOG_SHA and
            view["status"] == "MATCHES_PRESENT", "CATALOG_PIN_MISMATCH")
    selected = view["selected_candidate"]
    exact_keys(selected, ROLE_KEYS, "SELECTED_ROLE_SHAPE_MISMATCH")
    require(selected == {"candidate_id": CONSUMER, "candidate_sha256": CONSUMER_SHA,
                        "calculation_status": "NOT_PERFORMED", "review_status": "UNREVIEWED"},
            "SELECTED_ROLE_MISMATCH")
    require(type(view["incoming_report_references"]) is list and
            not view["incoming_report_references"], "INCOMING_REFERENCE_MISMATCH")
    outgoing = view["outgoing_declared_evidence"]
    require(type(outgoing) is list, "RESOLVER_OUTGOING_SHAPE_MISMATCH")
    for ref in outgoing:
        exact_keys(ref, REF_KEYS, "REFERENCE_SHAPE_MISMATCH")
        require(type(ref["archived_reports"]) is list, "ARCHIVE_ROLE_SHAPE_MISMATCH")
    matches = [ref for ref in outgoing if ref["archived_reports"]]
    require(len(matches) == 1, "REFERENCE_NOT_UNIQUE")
    return matches[0]

def resolve_pinned_stdout(raw):
    require(type(raw) is bytes and len(raw) == RESOLVER_STDOUT_LEN and
            digest(raw) == RESOLVER_STDOUT_SHA, "RESOLVER_STDOUT_PIN_MISMATCH")
    try:
        view = json.loads(raw)
    except (ValueError, UnicodeError):
        raise ValueError("RESOLVER_JSON_INVALID") from None
    return validate_resolver_result(view)

def preflight(ref, report_raw, archive_raw):
    exact_keys(ref, REF_KEYS, "REFERENCE_SHAPE_MISMATCH")
    require(ref["match_status"] == "EXACT_REFERENCE_MATCH", "REFERENCE_NOT_UNIQUE")
    require(ref["artifact_sha256"] == REPORT_SHA, "DECLARED_SHA_MISMATCH")
    url = ref["source_url"]
    require(type(url) is str, "URL_MISMATCH")
    try:
        parts = urlsplit(url)
    except ValueError:
        raise ValueError("URL_MISMATCH") from None
    # Distinguish another immutable commit from a changed origin/path.
    expected_prefix = "/e-gnatakis/AXIOM/blob/"
    if parts.scheme == "https" and parts.netloc == "github.com" and parts.path.startswith(expected_prefix):
        commit, sep, path = parts.path[len(expected_prefix):].partition("/")
        if sep and path == REPORT_PATH:
            require(commit == REPORT_COMMIT, "REPORT_VERSION_MISMATCH")
    require(url == REPORT_URL, "URL_MISMATCH")
    require(type(report_raw) is bytes and digest(report_raw) == REPORT_SHA, "SOURCE_BYTES_MISMATCH")
    require(type(archive_raw) is bytes and digest(archive_raw) == REPORT_SHA, "ARCHIVE_BYTES_MISMATCH")
    require(report_raw == archive_raw, "REPORT_ARCHIVE_DIFFER")
    consumer = ref["declared_reference"]
    providers = ref["archived_reports"]
    exact_keys(consumer, CONSUMER_KEYS, "CONSUMER_ROLE_SHAPE_MISMATCH")
    require(type(providers) is list and len(providers) == 1, "ARCHIVE_ROLE_SHAPE_MISMATCH")
    provider = providers[0]
    exact_keys(provider, PROVIDER_KEYS, "ARCHIVE_ROLE_SHAPE_MISMATCH")
    require(consumer["candidate_id"] == CONSUMER and
            consumer["evidence_id"] == "ev-alpoge-n0-distortion-predecessor-report" and
            consumer["evidence_type"] == "research_artifact" and
            consumer["role"] == "declared_evidence", "CONSUMER_ROLE_MISMATCH")
    require(provider["candidate_id"] == PROVIDER and
            provider["evidence_id"] == "ev-alpoge-n0-axiom-report" and
            provider["role"] == "archived_report" and
            provider["status"] == "ARCHIVED_SCOPED_RESULT" and
            provider["replayed_by_view"] is False, "ARCHIVE_ROLE_MISMATCH")
    require(consumer["candidate_sha256"] == CONSUMER_SHA, "CONSUMER_CANDIDATE_PIN_MISMATCH")
    require(provider["candidate_sha256"] == PROVIDER_SHA, "PROVIDER_CANDIDATE_PIN_MISMATCH")
    valid_scope(consumer["recorded_scope"], CONSUMER_SCOPE_SHA, "CONSUMER_SCOPE_PIN_MISMATCH")
    valid_scope(provider["recorded_scope"], PROVIDER_SCOPE_SHA, "PROVIDER_SCOPE_PIN_MISMATCH")
    require(all(v["review_status"] == "UNREVIEWED" and v["calculation_status"] == "NOT_PERFORMED"
                for v in [consumer, provider]), "REVIEW_STATE_MISMATCH")
    return provider["recorded_scope"]

def run_case(ref, report_raw, archive_raw, replay):
    try:
        scope = preflight(ref, report_raw, archive_raw)
    except ValueError as exc:
        return {"decision": "REFUSED", "reason": str(exc), "native_replay_started": False}
    actual = replay()
    require(actual == report_raw, "NATIVE_REPLAY_BYTES_MISMATCH")
    report = json.loads(actual)
    return {"decision": "PINNED_REPORT_REPLAY_MATCH", "native_replay_started": True,
            "report_sha256": digest(actual), "native_scope": report["native_scope"],
            "library_recorded_scope": scope,
            "native_results": [[x["status"], x["verified_rank"]] for x in report["native"]],
            "source_identity_authenticated": False, "scientific_truth_established": False,
            "canonical_promotion_authorized": False, "lean_comparator_executed": False}

def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("axiom", type=Path)
    cli.add_argument("library", type=Path)
    opt = cli.parse_args(argv)
    axiom, library = opt.axiom.resolve(), opt.library.resolve()
    checkout(axiom, AXIOM_HEAD)
    checkout(library, LIBRARY_HEAD)
    report = (axiom / REPORT_PATH).read_bytes()
    archive = (library / ARCHIVE_PATH).read_bytes()
    base = axiom / Path(REPORT_PATH).parent
    require(digest((base / "replay.py").read_bytes()) == REPLAY_SHA, "REPLAY_SOURCE_MISMATCH")
    require(digest((base / "source-metadata.json").read_bytes()) == METADATA_SHA, "METADATA_MISMATCH")
    result = subprocess.run([sys.executable, "-B", str(library / "scripts/candidate_report_references.py"),
                             CONSUMER], cwd=library, env=ENV, check=True, timeout=30,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    ref = resolve_pinned_stdout(result.stdout)
    launches = 0

    def replay():
        nonlocal launches
        launches += 1
        return subprocess.run([sys.executable, "-B", str(base / "replay.py"), "--source-metadata",
                               str(base / "source-metadata.json")], cwd=axiom,
                              env={**ENV, "PYTHONPATH": str(axiom / "src")}, timeout=60, check=True,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout

    positive = run_case(ref, report, archive, replay)
    require(positive["decision"] == "PINNED_REPORT_REPLAY_MATCH", "POSITIVE_CONTROL_FAILED")
    negatives = {}
    for name, value, reason in [
        ("sha", {"artifact_sha256": "0"*64}, "DECLARED_SHA_MISMATCH"),
        ("url", {"source_url": REPORT_URL.replace("github.com", "example.invalid")}, "URL_MISMATCH"),
        ("version_same_bytes", {"source_url": REPORT_URL.replace(REPORT_COMMIT, AXIOM_HEAD)}, "REPORT_VERSION_MISMATCH"),
    ]:
        negative = run_case({**ref, **value}, report, archive, replay)
        require(negative == {"decision": "REFUSED", "reason": reason, "native_replay_started": False},
                "NEGATIVE_CONTROL_FAILED:" + name)
        negatives[name] = negative
    for name, raw, archived, reason in [
        ("source_bytes", report+b" ", archive, "SOURCE_BYTES_MISMATCH"),
        ("archive_bytes", report, archive+b" ", "ARCHIVE_BYTES_MISMATCH"),
    ]:
        negative = run_case(ref, raw, archived, replay)
        require(negative == {"decision": "REFUSED", "reason": reason, "native_replay_started": False},
                "NEGATIVE_CONTROL_FAILED:" + name)
        negatives[name] = negative
    require(launches == 1, "NEGATIVE_TRIGGERED_NATIVE_REPLAY")
    checkout(axiom, AXIOM_HEAD)
    checkout(library, LIBRARY_HEAD)
    print(json.dumps({"format": "AXIOM-PUBLIC-REPORT-HANDOFF/0.1",
                      "axiom_commit": AXIOM_HEAD, "library_commit": LIBRARY_HEAD,
                      "report_commit": REPORT_COMMIT, "report_url": REPORT_URL,
                      "positive": positive, "negative_controls": negatives, "replay_launches": launches,
                      "network_used_by_demo": False, "registry_mutated": False,
                      "scientific_dependency_inferred": False,
                      "scope": "Fixed public native rank report; no source authentication, Lean check, RH/GRH, physics or canonical promotion."},
                     sort_keys=True, indent=2))

if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        print("Public report handoff refused: " + str(exc), file=sys.stderr)
        raise SystemExit(2) from None
