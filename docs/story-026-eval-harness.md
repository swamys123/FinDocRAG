# Story 026: Golden Evaluation Harness

## Completed work
- Added a versioned golden question set for `sample-service-agreement.pdf`.
- Added an end-to-end Python evaluation runner using authentication, multipart upload, ingestion readiness polling, document-scoped agent queries, answer fact checks, source checks, intent checks, and latency reporting.
- Added the Gradle `evalHarness` task.
- Added uniquely timestamped result output under `build/eval/` and an 80% default pass threshold; existing reports are never overwritten.
- Added a configurable 30-second default delay between completed query responses and the next golden case to accommodate free-tier provider rate limits.
- Added timestamped console and file runtime logging for authentication, upload, ingestion polling, HTTP timing, per-case results, failure reasons, and the final pass summary.
- Replaced basic entity and fee lookups with edge-focused cases covering SLA thresholds, payment states, capped penalties, disclosure exceptions, data breach notice, intellectual-property boundaries, liability exceptions, termination, force majeure, disputes, and not-in-document negatives.

## Pending work
- Improve evaluation reliability when the free-tier model daily quota is exhausted and the backend returns its offline fallback.
- Normalize Unicode hyphens and spacing in answer checks so formatting variants do not fail fact matching.
- Tune retrieval/source hints and pass thresholds after observing real provider answers.
- Add historical pass-rate and latency trend reporting if evaluation becomes part of CI.
- Add more documents and tenant-isolation cases after this first document benchmark is stable.

## Validation performed
- Golden fixture JSON parses successfully.
- The evaluation runner parses successfully as Python.
- The runner CLI and Python syntax were revalidated after adding logging.
- Timestamped report creation was validated for unique names and valid JSON output.
- The fixture now contains 15 edge-focused cases, with 14 possible inter-case waits at the 30-second default.
- Gradle registers the `evalHarness` task.
- The backend unit suite passes.
- Live evaluation uses PostgreSQL, Kafka, Gemini embedding, and OpenRouter generation providers.
- The fixture has been updated to 15 edge-focused cases and the default inter-query delay is 30 seconds.
- The 30-second live run completed with 0/15 passes. All 15 answers were marked as OpenRouter/offline fallback responses, so the result reflects provider degradation rather than model-quality or retrieval success. Report: `build/eval/golden-results-20261126T110308.867748Z.json`.
- The live delayed run completed in 30m 38s with 17/29 cases passing (58.6%; 5 chunks; 5.29s average query latency), below the 80% threshold. This was lower than the preceding no-delay run (19/29, 65.5%), so the delay did not improve the observed pass rate.
- OpenRouter logs show HTTP 429 responses, including an exhausted free-model daily quota; the backend returned offline fallback answers for affected queries. Some other failures were answer-matching or retrieval misses.

## Next implementation item
- Make the golden report distinguish provider-offline fallback results from model-quality failures, then rerun after the free-tier quota is available.
