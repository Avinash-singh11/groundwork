# R3-hybrid-fixed-retrieval

- Retriever: hybrid-fixed  |  slice: dev (100 questions)
- Latency measured on: Oracle VM A1.Flex 4 OCPU (ARM) (retrieval only, no LLM)
- Questions with no expected docs (excluded from recall): 6

| Metric | Value |
| --- | --- |
| recall@5 | 0.552 |
| recall@10 | 0.670 |
| recall@20 | 0.738 |
| hit@10 (any expected doc in top 10) | 0.734 |
| search latency p50 (ms) | 126.9 |
| search latency p95 (ms) | 195.0 |

## recall@10 by question type

| Type | recall@10 |
| --- | --- |
| basic | 0.886 |
| completeness | 0.229 |
| conflicting_info | 1.000 |
| constrained | 0.917 |
| intra_document_reasoning | 0.875 |
| miscellaneous | 0.750 |
| project_related | 0.566 |
| semantic | 0.280 |
