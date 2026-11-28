# R2-vector-source-retrieval

- Retriever: vector-source  |  slice: dev (100 questions)
- Latency measured on: Oracle VM A1.Flex 4 OCPU (ARM) (retrieval only, no LLM)
- Questions with no expected docs (excluded from recall): 6

| Metric | Value |
| --- | --- |
| recall@5 | 0.337 |
| recall@10 | 0.413 |
| recall@20 | 0.475 |
| hit@10 (any expected doc in top 10) | 0.479 |
| search latency p50 (ms) | 65.3 |
| search latency p95 (ms) | 94.8 |

## recall@10 by question type

| Type | recall@10 |
| --- | --- |
| basic | 0.514 |
| completeness | 0.028 |
| conflicting_info | 0.500 |
| constrained | 0.833 |
| intra_document_reasoning | 0.625 |
| miscellaneous | 0.250 |
| project_related | 0.462 |
| semantic | 0.160 |
