# Implementation Status

This file is the authoritative starting point for implementation work across sessions.

## Current Phase
- Status: Upload, ingestion, vector retrieval, agent query, comparison, trace, provider resilience, frontend workflows, and the optional Prometheus/Grafana/Tempo observability stack are implemented. Observability includes bounded-cardinality ingestion, DLQ, provider circuit-breaker, provider and agent API latency (including p95 histograms), and token-cost metrics, plus W3C trace propagation through the outbox and Kafka. Focused Vitest component tests cover login and recent trace flows. PDF page and section metadata now persist with chunks and appear in source citations. Retrieval combines tenant-scoped cosine-vector and PostgreSQL full-text candidates using reciprocal rank fusion. The golden evaluation harness now separates answer checks from source-ranking metrics. Audits 1–4 are implemented, including the transactional ingestion outbox, idempotent ingestion, DLQ publication/recovery and observability, content-hash deduplication, tenant-scoped HTTP idempotency, and a manual frontend upload retry that reuses its idempotency key. The [architecture and design overview](architecture-and-design-overview.md) summarizes current guarantees and maps business capabilities to their main Java service classes.
- Completed: Gradle Spring Boot project, tenant-aware JWT authentication, protected document APIs, tenant-scoped persistence, durable BYTEA upload sources, transactional ingestion outbox and `SKIP LOCKED` Kafka relay, partial unique indexes for live document chunks and tenant-scoped document content hashes, SHA-256 backfill and upload deduplication, failed-duplicate requeue, conflict-upserting chunk writes, atomic tenant-scoped ingestion claim/completion/failure transitions and READY no-op handling, embedding calls outside transactions with durable per-chunk staging and retry reuse, stale claim heartbeat/recovery through the outbox, explicit record-level Kafka acknowledgments and poison-message deserialization recovery, retry-count DLQ metadata, publish-before-fail recovery ordering, configured DLQ topic partitions/replication/retention, DLQ published-job metric and Actuator metrics exposure, tenant-scoped failure reasons in document status responses, tenant-admin replay, manual frontend upload retry with stable per-attempt idempotency keys, plus the existing agent, security, persistence, API, and provider features described in prior stories.
- Pending: Dedicated PostgreSQL/pgvector integration tests for the hybrid query paths and a larger multi-document ranking benchmark. The live golden run has exercised the migrated schema and hybrid retrieval end to end. Production Kafka topic creation permissions/effective replication and retention settings, deployment alert configuration, and production telemetry rate settings require environment verification.
- Validation history: The latest `test --rerun-tasks` run passed all 109 backend unit tests; `correctnessTest` passed all 38 Testcontainers correctness tests against Docker Engine 29 with `JAVA_TOOL_OPTIONS=-Dapi.version=1.44`, and `localIntegrationTest` passed all 5 tests against the configured local PostgreSQL/pgvector and Kafka services, including 3 live provider tests. The Docker-backed `integrationTest` is configured separately from local integration tests; see Story 023 for current verification. Full frontend `npm run build`, `npm run lint`, and `npm test` pass; the component suite has 8 tests across login and trace pages. `npm audit` reports no vulnerabilities. A live golden rerun through `./gradlew clean bootRun` passed 15/15 answers with 0 provider-offline cases; for the 14 labeled-evidence cases, mean Recall@5 was 1.0, mean MRR was 0.8333, and mean source nDCG was 0.8671.
- Compose/runtime verification (Story 028): `composeConfigTest` and all 109 backend unit tests passed; the Testcontainers `integrationTest` passed 2 tests and `correctnessTest` passed 38. Frontend tests/build/lint passed. With no host-local Kafka suite run, the Compose PostgreSQL/Kafka services became healthy and the backend health, demo auth, and frontend endpoints returned HTTP 200. Database/upload-volume persistence across restart remains pending.
- Documentation: the retrieval strategy, architecture overview, root README, project README, and developer guide describe hybrid cosine-vector/full-text retrieval, query-facet expansion, RRF, PDF page/section source metadata, and the golden evaluation. The live golden rerun through `./gradlew clean bootRun` passed 15/15 answers with 0 provider-offline cases; for the 14 labeled-evidence cases, mean Recall@5 was 1.0, mean MRR was 0.8333, and mean source nDCG was 0.8671. The five-chunk single-document fixture is an end-to-end check, not a representative ranking benchmark.
- Next item: Run focused PostgreSQL/pgvector hybrid-query integration tests and expand ranking evaluation to multiple longer documents; then verify DLQ topic settings and alerts in the target deployment.
- Story 016: The source-mounted full-stack Compose quickstart is implemented and runtime-verified with Docker Compose; all four services were running, the backend health check and demo auth returned HTTP 200, and the Kafka ingestion consumer registered. Gemini-backed ingestion has since been exercised by the live golden run; volume persistence across restart remains unverified.

## Stories and Phases

| ID | Handoff | Status | Next item |
| --- | --- | --- | --- |
| Setup | This file | Complete | Register the first implementation story |

| Standards | Repository guidance | Complete | Apply standards to the first implementation story |

| Story 001 | [Gradle foundation and core API slice](story-001-gradle-foundation.md) | Complete | Implement PostgreSQL entities and tenant-scoped repositories |

| Story 002 | [Persistence and tenant isolation](story-002-persistence.md) | Complete | Add Gemini embeddings and pgvector retrieval |

| Story 003 | [Embeddings and vector retrieval](story-003-embeddings.md) | Complete | Complete provider resilience tests and live provider validation |

