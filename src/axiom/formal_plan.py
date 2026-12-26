"""Typed 0.7 formal evidence steps: preflight pinned artifacts, execute explicit verifiers."""
from jsonschema import Draft202012Validator

from axiom.exact import digest, encoded
from axiom.exact_cli import load_json
from axiom.plan_receipt import pinned_bytes
from axiom.polynomial_identity import MAX_INPUT, MAX_REPORT, validate_ast
from axiom.identity_certificate import strict_pair
from axiom import polynomial_identity, identity_certificate, bernstein_interval, bernstein_certificate
from axiom import bernstein_box, box_certificate, rational_function_identity, rational_function_certificate
from axiom import linear_implication
from axiom.validate import SCHEMA_PATH

FORMAT = "AXIOM-FORMAL-CHECK/0.1"
FORMAL_SCHEMA = SCHEMA_PATH.with_name("formal-check-0.1.schema.json")
CERTIFICATES = {
    "verify-identity-certificate": (polynomial_identity.IDENTITY_SCHEMA, identity_certificate.CERT_SCHEMA,
                                   identity_certificate.RESULT_FORMAT, "polynomial_identity_established"),
    "verify-interval-certificate": (bernstein_interval.INTERVAL_SCHEMA, bernstein_certificate.CERT_SCHEMA,
                                   bernstein_certificate.RESULT_FORMAT, "nonnegativity_established"),
    "verify-box-certificate": (bernstein_box.BOX_SCHEMA, box_certificate.CERT_SCHEMA,
                               box_certificate.RESULT_FORMAT, "nonnegativity_established"),
    "verify-rational-function-certificate": (rational_function_identity.FUNCTION_SCHEMA, rational_function_certificate.CERT_SCHEMA,
                                             rational_function_certificate.RESULT_FORMAT, "rational_function_identity_established"),
}
METHODS = frozenset((*CERTIFICATES, "check-linear-evidence", "check-box-nonnegativity"))
CERT_REPORT_FIELDS = {"format", "status", "verified_outcome", "certificate_sha256", "assertion_sha256",
                      "assertion_schema_sha256", "certificate_schema_sha256", "independent_integer_operations",
                      "canonical_promotion_authorized", "scientific_truth_established", "producer_authenticated"}
LINEAR_REPORT_FIELDS = {"format", "claim_id", "domain", "variables", "assertion_sha256", "assertion_schema_sha256",
                        "evidence_sha256", "evidence_schema_sha256", "evidence_kind", "status", "reason",
                        "implication_established", "nonvacuity_established", "combined_affine", "witness",
                        "solver_completeness_claimed", "scientific_truth_established", "canonical_promotion_authorized",
                        "producer_authenticated", "arithmetic_operations"}
