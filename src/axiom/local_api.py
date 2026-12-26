"""Strict caller-token loopback verification API; not a public authenticated service."""
import argparse
import base64
import binascii
import csv
import hmac
import os
from pathlib import Path
import re
import socket
import socketserver
import sys
import time
from types import SimpleNamespace

from jsonschema import Draft202012Validator, ValidationError

from axiom.exact import digest, encoded
from axiom.exact_cli import load_json
from axiom.plan_receipt import pinned_bytes
from axiom import resolution, linear_implication, annual_claim, palmer_claim
from axiom import polynomial_identity, identity_certificate, bernstein_interval, bernstein_certificate
from axiom import bernstein_box, box_certificate, rational_function_identity, rational_function_certificate
from axiom.validate import SCHEMA_PATH

BIND = "127.0.0.1"
TOKEN_ENV = "AXIOM_LOCAL_TOKEN"
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9._~-]{32,128}")
PIN = re.compile(r"[a-f0-9]{64}")
HEADER_NAME = re.compile(rb"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
LENGTH = re.compile(rb"(?:0|[1-9][0-9]{0,6})")
HEADER_SECONDS = 3.0
BODY_SECONDS = 5.0
WRITE_SECONDS = 3.0
MAX_HEADER = 16 * 1024
MAX_HEADER_LINE = 8 * 1024
MAX_HEADERS = 32
MAX_BODY = 768 * 1024
MAX_RESPONSE = 768 * 1024
REQUEST_SCHEMA = SCHEMA_PATH.with_name("local-api-request-0.1.schema.json")
RESPONSE_SCHEMA = SCHEMA_PATH.with_name("local-api-response-0.1.schema.json")
CAPABILITY_SCHEMA = SCHEMA_PATH.with_name("local-api-capabilities-0.1.schema.json")
ROUTES = {"GET": "/v1/capabilities", "POST": "/v1/verify"}
FORMAL_ROUTES = {"GET": "/v2/capabilities", "POST": "/v2/verify"}
FORMAL_REQUEST_SCHEMA = SCHEMA_PATH.with_name("local-api-request-0.2.schema.json")
FORMAL_RESPONSE_SCHEMA = SCHEMA_PATH.with_name("local-api-response-0.2.schema.json")
FORMAL_CAPABILITY_SCHEMA = SCHEMA_PATH.with_name("local-api-capabilities-0.2.schema.json")
SOURCE_ROUTES = {"GET": "/v3/capabilities", "POST": "/v3/verify"}
SOURCE_REQUEST_SCHEMA = SCHEMA_PATH.with_name("local-api-request-0.3.schema.json")
SOURCE_RESPONSE_SCHEMA = SCHEMA_PATH.with_name("local-api-response-0.3.schema.json")
SOURCE_CAPABILITY_SCHEMA = SCHEMA_PATH.with_name("local-api-capabilities-0.3.schema.json")
MAX_MAPPING = 16 * 1024
MAX_SOURCE = 256 * 1024
MAX_FORMAL_ASSERTION = 64 * 1024
MAX_FORMAL_CERTIFICATE = 256 * 1024
REQUEST_HEADERS = {"host", "authorization", "content-type", "content-length", "connection", "accept",
                   "accept-encoding", "user-agent"}
RESPONSE_HEADERS = {"content-type", "content-length", "connection", "cache-control", "x-content-type-options"}
REASONS = {200: "OK", 400: "Bad Request", 401: "Unauthorized", 404: "Not Found",
           408: "Request Timeout", 409: "Conflict", 413: "Payload Too Large", 500: "Internal Server Error"}
METHODS = {
    "resolution": (resolution.ASSERTION_SCHEMA, resolution.EVIDENCE_SCHEMA, resolution.MAX_INPUT,
                   resolution.FORMAT, resolution.EVIDENCE_FORMAT),
    "linear-implication": (linear_implication.ASSERTION_SCHEMA, linear_implication.EVIDENCE_SCHEMA,
                           linear_implication.MAX_INPUT, linear_implication.FORMAT, linear_implication.EVIDENCE_FORMAT),
}
FORMAL_METHODS = {
    "identity-certificate": (polynomial_identity.IDENTITY_SCHEMA, identity_certificate.CERT_SCHEMA,
                             polynomial_identity.FORMAT, identity_certificate.FORMAT),
    "interval-certificate": (bernstein_interval.INTERVAL_SCHEMA, bernstein_certificate.CERT_SCHEMA,
                             bernstein_interval.FORMAT, bernstein_certificate.FORMAT),
    "box-certificate": (bernstein_box.BOX_SCHEMA, box_certificate.CERT_SCHEMA,
                        bernstein_box.FORMAT, box_certificate.FORMAT),
    "rational-function-certificate": (rational_function_identity.FUNCTION_SCHEMA, rational_function_certificate.CERT_SCHEMA,
                                      rational_function_identity.FORMAT, rational_function_certificate.FORMAT),
}

SOURCE_METHODS = {
    "annual-mean-difference": (annual_claim, annual_claim.FINITE_SCHEMA, "AXIOM-FINITE-ASSERTION/0.1"),
    "palmer-sample-mass-difference": (palmer_claim, palmer_claim.RATIONAL_SCHEMA, "AXIOM-FINITE-RATIONAL-ASSERTION/0.1"),
}


class ProtocolError(ValueError):
    """Fixed status/code only, never raw request, exception detail or secret."""
    def __init__(self, status, code):
        super().__init__(code)
        self.status = status
        self.code = code


def require(ok, code="INVALID_REQUEST", status=400):
    if not ok:
        raise ProtocolError(status, code)


def token_value(token):
    require(type(token) is str and TOKEN_PATTERN.fullmatch(token) is not None, "INVALID_TOKEN_CONFIGURATION")
    return token.encode("ascii")


def recv_before(sock, deadline, count):
    remaining = deadline - time.monotonic()
    require(remaining > 0, "REQUEST_TIMEOUT", 408)
    sock.settimeout(remaining)
    try:
        return sock.recv(count)
    except socket.timeout as exc:
        raise ProtocolError(408, "REQUEST_TIMEOUT") from exc


def read_head(sock, deadline):
    """Parse raw CRLF header block before any semantic dispatch/auth."""
    buffer = bytearray()
    while True:
        marker = buffer.find(b"\r\n\r\n")
        if marker >= 0:
            require(marker + 4 <= MAX_HEADER, "HEADER_LIMIT", 413)
            lines = bytes(buffer[:marker]).split(b"\r\n")
            require(1 <= len(lines) <= MAX_HEADERS + 1 and all(0 < len(line) <= MAX_HEADER_LINE for line in lines),
                    "HEADER_LIMIT", 413)
            # Strict ASCII visible range throughout; CR/LF within a line,
            # folding/whitespace-before-colon and control chars cannot hide
            # later critical auth/framing fields.
            require(all(all(32 <= c <= 126 for c in line) for line in lines), "MALFORMED_HEADER")
            headers = {}
            for line in lines[1:]:
                name, separator, value = line.partition(b":")
                require(bool(separator) and HEADER_NAME.fullmatch(name) is not None,
                        "MALFORMED_HEADER")
                require(value.startswith(b" ") and len(value) > 1 and not value[1:].startswith(b" ")
                        and not value.endswith(b" "), "MALFORMED_HEADER")
                key = name.decode("ascii").lower()
                require(key not in headers, "DUPLICATE_HEADER")
                headers[key] = value[1:]
            return lines[0], headers, bytes(buffer[marker+4:])
        require(len(buffer) < MAX_HEADER, "HEADER_LIMIT", 413)
        chunk = recv_before(sock, deadline, min(4096, MAX_HEADER - len(buffer)))
        require(bool(chunk), "INCOMPLETE_HEADER")
        buffer.extend(chunk)


def content_length(headers, required, maximum):
    if "content-length" not in headers:
        require(not required, "MISSING_CONTENT_LENGTH")
        return 0
    value = headers["content-length"]
    require(LENGTH.fullmatch(value) is not None, "INVALID_CONTENT_LENGTH")
    length = int(value)
    require(length <= maximum, "BODY_LIMIT", 413)
    return length


def read_body(sock, initial, length, deadline):
    require(len(initial) <= length, "SURPLUS_REQUEST_OR_RESPONSE_BYTES")
    body = bytearray(initial)
    while len(body) < length:
        # The limit was checked before allocation; read one extra byte at most
        # to detect surplus bytes already buffered in the same request.
        chunk = recv_before(sock, deadline, min(65536, length - len(body) + 1))
        require(bool(chunk), "INCOMPLETE_BODY")
        require(len(body) + len(chunk) <= length, "SURPLUS_REQUEST_OR_RESPONSE_BYTES")
        body.extend(chunk)
    return bytes(body)


def read_request(sock, port, token):
    first, headers, initial = read_head(sock, time.monotonic() + HEADER_SECONDS)
    parts = first.split(b" ")
    require(len(parts) == 3 and parts[2] == b"HTTP/1.1", "BAD_REQUEST_LINE")
    verb, route = parts[:2]
    require((verb, route) in ((b"GET", b"/v1/capabilities"), (b"POST", b"/v1/verify"),
                               (b"GET", b"/v2/capabilities"), (b"POST", b"/v2/verify"),
                               (b"GET", b"/v3/capabilities"), (b"POST", b"/v3/verify")),
            "UNKNOWN_ROUTE", 404)
    require(set(headers) <= REQUEST_HEADERS, "UNSUPPORTED_HEADER")
    require(headers.get("host") == f"{BIND}:{port}".encode("ascii"), "INVALID_HOST")
    require(headers.get("connection", b"close") == b"close", "INVALID_CONNECTION")
    require(headers.get("accept-encoding", b"identity") == b"identity", "INVALID_ACCEPT_ENCODING")
    # Verify a single caller-supplied token before reading an untrusted body.
    # No header values or secrets ever enter exception/output/log messages.
    bearer = headers.get("authorization", b"")
    require(bearer.startswith(b"Bearer ") and hmac.compare_digest(bearer[7:], token),
            "UNAUTHORIZED", 401)
    if verb == b"GET":
        require("content-type" not in headers, "UNEXPECTED_CONTENT_TYPE")
        require(content_length(headers, False, MAX_BODY) == 0 and not initial, "UNEXPECTED_GET_BODY")
        return route.decode("ascii"), b""
    require(headers.get("content-type") == b"application/json", "INVALID_CONTENT_TYPE")
    length = content_length(headers, True, MAX_BODY)
    require(length > 0, "EMPTY_REQUEST")
    body = read_body(sock, initial, length, time.monotonic() + BODY_SECONDS)
    # This profile serves one request and closes. It never interprets later
    # bytes as a second/pipelined request; surplus already read is rejected.
    return route.decode("ascii"), body


def checked_blob(text, expected, limit):
    require(type(text) is str and type(expected) is str and PIN.fullmatch(expected) is not None,
            "INVALID_ARTIFACT_PIN")
    require(len(text) <= 4 * ((limit + 2) // 3) and len(text) > 0, "ARTIFACT_LIMIT", 413)
    try:
        raw = base64.b64decode(text, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise ProtocolError(400, "INVALID_BASE64") from exc
    require(0 < len(raw) <= limit, "ARTIFACT_LIMIT", 413)
    require(base64.b64encode(raw).decode("ascii") == text, "NONCANONICAL_BASE64")
    require(digest(raw) == expected, "ARTIFACT_PIN_MISMATCH")
    return raw


def capabilities():
    data = {"format": "AXIOM-LOCAL-CAPABILITIES/0.1", "methods": {},
            "request_schema_sha256": digest(REQUEST_SCHEMA.read_bytes()),
            "response_schema_sha256": digest(RESPONSE_SCHEMA.read_bytes()), "max_body_bytes": MAX_BODY,
            "max_response_bytes": MAX_RESPONSE, "token_required": True, "bind_address": BIND,
            "schema_digests_are_local_measurements_not_independent_trust": True,
            "producer_authenticated": False, "scientific_truth_established": False,
            "canonical_promotion_authorized": False, "production_readiness_established": False}
    for method, (schema, es, limit, assertion_format, evidence_format) in METHODS.items():
        data["methods"][method] = {"assertion_format": assertion_format, "evidence_format": evidence_format,
                                  "schema_sha256": digest(schema.read_bytes()),
                                  "evidence_schema_sha256": digest(es.read_bytes()), "max_artifact_bytes": limit}
    return data


def verify_request(request):
    """Explicit allowlist only; data bytes, never instructions or paths."""
    try:
        Draft202012Validator(load_json(REQUEST_SCHEMA.read_bytes())).validate(request)
    except ValidationError as exc:
        raise ProtocolError(400, "REQUEST_SCHEMA_INVALID") from exc
    method = request["method"]
    require(method in METHODS, "METHOD_NOT_ALLOWED")
    source_schema, evidence_schema, limit, _, _ = METHODS[method]
    try:
        # Fixed package-owned paths, regular bounded files and caller pins.
        source_schema = pinned_bytes(source_schema, request["schema_sha256"], limit)
        evidence_schema = pinned_bytes(evidence_schema, request["evidence_schema_sha256"], limit)
    except (OSError, ValueError) as exc:
        raise ProtocolError(400, "SCHEMA_PIN_MISMATCH") from exc
    raw = checked_blob(request["assertion_b64"], request["assertion_sha256"], limit)
    require((request["evidence_b64"] is None) == (request["evidence_sha256"] is None), "EVIDENCE_PIN_REQUIRED")
    evidence = None if request["evidence_b64"] is None else checked_blob(request["evidence_b64"], request["evidence_sha256"], limit)
    try:
        if method == "resolution":
            report = resolution.verify(raw, source_schema, evidence, evidence_schema)
        else:
            report = linear_implication.verify(raw, source_schema, evidence, evidence_schema)
    except (ValueError, TypeError, KeyError, ValidationError, RecursionError) as exc:
        raise ProtocolError(400, "NATIVE_INPUT_INVALID") from exc
    require(report["status"] == request["expected_status"], "EXPECTED_STATUS_MISMATCH", 409)
    require(report["assertion_sha256"] == digest(raw) and report["assertion_schema_sha256"] == digest(source_schema)
            and report["evidence_sha256"] == (None if evidence is None else digest(evidence))
            and report["evidence_schema_sha256"] == digest(evidence_schema), "NATIVE_REPORT_BINDING_MISMATCH", 500)
    response = {"format": "AXIOM-LOCAL-VERIFY-RESPONSE/0.1", "status": "EXPECTATION_MATCHED",
                "method": method, "decision_status": report["status"], "report_sha256": digest(encoded(report)+b"\n"),
                "report": report, "local_access_control_checked": True, "producer_authenticated": False,
                "scientific_truth_established": False, "canonical_promotion_authorized": False,
                "production_readiness_established": False}
    Draft202012Validator(load_json(RESPONSE_SCHEMA.read_bytes())).validate(response)
    return response


def formal_capabilities():
    data = {"format": "AXIOM-LOCAL-CAPABILITIES/0.2", "methods": {},
            "request_schema_sha256": digest(FORMAL_REQUEST_SCHEMA.read_bytes()),
            "response_schema_sha256": digest(FORMAL_RESPONSE_SCHEMA.read_bytes()), "max_body_bytes": MAX_BODY,
            "max_response_bytes": MAX_RESPONSE, "token_required": True, "bind_address": BIND,
            "schema_digests_are_local_measurements_not_independent_trust": True,
            "producer_authenticated": False, "scientific_truth_established": False,
            "canonical_promotion_authorized": False, "production_readiness_established": False}
    for method, (schema, cs, assertion_format, cert_format) in FORMAL_METHODS.items():
        data["methods"][method] = {"assertion_format": assertion_format, "certificate_format": cert_format,
                                  "schema_sha256": digest(schema.read_bytes()),
                                  "certificate_schema_sha256": digest(cs.read_bytes()),
                                  "max_assertion_bytes": MAX_FORMAL_ASSERTION, "max_certificate_bytes": MAX_FORMAL_CERTIFICATE}
    return data


def verify_certificate_request(request):
    """Version 0.2 pure independent certificates only; no producer or solver."""
    try:
        Draft202012Validator(load_json(FORMAL_REQUEST_SCHEMA.read_bytes())).validate(request)
    except ValidationError as exc:
        raise ProtocolError(400, "REQUEST_SCHEMA_INVALID") from exc
    method = request["method"]
    require(method in FORMAL_METHODS, "METHOD_NOT_ALLOWED")
    source_schema, cert_schema, _, _ = FORMAL_METHODS[method]
    try:
        source_schema = pinned_bytes(source_schema, request["schema_sha256"], MAX_FORMAL_ASSERTION)
        cert_schema = pinned_bytes(cert_schema, request["certificate_schema_sha256"], MAX_FORMAL_ASSERTION)
    except (OSError, ValueError) as exc:
        raise ProtocolError(400, "SCHEMA_PIN_MISMATCH") from exc
    raw = checked_blob(request["assertion_b64"], request["assertion_sha256"], MAX_FORMAL_ASSERTION)
    cert = checked_blob(request["certificate_b64"], request["certificate_sha256"], MAX_FORMAL_CERTIFICATE)
    backend = {
        "identity-certificate": identity_certificate.certificate_verification_report,
        "interval-certificate": bernstein_certificate.certificate_verification_report,
        "box-certificate": box_certificate.certificate_verification_report,
        "rational-function-certificate": rational_function_certificate.certificate_verification_report,
    }[method]
    try:
        report = backend(raw, source_schema, cert, cert_schema, request["assertion_sha256"],
                         request["schema_sha256"], request["certificate_schema_sha256"], request["certificate_sha256"])
    except (ValueError, TypeError, KeyError, ValidationError, RecursionError) as exc:
        raise ProtocolError(400, "NATIVE_CERTIFICATE_INVALID") from exc
    require(report["status"] == "CERTIFICATE_VALID" and report["verified_outcome"] in ("ACCEPTED", "REJECTED"),
            "NATIVE_CERTIFICATE_NOT_DECISIVE", 500)
    require(report["verified_outcome"] == request["expected_status"], "EXPECTED_STATUS_MISMATCH", 409)
    require(report["assertion_sha256"] == digest(raw) and report["assertion_schema_sha256"] == digest(source_schema)
            and report["certificate_sha256"] == digest(cert) and report["certificate_schema_sha256"] == digest(cert_schema)
            and report["producer_authenticated"] is False and report["scientific_truth_established"] is False
            and report["canonical_promotion_authorized"] is False, "NATIVE_REPORT_BINDING_MISMATCH", 500)
    response = {"format": "AXIOM-LOCAL-VERIFY-RESPONSE/0.2", "status": "EXPECTATION_MATCHED",
                "method": method, "certificate_status": report["status"], "decision_status": report["verified_outcome"],
                "report_sha256": digest(encoded(report)+b"\n"), "report": report, "local_access_control_checked": True,
                "producer_authenticated": False, "scientific_truth_established": False,
                "canonical_promotion_authorized": False, "production_readiness_established": False}
    Draft202012Validator(load_json(FORMAL_RESPONSE_SCHEMA.read_bytes())).validate(response)
    return response


def source_capabilities():
    data = {"format": "AXIOM-LOCAL-CAPABILITIES/0.3", "methods": {},
            "request_schema_sha256": digest(SOURCE_REQUEST_SCHEMA.read_bytes()),
            "response_schema_sha256": digest(SOURCE_RESPONSE_SCHEMA.read_bytes()), "max_body_bytes": MAX_BODY,
            "max_response_bytes": MAX_RESPONSE, "token_required": True, "bind_address": BIND,
            "schema_digests_are_local_measurements_not_independent_trust": True,
            "producer_authenticated": False, "scientific_truth_established": False,
            "canonical_promotion_authorized": False, "production_readiness_established": False}
    for method, (module, assertion_schema, assertion_format) in SOURCE_METHODS.items():
        data["methods"][method] = {"mapping_format": module.FORMAT, "assertion_format": assertion_format,
                                  "mapping_schema_sha256": digest(module.MAPPING_SCHEMA.read_bytes()),
                                  "assertion_schema_sha256": digest(assertion_schema.read_bytes()),
                                  "max_mapping_bytes": MAX_MAPPING, "max_source_bytes": MAX_SOURCE,
                                  "max_assertion_bytes": MAX_MAPPING}
    return data


def verify_source_request(request):
    """Version 0.3 source-specific mapping replay; only bytes and fixed schemas."""
    try:
        Draft202012Validator(load_json(SOURCE_REQUEST_SCHEMA.read_bytes())).validate(request)
    except ValidationError as exc:
        raise ProtocolError(400, "REQUEST_SCHEMA_INVALID") from exc
    method = request["method"]
    require(method in SOURCE_METHODS, "METHOD_NOT_ALLOWED")
    module, assertion_schema, _ = SOURCE_METHODS[method]
    try:
        mapping_schema = pinned_bytes(module.MAPPING_SCHEMA, request["mapping_schema_sha256"], MAX_MAPPING)
        assertion_schema = pinned_bytes(assertion_schema, request["assertion_schema_sha256"], MAX_MAPPING)
    except (OSError, ValueError) as exc:
        raise ProtocolError(400, "SCHEMA_PIN_MISMATCH") from exc
    mapping = checked_blob(request["mapping_b64"], request["mapping_sha256"], MAX_MAPPING)
    source = checked_blob(request["source_b64"], request["source_sha256"], MAX_SOURCE)
    assertion = checked_blob(request["assertion_b64"], request["assertion_sha256"], MAX_MAPPING)
    pins = SimpleNamespace(claim_sha256=request["mapping_sha256"], source_sha256=request["source_sha256"],
                           assertion_sha256=request["assertion_sha256"], mapping_schema_sha256=request["mapping_schema_sha256"],
                           assertion_schema_sha256=request["assertion_schema_sha256"], expect_status=None)
    try:
        report = module.verify_bytes(mapping, source, assertion, mapping_schema, assertion_schema, pins)
    except (ValueError, TypeError, KeyError, ValidationError, RecursionError, csv.Error) as exc:
        raise ProtocolError(400, "NATIVE_MAPPING_INVALID") from exc
    require(report["status"] == request["expected_status"], "EXPECTED_STATUS_MISMATCH", 409)
    require(report["claim_sha256"] == digest(mapping) and report["source_sha256"] == digest(source)
            and report["assertion_sha256"] == digest(assertion)
            and report["mapping_schema_sha256"] == digest(mapping_schema)
            and report["assertion_schema_sha256"] == digest(assertion_schema)
            and report["assertion_byte_match"] is True and report["raw_measurement_replication"] is False
            and report["producer_authenticated"] is False and report["scientific_truth_established"] is False
            and report["causal_inference_performed"] is False and report["canonical_promotion_authorized"] is False,
            "NATIVE_REPORT_BINDING_MISMATCH", 500)
    response = {"format": "AXIOM-LOCAL-VERIFY-RESPONSE/0.3", "status": "EXPECTATION_MATCHED",
                "method": method, "mapping_status": "MATCHES_PINNED_ASSERTION", "decision_status": report["status"],
                "report_sha256": digest(encoded(report)+b"\n"), "report": report, "local_access_control_checked": True,
                "producer_authenticated": False, "scientific_truth_established": False,
                "canonical_promotion_authorized": False, "production_readiness_established": False}
    Draft202012Validator(load_json(SOURCE_RESPONSE_SCHEMA.read_bytes())).validate(response)
    return response


def send_response(sock, status, data, secret):
    raw = encoded(data) + b"\n"
    # A caller could accidentally place the access token inside an artifact's
    # claim ID or other reportable field. Never reflect that literal secret
    # in any response, even on an otherwise legitimate request.
    if secret in raw:
        status = 400
        raw = encoded({"format": "AXIOM-LOCAL-ERROR/0.1", "code": "TOKEN_IN_RESPONSE"}) + b"\n"
    if len(raw) > MAX_RESPONSE:
        status = 500
        raw = encoded({"format": "AXIOM-LOCAL-ERROR/0.1", "code": "RESPONSE_LIMIT"}) + b"\n"
    header = (f"HTTP/1.1 {status} {REASONS[status]}\r\nContent-Type: application/json\r\n"
              f"Content-Length: {len(raw)}\r\nConnection: close\r\nCache-Control: no-store\r\n"
              "X-Content-Type-Options: nosniff\r\n\r\n").encode("ascii")
    sock.settimeout(WRITE_SECONDS)
    try:
        sock.sendall(header + raw)
    except OSError:
        pass  # closed/slow client; do not log request or exception


class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        try:
            route, body = read_request(self.request, self.server.server_address[1], self.server.token)
            if route == ROUTES["GET"]:
                data = capabilities()
            elif route == FORMAL_ROUTES["GET"]:
                data = formal_capabilities()
            elif route == SOURCE_ROUTES["GET"]:
                data = source_capabilities()
            else:
                try:
                    request = load_json(body)
                except (ValueError, TypeError, RecursionError) as exc:
                    raise ProtocolError(400, "MALFORMED_JSON") from exc
                if route == ROUTES["POST"]:
                    data = verify_request(request)
                elif route == FORMAL_ROUTES["POST"]:
                    data = verify_certificate_request(request)
                else:
                    data = verify_source_request(request)
            send_response(self.request, 200, data, self.server.token)
        except ProtocolError as exc:
            send_response(self.request, exc.status, {"format": "AXIOM-LOCAL-ERROR/0.1", "code": exc.code}, self.server.token)
        except (OSError, ValueError, TypeError, KeyError, ValidationError, RecursionError):
            # Fixed generic error, never a request, token or internal detail.
            send_response(self.request, 500, {"format": "AXIOM-LOCAL-ERROR/0.1", "code": "LOCAL_CHECK_FAILED"}, self.server.token)


class LoopbackServer(socketserver.TCPServer):
    allow_reuse_address = True
    request_queue_size = 8
    address_family = socket.AF_INET

    def handle_error(self, request, client_address):
        # No default traceback or raw request logging (including auth token).
        pass


def create_server(port, token):
    require(type(port) is int and 0 <= port <= 65535, "INVALID_PORT")
    value = token_value(token)
    server = LoopbackServer((BIND, port), Handler)
    server.token = value
    return server


def client_exchange(port, token, verb, route, body=None):
    """Minimal strict loopback-only client, validates response bytes and EOF."""
    require(type(port) is int and 1 <= port <= 65535, "INVALID_PORT")
    value = token_value(token)
    require(verb in ROUTES and route in (ROUTES[verb], FORMAL_ROUTES[verb], SOURCE_ROUTES[verb]), "UNKNOWN_ROUTE")
    require((verb == "GET" and body is None) or (verb == "POST" and type(body) is bytes and 0 < len(body) <= MAX_BODY),
            "CLIENT_BODY_INVALID")
    command = (f"{verb} {route} HTTP/1.1\r\nHost: {BIND}:{port}\r\n".encode("ascii") +
               b"Authorization: Bearer " + value + b"\r\nConnection: close\r\n")
    if body is not None:
        command += f"Content-Type: application/json\r\nContent-Length: {len(body)}\r\n".encode("ascii")
    with socket.create_connection((BIND, port), timeout=HEADER_SECONDS) as sock:
        sock.settimeout(WRITE_SECONDS)
        sock.sendall(command + b"\r\n" + (body or b""))
        first, headers, initial = read_head(sock, time.monotonic() + HEADER_SECONDS)
        statuses = {f"HTTP/1.1 {code} {reason}".encode("ascii"): code for code, reason in REASONS.items()}
        require(first in statuses, "INVALID_RESPONSE_STATUS")
        require(set(headers) == RESPONSE_HEADERS and headers["content-type"] == b"application/json"
                and headers["connection"] == b"close" and headers["cache-control"] == b"no-store"
                and headers["x-content-type-options"] == b"nosniff", "INVALID_RESPONSE_HEADERS")
        size = content_length(headers, True, MAX_RESPONSE)
        require(size > 0, "EMPTY_RESPONSE")
        deadline = time.monotonic() + BODY_SECONDS
        raw = read_body(sock, initial, size, deadline)
        require(recv_before(sock, deadline, 1) == b"", "SURPLUS_RESPONSE_BYTES")
        require(value not in raw, "TOKEN_IN_RESPONSE")
        return statuses[first], raw


def client_capabilities(port, token):
    status, raw = client_exchange(port, token, "GET", ROUTES["GET"])
    require(status == 200, "CAPABILITY_REQUEST_FAILED")
    actual = load_json(raw)
    Draft202012Validator(load_json(CAPABILITY_SCHEMA.read_bytes())).validate(actual)
    require(raw == encoded(capabilities()) + b"\n", "LOCAL_CAPABILITY_PARITY_MISMATCH")
    return actual


def client_verify(port, token, request):
    status, raw = client_exchange(port, token, "POST", ROUTES["POST"], encoded(request)+b"\n")
    require(status == 200, "LOCAL_VERIFICATION_REQUEST_FAILED")
    actual = load_json(raw)
    Draft202012Validator(load_json(RESPONSE_SCHEMA.read_bytes())).validate(actual)
    # Independent local reexecution of the same selected native verifier, not
    # trust in a remote/native report hash. No server-provided paths/pins used.
    expected = verify_request(request)
    require(raw == encoded(expected)+b"\n", "LOCAL_NATIVE_REPORT_PARITY_MISMATCH")
    report = encoded(expected["report"]) + b"\n"
    require(digest(report) == expected["report_sha256"], "NATIVE_REPORT_DIGEST_MISMATCH")
    return report


def client_formal_capabilities(port, token):
    status, raw = client_exchange(port, token, "GET", FORMAL_ROUTES["GET"])
    require(status == 200, "CAPABILITY_REQUEST_FAILED")
    actual = load_json(raw)
    Draft202012Validator(load_json(FORMAL_CAPABILITY_SCHEMA.read_bytes())).validate(actual)
    require(raw == encoded(formal_capabilities()) + b"\n", "LOCAL_CAPABILITY_PARITY_MISMATCH")
    return actual


def client_verify_certificate(port, token, request):
    status, raw = client_exchange(port, token, "POST", FORMAL_ROUTES["POST"], encoded(request)+b"\n")
    require(status == 200, "LOCAL_VERIFICATION_REQUEST_FAILED")
    actual = load_json(raw)
    Draft202012Validator(load_json(FORMAL_RESPONSE_SCHEMA.read_bytes())).validate(actual)
    expected = verify_certificate_request(request)
    require(raw == encoded(expected)+b"\n", "LOCAL_NATIVE_REPORT_PARITY_MISMATCH")
    report = encoded(expected["report"]) + b"\n"
    require(digest(report) == expected["report_sha256"], "NATIVE_REPORT_DIGEST_MISMATCH")
    return report


def client_source_capabilities(port, token):
    status, raw = client_exchange(port, token, "GET", SOURCE_ROUTES["GET"])
    require(status == 200, "CAPABILITY_REQUEST_FAILED")
    actual = load_json(raw)
    Draft202012Validator(load_json(SOURCE_CAPABILITY_SCHEMA.read_bytes())).validate(actual)
    require(raw == encoded(source_capabilities()) + b"\n", "LOCAL_CAPABILITY_PARITY_MISMATCH")
    return actual


def client_verify_source(port, token, request):
    status, raw = client_exchange(port, token, "POST", SOURCE_ROUTES["POST"], encoded(request)+b"\n")
    require(status == 200, "LOCAL_VERIFICATION_REQUEST_FAILED")
    actual = load_json(raw)
    Draft202012Validator(load_json(SOURCE_RESPONSE_SCHEMA.read_bytes())).validate(actual)
    expected = verify_source_request(request)
    require(raw == encoded(expected)+b"\n", "LOCAL_NATIVE_REPORT_PARITY_MISMATCH")
    report = encoded(expected["report"]) + b"\n"
    require(digest(report) == expected["report_sha256"], "NATIVE_REPORT_DIGEST_MISMATCH")
    return report


def local_source_request(args):
    data = {"format": "AXIOM-LOCAL-VERIFY-REQUEST/0.3", "method": args.method,
            "mapping_schema_sha256": args.mapping_schema_sha256, "assertion_schema_sha256": args.assertion_schema_sha256,
            "expected_status": args.expect_status}
    for name, limit in (("mapping", MAX_MAPPING), ("source", MAX_SOURCE), ("assertion", MAX_MAPPING)):
        pin = getattr(args, name+"_sha256")
        raw = pinned_bytes(getattr(args, name), pin, limit)
        data[name+"_b64"] = base64.b64encode(raw).decode("ascii")
        data[name+"_sha256"] = pin
    return data


def local_request(args):
    _, _, limit, _, _ = METHODS[args.method]
    require((args.evidence is None) == (args.evidence_sha256 is None), "EVIDENCE_PIN_REQUIRED")
    raw = pinned_bytes(args.assertion, args.input_sha256, limit)
    evidence = None if args.evidence is None else pinned_bytes(args.evidence, args.evidence_sha256, limit)
    return {"format": "AXIOM-LOCAL-VERIFY-REQUEST/0.1", "method": args.method,
            "assertion_b64": base64.b64encode(raw).decode("ascii"), "assertion_sha256": args.input_sha256,
            "schema_sha256": args.schema_sha256, "evidence_b64": None if evidence is None else base64.b64encode(evidence).decode("ascii"),
            "evidence_sha256": args.evidence_sha256, "evidence_schema_sha256": args.evidence_schema_sha256,
            "expected_status": args.expect_status}


def local_certificate_request(args):
    raw = pinned_bytes(args.assertion, args.input_sha256, MAX_FORMAL_ASSERTION)
    cert = pinned_bytes(args.certificate, args.certificate_sha256, MAX_FORMAL_CERTIFICATE)
    return {"format": "AXIOM-LOCAL-VERIFY-REQUEST/0.2", "method": args.method,
            "assertion_b64": base64.b64encode(raw).decode("ascii"), "assertion_sha256": args.input_sha256,
            "schema_sha256": args.schema_sha256, "certificate_b64": base64.b64encode(cert).decode("ascii"),
            "certificate_sha256": args.certificate_sha256, "certificate_schema_sha256": args.certificate_schema_sha256,
            "expected_status": args.expect_status}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve")
    serve.add_argument("--port", type=int, default=8765)
    caps = commands.add_parser("capabilities")
    caps.add_argument("--port", type=int, required=True)
    verify = commands.add_parser("verify")
    verify.add_argument("--port", type=int, required=True)
    verify.add_argument("--method", choices=tuple(METHODS), required=True)
    verify.add_argument("assertion", type=Path)
    verify.add_argument("--input-sha256", required=True)
    verify.add_argument("--schema-sha256", required=True)
    verify.add_argument("--evidence", type=Path)
    verify.add_argument("--evidence-sha256")
    verify.add_argument("--evidence-schema-sha256", required=True)
    verify.add_argument("--expect-status", choices=("ACCEPTED", "REJECTED", "INCONCLUSIVE"), required=True)
    formal_caps = commands.add_parser("formal-capabilities")
    formal_caps.add_argument("--port", type=int, required=True)
    certificate = commands.add_parser("verify-certificate")
    certificate.add_argument("--port", type=int, required=True)
    certificate.add_argument("--method", choices=tuple(FORMAL_METHODS), required=True)
    certificate.add_argument("assertion", type=Path)
    certificate.add_argument("--input-sha256", required=True)
    certificate.add_argument("--schema-sha256", required=True)
    certificate.add_argument("--certificate", type=Path, required=True)
    certificate.add_argument("--certificate-sha256", required=True)
    certificate.add_argument("--certificate-schema-sha256", required=True)
    certificate.add_argument("--expect-status", choices=("ACCEPTED", "REJECTED"), required=True)
    source_caps = commands.add_parser("source-capabilities")
    source_caps.add_argument("--port", type=int, required=True)
    source = commands.add_parser("verify-source")
    source.add_argument("--port", type=int, required=True)
    source.add_argument("--method", choices=tuple(SOURCE_METHODS), required=True)
    for name in ("mapping", "source", "assertion"):
        source.add_argument("--"+name, type=Path, required=True)
        source.add_argument("--"+name+"-sha256", required=True)
    source.add_argument("--mapping-schema-sha256", required=True)
    source.add_argument("--assertion-schema-sha256", required=True)
    source.add_argument("--expect-status", choices=("ACCEPTED", "REJECTED"), required=True)
    args = parser.parse_args(argv)
    try:
        token = os.environ.get(TOKEN_ENV)
        token_value(token)
        if args.command == "serve":
            with create_server(args.port, token) as server:
                print(f"AXIOM local verification API listening at http://{BIND}:{server.server_address[1]}", flush=True)
                try:
                    server.serve_forever()
                except KeyboardInterrupt:
                    pass
            return 0
        if args.command == "capabilities":
            output = encoded(client_capabilities(args.port, token)) + b"\n"
        elif args.command == "formal-capabilities":
            output = encoded(client_formal_capabilities(args.port, token)) + b"\n"
        elif args.command == "verify-certificate":
            output = client_verify_certificate(args.port, token, local_certificate_request(args))
        elif args.command == "source-capabilities":
            output = encoded(client_source_capabilities(args.port, token)) + b"\n"
        elif args.command == "verify-source":
            output = client_verify_source(args.port, token, local_source_request(args))
        else:
            output = client_verify(args.port, token, local_request(args))
        sys.stdout.buffer.write(output)
        return 0
    except ProtocolError as exc:
        parser.error(exc.code)
    except (OSError, ValueError, TypeError, KeyError, ValidationError, RecursionError):
        parser.error("LOCAL_API_FAILED")


if __name__ == "__main__":
    raise SystemExit(main())
