# R4-rerank-ms-marco-MiniLM-L6-v2-c50-retrieval

- Retriever: hybrid-fixed-rerank  |  slice: dev (100 questions)
- Latency measured on: Oracle VM A1.Flex 4 OCPU (ARM) (retrieval only, no LLM)
- Questions with no expected docs (excluded from recall): 6

| Metric | Value |
| --- | --- |
| recall@5 | 0.619 |
| recall@10 | 0.657 |
| recall@20 | 0.725 |
| hit@10 (any expected doc in top 10) | 0.723 |
| search latency p50 (ms) | 5215.6 |
| search latency p95 (ms) | 5762.0 |
| retrieve stage p50 / p95 (ms) | 102.3 / 123.8 |
| passages stage p50 / p95 (ms) | 11.0 / 15.3 |
| rerank stage p50 / p95 (ms) | 5101.8 / 5626.9 |

## recall@10 by question type

| Type | recall@10 |
| --- | --- |
| basic | 0.857 |
| completeness | 0.240 |
| conflicting_info | 0.750 |
| constrained | 0.917 |
| intra_document_reasoning | 1.000 |
| miscellaneous | 1.000 |
| project_related | 0.660 |
| semantic | 0.200 |
