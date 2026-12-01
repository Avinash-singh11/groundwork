# R5-agent

- Retriever: API pipeline agent top 10  |  answerer: gemini/gemini-3.5-flash-lite  |  judge: cerebras/gpt-oss-120b (own judge)
- Slice: dev (100 questions)
- Latency = request sent -> done event, measured by the harness calling the API (http://backend:8000, commit 5258774) on Oracle VM A1.Flex 4 OCPU (ARM); models on the provider's free tier; judge time excluded
- Own judge = the benchmark's published prompts on our judge model. Not the official score: different judge
  model, no LLM re-check of gold documents, citations removed by regex. Extra docs are not LLM-checked for
  'valid' extras, so they are an upper bound.

| Metric | Value |
| --- | --- |
| Overall (mean correct x completeness) | 0.544 |
| Correctness | 0.670 |
| Completeness | 0.583 |
| Answer doc recall (cited vs expected) | 0.613 |
| Extra docs per question (upper bound) | 0.84 |
| Latency p50 / p95 (ms) | 11289 / 14235 |
| TTFT p50 / p95 (ms) | 10972 / 12087 |
| Retrieval recall (top 10 sources vs expected) | 0.637 |
| LLM calls per question | 2.66 |
| Searches per question (agent) | 2.53 |
| Agent stop reasons | {'round-budget': 39, 'search-budget': 57, 'planner-done': 4} |
| Agent fallbacks / failed steps | 0 |
| Answer cost per question (list price, USD) | 0.00652 |
| Judge calls / tokens (total) | 602 / 473078 |
| Judge cost, whole run (list price, USD) | 0.2142 |

## Overall by question type

| Type | Overall |
| --- | --- |
| basic | 0.664 |
| completeness | 0.327 |
| conflicting_info | 0.539 |
| constrained | 0.847 |
| high_level | 0.000 |
| info_not_found | 1.000 |
| intra_document_reasoning | 0.750 |
| miscellaneous | 0.938 |
| project_related | 0.577 |
| semantic | 0.169 |
