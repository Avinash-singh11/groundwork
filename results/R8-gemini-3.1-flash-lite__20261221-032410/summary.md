# R8-gemini-3.1-flash-lite

- Retriever: API pipeline hybrid top 10  |  answerer: gemini/gemini-3.1-flash-lite  |  judge: cerebras/gpt-oss-120b (own judge)
- Slice: dev (100 questions)
- Latency = request sent -> done event, measured by the harness calling the API (http://backend:8000, commit 815d942) on Oracle VM A1.Flex 4 OCPU (ARM); models on the provider's free tier; judge time excluded
- Own judge = the benchmark's published prompts on our judge model. Not the official score: different judge
  model, no LLM re-check of gold documents, citations removed by regex. Extra docs are not LLM-checked for
  'valid' extras, so they are an upper bound.

| Metric | Value |
| --- | --- |
| Overall (mean correct x completeness) | 0.602 |
| Correctness | 0.680 |
| Completeness | 0.655 |
| Answer doc recall (cited vs expected) | 0.626 |
| Extra docs per question (upper bound) | 0.70 |
| Latency p50 / p95 (ms) | 2030 / 21058 |
| TTFT p50 / p95 (ms) | 1284 / 20491 |
| Retrieval recall (top 10 sources vs expected) | 0.670 |
| LLM calls per question | 1.00 |
| Answers from the backup model | 0 |
| Answer cost per question (list price, USD) | 0.00460 |
| Judge calls / tokens (total) | 602 / 447911 |
| Judge cost, whole run (list price, USD) | 0.2030 |

## Overall by question type

| Type | Overall |
| --- | --- |
| basic | 0.810 |
| completeness | 0.304 |
| conflicting_info | 0.736 |
| constrained | 0.813 |
| high_level | 0.000 |
| info_not_found | 1.000 |
| intra_document_reasoning | 0.875 |
| miscellaneous | 0.500 |
| project_related | 0.434 |
| semantic | 0.252 |
