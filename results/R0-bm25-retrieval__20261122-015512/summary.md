# R0-bm25-retrieval

- Retriever: keyword  |  slice: dev (100 questions)
- Latency measured on: laptop CPU (AMD64 Family 23 Model 24 Stepping 1, AuthenticAMD) (retrieval only, no LLM)
- Questions with no expected docs (excluded from recall): 6

| Metric | Value |
| --- | --- |
| recall@5 | 0.585 |
| recall@10 | 0.656 |
| recall@20 | 0.727 |
| hit@10 (any expected doc in top 10) | 0.745 |
| search latency p50 (ms) | 1813.0 |
| search latency p95 (ms) | 3901.3 |

## recall@10 by question type

| Type | recall@10 |
| --- | --- |
| basic | 0.771 |
| completeness | 0.340 |
| conflicting_info | 0.875 |
| constrained | 0.667 |
| intra_document_reasoning | 1.000 |
| miscellaneous | 0.750 |
| project_related | 0.477 |
| semantic | 0.440 |
