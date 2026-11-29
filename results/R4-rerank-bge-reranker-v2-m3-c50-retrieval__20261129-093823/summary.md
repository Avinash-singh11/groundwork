# R4-rerank-bge-reranker-v2-m3-c50-retrieval

- Retriever: hybrid-fixed-rerank  |  slice: dev (100 questions)
- Latency measured on: Oracle VM A1.Flex 4 OCPU (ARM) (retrieval only, no LLM)
- Questions with no expected docs (excluded from recall): 6

| Metric | Value |
| --- | --- |
| recall@5 | 0.613 |
| recall@10 | 0.689 |
| recall@20 | 0.788 |
| hit@10 (any expected doc in top 10) | 0.745 |
| search latency p50 (ms) | 124658.1 |
| search latency p95 (ms) | 127033.8 |
| retrieve stage p50 / p95 (ms) | 101.0 / 129.7 |
| passages stage p50 / p95 (ms) | 10.8 / 15.1 |
| rerank stage p50 / p95 (ms) | 124536.1 / 126923.6 |

## recall@10 by question type

| Type | recall@10 |
| --- | --- |
| basic | 0.857 |
| completeness | 0.403 |
| conflicting_info | 1.000 |
| constrained | 0.750 |
| intra_document_reasoning | 1.000 |
| miscellaneous | 1.000 |
| project_related | 0.587 |
| semantic | 0.320 |
