# FinDocRAG: Backend and Developer Setup

Tenant-aware document intelligence application built with Spring Boot 3.2, Java 17, PostgreSQL with pgvector, Apache Kafka, and a Vite/React frontend. It supports document upload and download, asynchronous PDF/text ingestion, tenant-scoped hybrid retrieval (cosine-vector plus PostgreSQL full-text search fused with RRF), grounded agent responses with page/section-aware citations, session-aware queries, document comparison, query traces, and an optional local Prometheus/Grafana/Tempo observability stack.

## Prerequisites

For host-based local runs:
- Java 17
- PostgreSQL with pgvector on `localhost:5432`
- Apache Kafka on `localhost:9092`
- Node.js and npm (current LTS) for the frontend
- PostgreSQL test database `findoc-test-db` for `localIntegrationTest`
- Docker Engine with an accessible socket for the containerized `integrationTest` and `correctnessTest`

## Run with Docker Compose

See the root [Compose quick start](../README.md#quick-start-run-everything-with-docker-compose) for the full instructions, ports, and shutdown commands. It starts PostgreSQL/pgvector, Kafka, the backend, and the frontend using `findoc-rag/.env`.

## Run Observability

From the repository root, start the normal application with the opt-in Prometheus, Grafana, and Tempo services:

```bash
docker compose --env-file findoc-rag/.env -f docker-compose.yml -f docker-compose.observability.yml --profile observability up -d
```

The observability Compose override activates `application-observability.yml`: the backend exports OTLP traces to Tempo and serves management endpoints on internal port `8081`. The port is intentionally not published to the host; Prometheus scrapes `backend:8081/actuator/prometheus` over the Compose network. Normal Compose startup remains unchanged when the override is omitted.

- Grafana: http://localhost:3000 (`admin` / `findoc-local` by default)
- Prometheus: http://localhost:9090
- Tempo query API: http://localhost:3200
- Grafana dashboard: **Dashboards → FinDocRAG → FinDocRAG Observability**
- Traces: **Explore → Tempo**; generate HTTP requests and document ingestion to see spans cross the outbox and Kafka.

The dashboard includes outbox pending count and age, Kafka consumer lag, retained DLQ depth, provider and agent API p95 latency, breaker state, provider-reported token counts, and estimated token cost. Agent API latency is broken down by URI for the query and explain endpoints and is exported as Prometheus histogram buckets; provider request latency is shown by provider. Provider token costs are disabled until USD-per-million-token rates are set with `GEMINI_INPUT_USD_PER_MILLION_TOKENS`, `OPENROUTER_INPUT_USD_PER_MILLION_TOKENS`, and `OPENROUTER_OUTPUT_USD_PER_MILLION_TOKENS`. The rates must reflect the provider/model pricing you intend to use; estimates do not represent billed charges. Set `GRAFANA_ADMIN_USER` and `GRAFANA_ADMIN_PASSWORD` to override the local-only Grafana defaults.

Example panels below show endpoint-level API p95, provider p95, and a Tempo trace for an agent query. The latency panels help distinguish time spent in the application/API from time spent waiting on an external provider; the trace provides per-request span detail.

![Agent query and explain API p95 latency by endpoint](../screens/api_p95_latency.png)

![External provider request p95 latency by provider](../screens/provider_p95_latency.png)

![FinDocRAG query request trace in Grafana Tempo](../screens/api_trace.png)

Stop the full stack while preserving the database, Grafana, Prometheus, and Tempo volumes:

```bash
docker compose --env-file findoc-rag/.env -f docker-compose.yml -f docker-compose.observability.yml --profile observability down
```

Do not use `down -v` unless you intend to delete those volumes. The profile, default Grafana credentials, and unprotected internal management endpoint are for local development and must be adapted before production deployment.

## Run Locally (Backend)

From this directory:

```bash
cp .env.example .env
```

Set a unique `JWT_SECRET` with at least 32 characters. Provider keys are required for live Gemini embedding and OpenRouter generation validation, but are optional for application startup. `.env` is local and Git-ignored; use environment injection or a secret manager in CI and deployments.

Start the backend:

```bash
./gradlew bootRun --console=plain
```

It listens on `http://localhost:8080`. The health check is:

```bash
curl -i http://localhost:8080/actuator/health
```

The public routes are `/actuator/health`, `/api/v1/auth/token`, `/v3/api-docs/**`, and `/swagger-ui/**`. All other requests require bearer-token authentication. The seeded local demo account is tenant `00000000-0000-0000-0000-000000000001`, username `demo@findoc.local`, and password `demo123`.

## API Docs (Swagger UI)

When the backend is running, the generated OpenAPI specification is available at:

- JSON specification: http://localhost:8080/v3/api-docs
- Swagger UI: http://localhost:8080/swagger-ui/index.html

Swagger UI documents the authentication, document, and agent APIs. Use its **Authorize** control with the JWT returned by `/api/v1/auth/token` to call protected operations.

## Frontend

The React frontend provides login, document upload/list/status polling/delete, document selection, session-aware agent queries, and recent-query trace explanations. Direct session-history browsing and document comparison remain backend API workflows without dedicated frontend screens.

From `frontend/`:

```bash
cp .env.example .env
npm ci
npm run dev
```

The development server listens on `http://localhost:5173`. Set `VITE_API_BASE_URL` in `frontend/.env` when the backend uses another address. The backend allows this origin by default; configure `FINDOC_CORS_ALLOWED_ORIGINS` for other origins.

## Configuration and Limits

Use `.env.example` as the non-secret configuration reference. It includes database/Kafka settings, the local integration test database name, Gemini and OpenRouter provider settings, ingestion topic and retry settings, and rolling log configuration. Additional settings such as provider circuit-breaker thresholds and CORS origins can be supplied as environment variables; they are configured in `application.yml` but are not listed in `.env.example`. Gradle loads the populated, Git-ignored `.env` into backend run and test processes without modifying `application.yml`.

- Uploads are limited to 20 MB.
- Ingestion chunks contain up to 512 whitespace-delimited terms with a 50-term overlap; this is not model-tokenizer-based chunking.
- Retrieval returns five sources by default.
- The query path is a fixed classify, retrieve, and generate sequence, not an iterative agent loop. `agent.max-iterations` defaults to five and is clamped to at most five, but does not drive the current query flow.
- Ingestion retries use exponential backoff and route exhausted messages to `findoc.ingestion.dlq`.
- OpenRouter generation and comparison have deterministic fallback behavior; Gemini embedding requires a working provider.

## Run the Tests

Run from this directory:

```bash
./gradlew composeConfigTest --console=plain
./gradlew compileJava --console=plain
./gradlew test --console=plain
./gradlew localIntegrationTest --console=plain
./gradlew integrationTest --console=plain
./gradlew correctnessTest --console=plain
```

`composeConfigTest` validates the root Compose definition with the Docker Compose CLI without starting containers. It is separate from `test`, which does not require Docker Compose.

Run frontend checks from `frontend/`:

```bash
npm run build
npm run lint
```

## Run the Golden Evaluation Harness

With the backend and local PostgreSQL/Kafka stack running and provider credentials configured:

```bash
./gradlew evalHarness --console=plain
```

The harness authenticates with the seeded demo account, uploads `../sample-service-agreement.pdf`, waits for ingestion, and asks all 15 cases in `src/test/resources/eval/sample-service-agreement.golden.json`. The fixture covers penalties, payment boundaries, SLA thresholds, maintenance exclusions, disclosures, liability, termination, disputes, and negative cases.

Each case checks required facts, forbidden facts, and expected intent. When relevance labels are present, the report also calculates source Recall@K, MRR, nDCG, and relevant/retrieved evidence counts. Responses starting with the backend's provider-offline fallback are marked `not evaluated` and excluded from the answer pass-rate denominator.

The runner writes uniquely timestamped files under `build/eval/`, for example:

- `build/eval/golden-results-20261126T101828.123456Z.json`
- `build/eval/golden-eval.log`

Existing reports are never overwritten. The JSON report includes the document ID and chunk count, summary and retrieval metrics, threshold settings, latency, and per-case evidence and failure details.

To reduce free-tier provider rate limiting, the runner waits 30 seconds after each successful query before sending the next case (14 waits for the 15-case fixture). Set `--request-delay` to change this interval or `0` to disable it. It fails below an 80% pass rate by default.

Run the Python runner directly to override the backend, delay, quality threshold, retrieval depth, fixture, PDF, or output:

```bash
python3 eval/run_golden_eval.py \
  --base-url http://localhost:8080 \
  --request-delay 30 \
  --retrieval-k 5 \
  --minimum-pass-rate 0.90
```

`test` runs the backend unit suite without Docker or live services. `integrationTest` runs only tests tagged `integration`; these use Testcontainers for PostgreSQL/pgvector and Kafka and require an accessible Docker socket. This task is separate from `localIntegrationTest`, which runs tests tagged `local-integration` against the PostgreSQL database named by `TEST_DB_NAME` (default `findoc-test-db`) and the Kafka broker configured by `KAFKA_BOOTSTRAP_SERVERS`. The local database must already exist before running the local suite:

```sql
CREATE DATABASE "findoc-test-db";
```

The local suite validates Liquibase, BYTEA source persistence, pgvector cosine retrieval, tenant isolation, soft-deleted chunks, Kafka ingestion, chunking, and document readiness with deterministic test embeddings. Live Gemini and OpenRouter checks are also tagged `local-integration`; after the Spring context starts, they are skipped when their provider API keys are absent. The local settings are in `src/test/resources/application-local-pg.yml` and can be overridden by environment variables. Detailed endpoint examples and current runtime notes are in the [developer guide](../docs/dev-guide/README.md).

`correctnessTest` runs the distributed-systems tests tagged `correctness`, also using Testcontainers for PostgreSQL/pgvector and Kafka. It exercises upload/outbox atomicity and relay recovery, ingestion redelivery and concurrency, poison-message handling, dead-letter publishing and replay contracts, and upload idempotency/content deduplication. Audits 1–4 are implemented and covered by this suite. If Testcontainers reports that Docker API 1.32 is too old, run either Docker-backed task with `JAVA_TOOL_OPTIONS=-Dapi.version=1.44`:

```bash
JAVA_TOOL_OPTIONS=-Dapi.version=1.44 ./gradlew correctnessTest --console=plain
```
