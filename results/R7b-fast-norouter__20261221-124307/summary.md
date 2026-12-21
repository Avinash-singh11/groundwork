# R7b-fast-norouter

- Retriever: API pipeline fast top 10  |  answerer: gemini/gemini-3.5-flash-lite  |  judge: cerebras/gpt-oss-120b (own judge)
- Slice: dev (100 questions)
- Latency = request sent -> done event, measured by the harness calling the API (http://backend:8000, commit 98837cc) on Oracle VM A1.Flex 4 OCPU (ARM); models on the provider's free tier; judge time excluded
- Own judge = the benchmark's published prompts on our judge model. Not the official score: different judge
  model, no LLM re-check of gold documents, citations removed by regex. Extra docs are not LLM-checked for
  'valid' extras, so they are an upper bound.

| Metric | Value |
| --- | --- |
| Overall (mean correct x completeness) | 0.592 |
| Correctness | 0.670 |
| Completeness | 0.660 |
| Answer doc recall (cited vs expected) | 0.627 |
| Extra docs per question (upper bound) | 0.82 |
| Latency p50 / p95 (ms) | 3116 / 10551 |
| TTFT p50 / p95 (ms) | 1800 / 8193 |
| Retrieval recall (top 10 sources vs expected) | 0.670 |
| LLM calls per question | 1.00 |
| Paths (router) | {'fast': 100} |
| Overall by path | {'fast': 0.5922} |
| Latency p50 by path (ms) | {'fast': 3115.5} |
| Router errors (sent to the fast path) | 0 |
| Cache hits (distinct questions; should be 0) | 0 |
| Highest cache similarity seen | 0.776 |
| Answers from the backup model | 0 |
| Answer cost per question (list price, USD) | 0.00572 |
| Judge calls / tokens (total) | 602 / 470851 |
| Judge cost, whole run (list price, USD) | 0.2115 |

## Overall by question type

| Type | Overall |
| --- | --- |
| basic | 0.785 |
| completeness | 0.332 |
| conflicting_info | 0.771 |
| constrained | 0.674 |
| high_level | 0.000 |
| info_not_found | 1.000 |
| intra_document_reasoning | 0.792 |
| miscellaneous | 0.625 |
| project_related | 0.490 |
| semantic | 0.262 |
