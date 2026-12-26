"""Independently replay a caller-pinned NOEMA CNF bound JSON report projection.

This consumes the explicit JSON carrier, not native SX or NOEMA codec output
attestation. No path, network, process, synthesis, or identity authority.
"""
import json
import re
from urllib.parse import urlsplit

from axiom.exact import digest, encoded
from axiom import resolution

FORMAT = "AXIOM-NOEMA-CNF-REPLAY/0.1"
MANIFEST = "NOEMA-CNF-REPORT-BINDING/0.1"
BOUND = "NOEMA-CNF-BOUND-REPORTS/0.1"
MAX_JSON = 512 * 1024
SHA = re.compile(r"[0-9a-f]{64}")
ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}")
FIELDS = ("claim_id", "assertion_sha256", "evidence_sha256", "report_sha256",
          "evidence_kind", "status", "reason", "unsatisfiability_established",
          "satisfiability_established", "verified_proof", "satisfying_assignment",
          "source_clause_count", "literal_operations", "solver_completeness_claimed",
          "scientific_truth_established", "producer_authenticated", "canonical_promotion_authorized")
PIN_FIELDS = FIELDS[1:4]
SCHEMA_SHA = "a36dd9db0bea8d8074af9e722557abdd7af14579e64a5a8482bf332d08f70c36"
EVIDENCE_SCHEMA_SHA = "f471eaf9cb1149c14c9111dd47f0cc4d612b04a2ff6a824a58acfa5fe2515270"


def require(condition):
    if not condition:
        raise ValueError("incompatible independently pinned NOEMA CNF replay")


def keys(obj, expected):
    require(type(obj) is dict and set(obj) == set(expected))


def pin(raw, expected, limit=MAX_JSON):
    require(type(raw) is bytes and 0 < len(raw) <= limit and type(expected) is str
            and SHA.fullmatch(expected) is not None and digest(raw) == expected)


def _pairs(pairs):
    obj = {}
    for key, value in pairs:
        require(key not in obj)
        obj[key] = value
    return obj


def _integer(token):
    require(re.fullmatch(r"0|-?[1-9][0-9]{0,20}", token) is not None)
    return int(token)


def _bad(_):
    raise ValueError("noninteger JSON number")


def _parse(raw):
    try:
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs,
                         parse_int=_integer, parse_float=_bad, parse_constant=_bad)
        pending = [(obj, 0)]
        while pending:
            value, depth = pending.pop()
            require(depth <= 12)
            if type(value) is str:
                value.encode("utf-8")
            elif type(value) is dict:
                pending.extend((x, depth + 1) for x in (*value.keys(), *value.values()))
            elif type(value) is list:
                pending.extend((x, depth + 1) for x in value)
        return obj
    except (UnicodeError, RecursionError, OverflowError, TypeError, ValueError):
        raise ValueError("invalid bounded exact JSON") from None


def _match(value, pattern):
    return type(value) is str and pattern.fullmatch(value) is not None


def _attribution(value, claim):
    keys(value, ("speaker", "actor", "mode", "certainty", "scope", "evidence"))
    require(_match(value["speaker"], ID) and _match(value["actor"], ID)
            and value["mode"] == "reported" and value["certainty"] == "certain")
    scope = value["scope"]
    keys(scope, ("id", "speaker", "dimension", "target"))
    require(_match(scope["id"], ID) and _match(scope["speaker"], ID)
            and scope["dimension"] == "run" and scope["target"] == claim)
    ev = value["evidence"]
    require(type(ev) is list and len(ev) == 2)
    for source in ev:
        keys(source, ("id", "speaker", "url"))
        u = source["url"]
        require(_match(source["id"], ID) and _match(source["speaker"], ID)
                and type(u) is str and 0 < len(u) <= 2048 and u.startswith("https://")
                and all(33 <= ord(c) <= 126 for c in u))
        try:
            parsed = urlsplit(u)
            require(parsed.scheme == "https" and parsed.hostname is not None
                    and parsed.username is None and parsed.password is None and "\\" not in u)
        except ValueError:
            raise ValueError("invalid literal source URL") from None
    return [scope["id"], *(s["id"] for s in ev)], [s["url"] for s in ev]


