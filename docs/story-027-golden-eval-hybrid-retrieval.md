# Story 027: Golden Evaluation and Hybrid Retrieval

## Completed work

- Hardened golden-answer evaluation with duplicate-key rejection, normalized matching, alternatives for required facts, contextual forbidden-pattern checks, and explicit handling of provider-offline answers.
- Added source-evidence groups and Recall@K, MRR, and nDCG reporting to distinguish retrieval ranking from answer-generation quality.
- Updated generation instructions to request complete, evidence-grounded answers and retain labeled source excerpts.
- Preserved PDF page text and detected section headings through chunk creation and durable ingestion staging. Exposed page and section labels in source responses and the query UI.
- Added query-facet expansion and tenant-scoped hybrid retrieval: cosine-vector and PostgreSQL full-text candidate lists are fused with reciprocal rank fusion. Added the corresponding full-text index and chunk-metadata migration.
- Added focused evaluator, retrieval, generation, chunking, extraction, ingestion, and integration tests.
- Updated the root README, project README, and developer guide with prerequisites, live-run commands, report locations, thresholds, provider-offline behavior, and CLI overrides for the golden evaluation set.

## Pending work

- Run the dedicated local PostgreSQL/pgvector and Kafka integration test suite for the new retrieval query paths; the latest live golden run exercised migrated schema and hybrid search end to end but does not replace focused integration coverage.
- Expand the relevance labels to a multi-document, longer-document benchmark before tuning candidate counts or fusion weights, and verify that evidence groups match the resulting chunk boundaries.
- Compare the measured hybrid baseline against later options such as a cross-encoder reranker; do not introduce a reranker without benchmark evidence.

## Validation performed

- Backend unit suite: 103 tests, 0 failures/errors; run with a sanitized temporary Gradle build script, which was removed after validation.
- Evaluator suite: 10 tests passed; the 15-case fixture has unique IDs. An earlier saved report had a genuine confidentiality coverage miss; the latest live run passes that case and the complete fixture.
- Frontend TypeScript check: `npx tsc -b` passed.
- `git diff --check` passed; Liquibase changelog XML parses.
- Live golden rerun via `./gradlew clean bootRun` from `findoc-rag/`: 15/15 passed, 0 provider-offline, 0 answer failures, average latency 7.675 seconds.
- Live retrieval report: 5 chunks, 14 cases with evidence labels, mean Recall@K 1.0, mean MRR 0.8333, mean source nDCG 0.8671 at K=5.
- The source nDCG value is provisional: current evidence labels are not chunk-level qrels, and the evaluator's ideal-DCG denominator assumes all evidence groups can be satisfied at rank 1.
- The live run successfully applied/used the current schema and hybrid search, but the dedicated PostgreSQL/Kafka integration suite remains unverified.

## Next implementation item

Run focused PostgreSQL/pgvector integration tests, then expand the benchmark and tune retrieval using multi-document ranking results.
