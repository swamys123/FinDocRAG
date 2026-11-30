# FinDocRAG Developer Guide

## Current status

The implementation is now beyond the initial scaffold and includes the main tenant-aware backend flow for document ingestion and agent querying, plus an opt-in Prometheus, Grafana, and Tempo stack for local metrics and distributed tracing.

Previously recorded validation (not rerun during this documentation update):

- `test`: **109 passed**; Docker-backed `integrationTest`: **1 passed**; `correctnessTest`: **38 passed** using `JAVA_TOOL_OPTIONS=-Dapi.version=1.44`.
- On 2026-10-26, `localIntegrationTest` passed all **5 tests** against local PostgreSQL/pgvector and Kafka, including three live-provider tests.
- Frontend `npm test`: **8 passed** across the login and recent-trace component suites; `npm run build` and `npm run lint` passed; `npm audit` reported no vulnerabilities.

Implemented so far:

- Gradle-based Spring Boot 3.2 Java 17 application scaffold
- Tenant-aware JWT authentication with both `tenant_id` and `user_id` claims
- Protected document APIs for listing, uploading, checking status, and deleting documents
- Tenant-scoped persistence and seeded demo tenant/user data
- Text/PDF extraction that preserves PDF page text and propagates chunk page numbers and detected section headings into source metadata where available
- Chunking at up to 512 whitespace-delimited terms with 50-term overlap; counts use whitespace splitting, not a model tokenizer
- Tenant- and document-scoped hybrid retrieval: cosine-vector (`<=>`) and PostgreSQL English full-text candidates, fused with reciprocal rank fusion (RRF)
- Kafka ingestion producer/consumer wiring with retry/DLQ handling checks
- Fixed classify, hybrid-retrieve, and generate agent query flow with structured citations
- Tenant-scoped session history and query-trace explanation endpoints, plus a recent-query trace screen in the frontend
- Tenant-safe document comparison with independent retrieval for each document
- Optional tenant-scoped HTTP idempotency keys for upload, query, and comparison; tenant-admin replay for failed ingestion jobs
- Tenant-scoped document content-hash deduplication and manual upload retry using the same idempotency key for that attempt
- Session and trace persistence with request-scoped MDC logging for `trace_id`, `tenant_id`, and `user_id`
- Optional local Prometheus metrics, Grafana dashboards, Tempo OTLP traces, and W3C trace-context propagation through ingestion
- OpenRouter-backed generation with structured comparison fallback and response validation
- React frontend with login, document management, status polling, document selection, session-aware queries, and recent-query trace explanations
- Vitest component tests for login success/failure states and recent-trace loading, empty, failure, and detail-expansion states
- Backend CORS configuration for the local frontend origin
- Generated OpenAPI documentation and Swagger UI with bearer JWT security metadata

Current runtime caveats:

- `integrationTest` runs tests tagged `integration` with PostgreSQL/Kafka Testcontainers and requires an accessible Docker socket. `localIntegrationTest` runs tests tagged `local-integration` against local PostgreSQL and Kafka; its PostgreSQL test database must already exist. It also includes live-provider tests, which skip when the corresponding Gemini/OpenRouter key is absent.
- `correctnessTest` uses Testcontainers and covers outbox delivery/recovery, ingestion idempotency, poison messages, dead-letter handling, upload idempotency, and content-hash deduplication. Audits 1–4 are implemented, and the full suite has passed. If Docker 29 rejects the Testcontainers Docker API negotiation, use `JAVA_TOOL_OPTIONS=-Dapi.version=1.44`.
- Production Kafka topic permissions, replication, retention, alert configuration, and telemetry retention/rates still require deployment verification. Provider token counts and estimated costs also depend on returned usage metadata and configured rates.

## Prerequisites

- Java 17
- PostgreSQL running locally on `localhost:5432`
- Apache Kafka running locally on `localhost:9092`
- Database name: `findoc`
- Database user: `postgres`
- Database password: `postgres`
- A JWT secret, for example: `local-dev-secret-at-least-32-characters-long`
- A current Node.js LTS release with npm for the frontend

## Local Setup

From the project root:

```bash
cd findoc-rag
cp -n .env.example .env
./gradlew bootRun --console=plain
```