def verify_bound(manifest_raw, bound_raw, *, manifest_sha256, bound_sha256,
                 source_artifacts, source_pins, assertion_schema, evidence_schema,
                 assertion_schema_sha256, evidence_schema_sha256):
    """Return a report only when every ordered case independently replays.

    source_artifacts: caller-owned mapping claim_id -> {assertion,evidence,report} bytes.
    source_pins: independently reviewed mapping claim_id -> the three SHA fields.
    Manifest and bound JSON each have independent raw pins. Schema pins are fixed
    to the exact reviewed native profile. The manifest's prior/schema pins are
    carried as declarations only: this receiver does not validate native wire.
    """
    pin(manifest_raw, manifest_sha256)
    pin(bound_raw, bound_sha256)
    require(assertion_schema_sha256 == SCHEMA_SHA and evidence_schema_sha256 == EVIDENCE_SCHEMA_SHA)
    pin(assertion_schema, assertion_schema_sha256, resolution.MAX_INPUT)
    pin(evidence_schema, evidence_schema_sha256, resolution.MAX_INPUT)
    m, b = _parse(manifest_raw), _parse(bound_raw)
    keys(m, ("profile", "task", "native_prior_sha256", "native_schema_sha256", "cases"))
    keys(b, ("profile", "manifest_sha256", "task", "entries"))
    require(m["profile"] == MANIFEST and b["profile"] == BOUND and _match(m["task"], ID)
            and b["task"] == m["task"] and b["manifest_sha256"] == manifest_sha256
            and _match(m["native_prior_sha256"], SHA) and _match(m["native_schema_sha256"], SHA))
    cases, entries = m["cases"], b["entries"]
    require(type(cases) is list and 1 <= len(cases) <= 7 and type(entries) is list and len(entries) == len(cases))
    seen = {k: set() for k in ("claim_id", *PIN_FIELDS)}
    ids, urls = [], []
    for c, e in zip(cases, entries):
        keys(c, ("claim_id", *PIN_FIELDS, "attribution"))
        keys(e, ("report", "attribution"))
        require(_match(c["claim_id"], resolution.CLAIM) and all(_match(c[k], SHA) for k in PIN_FIELDS))
        for k, values in seen.items():
            require(c[k] not in values)
            values.add(c[k])
        cids, curls = _attribution(c["attribution"], c["claim_id"])
        ids.extend(cids); urls.extend(curls)
        # Canonical encoding also distinguishes booleans from integers.
        require(encoded(e["attribution"]) == encoded(c["attribution"]))
        keys(e["report"], FIELDS)
        require(all(e["report"][k] == c[k] for k in ("claim_id", *PIN_FIELDS)))
    require(len(ids) == len(set(ids)) and len(urls) == len(set(urls)))
    keys(source_artifacts, seen["claim_id"])
    keys(source_pins, seen["claim_id"])
    # Preflight caller-owned artifacts and all independent pins before replay.
    for c in cases:
        name = c["claim_id"]
        supplied = source_artifacts[name]
        expected = source_pins[name]
        keys(supplied, ("assertion", "evidence", "report"))
        keys(expected, PIN_FIELDS)
        for role, field, limit in zip(("assertion", "evidence", "report"), PIN_FIELDS,
                                      (resolution.MAX_INPUT, resolution.MAX_INPUT, resolution.MAX_REPORT)):
            require(expected[field] == c[field])
            pin(supplied[role], expected[field], limit)
    results = []
    for c, e in zip(cases, entries):
        name = c["claim_id"]
        supplied = source_artifacts[name]
        native = resolution.verify(supplied["assertion"], assertion_schema,
                                   supplied["evidence"], evidence_schema)
        native_raw = encoded(native) + b"\n"
        require(native_raw == supplied["report"] and native["claim_id"] == name)
        projected = {k: digest(native_raw) if k == "report_sha256" else native[k] for k in FIELDS}
        require(encoded(projected) == encoded(e["report"]))
        results.append({"claim_id": name, "report_sha256": digest(native_raw),
                        "status": native["status"], "reason": native["reason"],
                        "unsatisfiability_established": native["unsatisfiability_established"],
                        "satisfiability_established": native["satisfiability_established"],
                        "literal_projection_matches": True})
    return {"format": FORMAT, "manifest_sha256": manifest_sha256, "bound_sha256": bound_sha256,
            "assertion_schema_sha256": assertion_schema_sha256, "evidence_schema_sha256": evidence_schema_sha256,
            "task": m["task"], "status": "REPLAY_MATCH", "cases": results,
            "native_codec_validated": False, "attribution_matches_manifest": True,
            "producer_authenticated": False, "scientific_truth_established": False,
            "canonical_promotion_authorized": False}
