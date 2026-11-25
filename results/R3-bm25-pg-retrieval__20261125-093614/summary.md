# R3-bm25-pg-retrieval

- Retriever: bm25-pg  |  slice: dev (100 questions)
- Latency measured on: Oracle VM A1.Flex 4 OCPU (ARM) (retrieval only, no LLM)
- Questions with no expected docs (excluded from recall): 6

| Metric | Value |
| --- | --- |
| recall@5 | 0.604 |
| recall@10 | 0.679 |
| recall@20 | 0.735 |
| hit@10 (any expected doc in top 10) | 0.734 |
| search latency p50 (ms) | 31.5 |
| search latency p95 (ms) | 40.9 |

## recall@10 by question type

| Type | recall@10 |
| --- | --- |
| basic | 0.829 |
| completeness | 0.392 |
| conflicting_info | 0.875 |
| constrained | 0.917 |
| intra_document_reasoning | 0.875 |
| miscellaneous | 0.750 |
| project_related | 0.658 |
| semantic | 0.360 |
