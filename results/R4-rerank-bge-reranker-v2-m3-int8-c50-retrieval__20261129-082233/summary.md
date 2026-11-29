# R4-rerank-bge-reranker-v2-m3-int8-c50-retrieval

- Retriever: hybrid-fixed-rerank  |  slice: dev (100 questions)
- Latency measured on: Oracle VM A1.Flex 4 OCPU (ARM) (retrieval only, no LLM)
- Questions with no expected docs (excluded from recall): 6

| Metric | Value |
| --- | --- |
| recall@5 | 0.597 |
| recall@10 | 0.717 |
| recall@20 | 0.772 |
| hit@10 (any expected doc in top 10) | 0.766 |
| search latency p50 (ms) | 44156.1 |
| search latency p95 (ms) | 44621.3 |
| retrieve stage p50 / p95 (ms) | 99.6 / 123.3 |
| passages stage p50 / p95 (ms) | 10.8 / 14.7 |
| rerank stage p50 / p95 (ms) | 44039.2 / 44507.9 |

## recall@10 by question type

| Type | recall@10 |
| --- | --- |
| basic | 0.857 |
| completeness | 0.361 |
| conflicting_info | 1.000 |
| constrained | 0.917 |
| intra_document_reasoning | 1.000 |
| miscellaneous | 1.000 |
| project_related | 0.679 |
| semantic | 0.360 |
