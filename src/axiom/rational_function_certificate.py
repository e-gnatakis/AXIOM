"""Independently verify rational-function identities using integer polynomial arithmetic."""
import argparse
from pathlib import Path
import sys

from jsonschema import Draft202012Validator, ValidationError

from axiom.exact import digest, encoded
from axiom.exact_cli import load_json
from axiom.identity_certificate import (
    IntegerBudget, Limit, add_polys, canonical_terms, evaluate, expand,
    mul_polys, pair, require, strict_pair, wire_pair,
)
from axiom.plan_receipt import pinned_bytes
from axiom.polynomial_identity import MAX_INPUT, MAX_DEGREE
from axiom.rational_function_identity import (
    DOMAIN, FUNCTION_SCHEMA, MAX_OPERAND_DEGREE, operands, verify as produce_result,
)

FORMAT = "AXIOM-RATIONAL-FUNCTION-IDENTITY-CERTIFICATE/0.1"
RESULT_FORMAT = "AXIOM-RATIONAL-FUNCTION-IDENTITY-CERTIFICATE-VERIFICATION/0.1"
CERT_SCHEMA = FUNCTION_SCHEMA.with_name("rational-function-identity-certificate-0.1.schema.json")
MAX_CERTIFICATE = 512 * 1024
OPERAND_KEYS = ("left_numerator", "left_denominator", "right_numerator", "right_denominator")
TERM_KEYS = ("cross_difference_terms", "denominator_product_terms")


def ratio(numerator, denominator, budget):
    require(denominator[0] != 0, "original denominator is zero at witness")
    n = budget.mul(numerator[0], denominator[1])
    d = budget.mul(numerator[1], denominator[0])
    return pair(-n if d < 0 else n, abs(d), budget)


def check_shape(cert, schema):
    Draft202012Validator(load_json(schema)).validate(cert)
    for entries in [*cert["operand_terms"].values(), *(cert[k] for k in TERM_KEYS)]:
        for term in entries:
            strict_pair(term["coefficient"])
            require(all(type(v) is int for v in term["powers"].values()), "invalid exact exponent")
    witness = cert["domain_witness"]
    for val in [*witness["assignment"].values(), *(witness[k] for k in (*OPERAND_KEYS, "left_value", "right_value"))]:
        strict_pair(val)


def independent_verify(raw, source_schema, cert, cert_schema, assertion_pin, source_pin, cert_schema_pin):
    """Use shared structural preflight only; no Fraction producer arithmetic."""
    require(0 < len(raw) <= MAX_INPUT and 0 < len(source_schema) <= MAX_INPUT
            and 0 < len(cert_schema) <= MAX_INPUT, "independent verifier input exceeds byte limit")
    require(digest(raw) == assertion_pin and digest(source_schema) == source_pin
            and digest(cert_schema) == cert_schema_pin, "independent source/schema digest mismatch")
    document = load_json(raw)
    nodes = operands(document, load_json(source_schema))
    names = document["variables"]
    check_shape(cert, cert_schema)
    require(cert["assertion_sha256"] == assertion_pin and cert["assertion_schema_sha256"] == source_pin
            and cert["certificate_schema_sha256"] == cert_schema_pin and cert["claim_id"] == document["claim_id"]
            and cert["variables"] == names and cert["domain"] == DOMAIN, "certificate identity mismatch")

    budget = IntegerBudget()
    polynomials = [expand(node, names, budget) for node in nodes]
    if any(sum(k) > MAX_OPERAND_DEGREE for poly, _ in polynomials for k in poly):
        raise Limit("integer verifier operand degree limit")
    p, q, r, s = polynomials
    require(bool(q[0]) and bool(s[0]), "identically zero denominator: no nonvacuous certificate")
    difference = add_polys(mul_polys(p, s, budget), mul_polys(r, q, budget), budget, -1)
    product = mul_polys(q, s, budget)
    require(bool(product[0]), "denominator product invariant failed")
    for key, poly in zip(OPERAND_KEYS, polynomials):
        require(cert["operand_terms"][key] == canonical_terms(poly, names, budget),
                "certificate operand coefficients differ from independent expansion")
    for key, poly in zip(TERM_KEYS, (difference, product)):
        require(cert[key] == canonical_terms(poly, names, budget),
                "certificate cross-product coefficients differ from independent expansion")
    actual = "REJECTED" if difference[0] else "ACCEPTED"
    require(cert["status"] == actual, "certificate outcome differs from exact cross difference")

    w = cert["domain_witness"]
    require(set(w["assignment"]) == set(names), "missing or wrong witness variables")
    assignment = {}
    for name, val in w["assignment"].items():
        require(val["den"] == 1 and -MAX_DEGREE <= val["num"] <= MAX_DEGREE,
                "witness exceeds bounded integer domain")
        assignment[name] = val["num"]
    values = [evaluate(node, assignment, budget) for node in nodes]
    for key, value in zip(OPERAND_KEYS, values):
        require(w[key] == wire_pair(value), "original operand witness value mismatch")
    lhs, rhs = ratio(values[0], values[1], budget), ratio(values[2], values[3], budget)
    require(w["left_value"] == wire_pair(lhs) and w["right_value"] == wire_pair(rhs)
            and (lhs != rhs) == (actual == "REJECTED"), "direct common-domain witness mismatch")
    return actual, budget.ops


