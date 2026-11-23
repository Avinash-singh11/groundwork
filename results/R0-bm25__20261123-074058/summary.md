# R0-bm25

- Retriever: keyword top 10  |  answerer: gemini/gemini-3.5-flash-lite  |  judge: cerebras/gpt-oss-120b (own judge)
- Slice: dev (100 questions)
- Latency = retrieval + answer, measured from laptop (AMD64 Family 23 Model 24 Stepping 1, AuthenticAMD) calling the provider's free tier; judge time excluded
- Own judge = the benchmark's published prompts on our judge model. Not the official score: different judge
  model, no LLM re-check of gold documents, citations removed by regex. Extra docs are not LLM-checked for
  'valid' extras, so they are an upper bound.

| Metric | Value |
| --- | --- |
| Overall (mean correct x completeness) | 0.580 |
| Correctness | 0.660 |
| Completeness | 0.632 |
| Answer doc recall (cited vs expected) | 0.633 |
| Extra docs per question (upper bound) | 0.95 |
| Latency p50 / p95 (ms) | 5151 / 10302 |
| Answer cost per question (list price, USD) | 0.00539 |
| Judge calls / tokens (total) | 602 / 467406 |
| Judge cost, whole run (list price, USD) | 0.2109 |

## Overall by question type

| Type | Overall |
| --- | --- |
| basic | 0.682 |
| completeness | 0.250 |
| conflicting_info | 0.736 |
| constrained | 0.458 |
| high_level | 0.000 |
| info_not_found | 1.000 |
| intra_document_reasoning | 0.958 |
| miscellaneous | 0.688 |
| project_related | 0.457 |
| semantic | 0.373 |
