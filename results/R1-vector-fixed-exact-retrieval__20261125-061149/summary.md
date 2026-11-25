# R1-vector-fixed-exact-retrieval

- Retriever: vector-fixed-exact  |  slice: dev (100 questions)
- Latency measured on: Oracle VM A1.Flex 4 OCPU (ARM) (retrieval only, no LLM)
- Questions with no expected docs (excluded from recall): 6

| Metric | Value |
| --- | --- |
| recall@5 | 0.426 |
| recall@10 | 0.477 |
| recall@20 | 0.510 |
| hit@10 (any expected doc in top 10) | 0.553 |
| search latency p50 (ms) | 4222.7 |
| search latency p95 (ms) | 4293.9 |

## recall@10 by question type

| Type | recall@10 |
| --- | --- |
| basic | 0.571 |
| completeness | 0.090 |
| conflicting_info | 0.875 |
| constrained | 0.750 |
| intra_document_reasoning | 0.625 |
| miscellaneous | 0.750 |
| project_related | 0.431 |
| semantic | 0.200 |