| Story 004 | [Agent generation and audit trace](story-004-agent-generation.md) | Complete | Add operational circuit-breaker metrics if required |

| Story 005 | [Developer runbook and endpoint validation](story-005-dev-runbook.md) | Complete | Keep the runbook aligned with evolving API and infrastructure changes |

| Story 006 | [File-based troubleshooting logging](story-006-file-logging.md) | Complete | Keep the log location aligned with the runtime environment |

| Story 007 | [Local dotenv configuration](story-007-local-dotenv-configuration.md) | Complete | Validate a populated `.env` against the live PostgreSQL/Kafka stack |

| Story 008 | [Root README onboarding](story-008-root-readme-onboarding.md) | Complete | Keep setup and feature documentation aligned with implementation changes |

| Story 009 | [Public documentation alignment](story-009-public-documentation-alignment.md) | Complete | Complete live infrastructure and provider validation |

| Story 010 | [Basic React frontend](story-010-basic-react-frontend.md) | Complete | Keep the frontend aligned with backend API changes |

| Story 011 | [Controller contracts and OpenAPI](story-011-controller-contracts-openapi.md) | Complete | Run live infrastructure/provider validation and verify generated docs at runtime |

| Story 012 | [Architecture and portfolio positioning](story-012-architecture-and-portfolio-positioning.md) | Complete | Keep the architecture diagram aligned with runtime changes |

| Story 013 | [Structured explain traces](story-013-structured-explain-traces.md) | Complete | Validate the new Liquibase migration against the live PostgreSQL stack with existing trace rows |

| Story 014 | [Recent traces listing UI](story-014-recent-traces-listing.md) | Complete | Run the full unit suite and manually validate `/traces` against the live PostgreSQL/Kafka stack |
| Story 015 | [README operational source of truth](story-015-readme-operational-source-of-truth.md) | Complete | Keep the runbook aligned with runtime and validation changes |

| Story 016 | [Full-stack Compose quickstart](story-016-compose-quickstart.md) | Complete | Verify Gemini-backed ingestion and volume persistence across restart |

| Story 017 | [Transactional ingestion outbox](story-017-transactional-outbox.md) | Complete | Implement Audit 2 ingestion idempotency |

| Story 018 | [Audit 2 ingestion idempotency](story-018-audit-2-ingestion-idempotency.md) · [Design decisions](story-018-audit-2-ingestion-idempotency-design-decisions.md) | Complete | Verify production Kafka topic configuration and alerting |

| Story 019 | [Audit 4 tenant-scoped idempotency keys](story-019-idempotency-keys.md) | Complete | Verify production Kafka topic configuration and alerting |

| Story 020 | [Tenant-admin DLQ replay](story-020-dlq-replay.md) · [Design decisions](story-020-dlq-replay-design-decisions.md) | Complete; correctness integration tests pass in Docker-enabled environment | Verify production DLQ configuration |

| Story 021 | [README factual consistency review](story-021-readme-fact-check.md) | Complete | Keep public documentation aligned with implementation changes |

| Story 022 | [Distributed-systems audit completion](story-022-audit-completion.md) | Complete; all 38 correctness tests pass | Verify production Kafka topic configuration and alerting |

| Story 023 | [Test suite readiness and scope](story-023-test-suite-readiness.md) | Complete; local PostgreSQL database and 5 local integration tests verified | Verify production Kafka topic configuration and alerting |

| Story 024 | [README implementation fact check](story-024-readme-implementation-fact-check.md) | Complete | Verify production Kafka DLQ configuration and alerting |

| Story 025 | [Frontend readiness and component tests](story-025-frontend-readiness.md) | Complete | Verify production Kafka DLQ configuration and alerting |

| Story 026 | [Golden evaluation harness](story-026-eval-harness.md) | Complete; timestamped console/file runtime logging and unique, non-overwriting report filenames added; 60-second delayed live run completed at 17/29 (58.6%); OpenRouter free-tier quota exhausted | Distinguish provider-offline fallback from quality failures and normalize Unicode answer matching |

| Story 027 | [Golden evaluation and hybrid retrieval](story-027-golden-eval-hybrid-retrieval.md) | Implemented; 109 backend unit tests, 10 evaluator tests, and live golden 15/15 pass; dedicated PostgreSQL integration suite and multi-document benchmark pending | Validate hybrid query with focused integration tests and broaden relevance labels |

| Story 028 | [Docker Compose and app runtime verification](story-028-compose-runtime-verification.md) | Complete; Compose config test, non-local-Kafka backend/frontend suites, and runtime smoke checks passed | Verify database and upload-volume persistence across a Compose restart |

| Story 026 | [Metrics, tracing, and local observability](story-026-observability.md) | Complete; Compose override activates Spring observability profile and README guidance is aligned | Verify production Kafka and telemetry configuration and alerting |

| Architecture | [Architecture and design overview](architecture-and-design-overview.md) | Complete | Keep the guide aligned with major runtime and reliability changes |

| Audit | [Distributed-systems correctness audit (1–4) and correctness tests](audit/correctness-audit.md) | Implemented; 38/38 correctness tests pass | Verify production-only configuration |

## Priority Order

1. Run focused PostgreSQL/pgvector hybrid-retrieval integration tests and expand the benchmark to multiple documents.
2. Verify configured DLQ replication, retention, permissions, and alerting in the target deployment.
3. Complete and document canonical chunk-level relevance labels and a maintained multi-document ranking baseline.
4. Configure and validate production token-cost rates and telemetry retention.

## Handoff Format

Each implementation handoff under `docs/` must record:

- Completed work
- Pending work
- Validation performed
- Next implementation item
