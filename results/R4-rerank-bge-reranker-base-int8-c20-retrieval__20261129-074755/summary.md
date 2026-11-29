# R4-rerank-bge-reranker-base-int8-c20-retrieval

- Retriever: hybrid-fixed-rerank  |  slice: dev (100 questions)
- Latency measured on: Oracle VM A1.Flex 4 OCPU (ARM) (retrieval only, no LLM)
- Questions with no expected docs (excluded from recall): 6

| Metric | Value |
| --- | --- |
| recall@5 | 0.611 |
| recall@10 | 0.685 |
| recall@20 | 0.738 |
| hit@10 (any expected doc in top 10) | 0.745 |
| search latency p50 (ms) | 5796.3 |
| search latency p95 (ms) | 5879.0 |
| retrieve stage p50 / p95 (ms) | 100.1 / 126.3 |
| passages stage p50 / p95 (ms) | 42.6 / 57.7 |
| rerank stage p50 / p95 (ms) | 5653.3 / 5737.2 |

## recall@10 by question type

| Type | recall@10 |
| --- | --- |
| basic | 0.886 |
| completeness | 0.330 |
| conflicting_info | 0.875 |
| constrained | 0.917 |
| intra_document_reasoning | 0.875 |
| miscellaneous | 0.750 |
| project_related | 0.639 |
| semantic | 0.320 |
