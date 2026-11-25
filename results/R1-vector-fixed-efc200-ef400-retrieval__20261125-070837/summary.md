# R1-vector-fixed-efc200-ef400-retrieval

- Retriever: vector-fixed  |  slice: dev (100 questions)
- Latency measured on: Oracle VM A1.Flex 4 OCPU (ARM) (retrieval only, no LLM)
- Questions with no expected docs (excluded from recall): 6

| Metric | Value |
| --- | --- |
| recall@5 | 0.384 |
| recall@10 | 0.423 |
| recall@20 | 0.464 |
| hit@10 (any expected doc in top 10) | 0.500 |
| search latency p50 (ms) | 49.1 |
| search latency p95 (ms) | 156.1 |

## recall@10 by question type

| Type | recall@10 |
| --- | --- |
| basic | 0.514 |
| completeness | 0.090 |
| conflicting_info | 0.875 |
| constrained | 0.750 |
| intra_document_reasoning | 0.500 |
| miscellaneous | 0.250 |
| project_related | 0.431 |
| semantic | 0.200 |
