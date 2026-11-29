# R4-rerank-bge-reranker-base-int8-c50-retrieval

- Retriever: hybrid-fixed-rerank  |  slice: dev (100 questions)
- Latency measured on: Oracle VM A1.Flex 4 OCPU (ARM) (retrieval only, no LLM)
- Questions with no expected docs (excluded from recall): 6

| Metric | Value |
| --- | --- |
| recall@5 | 0.622 |
| recall@10 | 0.702 |
| recall@20 | 0.761 |
| hit@10 (any expected doc in top 10) | 0.766 |
| search latency p50 (ms) | 14246.9 |
| search latency p95 (ms) | 14460.3 |
| retrieve stage p50 / p95 (ms) | 100.1 / 126.5 |
| passages stage p50 / p95 (ms) | 63.5 / 88.8 |
| rerank stage p50 / p95 (ms) | 14082.1 / 14283.2 |

## recall@10 by question type

| Type | recall@10 |
| --- | --- |
| basic | 0.886 |
| completeness | 0.444 |
| conflicting_info | 0.750 |
| constrained | 0.750 |
| intra_document_reasoning | 1.000 |
| miscellaneous | 1.000 |
| project_related | 0.592 |
| semantic | 0.360 |