def certificate_verification_report(raw, schema, cert_raw, cert_schema, assertion_pin, schema_pin, cert_schema_pin, cert_pin):
    require(0 < len(cert_raw) <= MAX_CERTIFICATE and digest(cert_raw) == cert_pin,
            "certificate size or independent digest differs")
    cert = load_json(cert_raw)
    require(encoded(cert) + b"\n" == cert_raw, "expected canonical certificate bytes")
    status, operations = independent_verify(raw, schema, cert, cert_schema, assertion_pin, schema_pin, cert_schema_pin)
    return {"format": RESULT_FORMAT, "status": "CERTIFICATE_VALID", "verified_outcome": status,
            "domain": DOMAIN, "certificate_sha256": cert_pin, "assertion_sha256": assertion_pin,
            "assertion_schema_sha256": schema_pin, "certificate_schema_sha256": cert_schema_pin,
            "independent_integer_operations": operations, "common_domain_nonempty_established": True,
            "rational_function_identity_established": status == "ACCEPTED",
            "equal_defined_domains_established": False, "equality_at_undefined_points_established": False,
            "canonical_promotion_authorized": False, "scientific_truth_established": False,
            "producer_authenticated": False}


def no_certificate(reason, pin):
    return {"format": RESULT_FORMAT, "status": "INCONCLUSIVE", "certificate_issued": False,
            "reason": reason, "assertion_sha256": pin, "domain": DOMAIN,
            "common_domain_nonempty_established": False, "rational_function_identity_established": False,
            "equal_defined_domains_established": False, "equality_at_undefined_points_established": False,
            "canonical_promotion_authorized": False, "scientific_truth_established": False,
            "producer_authenticated": False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("create", "verify"):
        cli = commands.add_parser(name)
        cli.add_argument("assertion", type=Path)
        cli.add_argument("--input-sha256", required=True)
        cli.add_argument("--schema-sha256", required=True)
        cli.add_argument("--certificate-schema-sha256", required=True)
        cli.add_argument("--expect-status", required=True, choices=("ACCEPTED", "REJECTED", "INCONCLUSIVE")
                         if name == "create" else ("ACCEPTED", "REJECTED"))
        if name == "verify":
            cli.add_argument("--certificate", type=Path, required=True)
            cli.add_argument("--certificate-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        raw = pinned_bytes(args.assertion, args.input_sha256, MAX_INPUT)
        schema = pinned_bytes(FUNCTION_SCHEMA, args.schema_sha256, MAX_INPUT)
        cert_schema = pinned_bytes(CERT_SCHEMA, args.certificate_schema_sha256, MAX_INPUT)
        if args.command == "create":
            result = produce_result(raw, schema)
            require(result["status"] == args.expect_status, "actual outcome differs from independent expectation")
            if result["status"] == "INCONCLUSIVE":
                output, code = no_certificate(result["reason"], args.input_sha256), 1
            else:
                output = {k: result[k] for k in ("claim_id", "variables", "status", "domain", "operand_terms",
                                                 *TERM_KEYS, "domain_witness")}
                output.update(format=FORMAT, assertion_sha256=args.input_sha256,
                              assertion_schema_sha256=args.schema_sha256,
                              certificate_schema_sha256=args.certificate_schema_sha256)
                try:
                    independent_verify(raw, schema, output, cert_schema, args.input_sha256,
                                       args.schema_sha256, args.certificate_schema_sha256)
                    if len(encoded(output)) + 1 > MAX_CERTIFICATE:
                        raise Limit("certificate output size limit")
                    code = 0
                except Limit as exc:
                    output, code = no_certificate(str(exc), args.input_sha256), 1
        else:
            cert_raw = pinned_bytes(args.certificate, args.certificate_sha256, MAX_CERTIFICATE)
            output = certificate_verification_report(raw, schema, cert_raw, cert_schema, args.input_sha256,
                                                     args.schema_sha256, args.certificate_schema_sha256,
                                                     args.certificate_sha256)
            require(output["verified_outcome"] == args.expect_status, "verified outcome differs from expectation")
            code = 0
        data = encoded(output) + b"\n"
        if len(data) > MAX_CERTIFICATE:
            raise Limit("certificate output size limit")
    except ValidationError:
        parser.error("rational-function assertion or certificate schema validation failed")
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as exc:
        parser.error(f"rational-function certificate failed: {exc}")
    sys.stdout.buffer.write(data)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
