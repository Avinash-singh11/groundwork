# Semantic cache threshold check (200 distinct questions, 30 rewordings)

- Encoder: bge-small-en-v1.5 (the API's query encoder). Rewordings by cerebras/qwen-3.8-27b.
- Highest similarity between two different questions: 0.7871
- Rewordings: median similarity 0.9717, lowest 0.7140
- Threshold in code (groundwork/cache/semantic.py): 0.92

| Threshold | Different-question pairs that would hit (false hits) | Rewordings that hit |
| --- | --- | --- |
| 0.85 | 0 | 0.933 |
| 0.88 | 0 | 0.933 |
| 0.90 | 0 | 0.933 |
| 0.92 | 0 | 0.867 |
| 0.94 | 0 | 0.800 |
| 0.95 | 0 | 0.767 |
| 0.96 | 0 | 0.600 |
| 0.97 | 0 | 0.533 |
| 0.98 | 0 | 0.333 |
