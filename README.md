# FinDocRAG

FinDocRAG is a tenant-aware RAG backend for ingesting financial documents, retrieving relevant content, and generating grounded responses with source citations. It is built with Spring Boot, PostgreSQL with pgvector, Apache Kafka, Gemini embeddings, and OpenRouter generation.

[![Watch the FinDocRAG demo](screens/FinDocRefinedQuery.png)](https://youtu.be/Wnl3h9jDs8c)

*Watch the demo: upload a financial document, ask a question, and inspect the cited answer and its trace.*

## Key Features

The feature set is deliberately shaped around the lifecycle of a financial document rather than a generic chatbot demo:

- **Secure tenancy first:** JWTs carry `tenant_id` and `user_id`; the request context and tenant-owned data access use those claims to enforce the isolation boundary a multi-customer document product needs.
- **Durable document intake:** PDF and text uploads are stored with status tracking, original-file download, soft deletion, and a 20 MB limit. The source remains auditable even while asynchronous processing is still running.
- **Asynchronous ingestion:** Kafka separates the upload request from extraction and indexing. Failed jobs are retried and routed to a dead-letter topic; tenant administrators can request replay. DLQ publication safety, replay, and metrics are implemented; production topic settings, permissions, and alerting still need deployment verification.
- **Retrieval-ready content:** Extracted text is split into chunks of up to 512 whitespace-delimited terms with 50-term overlap; this count uses whitespace splitting rather than a model tokenizer. PDF page text is preserved so chunks can carry page numbers and detected section headings into citations.
- **Tenant-safe hybrid search:** Gemini query embeddings retrieve cosine-vector candidates, while PostgreSQL full-text search uses compound-query facets. Reciprocal Rank Fusion combines the tenant- and document-scoped candidate lists before returning five sources by default.
- **Inspectable query flow:** Queries use a fixed classify, retrieve, and generate pipeline with tenant-scoped session history, structured citations, and recorded stage traces.
- **Evidence-based comparison:** Comparison retrieves evidence independently for each requested document, reducing the risk that one document silently dominates the result.
- **Provider resilience:** Gemini handles embeddings while OpenRouter handles generation, with response validation, circuit breakers, and local fallback behavior for generation failures. Provider roles and configuration are explicit.
- **Operational foundations:** Liquibase migrations, seeded local demo data, request logging with trace context, generated OpenAPI documentation with Swagger UI, tenant-scoped HTTP idempotency keys for uploads/queries/comparisons, and role-gated tenant-admin DLQ replay support the core workflow.

## Architecture

The diagram below shows the main request and data paths, including where the tenant boundary is enforced and where asynchronous processing begins.

![FinDocRAG architecture diagram](docs/architecture-diagram.svg)

The editable diagram source and a short explanation of the design decisions are in [docs/story-012-architecture-and-portfolio-positioning.md](docs/story-012-architecture-and-portfolio-positioning.md).

## Why I Built This (Singapore FinTech Focus)

I built FinDocRAG as a portfolio project targeted at Singapore's financial-services market. The domain is a useful test of production-minded document intelligence: financial teams need to find answers in regulated documents, retain evidence for review, and keep customer data isolated when the same platform serves multiple organizations.

That target shaped the architecture. The project treats multi-tenancy, auditability, asynchronous ingestion, source citations, provider failure, and bounded agent behavior as first-class concerns rather than polishing them after a chatbot prototype works. It is intended to show how an AI feature can fit into the controls, operational expectations, and document-heavy workflows common to Singapore fintech, banking, insurance, and compliance products.

## Product Tour

The frontend provides a focused workflow for uploading financial documents, monitoring ingestion, selecting source documents, and asking grounded questions with citations.

### Upload and Track Financial Documents

Upload documents, track processing status and chunk counts, and manage the tenant's document library from one view.

![FinDocRAG document management screen](screens/Document_Listing.png)

### Ask Questions, Get Cited Answers

Ask a precise question against the selected service agreement to compare P1 and P4 incident definitions, response targets, resolution targets, and the timing rule.

![FinDocRAG query comparing P1 and P4 incident service levels](screens/FinDocRefinedQuery.png)

### Explainable Answers: See How Each Answer Was Built

For a follow-up that tests cross-section retrieval and careful interpretation, ask:

> **Section 4.1 sets a 15-minute initial response target for P1 incidents, while Section 5.2 lists a penalty when P1 response exceeds one hour. Explain the difference between the SLA target and the penalty trigger, including the penalty amount and cap. Do not assume the agreement states what happens between those thresholds; cite both sections.**

![FinDocRAG follow-up query comparing the P1 response target and penalty trigger](screens/RefinedFollowUpQuery.png)

Both examples use the same agreement and selected-document query flow. Answers appear before the source cards; scroll below the answer to inspect the retrieved excerpts. The screenshots show the response text, detected intent, confidence, and source evidence.

The backend processes a query through three recorded stages, then persists the conversation and trace:

1. **classify_intent:** The system identifies what kind of question is being asked.
2. **vector_search:** It finds the most relevant passages in the selected documents while respecting the user's document access.
3. **generate_report:** It uses those passages and the current conversation context to produce a grounded answer with source citations.
4. **Persist the conversation:** The question and answer are saved so the session can continue naturally.
5. **Persist the trace:** The system records the intent, confidence, timings, and stage results so the answer can be reviewed later.

The Recent Queries page lists up to the user's five most recent queries. Selecting **Explain** opens the recorded `classify_intent`, `vector_search`, and `generate_report` stages, including their timings and a concise view of what each stage received and produced. This gives reviewers a practical explanation of how the answer was formed without exposing internal implementation details.

![FinDocRAG recent queries including the new SLA comparison and follow-up](screens/Recent_Queries.png)

![FinDocRAG execution trace details for the P1 and P4 comparison query](screens/Executed_Query_Detail.png)

### Watch the Demo (Video)

Watch the [FinDocRAG demo recording](https://youtu.be/Wnl3h9jDs8c) for an overview of the document-intelligence workflow, from managing source documents to reviewing grounded answers and their supporting trace.

## Quick Start: Run Everything with Docker Compose

From the repository root, create the local environment file only if it does not already exist, then replace its placeholder `JWT_SECRET`:

```bash
cp -n findoc-rag/.env.example findoc-rag/.env
```

Start PostgreSQL with pgvector, Kafka, the Spring Boot backend, and the Vite frontend:

```bash
docker compose --env-file findoc-rag/.env up -d
docker compose --env-file findoc-rag/.env logs -f backend frontend
```

Open the frontend at http://localhost:5173. The backend health endpoint is http://localhost:8080/actuator/health and Swagger UI is http://localhost:8080/swagger-ui/index.html. PostgreSQL and Kafka are available to host tools on ports 5433 and 9093 by default; the backend uses Compose's internal service addresses. Set `FINDOC_POSTGRES_PORT` or `FINDOC_KAFKA_PORT` in the shell to change the published ports.

Stop the services while preserving database state:

```bash
docker compose --env-file findoc-rag/.env down
```

The database and uploaded-file volumes are removed only by `docker compose --env-file findoc-rag/.env down -v`; use that only when you intend to reset local data. This source-mounted development setup is not intended for production. Gemini-backed document ingestion requires a valid `GEMINI_API_KEY`; keep provider credentials in the ignored `.env` file, not in Compose YAML.

## Observability

The optional observability profile adds Prometheus, Grafana, and Tempo. Prometheus scrapes bounded-cardinality application metrics; Tempo receives OTLP traces. The separate Spring `observability` profile moves management endpoints to the backend's internal port `8081`, which is not published to the host. The Compose override activates that Spring profile when starting the observability stack.

Start the normal application and the observability services from the repository root:

```bash
docker compose --env-file findoc-rag/.env -f docker-compose.yml -f docker-compose.observability.yml --profile observability up -d
```

Open [Grafana](http://localhost:3000) (`admin` / `findoc-local` by default), select **Dashboards → FinDocRAG → FinDocRAG Observability**, and use **Explore → Tempo** to find distributed traces. [Prometheus](http://localhost:9090) is also available directly; its target scrapes `backend:8081/actuator/prometheus` inside the Compose network. Tempo's query API is at [http://localhost:3200](http://localhost:3200). Generate traffic, including a document upload, to populate ingestion and end-to-end HTTP → outbox → Kafka → consumer traces.

The dashboard covers ingestion consumer lag, pending outbox count and age, DLQ depth, provider circuit-breaker state, provider and agent API p95 latency, provider-reported token usage, and estimated token cost. Agent API latency is grouped by URI for the query and explain endpoints; provider latency is grouped by provider. Token counts are recorded only when the provider response contains usage metadata. Cost is emitted only after configuring the relevant USD-per-million-token rates (`GEMINI_INPUT_USD_PER_MILLION_TOKENS`, `OPENROUTER_INPUT_USD_PER_MILLION_TOKENS`, and `OPENROUTER_OUTPUT_USD_PER_MILLION_TOKENS`); the estimates are not a billing source of truth. Override the development Grafana credentials with `GRAFANA_ADMIN_USER` and `GRAFANA_ADMIN_PASSWORD`.

![Provisioned FinDocRAG observability dashboard](screens/observability-overview.png)

### Request and provider latency

The agent API p95 panel compares rolling request latency for `/api/v1/agent/query` and `/api/v1/agent/explain/{queryId}`. The provider p95 panel separately tracks external provider request latency, making it easier to distinguish application/API delays from model-provider delays.

![Agent query and explain API p95 latency by endpoint](screens/api_p95_latency.png)

![External provider request p95 latency by provider](screens/provider_p95_latency.png)

### Distributed request trace

Tempo traces show the spans for an individual agent API request, including the HTTP request and its security-filter processing. End-to-end ingestion traces can additionally show outbox and Kafka processing.

![FinDocRAG query request trace in Grafana Tempo](screens/api_trace.png)

![FinDocRAG distributed ingestion trace in Grafana Tempo](screens/observability-trace.png)

Stop the full stack without deleting persistent volumes:

```bash
docker compose --env-file findoc-rag/.env -f docker-compose.yml -f docker-compose.observability.yml --profile observability down
```

The observability Compose profile and development credentials are for local use, not production deployment. See the [backend developer runbook](findoc-rag/README.md#run-observability) for service details and configuration.

## Run the Golden Evaluation Set

The golden set provides a live end-to-end quality check for the sample financial agreement. It validates answer facts and forbidden facts, expected intent, source evidence, recall@K, MRR, nDCG, and query latency.

Start the normal application stack and ensure Gemini embedding and generation provider credentials are configured:

```bash
docker compose --env-file findoc-rag/.env up -d
cd findoc-rag
./gradlew evalHarness --console=plain
```

For the same live validation sequence recorded above, start the backend explicitly, then run the harness from `findoc-rag/`:

```bash
cd findoc-rag
./gradlew clean bootRun
# In a second terminal, from findoc-rag/:
./gradlew evalHarness --console=plain
```

The harness:

1. Authenticates with the seeded demo account.
2. Uploads `../sample-service-agreement.pdf`.
3. Waits for ingestion to reach `READY`.
4. Runs all 15 cases in `src/test/resources/eval/sample-service-agreement.golden.json`.
5. Writes a uniquely timestamped JSON report and matching log under `build/eval/`.

The default 30-second delay between queries helps avoid free-tier provider rate limits. The default quality threshold is 80%; the command exits with failure when an evaluated pass rate falls below it or every generation result is provider-offline. Existing reports are never overwritten.

Latest validated live run: 15/15 cases passed (`100%`), 15 were evaluated, 0 generation results were provider-offline, and average query latency was 7.675 seconds. At retrieval cutoff `K=5`, mean source Recall@5 was `1.0`, mean MRR was `0.833`, and mean source nDCG was `0.867` across 14 evidence-labeled cases. This is the result of the five-chunk sample-document fixture, not a broad multi-document benchmark. The saved report is [`findoc-rag/build/eval/golden-results-live-20261128T045218.921355Z.json`](findoc-rag/build/eval/golden-results-live-20261128T045218.921355Z.json).

Run the Python runner directly to override the backend, delay, fixture, retrieval depth, threshold, or output:

```bash
python3 eval/run_golden_eval.py \
  --base-url http://localhost:8080 \
  --request-delay 30 \
  --retrieval-k 5 \
  --minimum-pass-rate 0.90
```

Use `--request-delay 0` for a fast run when the provider quota is not constrained. Set `GEMINI_API_KEY` and `OPENROUTER_API_KEY` in `findoc-rag/.env` or the process environment before running the live check; Gemini is required for ingestion, and provider-offline generation responses are reported separately rather than treated as answer-quality passes.

## Developer Guide

For prerequisites, local backend and frontend setup, configuration, public endpoints, OpenAPI/Swagger access, demo credentials, and validation commands, see the [developer runbook](findoc-rag/README.md).

### Backend and frontend tests

From the repository root, run the unit, Docker-backed integration, and distributed-systems correctness suites:

```bash
cd findoc-rag
JAVA_TOOL_OPTIONS="-Dapi.version=1.44" ./gradlew test integrationTest correctnessTest --console=plain
```

`test` runs the backend unit tests. `integrationTest` and `correctnessTest` run Docker-backed Testcontainers tests and require an accessible Docker socket. The `JAVA_TOOL_OPTIONS` setting provides Docker API compatibility for Docker 29/Testcontainers. In the verified environment, these suites passed 109 unit, 1 integration, and 38 correctness tests.

`localIntegrationTest` is a separate suite that requires a pre-existing local PostgreSQL test database and reachable Kafka. To run all four backend test tasks after those dependencies are ready:

```bash
JAVA_TOOL_OPTIONS="-Dapi.version=1.44" ./gradlew test integrationTest correctnessTest localIntegrationTest --console=plain
```

The frontend has Vitest component tests for login and recent-query trace flows. From the repository root, run them with:

```bash
cd findoc-rag/frontend
npm ci
npm test
```

The current component suite contains eight tests. Frontend build and lint commands are `npm run build` and `npm run lint`; see the [developer guide](docs/dev-guide/README.md) for detailed prerequisites and coverage.

## Project Status

FinDocRAG has locally validated core document-ingestion and query flows. The backend supports tenant-isolated JWT authentication, durable document uploads with content-hash deduplication, Kafka ingestion with retry/DLQ handling, PDF and text extraction, whitespace-delimited chunking, Gemini embeddings, pgvector cosine retrieval, session-aware generation, citations, explain traces, document comparison, optional idempotency keys, and provider fallback resilience. The React frontend covers login, upload and document status management (including safe retry with a stable idempotency key), document selection, grounded session-aware querying, and recent-query trace explanations, with focused Vitest component tests for login and recent traces. An opt-in local Prometheus/Grafana/Tempo stack provides application metrics and distributed traces. DLQ delivery safety, replay, and metrics are implemented; production Kafka topic permissions, replication/retention, alert configuration, and telemetry retention/rates still require deployment verification. See the [implementation status](docs/implementation-status.md).

## License

This project is licensed under the MIT License — see [LICENSE](LICENSE).
