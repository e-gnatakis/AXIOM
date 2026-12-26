# Independent formal certificate API (local v2)

The [v1 controlled loopback verification API](LOCAL_VERIFICATION_API_0.1.md) remains unchanged for resolution and linear evidence. Version 0.2 adds four independently implemented certificate verifiers, with distinct routes and immutable 0.1 schemas. It uses the same fixed loopback bind, caller-supplied environment token, strict raw request and response framing, absolute read deadlines, bounded bytes and exact native parity client. No public deployment, external backend, network fetch, subprocess, forwarded local file path or user key generation.

## Supported methods

| Explicit v2 method | Native independent check |
| --- | --- |
| identity-certificate | Integer common-denominator polynomial identity evidence |
| interval-certificate | Exact whole-interval Bernstein coefficient/cover evidence |
| box-certificate | Exact bivariate tensor coefficient and dyadic cover evidence |
| rational-function-certificate | Integer ratio identity on nonempty common rational domain where both original denominators are nonzero |

A valid certificate can establish either the scoped original mathematical statement or a genuine refutation. Native status `CERTIFICATE_VALID` is separate from semantic `verified_outcome` (ACCEPTED or REJECTED). The response repeats these explicitly as `certificate_status` and `decision_status`; HTTP 200 means the independently expected outcome matched, not that every certificate proves the original claim. An unresolved producer report is not a certificate, and no INCONCLUSIVE outcome is eligible for this certificate-only route. Native schema/shape failures and forged coefficient/witness evidence produce a generic error, not a purported proof.

## Use the same local server

Start the local server with your independently chosen token as described in the [v1 guide](LOCAL_VERIFICATION_API_0.1.md). Make sure the port belongs to the local AXIOM instance you started; loopback token possession does not authenticate the server or a real person. Do not send access tokens to an unknown local service, use them as arguments, or expose the service through a proxy or tunnel.

```sh
axiom-local-api formal-capabilities --port 8765
axiom-local-api verify-certificate --port 8765 --method box-certificate \
  examples/formal-plans/artifacts/box-refutation/assertion.json \
  --input-sha256 d9afde942de75116eb9f623464405d58362cdd1eaaf280e2d9cc88681da3c51a \
  --schema-sha256 fe1e5286267f7c3ddc34248f8d6a2030f56f8f5dcf821dbd256eda3ecef7735f \
  --certificate examples/formal-plans/artifacts/box-refutation/certificate.json \
  --certificate-sha256 2bcde08776584d18db36cd0ee1aff9b2113af6265c033e085d78d3809fd63b0e \
  --certificate-schema-sha256 d7c59997ca50f0fb5883e4fcc2f1a9052a780f1f9c21f663fd2545cbde0f3fd2 \
  --expect-status REJECTED
```

Actual native-equivalent raw report SHA-256 `02c6bfcd682725983451c8dc9e27754fd8fccec776f2f74f11bee7b6f1b1b7da`. This is the stable public Library shifted box counterexample archive, not a mathematical proof of the original nonnegative claim. A valid refutation certificate demonstrates an actual negative rational point, not failure of independent checking.

Actual positive Library identity, interval and box proof reports and AXIOM rational-function reports also match exactly over the local API. The client sends bytes only (no local file path) and independently reexecutes the selected certificate verifier before returning the original native report bytes.

| Actual archived certificate | Native verified outcome | Raw report SHA-256 |
| --- | --- | --- |
| Sophie-Germain identity | ACCEPTED | `9ad7f706a6a1dee51e7d9156fb5d687bfee49dd494c1656de10244637e8a749e` |
| Quarter-root interval certificate | ACCEPTED | `1187cdc9a5ec5708feb529395275961516b343e0fea63c83dfdd8e9c0ff8007e` |
| Product-square box certificate | ACCEPTED | `09ff45c99636e92bf4227a1a08b5de982246f0bf209fd4f465caea83bac44e28` |
| Shifted box refutation | REJECTED | `02c6bfcd682725983451c8dc9e27754fd8fccec776f2f74f11bee7b6f1b1b7da` |
| Rational-function common-domain certificate | ACCEPTED | `06bd1e2784d00d0a93f67f852a1cea24b3ce393048acf096046f509d599d6ae2` |

The corresponding raw artifacts and source provenance are in the [formal 0.7 plan examples](CHECK_PLAN_0.7.md). No source revision or scientific admission is authenticated by this service.

## Versioned route and bounded byte contract

- GET `/v2/capabilities`: fixed certificate method names, measured packaged schema digests and limits. Caller token and exact Host required.
- POST `/v2/verify`: `AXIOM-LOCAL-VERIFY-REQUEST/0.2`, exact method, canonical base64 assertion and certificate bytes, independently expected source and certificate raw SHA-256 and both packaged schema digests, explicit semantic expected status ACCEPTED or REJECTED. No arbitrary paths, optional missing evidence, INCONCLUSIVE certificate, external backend or generic command.

Certificate request raw assertion bytes ≤64 KiB, certificate ≤256 KiB (narrower than the native certificate checker). Existing body limit 768 KiB and strict raw framing/deadlines apply unchanged. Response `AXIOM-LOCAL-VERIFY-RESPONSE/0.2` includes the canonical native verifier report/raw digest and separate status fields. The [request](../src/axiom/schemas/local-api-request-0.2.schema.json), [response](../src/axiom/schemas/local-api-response-0.2.schema.json) and [capability](../src/axiom/schemas/local-api-capabilities-0.2.schema.json) schemas are separate from v1. The earlier v1 routes and exact response bytes remain unchanged.

This is a local controlled capability token, not a publicly deployable authentication scheme. No CORS, TLS, tenant isolation or authenticated producer identity; no scientific truth or canonical promotion authorization.
