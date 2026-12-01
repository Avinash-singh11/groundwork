# R3-hybrid-fixed

- Retriever: API pipeline hybrid top 10  |  answerer: gemini/gemini-3.5-flash-lite  |  judge: cerebras/gpt-oss-120b (own judge)
- Slice: dev (100 questions)
- Latency = request sent -> done event, measured by the harness calling the API (http://backend:8000, commit 5258774) on Oracle VM A1.Flex 4 OCPU (ARM); models on the provider's free tier; judge time excluded
- Own judge = the benchmark's published prompts on our judge model. Not the official score: different judge
  model, no LLM re-check of gold documents, citations removed by regex. Extra docs are not LLM-checked for
  'valid' extras, so they are an upper bound.

| Metric | Value |
| --- | --- |
| Overall (mean correct x completeness) | 0.607 |
| Correctness | 0.700 |
| Completeness | 0.650 |
| Answer doc recall (cited vs expected) | 0.634 |
| Extra docs per question (upper bound) | 0.73 |
| Latency p50 / p95 (ms) | 1772 / 4608 |
| TTFT p50 / p95 (ms) | 1375 / 2013 |
| Retrieval recall (top 10 sources vs expected) | 0.670 |
| LLM calls per question | 1.00 |
| Answer cost per question (list price, USD) | 0.00571 |
| Judge calls / tokens (total) | 602 / 468807 |
| Judge cost, whole run (list price, USD) | 0.2110 |

## Overall by question type

| Type | Overall |
| --- | --- |
| basic | 0.794 |
| completeness | 0.250 |
| conflicting_info | 0.771 |
| constrained | 0.807 |
| high_level | 0.000 |
| info_not_found | 1.000 |
| intra_document_reasoning | 0.833 |
| miscellaneous | 0.562 |
| project_related | 0.430 |
| semantic | 0.303 |
