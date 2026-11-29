# R4-rerank-ms-marco-MiniLM-L6-v2-int8-c30-retrieval

- Retriever: hybrid-fixed-rerank  |  slice: dev (100 questions)
- Latency measured on: Oracle VM A1.Flex 4 OCPU (ARM) (retrieval only, no LLM)
- Questions with no expected docs (excluded from recall): 6

| Metric | Value |
| --- | --- |
| recall@5 | 0.600 |
| recall@10 | 0.659 |
| recall@20 | 0.731 |
| hit@10 (any expected doc in top 10) | 0.723 |
| search latency p50 (ms) | 1700.7 |
| search latency p95 (ms) | 1911.4 |
| retrieve stage p50 / p95 (ms) | 101.5 / 123.2 |
| passages stage p50 / p95 (ms) | 6.8 / 9.6 |
| rerank stage p50 / p95 (ms) | 1592.9 / 1781.3 |

## recall@10 by question type

| Type | recall@10 |
| --- | --- |
| basic | 0.857 |
| completeness | 0.281 |
| conflicting_info | 0.750 |
| constrained | 0.917 |
| intra_document_reasoning | 1.000 |
| miscellaneous | 0.750 |
| project_related | 0.660 |
| semantic | 0.240 |
