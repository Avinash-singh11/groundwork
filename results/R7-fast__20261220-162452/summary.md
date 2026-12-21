# R7-fast

- Retriever: API pipeline fast top 10  |  answerer: gemini/gemini-3.5-flash-lite  |  judge: cerebras/gpt-oss-120b (own judge)
- Slice: dev (100 questions)
- Latency = request sent -> done event, measured by the harness calling the API (http://backend:8000, commit 815d942) on Oracle VM A1.Flex 4 OCPU (ARM); models on the provider's free tier; judge time excluded
- Own judge = the benchmark's published prompts on our judge model. Not the official score: different judge
  model, no LLM re-check of gold documents, citations removed by regex. Extra docs are not LLM-checked for
  'valid' extras, so they are an upper bound.

| Metric | Value |
| --- | --- |
| Overall (mean correct x completeness) | 0.579 |
| Correctness | 0.670 |
| Completeness | 0.631 |
| Answer doc recall (cited vs expected) | 0.642 |
| Extra docs per question (upper bound) | 0.62 |
| Latency p50 / p95 (ms) | 2883 / 8984 |
| TTFT p50 / p95 (ms) | 2112 / 7070 |
| Retrieval recall (top 10 sources vs expected) | 0.671 |
| LLM calls per question | 2.12 |
| Searches per question (agent) | 3.00 |
| Agent stop reasons | {'search-budget': 12} |
| Agent fallbacks / failed steps | 0 |
| Paths (router) | {'agent': 12, 'fast': 88} |
| Overall by path | {'agent': 0.3491, 'fast': 0.6098} |
| Latency p50 by path (ms) | {'agent': 8522.9, 'fast': 2673.3500000000004} |
| Router errors (sent to the fast path) | 0 |
| Cache hits (distinct questions; should be 0) | 0 |
| Highest cache similarity seen | 0.776 |
| Answers from the backup model | 0 |
| Answer cost per question (list price, USD) | 0.00583 |
| Judge calls / tokens (total) | 602 / 463865 |
| Judge cost, whole run (list price, USD) | 0.2104 |

## Overall by question type

| Type | Overall |
| --- | --- |
| basic | 0.770 |
| completeness | 0.082 |
| conflicting_info | 0.807 |
| constrained | 0.770 |
| high_level | 0.000 |
| info_not_found | 1.000 |
| intra_document_reasoning | 0.750 |
| miscellaneous | 0.688 |
| project_related | 0.478 |
| semantic | 0.245 |
