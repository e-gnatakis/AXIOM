# Local verification API (loopback only)

Version 0.1 provides an actual local HTTP interface for two explicitly allowed pure native methods: [propositional resolution evidence](PROPOSITIONAL_RESOLUTION_0.1.md) and [rational affine implication evidence](LINEAR_IMPLICATION_0.1.md). It is a controlled local service, **not** a public, remotely authenticated, multi-tenant or production deployment.

## Start and use

Install the reviewed Python package. Set your own secret access token in the environment, 32–128 ASCII letters/digits or `._~-`. Use a strong independently chosen token, not a value from the repository. No token is generated automatically or accepted as a command-line argument. In Bash, for example:

```sh
read -rs -p 'Local API token: ' AXIOM_LOCAL_TOKEN
export AXIOM_LOCAL_TOKEN
axiom-local-api serve --port 8765
```

The service binds literal `127.0.0.1` only. Port 0 obtains an ephemeral local port; the startup message displays only the listening URL. Keep the token out of logs, command arguments, uploaded artifacts and shared records. To stop the service, press Ctrl-C.

In another local terminal securely set the same environment token; the following uses the local client, which independently rechecks the native result before emitting its exact original report bytes.

```sh
axiom-local-api capabilities --port 8765
axiom-local-api verify --port 8765 --method resolution examples/resolution/distributed-contradiction.json \
  --input-sha256 f52be15b5ec73f890eb8d40043e54f85ba58f4341f2c1f95da66f2cf3153601e \
  --schema-sha256 a36dd9db0bea8d8074af9e722557abdd7af14579e64a5a8482bf332d08f70c36 \
  --evidence examples/resolution/distributed-contradiction.evidence.json \
  --evidence-sha256 87bf3dabc4a84b15428457412814740a10c1c34744b9373b6b3313b52309f90a \
  --evidence-schema-sha256 f471eaf9cb1149c14c9111dd47f0cc4d612b04a2ff6a824a58acfa5fe2515270 \
  --expect-status ACCEPTED
```

Actual native-equivalent resolution report SHA-256 `b15ec2b065e0152f9d39fb94f5d445a4026dbf6c751da348e8b0976cc831e4d1`. The client sends **bytes only** (never the local paths) and recomputes the selected native verifier using the independently pinned local materials. A well-framed fabricated response with rehashed report does not pass exact local parity.

## Closed request/response contract

The minimal strict v1 HTTP/1.1 subset has exactly two routes. The separate [v2 independent certificate API](LOCAL_CERTIFICATE_API_0.2.md) uses its own explicit endpoints and schemas without changing these v1 responses. Both require `Authorization: Bearer <caller-token>` and Host `127.0.0.1:<actual-port>`.

- GET `/v1/capabilities`: no body. Returns the fixed method names, packaged schema digest measurements and bounds, not independent trust or producer identity.
- POST `/v1/verify`: `Content-Type: application/json`, exact canonical decimal `Content-Length`, typed `AXIOM-LOCAL-VERIFY-REQUEST/0.1` JSON: the literal method (resolution or linear-implication), canonical base64 assertion and optional evidence raw bytes, independently expected lowercase SHA-256 for each, both packaged schema digests, explicit EXPECTED status ACCEPTED/REJECTED/INCONCLUSIVE. Evidence and its pin are both null when absent. Unknown keys and methods fail. No file path, shell, subprocess, network fetch, inference or external backend is accepted by the server.

The packaged [request](../src/axiom/schemas/local-api-request-0.1.schema.json), [response](../src/axiom/schemas/local-api-response-0.1.schema.json) and [capability](../src/axiom/schemas/local-api-capabilities-0.1.schema.json) schemas identify the literal contract. HTTP 200 returns `AXIOM-LOCAL-VERIFY-RESPONSE/0.1` with `EXPECTATION_MATCHED`, separate native decision status, native report and SHA-256 of its canonical bytes plus LF. A matched REJECTED or INCONCLUSIVE response is not proof of the original claim. Invalid inputs return generic 400, incorrect token 401, unknown route 404, read timeout 408, independently expected status mismatch 409, size limit 413, unexpected local failure 500; no success report in error responses. The service suppresses any response that would literally reflect its caller token, even if an otherwise valid artifact accidentally contains that token. No per-request logging.

## Framing and resource boundary

This is intentionally not a general HTTP server. The strict raw parser accepts CRLF-only ASCII headers, single request-line spaces, token header names immediately followed by colon and exactly one space then a nonempty printable value. Duplicate names (case-insensitive), folded or malformed lines, hidden/unknown critical fields, Origin, Transfer-Encoding, Expect, content encoding/upgrade and invalid Host are rejected before verification. Only fixed basic headers are allowed (Host, Authorization, Content-Type, Content-Length, Connection, Accept, identity Accept-Encoding, User-Agent). Connection is close, or absent in requests; no pipelined second request is processed.

Headers ≤16 KiB, individual line ≤8 KiB, ≤32 header fields; body ≤768 KiB with declared exact length checked before allocation; each decoded artifact is subject to its native method limits (resolution 256 KiB, linear 64 KiB). Absolute header deadline 3 seconds, body deadline 5 seconds even for slow trickle, response write deadline 3 seconds. Strict response framing includes exact Content-Length, JSON type, close, no-store, nosniff, and bounded size ≤768 KiB. The local raw client additionally requires end-of-stream after exact bytes and rejects malformed/duplicate response framing or surplus. Server rejects surplus bytes read with a request and closes after one request, never processing a second pipelined request. It cannot promise to diagnose delayed bytes arriving after a request has completed. Native verification retains its own exact arithmetic/evidence bounds.

Single served connection at a time; no arbitrary commands, external solvers, filesystem paths from requests, subprocesses or external network access. Access control is possession of the supplied local capability token, not authenticated personal identity, and transport has no TLS because it is loopback-only. Do not expose it through a proxy, tunnel, port forwarding or public host. A hostile local process with access to the token remains able to use it. Make sure the selected port belongs to the instance you started: loopback token possession does not authenticate the server to the client. Production authentication, tenant isolation, operational security, deployment, independent scientific interpretation and scientific truth all remain separate unmet goals.
