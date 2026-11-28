# R3-hybrid-source-retrieval

- Retriever: hybrid-source  |  slice: dev (100 questions)
- Latency measured on: Oracle VM A1.Flex 4 OCPU (ARM) (retrieval only, no LLM)
- Questions with no expected docs (excluded from recall): 6

| Metric | Value |
| --- | --- |
| recall@5 | 0.554 |
| recall@10 | 0.648 |
| recall@20 | 0.752 |
| hit@10 (any expected doc in top 10) | 0.723 |
| search latency p50 (ms) | 121.5 |
| search latency p95 (ms) | 204.2 |

## recall@10 by question type

| Type | recall@10 |
| --- | --- |
| basic | 0.886 |
| completeness | 0.188 |
| conflicting_info | 0.875 |
| constrained | 0.917 |
| intra_document_reasoning | 0.750 |
| miscellaneous | 0.750 |
| project_related | 0.524 |
| semantic | 0.280 |
