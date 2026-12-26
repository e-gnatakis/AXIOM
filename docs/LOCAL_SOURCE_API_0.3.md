# Local source-mapping API v3

This version adds two explicit, exact source checks to the existing loopback-only service. It does not interpret arbitrary scientific claims or fetch sources. It receives **bytes**, never a server-side user path or URL. It rederives the exact assertion from the reviewed mapping and published data, requires byte equality with the caller's archived assertion, and executes the original finite-integer or finite-rational checker. The native CLI and byte-only path share the same arithmetic and schema validation.

| Method | What is actually checked | What is not checked |
|---|---|---|
| `annual-mean-difference` | Exact equal-year mean difference between two explicit disjoint, complete periods of published NOAA annual global marine-surface CO₂ aggregates; integer millippm | Original instrument measurements, causal attribution, confidence intervals, future revisions, monthly aggregation |
| `palmer-sample-mass-difference` | Exact complete-case male-minus-female observed mean body mass in grams for one explicit species, rational sums and counts | Population inference, significance, causation, raw field measurement reproduction |

## Run locally

Use the existing [v1 token and local server setup](LOCAL_VERIFICATION_API_0.1.md). Supply your own token in `AXIOM_LOCAL_TOKEN`; do not put it in a command-line argument, source artifact or log. On a second terminal with the token set, from the checkout root:

```sh
axiom-local-api source-capabilities --port 8765
axiom-local-api verify-source --port 8765 --method annual-mean-difference \
  --mapping examples/library-plans/noaa-annual-claim-accepted.json \
  --mapping-sha256 5f71b62823486674aeabf0e5efa55c099b14deabcea92dc4252e2432ebac7a65 \
  --source examples/local-source-api/co2_annmean_gl.csv \
  --source-sha256 7b40c6d4f208baa44259e6baafaaa3f878c6e51db3dd77b08055379f35ad0d7c \
  --assertion examples/local-source-api/noaa-annual-accepted-assertion.json \
  --assertion-sha256 eda2c0e3f5da54a91b1cd70dbdbfc633548a8eeb0f599c3a5e0c652bba154c81 \
  --mapping-schema-sha256 d1ff13f2ef38a1fb79557de91764e8c7eba730654a7b481abb9500ffd2bb4035 \
  --assertion-schema-sha256 1af292a1c72d4835797201d6a86a4013ac63edf5ff5125ab8e6de82ab5117129 \
  --expect-status ACCEPTED > noaa-mapped-report.json
cmp noaa-mapped-report.json examples/local-source-api/noaa-annual-accepted-report.json
```

The caller reviews every source, mapping, assertion, schema and expected status independently; advertised schema digests do not supply independent trust. The client sends base64 bytes and exact SHA-256 pins only. It also recomputes the original native report locally and returns its canonical bytes only after exact response parity. This detects a mismatched report, not a malicious installation of both the checker and client.

HTTP `GET /v3/capabilities` and `POST /v3/verify` use separate [request](../src/axiom/schemas/local-api-request-0.3.schema.json), [response](../src/axiom/schemas/local-api-response-0.3.schema.json) and [capability](../src/axiom/schemas/local-api-capabilities-0.3.schema.json) schemas. Existing v1/v2 routes and response bytes are unchanged. The request has canonical base64 `mapping_b64`, `source_b64`, `assertion_b64` and their raw SHA-256 pins; `mapping_schema_sha256`, `assertion_schema_sha256` identify the fixed packaged schemas. Mapping and assertion each at most 16 KiB, source at most 256 KiB, body and response at most 768 KiB. Strict framing, deadlines, constant-time caller-token check and one-request close are inherited unchanged. There are no filesystem writes, external process or solver calls, or remote source fetches in the verification method.

A successful HTTP 200 has `EXPECTATION_MATCHED` plus `MATCHES_PINNED_ASSERTION` and the separate mathematical decision `ACCEPTED` or `REJECTED`. A matched `REJECTED` is a successfully checked refutation, not an accepted original claim. Invalid input or stale assertion returns 400, an expected outcome mismatch 409, other errors are bounded generic codes. No report is sent on errors. `INCONCLUSIVE` is not a request outcome for these two singleton source-derived assertion types.

## Actual pinned cases

The [source provenance and all exact pins](../examples/local-source-api/source-provenance.json) identify stable Library revision `e722fe95584f1a84656f845a883863a0e711c633` and six original native reports generated *before* refactoring at AXIOM `b8b8299a9ad6fa9babd5456c1dc573740b11626a`. The existing mapping examples are byte-identical to that Library archive. The copied source CSVs and assertions are unmodified. Independent integer-sum/cross-product calculations check the arithmetic:

| Case | Expected status | Exact actual difference | Frozen native report SHA-256 |
|---|---|---|---|
| NOAA 1980–89 vs 2010–19 | ACCEPTED | 53,878 millippm | `4a397fd26dcba74ac8779e95260d7a98bed456b41d9cc84db4139cafe9f2f129` |
| NOAA deliberate off-by-one | REJECTED | 53,878 millippm | `4380acf2b4ae5117416453de303152fe81e9160bdd8063931be4ffa9d6944f9f` |
| Adelie | ACCEPTED | 49250/73 g | `27b1826dc4ec56ed7a478092a1e184e5e9870bf407d09ca6d9425a884a2a53ac` |
| Chinstrap | ACCEPTED | 7000/17 g | `207fb6cbaced60be71b0a22c4dead3d3d330ad3b176b7b187196dbc9ada74234` |
| Gentoo | ACCEPTED | 2848425/3538 g | `9a47af6c8a32d794ac2aca765de76f541ba33ebf9a13bfbfdbf2c1096a0a06de` |
| Gentoo synthetic negative | REJECTED | 2848425/3538 g | `57afe51448d98c200e6487f7c98539e2c3052deef56370cb7110950a8e01e69e` |

These are local reproducible arithmetic controls, not new scientific discoveries. The actual tests use an in-process server with real loopback sockets and independently frozen native report bytes; no claim is made of a separately launched installed service, public hosting, producer authentication, scientific truth or canonical promotion. Native report flags remain false.

### Dataset credit

The NOAA snapshot is CC0 1.0, with original source headers retained. Credit Xin Lan, Pieter Tans and Kirk W. Thoning, *Trends in globally-averaged CO₂ determined from NOAA Global Monitoring Laboratory measurements*, version 2026-12, [DOI 10.15138/9N0H-ZH07](https://doi.org/10.15138/9N0H-ZH07). See [Library NOAA source and reuse notes](https://github.com/e-gnatakis/LibraryOfAlexandriAI/blob/e722fe95584f1a84656f845a883863a0e711c633/data/noaa-co2/README.md).

Palmer penguins data are CC0, published individual observations curated via the palmerpenguins project. Credit Gorman, Williams and Fraser (2014), *Ecological Sexual Dimorphism and Environmental Variability within a Community of Antarctic Penguins*, [DOI 10.1371/journal.pone.0090081](https://doi.org/10.1371/journal.pone.0090081). See [Library Palmer source and reuse notes](https://github.com/e-gnatakis/LibraryOfAlexandriAI/blob/e722fe95584f1a84656f845a883863a0e711c633/data/palmer-penguins/README.md).
