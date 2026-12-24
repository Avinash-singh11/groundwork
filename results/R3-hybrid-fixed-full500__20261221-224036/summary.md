# R3-hybrid-fixed-full500

- Retriever: API pipeline hybrid top 10  |  answerer: gemini/gemini-3.5-flash-lite  |  judge: cerebras/gpt-oss-120b (own judge)
- Slice: full (500 questions)
- Latency = request sent -> done event, measured by the harness calling the API (http://backend:8000, commit 98837cc) on Oracle VM A1.Flex 4 OCPU (ARM); models on the provider's free tier; judge time excluded
- Own judge = the benchmark's published prompts on our judge model. Not the official score: different judge
  model, no LLM re-check of gold documents, citations removed by regex. Extra docs are not LLM-checked for
  'valid' extras, so they are an upper bound.

| Metric | Value |
| --- | --- |
| Overall (mean correct x completeness) | 0.529 |
| Correctness | 0.634 |
| Completeness | 0.603 |
| Answer doc recall (cited vs expected) | 0.635 |
| Extra docs per question (upper bound) | 0.98 |
| Latency p50 / p95 (ms) | 4107 / 9771 |
| TTFT p50 / p95 (ms) | 2798 / 7487 |
| Retrieval recall (top 10 sources vs expected) | 0.663 |
| LLM calls per question | 1.00 |
| Answers from the backup model | 0 |
| Answer cost per question (list price, USD) | 0.00571 |
| Judge calls / tokens (total) | 2927 / 2502984 |
| Judge cost, whole run (list price, USD) | 1.1232 |

## Overall by question type

| Type | Overall |
| --- | --- |
| basic | 0.653 |
| completeness | 0.201 |
| conflicting_info | 0.635 |
| constrained | 0.629 |
| high_level | 0.392 |
| info_not_found | 1.000 |
| intra_document_reasoning | 0.746 |
| miscellaneous | 0.767 |
| project_related | 0.301 |
| semantic | 0.269 |
