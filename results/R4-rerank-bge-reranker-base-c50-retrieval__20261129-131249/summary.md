# R4-rerank-bge-reranker-base-c50-retrieval

- Retriever: hybrid-fixed-rerank  |  slice: dev (100 questions)
- Latency measured on: Oracle VM A1.Flex 4 OCPU (ARM) (retrieval only, no LLM)
- Questions with no expected docs (excluded from recall): 6

| Metric | Value |
| --- | --- |
| recall@5 | 0.633 |
| recall@10 | 0.699 |
| recall@20 | 0.755 |
| hit@10 (any expected doc in top 10) | 0.766 |
| search latency p50 (ms) | 36253.0 |
| search latency p95 (ms) | 36906.4 |
| retrieve stage p50 / p95 (ms) | 102.2 / 120.7 |
| passages stage p50 / p95 (ms) | 10.9 / 14.6 |
| rerank stage p50 / p95 (ms) | 36139.0 / 36786.4 |

## recall@10 by question type

| Type | recall@10 |
| --- | --- |
| basic | 0.886 |
| completeness | 0.444 |
| conflicting_info | 0.750 |
| constrained | 0.750 |
| intra_document_reasoning | 1.000 |
| miscellaneous | 1.000 |
| project_related | 0.556 |
| semantic | 0.360 |
