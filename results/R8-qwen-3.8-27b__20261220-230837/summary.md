# R8-qwen-3.8-27b

- Retriever: API pipeline hybrid top 10  |  answerer: cerebras/qwen-3.8-27b  |  judge: cerebras/gpt-oss-120b (own judge)
- Slice: dev (100 questions)
- Latency = request sent -> done event, measured by the harness calling the API (http://backend:8000, commit 815d942) on Oracle VM A1.Flex 4 OCPU (ARM); models on the provider's free tier; judge time excluded
- Own judge = the benchmark's published prompts on our judge model. Not the official score: different judge
  model, no LLM re-check of gold documents, citations removed by regex. Extra docs are not LLM-checked for
  'valid' extras, so they are an upper bound.

| Metric | Value |
| --- | --- |
| Overall (mean correct x completeness) | 0.615 |
| Correctness | 0.690 |
| Completeness | 0.670 |
| Answer doc recall (cited vs expected) | 0.662 |
| Extra docs per question (upper bound) | 0.94 |
| Latency p50 / p95 (ms) | 1953 / 9542 |
| TTFT p50 / p95 (ms) | 1856 / 7312 |
| Retrieval recall (top 10 sources vs expected) | 0.670 |
| LLM calls per question | 1.00 |
| Answers from the backup model | 0 |
| Answer cost per question (list price, USD) | 0.02267 |
| Judge calls / tokens (total) | 602 / 776281 |
| Judge cost, whole run (list price, USD) | 0.3205 |

## Overall by question type

| Type | Overall |
| --- | --- |
| basic | 0.713 |
| completeness | 0.500 |
| conflicting_info | 0.879 |
| constrained | 0.873 |
| high_level | 0.000 |
| info_not_found | 1.000 |
| intra_document_reasoning | 0.875 |
| miscellaneous | 0.750 |
| project_related | 0.571 |
| semantic | 0.290 |
