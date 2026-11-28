# Vector Search and Retrieval Strategy

This document describes the retrieval implementation currently used by FinDocRAG, its observed golden-set results, and the next evidence-led improvements. PostgreSQL with `pgvector` remains the single persistence and retrieval store; no external vector database is currently used.

## Why PostgreSQL with pgvector

PostgreSQL stores tenant/document metadata, source files, chunks, embeddings, and query history together. This keeps filtering and vector ranking within the same parameterized query and avoids dual-write synchronization with a separate vector service. PostgreSQL operations, backups, Liquibase migrations, and tenant-scoped predicates remain shared with the rest of the application.

`pgvector` supports HNSW and IVFFlat indexes. FinDocRAG currently has an IVFFlat cosine index. Its production suitability and latency at scale have not been established by the small golden fixture; benchmark with representative tenant sizes, document filters, and query distributions before making scale or latency commitments.

| Option | Current assessment |
|---|---|
| PostgreSQL + pgvector | Current choice: unified persistence, SQL filtering, and cosine-vector search. |
| Chroma | Useful for prototypes, but would add a separate persistence and authorization boundary here. |
| Qdrant, Pinecone, or Milvus | Possible future choices if measured scale or latency requirements exceed the PostgreSQL deployment; migration is not justified by current evidence. |

## Implemented retrieval pipeline

```mermaid
flowchart TD
    Query[User query] --> Embed[Gemini query embedding]
    Query --> Facets[Lexical facet expansion]
    Embed --> Dense[Cosine vector candidates]
    Facets --> Lexical[PostgreSQL full-text candidates]
    Dense --> Fuse[Reciprocal Rank Fusion]
    Lexical --> Fuse
    Fuse --> Scoped[Tenant, live document, and optional document-scope checks]
    Scoped --> TopK[Top-K passages with page/section labels]
    TopK --> Prompt[Grounded generation prompt + session context]
    Prompt --> Answer[OpenRouter answer or generation fallback]
```

### Ingestion and evidence metadata

* `ChunkingService` splits text on whitespace into at most 512 terms with 50 terms of overlap; this is not a model-aware tokenizer.
* PDF extraction retains individual page text. Chunking each page separately records a page number on PDF chunks; detected numbered and uppercase headings are also stored as section metadata. Plain-text sources may not have a page number.
* Gemini `gemini-embedding-001` produces 768-dimensional vectors for document chunks and user queries.
* Embedding progress (content, term count, vector, and metadata) is staged durably and reused on retry only when the staged text still matches.
* Query source responses expose the chunk page and section labels where available.

### Candidate retrieval and fusion

1. `AgentService` embeds the original user query. It does not replace the semantic query with extracted facets.
2. `QueryFacetExtractor` splits compound questions on conjunctions and common separators. It retains distinct parts containing at least two words and adds the original query as an alternative. The expanded form is used only for lexical search.
3. `DocumentChunkRepository` retrieves independently ranked candidate lists:
   * **Dense:** cosine distance using pgvector's `<=>` operator.
   * **Lexical:** PostgreSQL English full-text search using `to_tsvector`, `websearch_to_tsquery`, and `ts_rank_cd`.
4. Each candidate branch is capped at `max(agent.top-k, 20)` (default top-K is 5). The two lists are combined with Reciprocal Rank Fusion (RRF), using `1 / (60 + rank)` per list, then sorted by fused score and chunk index and limited to top-K.
5. Both all-tenant and document-scoped query variants filter chunk and parent-document tenant IDs, exclude deleted documents and chunks, and apply the optional document scope to both candidate branches and final rows.
6. The current trace keeps the established `vector_search` stage name for compatibility, but records `method=hybrid_rrf`, top-K, and candidate limit. Source `similarityScore` is the cosine similarity for display; it is not the fused RRF score and does not determine the hybrid ranking.

The full-text branch is supported by a partial GIN index on `to_tsvector('english', content)` for non-deleted chunks. The vector branch uses the existing IVFFlat cosine index (`vector_cosine_ops`, 100 lists). See the Liquibase changesets in `findoc-rag/src/main/resources/db/changelog/db.changelog-002-vector.xml` and `db.changelog-011-hybrid-retrieval.xml`.

### Query context and generation

The classifier assigns `LOOKUP`, `COMPARE`, `SUMMARISE`, or `REPORT`. The retrieved top-K passages, up to 10 recent messages from the tenant/user-scoped session, and explicit grounded-answer instructions are passed to generation. Comparison retrieves evidence independently for each requested document to avoid one document crowding out the other.

## Golden-set evaluation

The evaluator separates answer quality from retrieval evidence coverage:

* Answer checks normalize Markdown and punctuation, support alternatives for expected facts, and apply contextual forbidden patterns.
* Provider-offline fallback cases are marked not evaluated and are excluded from the answer pass-rate denominator.
* Evidence-group labels produce source Recall@K, MRR, and nDCG. These labels are section/source anchors rather than exhaustive graded chunk-level relevance judgments. In addition, the current nDCG implementation uses the number of evidence groups as its ideal DCG, effectively assuming all groups could be satisfied at rank 1; this is optimistic and nonstandard. Treat the ranking metrics as directional until chunk-level qrels and a canonical ideal ranking are implemented.

Latest live run used `./gradlew clean bootRun` followed by the 15-case golden fixture. It produced 15/15 answer passes, zero provider-offline cases, and 7.675 seconds average query latency. The report is [`golden-results-live-20261128T045218.921355Z.json`](../findoc-rag/build/eval/golden-results-live-20261128T045218.921355Z.json).

| Metric | Observed value |
|---|---:|
| Golden answer pass rate | 15/15 (100%) |
| Retrieval cutoff | K=5 |
| Evidence-labeled cases | 14 |
| Mean source Recall@5 | 1.000 |
| Mean source MRR | 0.833 |
| Mean source nDCG | 0.867 |
| Indexed chunks in the fixture document | 5 |

This is a successful end-to-end check of the configured path, not proof of broad ranking quality: one five-chunk document with top-K 5 is too small to compare ranking behavior across a large candidate set or multiple documents. Source nDCG inherits the fixture's evidence-group labels and current optimistic ideal-rank assumption; it is not a canonical score or a substitute for human-judged chunk-level relevance.

## Next retrieval improvements

1. **Broaden and label the benchmark first.** Add multiple documents, longer documents, cross-document queries, compound questions, exact identifiers, tables, and lexical-versus-semantic cases. Create chunk-level relevance labels, ensure evidence groups align with chunk boundaries, and fix nDCG's ideal-DCG computation against those judgments.
2. **Measure a baseline by query type.** Report Recall@K, MRR, nDCG, answer faithfulness/coverage, latency, and provider cost separately for lexical, semantic, and compound queries. Keep tenant isolation and optional document scope as mandatory invariants.
3. **Tune candidate depth and RRF only against that benchmark.** Compare candidate limits and fusion constants with fixed fixtures and record regressions; do not infer tuning needs from the current five-chunk result.
4. **Evaluate a cross-encoder reranker as a later experiment.** Rerank a bounded hybrid candidate pool only if the benchmark shows ranking misses and the measured relevance gain justifies added latency and operational complexity.
5. **Validate database query plans at representative scale.** Use `EXPLAIN (ANALYZE, BUFFERS)` to verify GIN/IVFFlat behavior under tenant and document filters, and assess whether index configuration or a separate vector store is warranted.

No reranker, external vector database, or unbenchmarked query rewriting is part of the current production path.
