# Story 027: Golden Evaluation and Hybrid Retrieval

## Completed work

- Hardened golden-answer evaluation with duplicate-key rejection, normalized matching, alternatives for required facts, contextual forbidden-pattern checks, and explicit handling of provider-offline answers.
- Added source-evidence groups and Recall@K, MRR, and nDCG reporting to distinguish retrieval ranking from answer-generation quality.
- Updated generation instructions to request complete, evidence-grounded answers and retain labeled source excerpts.
- Preserved PDF page text and detected section headings through chunk creation and durable ingestion staging. Exposed page and section labels in source responses and the query UI.
- Added query-facet expansion and tenant-scoped hybrid retrieval: cosine-vector and PostgreSQL full-text candidate lists are fused with reciprocal rank fusion. Added the corresponding full-text index and chunk-metadata migration.
- Added focused evaluator, retrieval, generation, chunking, extraction, ingestion, and integration tests.

## Pending work

- Run the migration and hybrid SQL integration tests against PostgreSQL/pgvector. Docker was unavailable, and the configured local database integration could not connect in this environment.
- Re-run the live golden set with an available generation provider. The saved pre-change answers still have one genuine coverage miss: the confidentiality response omits the prior-written-consent condition.
- Expand the relevance labels to a multi-document, longer-document benchmark before tuning candidate counts or fusion weights, and verify that evidence groups match the resulting chunk boundaries.
- Compare the measured hybrid baseline against later options such as a cross-encoder reranker; do not introduce a reranker without benchmark evidence.

## Validation performed

- Backend unit suite: 103 tests, 0 failures/errors; run with a sanitized temporary Gradle build script, which was removed after validation.
- Evaluator suite: 10 tests passed; the 15-case fixture has unique IDs, and rescoring the saved report leaves only `confidential-disclosures` failing answer assertions.
- Frontend TypeScript check: `npx tsc -b` passed.
- `git diff --check` passed; Liquibase changelog XML parses.
- PostgreSQL/Testcontainers integration remains unverified for the environment reasons above.

## Next implementation item

Run the PostgreSQL/pgvector integration tests and a live golden evaluation, then tune retrieval using multi-document ranking results.
