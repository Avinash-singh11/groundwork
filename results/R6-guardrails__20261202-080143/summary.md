# R6-guardrails

- Retriever: API pipeline guarded top 10  |  answerer: gemini/gemini-3.5-flash-lite  |  judge: cerebras/gpt-oss-120b (own judge)
- Slice: dev (100 questions)
- Latency = request sent -> done event, measured by the harness calling the API (http://backend:8000, commit 55ac58d) on Oracle VM A1.Flex 4 OCPU (ARM); models on the provider's free tier; judge time excluded
- Own judge = the benchmark's published prompts on our judge model. Not the official score: different judge
  model, no LLM re-check of gold documents, citations removed by regex. Extra docs are not LLM-checked for
  'valid' extras, so they are an upper bound.

| Metric | Value |
| --- | --- |
| Overall (mean correct x completeness) | 0.557 |
| Correctness | 0.660 |
| Completeness | 0.614 |
| Answer doc recall (cited vs expected) | 0.590 |
| Extra docs per question (upper bound) | 0.45 |
| Latency p50 / p95 (ms) | 3704 / 18404 |
| TTFT p50 / p95 (ms) | 1235 / 1722 |
| Retrieval recall (top 10 sources vs expected) | 0.670 |
| LLM calls per question | 2.78 |
| Guardrail outcomes | {'passed': 89, 'pruned': 5, 'refused': 6} |
| Passed the check first time | 0.610 |
| Retried once | 0.390 |
| Quotes found word for word | 0.970 |
| Sentences supported (final answers) | 0.788 |
| Refused: info_not_found / answerable | 2/4 / 5/96 |
| Verifier errors (answer kept, unverified) | 0 |
| Verify time p50 (ms) | 1030 |
| Answer cost per question (list price, USD) | n/a |
| Judge calls / tokens (total) | 602 / 447614 |
| Judge cost, whole run (list price, USD) | 0.2053 |

## Overall by question type

| Type | Overall |
| --- | --- |
| basic | 0.731 |
| completeness | 0.248 |
| conflicting_info | 0.761 |
| constrained | 0.825 |
| high_level | 0.000 |
| info_not_found | 1.000 |
| intra_document_reasoning | 0.833 |
| miscellaneous | 0.438 |
| project_related | 0.326 |
| semantic | 0.243 |