Set a unique `JWT_SECRET` in `.env` before starting the application. Add `GEMINI_API_KEY` and `OPENROUTER_API_KEY` when validating provider-backed embedding and generation flows. Gradle loads `.env` for `bootRun`, `test`, `localIntegrationTest`, and `integrationTest`; environment variables already supplied by your shell, CI system, or deployment platform take precedence. The `-n` option preserves any existing local `.env`.

`.env` is local and Git-ignored. Do not use it in CI or deployed environments; inject secrets through the environment or the platform secret manager instead.

## Optional Local Observability

From the repository root, start the normal application with the optional Prometheus, Grafana, and Tempo services:

```bash
docker compose --env-file findoc-rag/.env -f docker-compose.yml -f docker-compose.observability.yml --profile observability up -d
```

The Compose override activates the Spring `observability` profile, which serves management endpoints on internal port `8081` and exports OTLP traces to Tempo. Prometheus scrapes the backend over the Compose network; port `8081` is not published to the host. Omitting the override leaves the normal Compose setup unchanged. For dashboard access, service URLs, credentials, cost-rate configuration, screenshots, and shutdown instructions, see the root [observability overview](../../README.md#observability) and the detailed [backend observability runbook](../../findoc-rag/README.md#run-observability).

### Run backend test suites

From `findoc-rag/`, run the unit, Docker-backed integration, and distributed-systems correctness suites together:

```bash
JAVA_TOOL_OPTIONS="-Dapi.version=1.44" ./gradlew test integrationTest correctnessTest --console=plain
```

The API-version setting works around Docker 29/Testcontainers compatibility. These suites passed together in the verified environment. `integrationTest` and `correctnessTest` require Docker with an accessible socket.

`localIntegrationTest` is separate because it requires a pre-existing local PostgreSQL test database and a reachable Kafka broker. Run it from the same directory when those dependencies are ready:

```bash
./gradlew localIntegrationTest --console=plain
```

To run all four backend Gradle test tasks, including the local integration suite:

```bash
JAVA_TOOL_OPTIONS="-Dapi.version=1.44" ./gradlew test integrationTest correctnessTest localIntegrationTest --console=plain
```

### Run the golden evaluation set

The live golden evaluation is separate from the unit and Testcontainers suites. Start PostgreSQL and Kafka, start the backend, and configure working Gemini and generation-provider credentials before ingesting the sample document. From `findoc-rag/`:

```bash
./gradlew evalHarness --console=plain
```

The latest 15/15 live run used `./gradlew clean bootRun` to start the application first, then `./gradlew evalHarness --console=plain` from `findoc-rag/` in a second terminal. The harness used the default 30-second query delay and 80% pass threshold.

The Gradle task runs `eval/run_golden_eval.py` with `../sample-service-agreement.pdf` and `src/test/resources/eval/sample-service-agreement.golden.json`. The fixture contains 15 edge-focused cases and validates answer facts, forbidden facts, intent, source evidence, and ranking quality. It authenticates as the seeded demo user, uploads the PDF, polls until ingestion is ready, runs every case, and writes timestamped JSON and log files under `build/eval/`.

The default inter-query delay is 30 seconds to reduce provider rate limiting, and the default minimum pass rate is 80%. The runner excludes provider-offline fallback responses from the answer-quality denominator instead of counting provider outages as model failures.

Latest validated live run: 15/15 cases passed (`100%`), 15 were evaluated, 0 results were provider-offline, and average query latency was 7.675 seconds. With retrieval cutoff `K=5`, the 14 evidence-labeled cases had mean source Recall@5 `1.0`, mean MRR `0.833`, and mean source nDCG `0.867`. The saved report is [`golden-results-live-20261128T045218.921355Z.json`](../../findoc-rag/build/eval/golden-results-live-20261128T045218.921355Z.json). This run covers one five-chunk sample agreement and is not a broad multi-document ranking benchmark.

Use direct CLI arguments for a custom run:

```bash
python3 eval/run_golden_eval.py \
  --base-url http://localhost:8080 \
  --request-delay 30 \
  --retrieval-k 5 \
  --minimum-pass-rate 0.90
```

Use `--request-delay 0` to remove the delay. Additional options include `--pdf`, `--fixture`, `--ingestion-timeout`, `--poll-interval`, `--retrieval-k`, `--output`, `--log-file`, and `--log-level`.

Example report and log names:

```text
build/eval/golden-results-20261126T101828.123456Z.json
build/eval/golden-eval.log
```

The report is created with exclusive timestamped naming, so a rerun does not replace prior results. Gemini is required to embed the PDF; generation requires the configured OpenRouter provider or a valid provider-backed alternative. With no generation result or only provider-offline answers, the runner reports no answer-quality pass rate and exits unsuccessfully.

### Distributed-systems correctness tests

Run the full correctness suite from `findoc-rag/`:

```bash
JAVA_TOOL_OPTIONS="-Dapi.version=1.44" ./gradlew correctnessTest --console=plain
```

This task selects JUnit tests tagged `correctness` and starts PostgreSQL/pgvector and Kafka with Testcontainers. It needs an accessible Docker socket and does not require live Gemini or OpenRouter credentials. These are integration checks of real persistence and asynchronous messaging paths, not just controller-level tests. At a high level, they validate transactional-outbox delivery and recovery; ingestion idempotency, retry and concurrent-delivery behavior; staged embedding reuse; chunk uniqueness and upserts; stale-claim recovery; poison-record and dead-letter handling; and upload idempotency.

Idempotency keys are supported on three endpoints: document upload, agent query, and document comparison. The coverage checks response replay on the endpoints and, against PostgreSQL, verifies that an identical request under the same tenant/key replays the stored response, a changed request returns HTTP 422, concurrent requests are resolved by the database uniqueness constraint, the key is isolated by tenant, and a key can be reused after its 24-hour expiry. It also verifies that a failed operation rolls back its key reservation. These tests are separate from the standard `test` task.

Run the upload idempotency class on its own:

```bash
./gradlew correctnessTest --tests com.findoc.correctness.UploadIdempotencyIntegrationTest --console=plain
```

To run the Audit 2 ingestion-idempotency class on its own:

```bash
./gradlew correctnessTest --tests com.findoc.correctness.IngestionIdempotencyIntegrationTest --console=plain
```

This class exercises database uniqueness for live chunks, re-ingestion upserts and stale-tail cleanup, tenant-scoped claims, and atomic handling of concurrent or duplicate deliveries. It also checks that embedding-provider calls happen outside database transactions, successful embeddings are reused after a retry or stale-claim recovery, deletion during ingestion does not restore deleted data, and stale claims are requeued through the transactional outbox. Supporting correctness tests separately verify that malformed Kafka records reach the DLQ without blocking later valid ingestion and that exhausted delivery attempts are recorded accurately. Audit 1–4 correctness coverage is implemented and the full suite passes.

If Docker reports that the API version used by the installed Testcontainers dependency is too old, use:

```bash
JAVA_TOOL_OPTIONS="-Dapi.version=1.44" ./gradlew correctnessTest --console=plain
```

### Configuration reference

The non-secret template is `findoc-rag/.env.example`. Important settings include:

- `DB_USERNAME`, `DB_PASSWORD`, and `KAFKA_BOOTSTRAP_SERVERS` configure the local PostgreSQL and Kafka connections.
- `TEST_DB_NAME` selects the PostgreSQL database used by `localIntegrationTest` and defaults to `findoc-test-db`. Optional `TEST_DB_URL`, `TEST_DB_USERNAME`, and `TEST_DB_PASSWORD` values can override the derived test connection without changing application configuration.
- `GEMINI_API_KEY`, `GEMINI_EMBEDDING_MODEL`, and `GEMINI_BASE_URL` configure embeddings. A Gemini key is required for ingestion to create vector embeddings.
- `OPENROUTER_API_KEY`, `OPENROUTER_MODEL`, and `OPENROUTER_BASE_URL` configure answer generation and comparison. With no key, the application uses its local summary/comparison fallback.
- `FINDOC_INGESTION_TOPIC`, `FINDOC_INGESTION_GROUP`, and `FINDOC_INGESTION_DLQ` configure the ingestion topic, consumer group, and dead-letter topic.
- Ingestion retries use exponential backoff: `FINDOC_INGESTION_RETRY_INITIAL_INTERVAL_MS` defaults to `1000`, `FINDOC_INGESTION_RETRY_MULTIPLIER` to `2.0`, `FINDOC_INGESTION_RETRY_MAX_INTERVAL_MS` to `10000`, and `FINDOC_INGESTION_RETRY_MAX_RETRIES` to `2`.
- Provider circuit breakers open after three failures for 30 seconds by default. Override those values with `GEMINI_CIRCUIT_FAILURE_THRESHOLD`, `GEMINI_CIRCUIT_OPEN_DURATION_SECONDS`, `OPENROUTER_CIRCUIT_FAILURE_THRESHOLD`, and `OPENROUTER_CIRCUIT_OPEN_DURATION_SECONDS`.
- `LOG_PATH` and `LOG_FILE` configure the rolling application log location and filename.
- `FINDOC_CORS_ALLOWED_ORIGINS` configures the browser origins allowed to call `/api/**`; it defaults to `http://localhost:5173`.

The frontend uses a separate non-secret file at `findoc-rag/frontend/.env`:

- `VITE_API_BASE_URL` sets the backend base URL used by browser API requests and defaults to `http://localhost:8080` in `.env.example`.

The application accepts uploads up to 20 MB (`max-file-size` and `max-request-size`). Agent retrieval defaults to five sources (`agent.top-k`). The configuration declares `agent.max-iterations=5` and clamps the value to at most five, but the current query path is a fixed classify/retrieve/generate sequence rather than an iterative tool loop.

The application listens on:

- http://localhost:8080

## Frontend development

The basic frontend is a Vite + React + TypeScript application in `findoc-rag/frontend/`. It provides login, document upload/list/status polling/delete, document selection, and session-aware agent queries.

From the frontend directory:

```bash
cd findoc-rag/frontend
cp -n .env.example .env
npm ci
npm run dev
```

The development server listens on http://localhost:5173. The tracked frontend template sets `VITE_API_BASE_URL=http://localhost:8080`. For a different backend address, update `frontend/.env`.

The backend allows `http://localhost:5173` by default. When the frontend runs at another origin, set `FINDOC_CORS_ALLOWED_ORIGINS` in the backend `.env` to the allowed origin or comma-separated origins.

Frontend validation commands are:

```bash
npm test
npm run build
npm run lint
```

`npm test` runs the Vitest component suite (eight tests across `LoginPage` and `TracesPage`). The frontend includes a Recent Queries screen with expandable explanations for recorded traces and supports safe retry of a failed upload with the same idempotency key. It does not currently include session-history or document-comparison screens; those remain available through the backend API.

The project uses Spring Security to protect API endpoints. Public endpoints are:

- `/actuator/health`
- `/api/v1/auth/token`
- `/v3/api-docs`
- `/swagger-ui/**`

All other API routes require a valid bearer token.

## OpenAPI and Swagger UI

With the backend running locally, access the generated API documentation at:

- OpenAPI JSON: http://localhost:8080/v3/api-docs
- Swagger UI: http://localhost:8080/swagger-ui/index.html

The Swagger UI groups the implemented APIs under Authentication, Documents, Agent, and Administration. Click **Authorize** and enter the JWT returned by `/api/v1/auth/token` to try protected operations. Administration operations additionally require a tenant administrator role.

To inspect the raw specification from a terminal:

```bash
curl -i http://localhost:8080/v3/api-docs
```

## Demo Login (Seeded Account)

The database changelog seeds a demo tenant and user. The seeded password hash has been verified against `demo123`:

- Tenant ID: `00000000-0000-0000-0000-000000000001`
- Username: `demo@findoc.local`
- Password: `demo123`

## Health check

```bash
curl -i http://localhost:8080/actuator/health
```

Sample response:

```json
{
  "status": "UP"
}
```

## Authentication

Request:

```bash
curl -i -X POST http://localhost:8080/api/v1/auth/token \
  -H 'Content-Type: application/json' \
  -d '{
    "tenantId": "00000000-0000-0000-0000-000000000001",
    "username": "demo@findoc.local",
    "password": "demo123"
  }'
```

Sample response:

```json
{
  "accessToken": "eyJhbGciOiJIUzI1NiJ9....",
  "tokenType": "Bearer",
  "expiresIn": 3600,
  "tenantId": "00000000-0000-0000-0000-000000000001"
}
```

Save the token for later requests:

```bash
TOKEN="<accessToken value>"
```

## Document APIs

The JSON responses below show API shapes; example IDs, timestamps, scores, durations, and generated text are illustrative unless explicitly described as configured values.

### List documents

```bash
curl -i http://localhost:8080/api/v1/documents \
  -H "Authorization: Bearer $TOKEN"
```

Sample response:

```json
[
  {
    "documentId": "0e5dc0a9-f855-4b46-a2b9-6f4d88cee0b9",
    "filename": "sample.pdf",
    "fileType": "text/plain",
    "status": "PENDING",
    "chunkCount": 0,
    "createdAt": "2026-08-28T16:30:12.345Z"
  }
]
```

### Upload a document

```bash
curl -i -X POST http://localhost:8080/api/v1/documents/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@/path/to/sample.txt"
```

Sample response:

```json
{
  "documentId": "0e5dc0a9-f855-4b46-a2b9-6f4d88cee0b9",
  "filename": "sample.txt",
  "fileType": "text/plain",
  "status": "PENDING",
  "chunkCount": 0,
  "createdAt": "2026-08-28T16:30:12.345Z"
}
```

The upload endpoint returns HTTP 202 Accepted. The document starts in `PENDING` while a Kafka ingestion job extracts text, stores the PDF page count, splits the extracted text into chunks of up to 512 whitespace-delimited terms with 50-term overlap, creates embeddings, and marks the document `READY`. The chunk count uses whitespace splitting, not a model tokenizer. PDF text is extracted page-by-page, and chunks carry their page number and a detected section heading where available. Non-PDF text sources may have no page number. Processing failures mark the document `FAILED` after retry handling; a document must be `READY` before it can provide indexed content for queries or comparisons.

### Check document status

```bash
curl -i http://localhost:8080/api/v1/documents/0e5dc0a9-f855-4b46-a2b9-6f4d88cee0b9/status \
  -H "Authorization: Bearer $TOKEN"
```

Sample response:

```json
{
  "documentId": "0e5dc0a9-f855-4b46-a2b9-6f4d88cee0b9",
  "filename": "sample.txt",
  "fileType": "text/plain",
  "status": "PENDING",
  "chunkCount": 0,
  "createdAt": "2026-08-28T16:30:12.345Z"
}
```

### Download the original document

```bash
curl -i http://localhost:8080/api/v1/documents/0e5dc0a9-f855-4b46-a2b9-6f4d88cee0b9/download \
  -H "Authorization: Bearer $TOKEN" \
  -o sample.txt
```

### Delete a document

```bash
curl -i -X DELETE http://localhost:8080/api/v1/documents/0e5dc0a9-f855-4b46-a2b9-6f4d88cee0b9 \
  -H "Authorization: Bearer $TOKEN"
```

Response is HTTP 204 No Content.

### Document errors

Common invalid, missing, or unauthenticated requests return Spring `ProblemDetail` JSON with `type`, `title`, `status`, and `detail` fields. Examples include HTTP 400 for unsupported or empty files, invalid query/comparison input, or documents that are not ready; HTTP 401 for missing/invalid credentials; and HTTP 404 for tenant-scoped resources that do not exist. Document lookup and download remain tenant-scoped by the claims in the bearer token.

### Replay a failed ingestion job

Tenant administrators can request replay of a failed document through the transactional outbox. The endpoint derives the tenant from the JWT and reuses the document's stored owner; callers cannot supply either identifier. Repeating the request while the document is already `PENDING` does not enqueue another job.

```bash
curl -i -X POST http://localhost:8080/api/v1/admin/dlq/0e5dc0a9-f855-4b46-a2b9-6f4d88cee0b9/replay \
  -H "Authorization: Bearer $ADMIN_TOKEN"
```

The endpoint returns HTTP 202 when replay is queued or already pending, HTTP 403 unless the authenticated user has the `ADMIN` role, HTTP 404 for a missing or cross-tenant document, and HTTP 409 when the document is processing or already ready. The seeded demo account has the `USER` role and cannot use this endpoint. Role assignment is a trusted provisioning task; there is no self-service role elevation API. DLQ publish atomicity, retry recovery, topic provisioning, and metrics are implemented; effective production topic settings, permissions, and alerting still require deployment verification.

## Agent Query API (Ask Questions)

Use an omitted `sessionId` for the first question. Save the returned `sessionId` and provide it in a follow-up query.

`query` is required. `documentIds` and `sessionId` are optional: omit `documentIds` for tenant-scoped retrieval across the tenant's indexed documents, and omit `sessionId` to start a new session. Results are limited to the configured `agent.top-k` value, five by default. Retrieval combines cosine-vector and PostgreSQL full-text candidate lists using RRF; compound query facets are expanded for lexical search while the original query is embedded. Sources include page and section metadata where available.

Request:

```bash
curl -i -X POST http://localhost:8080/api/v1/agent/query \
  -H 'Content-Type: application/json' \
  -H "Authorization: Bearer $TOKEN" \
  -d '{
    "query": "Summarize the key financial risks in the uploaded document.",
    "documentIds": ["0e5dc0a9-f855-4b46-a2b9-6f4d88cee0b9"]
  }'
```

Sample response:

```json
{
  "queryId": "fce381db-c5d8-4a8e-b9d9-cf08436c522f",
  "sessionId": "6a1c86f1-674d-4b50-b8d5-6b5fef5c1be1",
  "answer": "[Illustrative generated answer based on retrieved content.]",
  "intent": "SUMMARISE",
  "sources": [
    {
      "chunkId": "b5cfa642-e727-47f4-a574-511c25fc8c92",
      "documentId": "0e5dc0a9-f855-4b46-a2b9-6f4d88cee0b9",
      "filename": "sample.txt",
      "content": "This report highlights liquidity risk and margin pressure.",
      "similarityScore": 0.91,
      "pageNumber": 1,
      "sectionHeading": "Liquidity Risk"
    }
  ],
  "stepsTaken": [
    "classify_intent",
    "vector_search",
    "generate_report"
  ],
  "confidence": 0.75
}
```

### Follow-up query

```bash
curl -i -X POST http://localhost:8080/api/v1/agent/query \
  -H 'Content-Type: application/json' \
  -H "Authorization: Bearer $TOKEN" \
  -d '{
    "query": "What evidence supports that conclusion?",
    "sessionId": "6a1c86f1-674d-4b50-b8d5-6b5fef5c1be1"
  }'
```

The response keeps the same `sessionId` and includes the new query's `queryId`. The frontend carries this session ID across follow-up questions.

### Session history

```bash
curl -i http://localhost:8080/api/v1/agent/sessions/6a1c86f1-674d-4b50-b8d5-6b5fef5c1be1 \
  -H "Authorization: Bearer $TOKEN"
```

Sample response:

```json
{
  "sessionId": "6a1c86f1-674d-4b50-b8d5-6b5fef5c1be1",
  "messages": [
    {
      "role": "user",
      "content": "Summarize the key financial risks in the uploaded document.",
      "createdAt": "2026-09-04T10:15:30.123Z"
    },
    {
      "role": "assistant",
      "content": "The main risks are liquidity pressure and margin erosion.",
      "createdAt": "2026-09-04T10:15:30.450Z"
    }
  ]
}
```

### Query Explanation (Trace)

```bash
curl -i http://localhost:8080/api/v1/agent/explain/fce381db-c5d8-4a8e-b9d9-cf08436c522f \
  -H "Authorization: Bearer $TOKEN"
```

Sample response:

```json
{
  "queryId": "fce381db-c5d8-4a8e-b9d9-cf08436c522f",
  "query": "Summarize the key financial risks in the uploaded document.",
  "intent": "SUMMARISE",
  "fullTrace": [
    {
      "step": 1,
      "tool": "classify_intent",
      "input": { "query": "Summarize the key financial risks in the uploaded document." },
      "output": { "intent": "SUMMARISE" },
      "durationMs": 2
    },
    {
      "step": 2,
      "tool": "vector_search",
      "input": { "topK": 5, "documentIds": [] },
      "output": { "chunksFound": 2, "topScore": 0.87, "scores": [0.87, 0.83] },
      "durationMs": 24
    },
    {
      "step": 3,
      "tool": "generate_report",
      "input": { "chunkCount": 2, "format": "summary" },
      "output": { "answerLength": 634 },
      "durationMs": 298
    }
  ],
  "totalDurationMs": 324
}
```

### Compare two documents

Both documents must belong to the authenticated tenant and have `READY` status.

```bash
curl -i -X POST http://localhost:8080/api/v1/agent/compare \
  -H 'Content-Type: application/json' \
  -H "Authorization: Bearer $TOKEN" \
  -d '{
    "documentIdA": "0e5dc0a9-f855-4b46-a2b9-6f4d88cee0b9",
    "documentIdB": "f44d15a8-b94d-4085-b1c3-23db7a915cc9",
    "aspect": "termination clauses"
  }'
```

Comparison retrieves evidence independently for each document. Both IDs must be tenant-owned documents with `READY` status; the response returns separate `documentASources` and `documentBSources` arrays.

Sample response:

```json
{
  "queryId": "401f67a1-46b5-4a70-8ac2-0eec974b3c2a",
  "similarities": ["Both documents contain content relevant to termination clauses."],
  "differences": [
    "Document A: Termination requires 30 days written notice.",
    "Document B: Termination requires 90 days written notice."
  ],
  "summary": "Comparison completed for termination clauses.",
  "documentASources": [
    {
      "chunkId": "b5cfa642-e727-47f4-a574-511c25fc8c92",
      "documentId": "0e5dc0a9-f855-4b46-a2b9-6f4d88cee0b9",
      "filename": "agreement-a.txt",
      "content": "Termination requires 30 days written notice.",
      "similarityScore": 0.88,
      "pageNumber": null,
      "sectionHeading": null
    }
  ],
  "documentBSources": [
    {
      "chunkId": "5d5dd6dd-43fd-4e62-b4cb-e194e2c1df63",
      "documentId": "f44d15a8-b94d-4085-b1c3-23db7a915cc9",
      "filename": "agreement-b.txt",
      "content": "Termination requires 90 days written notice.",
      "similarityScore": 0.86,
      "pageNumber": null,
      "sectionHeading": null
    }
  ]
}
```

## Optional HTTP idempotency keys

The upload, agent query, and document comparison `POST` endpoints accept an optional `Idempotency-Key` header. Keys are scoped to the authenticated tenant, must be non-blank and at most 255 characters, and expire after 24 hours. A repeated request with the same key and request fingerprint replays the stored status and response; reusing the key with a different request returns HTTP 422. Responses for keyed requests include `Idempotent-Replayed: true` or `false`. These headers are allowed/exposed by the configured API CORS policy. The frontend uses a stable key for a given upload attempt, so retrying after a failed request does not create a duplicate upload. It does not currently attach keys to query or comparison requests.

## Verification checklist

Before you consider a local test successful, confirm:

1. PostgreSQL is reachable on `localhost:5432`.
2. The application starts with `./gradlew bootRun` without runtime exceptions.
3. `/actuator/health` returns HTTP 200.
4. `/api/v1/auth/token` returns a bearer token for the seeded demo user.
5. A document upload returns HTTP 202 and a `DocumentResponse` with a valid `documentId`.
6. A protected request without a token returns HTTP 401.
7. After the document is `READY`, an agent query returns non-empty structured `sources`, `queryId`, and `sessionId`.
8. `GET /api/v1/agent/sessions/{sessionId}`, `GET /api/v1/agent/explain/{queryId}`, and `GET /api/v1/agent/traces/recent` return HTTP 200 for the authenticated user's records.
9. Comparing two tenant-owned `READY` documents returns HTTP 200 and includes separate source arrays for the two document scopes.
10. For live end-to-end verification, confirm Kafka ingestion, PostgreSQL/pgvector persistence and retrieval, and provider-backed Gemini/OpenRouter calls separately; unit tests and application startup do not prove those integrations.

For frontend verification, also confirm that login succeeds, documents can be selected and uploaded, status polling reaches `READY` or `FAILED`, follow-up queries reuse the returned session, and the Recent Queries screen lists and expands trace details.

## Notes

- This project is intentionally tenant-scoped. Tokens carry both `tenant_id` and `user_id` claims.
- The current query path is a fixed classify, hybrid-retrieval, and generation sequence with three recorded trace steps; it is not an iterative tool loop. The trace retains the `vector_search` stage name for compatibility and records `method=hybrid_rrf`. `agent.max-iterations` is configured as 5 and clamped to at most 5, but is not used to drive this fixed sequence.
- OpenRouter generation and comparison fall back to deterministic local responses when the API key is blank, a provider call fails, or its circuit breaker is open. Gemini embedding does not have an equivalent fallback, so ingestion requires a working Gemini key and endpoint.
- Integration tests that use Testcontainers require a working Docker socket; when the daemon is unavailable, validate the live PostgreSQL/Kafka workflow with separately running local services.
- The project includes a seeded demo tenant and user, but production deployments should rely on a proper secret manager and database administration workflow.
- The frontend provides a recent-query list and expandable trace explanations; focused component tests cover login and recent-trace behavior.
