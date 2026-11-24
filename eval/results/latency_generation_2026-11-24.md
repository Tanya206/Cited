# Latency and tokens per request (2026-11-24)

**Caveat.** Measured on a sequential load of 76 requests (one at a time, local single-process server) on AMD Ryzen 7 7735U (8 cores, 16 threads), 16 GB RAM (15.2 GB usable), integrated Radeon graphics, no CUDA GPU; Windows 11; generator calls go over the internet to Groq. Server-side stage timings exclude rate-limit waits and retries, which are reported separately. Generate latency includes network time to the provider and its queue. p99 is not reported below n=1000. This is not a concurrency or throughput test.

Generator: openai/gpt-oss-20b; prompt: answer_v1.

Excluded (collected before timing existed): G09, G27, G33, G60, G106.

## Server-side stage latency (ms, nearest-rank percentiles)

| Stage | n | mean | p50 | p95 | max |
|---|---|---|---|---|---|
| validate_ms | 76 | 0.0 | 0.0 | 0.0 | 0.1 |
| retrieve_ms | 76 | 61.2 | 53.0 | 80.4 | 316.2 |
| rerank_ms | 76 | 1380.6 | 1368.6 | 1566.8 | 1771.9 |
| generate_ms | 76 | 1110.5 | 1073.2 | 1636.5 | 2810.8 |
| total_ms | 76 | 2560.7 | 2515.2 | 3272.3 | 4047.2 |

## Generator tokens per request (provider-reported)

| Field | mean | p50 | p95 | max |
|---|---|---|---|---|
| prompt_tokens | 2156.6 | 2175.0 | 2600.0 | 4342.0 |
| completion_tokens | 420.5 | 386.0 | 781.0 | 1502.0 |
| reasoning_tokens | 321.2 | 282.0 | 668.0 | 1159.0 |
| total_tokens | 2577.1 | 2503.0 | 3151.0 | 5844.0 |
| provider_calls | 1.0 | 1.0 | 1.0 | 2.0 |

## Client-side waits and retries (not in the latencies above)

- Rate-limit waits: 85 (1544.0 s in total)
- Error retries: 0 (0.0 s of backoff)
- Time spent on failed attempts: 168.3 s
