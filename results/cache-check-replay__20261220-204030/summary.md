# Semantic cache replay (20 dev questions asked again after R7-fast__20261220-162452)

- Measured by the harness calling http://backend:8000 (Oracle VM A1.Flex 4 OCPU, ARM), same machine as R7.
- Hits: 20/20; identical answer text: 20/20

| | p50 ms | p95 ms |
| --- | --- | --- |
| Cache hit (this check) | 47.55 | 61.11 |
| Same questions in the R7 run | 3460.9500000000003 | 8983.68 |

- p50 latency cut on a hit: 98.6%
