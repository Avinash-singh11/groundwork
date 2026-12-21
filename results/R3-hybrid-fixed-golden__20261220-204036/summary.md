# R3-hybrid-fixed-golden

- Retriever: API pipeline hybrid top 10  |  answerer: gemini/gemini-3.5-flash-lite  |  judge: cerebras/gpt-oss-120b (own judge)
- Slice: golden (100 questions)
- Latency = request sent -> done event, measured by the harness calling the API (http://backend:8000, commit 815d942) on Oracle VM A1.Flex 4 OCPU (ARM); models on the provider's free tier; judge time excluded
- Own judge = the benchmark's published prompts on our judge model. Not the official score: different judge
  model, no LLM re-check of gold documents, citations removed by regex. Extra docs are not LLM-checked for
  'valid' extras, so they are an upper bound.

| Metric | Value |
| --- | --- |
| Overall (mean correct x completeness) | 0.746 |
| Correctness | 0.790 |
| Completeness | 0.787 |
| Answer doc recall (cited vs expected) | 0.762 |
| Extra docs per question (upper bound) | 0.62 |
| Latency p50 / p95 (ms) | 2314 / 4582 |
| TTFT p50 / p95 (ms) | 1728 / 4156 |
| Retrieval recall (top 10 sources vs expected) | 0.775 |
| LLM calls per question | 1.00 |
| Answers from the backup model | 0 |
| Answer cost per question (list price, USD) | 0.00534 |
| Judge calls / tokens (total) | 349 / 214265 |
| Judge cost, whole run (list price, USD) | 0.0967 |

## Overall by question type

| Type | Overall |
| --- | --- |
| basic | 0.629 |
| constrained | 0.738 |
| info_not_found | 1.000 |
| intra_document_reasoning | 0.912 |
| semantic | 0.450 |