BOX_REPORT_FIELDS = {"format", "claim_id", "variables", "assertion_sha256", "schema_sha256", "box", "scope",
                     "root_tensor_coefficients", "leaves", "coverage_complete", "counterexample", "status",
                     "resource_limit", "nonnegativity_established", "scientific_truth_established",
                     "producer_authenticated", "canonical_promotion_authorized", "arithmetic_operations"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def exact_numbers(value):
    """Bound all exact rational pairs and reject floats even in skipped artifacts."""
    stack = [value]
    while stack:
        item = stack.pop()
        if isinstance(item, dict):
            if set(item) == {"num", "den"}:
                strict_pair(item)
            else:
                stack.extend(item.values())
        elif isinstance(item, list):
            stack.extend(item)
        elif type(item) is float:
            raise ValueError("formal artifact contains noninteger numeric representation")


def canonical_json(raw):
    value = load_json(raw)
    require(encoded(value) + b"\n" == raw, "expected canonical formal evidence/report bytes")
    exact_numbers(value)
    return value


def validate_source(method, raw, schema):
    doc = load_json(raw)
    if method == "verify-identity-certificate":
        validate_ast(doc, load_json(schema))
    elif method == "verify-interval-certificate":
        bernstein_interval.prepare(raw, schema)
    elif method in ("verify-box-certificate", "check-box-nonnegativity"):
        bernstein_box.prepare(raw, schema)
    elif method == "verify-rational-function-certificate":
        rational_function_identity.operands(doc, load_json(schema))
    elif method == "check-linear-evidence":
        # Shared structural/rational parser only; no proof/witness evaluation.
        linear_implication.prepare_assertion(raw, schema)
    else:
        raise ValueError("unsupported formal profile")
    return doc


def validate_certificate(method, cert, cert_schema, doc, pins, expected):
    Draft202012Validator(load_json(cert_schema)).validate(cert)
    require(cert["assertion_sha256"] == pins["assertion"] and cert["assertion_schema_sha256"] == pins["schema"]
            and cert["certificate_schema_sha256"] == pins["certificate_schema"]
            and cert["claim_id"] == doc["claim_id"] and cert["status"] == expected,
            "formal certificate assertion/claim/schema/expected outcome mismatch")
    if method == "verify-interval-certificate":
        require(cert["variable"] == doc["variable"] and cert["interval"] == doc["interval"],
                "formal certificate interval identity mismatch")
    else:
        require(cert["variables"] == doc["variables"], "formal certificate variable identity mismatch")
    if method == "verify-box-certificate":
        require(cert["box"] == doc["box"], "formal certificate box identity mismatch")
    if method == "verify-rational-function-certificate":
        require(cert["domain"] == doc["domain"], "formal certificate domain identity mismatch")


def validate_linear_evidence(evidence, evidence_schema, doc, pins):
    Draft202012Validator(load_json(evidence_schema)).validate(evidence)
    require(evidence["assertion_sha256"] == pins["assertion"], "linear evidence assertion identity mismatch")
    linear_implication.exact_mapping(evidence["assignment"], doc["variables"])
    if evidence["kind"] == "nonnegative_combination":
        for weight in evidence["weights"]:
            linear_implication.bounded_rational(weight)
        linear_implication.bounded_rational(evidence["slack"])


def validate_report(method, report, pins, expected, claim):
    """Check declared archive shape/identity, never infer mathematical validity from it."""
    require(isinstance(report, dict), "expected formal report object")
    require(report.get("scientific_truth_established") is False and report.get("producer_authenticated") is False
            and report.get("canonical_promotion_authorized") is False, "formal report authority mismatch")
    if method in CERTIFICATES:
        _, _, format_name, theorem_flag = CERTIFICATES[method]
        fields = CERT_REPORT_FIELDS | {theorem_flag}
        if method == "verify-rational-function-certificate":
            fields |= {"domain", "common_domain_nonempty_established", "equal_defined_domains_established",
                       "equality_at_undefined_points_established"}
            require(report.get("domain") == rational_function_identity.DOMAIN
                    and report.get("common_domain_nonempty_established") is True
                    and report.get("equal_defined_domains_established") is False
                    and report.get("equality_at_undefined_points_established") is False,
                    "rational-function scope mismatch")
        require(set(report) == fields and report["format"] == format_name
                and report["status"] == "CERTIFICATE_VALID" and report["verified_outcome"] == expected
                and report[theorem_flag] is (expected == "ACCEPTED"), "formal certificate report shape/outcome mismatch")
        require(type(report["independent_integer_operations"]) is int and 0 <= report["independent_integer_operations"] <= 65536,
                "invalid independent operation count")
        require(report["assertion_sha256"] == pins["assertion"] and report["assertion_schema_sha256"] == pins["schema"]
                and report["certificate_sha256"] == pins["certificate"]
                and report["certificate_schema_sha256"] == pins["certificate_schema"], "formal certificate report pin mismatch")
    elif method == "check-linear-evidence":
        require(set(report) == LINEAR_REPORT_FIELDS and report["format"] == linear_implication.RESULT_FORMAT
                and report["claim_id"] == claim and report["status"] == expected
                and report["domain"] == linear_implication.DOMAIN and report["solver_completeness_claimed"] is False
                and report["implication_established"] is (expected == "ACCEPTED")
                and report["nonvacuity_established"] is (expected in ("ACCEPTED", "REJECTED"))
                and (report["witness"] is None) == (expected == "INCONCLUSIVE")
                and (report["combined_affine"] is None) == (expected != "ACCEPTED"), "linear report shape/outcome mismatch")
        require(report["assertion_sha256"] == pins["assertion"] and report["assertion_schema_sha256"] == pins["schema"]
                and report["evidence_sha256"] == pins.get("evidence")
                and report["evidence_schema_sha256"] == pins["evidence_schema"], "linear report pin mismatch")
        require(type(report["arithmetic_operations"]) is int and 0 <= report["arithmetic_operations"] <= 65536,
                "invalid linear operation count")
    else:
        require(method == "check-box-nonnegativity" and set(report) == BOX_REPORT_FIELDS
                and report["format"] == bernstein_box.RESULT_FORMAT and report["claim_id"] == claim
                and report["status"] == expected and report["nonnegativity_established"] is (expected == "ACCEPTED")
                and (report["counterexample"] is not None) == (expected == "REJECTED"), "bounded box report shape/outcome mismatch")
        require(report["assertion_sha256"] == pins["assertion"] and report["schema_sha256"] == pins["schema"],
                "bounded box report pin mismatch")
        require(type(report["arithmetic_operations"]) is int and 0 <= report["arithmetic_operations"] <= 65536,
                "invalid box operation count")


def prepare_formal(step, root, rooted_path):
    """Preflight every pinned artifact even for a dependency-blocked step."""
    method = step["method"]
    pins = {}
    blobs = {}

    def artifact(role, spec, limit):
        path = rooted_path(root, spec["path"])
        blobs[role] = pinned_bytes(path, spec["sha256"], limit)
        pins[role] = spec["sha256"]

    def schema(role, path, pin):
        blobs[role] = pinned_bytes(path, pin, MAX_INPUT)
        pins[role] = pin

    artifact("assertion", step["artifact"], MAX_INPUT)
    artifact("report", step["report"], MAX_REPORT)
    schema("formal_envelope_schema", FORMAL_SCHEMA, step["formal_envelope_schema_sha256"])
    if method in CERTIFICATES:
        source_schema, cert_schema, _, _ = CERTIFICATES[method]
        schema("schema", source_schema, step["schema_sha256"])
        schema("certificate_schema", cert_schema, step["certificate_schema_sha256"])
        artifact("certificate", step["certificate"], MAX_REPORT)
    elif method == "check-linear-evidence":
        schema("schema", linear_implication.ASSERTION_SCHEMA, step["schema_sha256"])
        schema("evidence_schema", linear_implication.EVIDENCE_SCHEMA, step["evidence_schema_sha256"])
        if step["evidence"] is not None:
            artifact("evidence", step["evidence"], MAX_INPUT)
    elif method == "check-box-nonnegativity":
        schema("schema", bernstein_box.BOX_SCHEMA, step["schema_sha256"])
    else:
        raise ValueError("unsupported formal step")
    doc = validate_source(method, blobs["assertion"], blobs["schema"])
    require(doc["claim_id"] == step["claim_id"], "formal assertion claim identity differs from plan")
    if method in CERTIFICATES:
        cert = canonical_json(blobs["certificate"])
        validate_certificate(method, cert, blobs["certificate_schema"], doc, pins, step["expected_status"])
    evidence = None
    if "evidence" in blobs:
        evidence = load_json(blobs["evidence"])
        exact_numbers(evidence)
        validate_linear_evidence(evidence, blobs["evidence_schema"], doc, pins)
    report = canonical_json(blobs["report"])
    validate_report(method, report, pins, step["expected_status"], step["claim_id"])
    if method == "check-linear-evidence":
        require(report["variables"] == doc["variables"] and report["evidence_kind"] ==
                (evidence["kind"] if evidence is not None else None), "linear report variable/evidence identity mismatch")
    if method == "check-box-nonnegativity":
        require(report["variables"] == doc["variables"] and report["box"] == doc["box"],
                "bounded box report variable/domain identity mismatch")
    # Archived shape/pin bindings are not a successful independent replay.
    return blobs, pins


def certificate_backend(method):
    if method == "verify-identity-certificate":
        return identity_certificate.certificate_verification_report
    if method == "verify-interval-certificate":
        return bernstein_certificate.certificate_verification_report
    if method == "verify-box-certificate":
        return box_certificate.certificate_verification_report
    if method == "verify-rational-function-certificate":
        return rational_function_certificate.certificate_verification_report
    raise ValueError("unsupported certificate method")


def execute_formal(step, blobs, pins):
    method = step["method"]
    if method in CERTIFICATES:
        actual = certificate_backend(method)(blobs["assertion"], blobs["schema"], blobs["certificate"],
                                             blobs["certificate_schema"], pins["assertion"], pins["schema"],
                                             pins["certificate_schema"], pins["certificate"])
        expected = actual["verified_outcome"]
    elif method == "check-linear-evidence":
        actual = linear_implication.verify(blobs["assertion"], blobs["schema"], blobs.get("evidence"), blobs["evidence_schema"])
        expected = actual["status"]
    elif method == "check-box-nonnegativity":
        actual = bernstein_box.verify(blobs["assertion"], blobs["schema"])
        expected = actual["status"]
    else:
        raise ValueError("unsupported formal execution")
    require(expected == step["expected_status"], "actual formal outcome differs from independent plan expectation")
    require(encoded(actual) + b"\n" == blobs["report"], "actual formal report bytes differ from pinned archive")
    result = {"format": FORMAT, "method": method, "status": actual["status"], "decision_status": expected,
              "claim_id": step["claim_id"], "declared_source_commit": step.get("source_commit"),
              "result": actual, "provenance": {"inputs": [{"role": role, "sha256": pin}
                                                         for role, pin in sorted(pins.items())]},
              "producer_authenticated": False, "scientific_truth_established": False, "canonical_promotion_authorized": False}
    validate_envelope(result, blobs["formal_envelope_schema"])
    return result


def validate_envelope(report, schema=None):
    """Check formal envelope internal identity, not proof replay or authentication."""
    schema = FORMAL_SCHEMA.read_bytes() if schema is None else schema
    Draft202012Validator(load_json(schema)).validate(report)
    method = report["method"]
    inputs = report["provenance"]["inputs"]
    pins = {item["role"]: item["sha256"] for item in inputs}
    expected_roles = {"assertion", "schema", "formal_envelope_schema", "report"}
    if method in CERTIFICATES:
        expected_roles |= {"certificate", "certificate_schema"}
    elif method == "check-linear-evidence":
        expected_roles.add("evidence_schema")
        if report["result"]["evidence_sha256"] is not None:
            expected_roles.add("evidence")
    require(len(pins) == len(inputs) and set(pins) == expected_roles, "formal envelope provenance roles mismatch")
    require(digest(schema) == pins["formal_envelope_schema"]
            and digest(encoded(report["result"]) + b"\n") == pins["report"], "formal envelope digest mismatch")
    require(report["status"] == report["result"]["status"], "formal envelope status mismatch")
    validate_report(method, report["result"], pins, report["decision_status"], report["claim_id"])
    return report
