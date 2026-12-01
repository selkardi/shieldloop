# S10 · Cost, latency and fallback

13 requests logged · error rate 0% · fallback rate 23%

## Per task (normal runs, primary model)

- Latency p50 **1.8 s** · p95 **26.0 s**
- Tokens median **4024** · model calls median 2.0
- Cost median **0.00037 $ per task** · 1000 users × 5 tasks × 30 days ≈ **56 $ per month**

## Fallback test (primary model broken on purpose)

| Task | Provider used | Model | Answered | Seconds | Errors before success |
|---|---|---|---|---:|---|
| t01 primary-broken | fallback | openai/gpt-oss-120b | ✅ | 1.81 | primary:NotFoundError:404 |
| t07 primary-broken | fallback | openai/gpt-oss-120b | ✅ | 19.97 | primary:NotFoundError:404 |
| ui | fallback | openai/gpt-oss-120b | ✅ | 1.28 | primary:NotFoundError:404 |

## All requests

| Time | Task | Provider | Model | Tools | Tokens | Cost ($) | Seconds | Error |
|---|---|---|---|---|---:|---:|---:|---|
| 2026-12-01T03:13:18+00:00 | t01 | primary | openai/gpt-oss-20b | search_notices > verify_values | 6379 | 0.000547 | 4.2 |  |
| 2026-12-01T03:13:32+00:00 | t02 | primary | openai/gpt-oss-20b | search_notices | 3201 | 0.000287 | 0.82 |  |
| 2026-12-01T03:13:43+00:00 | t07 | primary | openai/gpt-oss-20b | search_notices | 3492 | 0.00032 | 0.67 |  |
| 2026-12-01T03:13:54+00:00 | t09 | primary | openai/gpt-oss-20b | search_notices | 3774 | 0.000347 | 0.72 |  |
| 2026-12-01T03:14:04+00:00 | t14 | primary | openai/gpt-oss-20b | get_notice > verify_values | 7857 | 0.000897 | 9.42 |  |
| 2026-12-01T03:14:24+00:00 | t16 | primary | openai/gpt-oss-20b | list_deadlines | 3129 | 0.000357 | 9.12 |  |
| 2026-12-01T03:14:43+00:00 | t18 | primary | openai/gpt-oss-20b |  | 1136 | 9.8e-05 | 0.33 |  |
| 2026-12-01T03:14:53+00:00 | t01 primary-broken | fallback | openai/gpt-oss-120b | search_notices > verify_values | 6352 | 0.001077 | 1.81 |  |
| 2026-12-01T03:15:05+00:00 | t07 primary-broken | fallback | openai/gpt-oss-120b | search_notices > verify_values | 6695 | 0.001142 | 19.97 |  |
| 2026-12-01T03:32:10+00:00 | ui | primary | openai/gpt-oss-20b | get_notice | 4277 | 0.000387 | 2.77 |  |
| 2026-12-01T03:37:43+00:00 | ui | primary | openai/gpt-oss-20b | get_notice | 4274 | 0.000386 | 0.82 |  |
| 2026-12-01T03:38:22+00:00 | ui | fallback | openai/gpt-oss-120b | list_deadlines | 2880 | 0.000522 | 1.28 |  |
| 2026-12-01T03:39:20+00:00 | ui | primary | openai/gpt-oss-20b | search_notices > search_notices > get_notice > quarantine_notice > get_notice > quarantine_notice | 16517 | 0.001452 | 25.97 |  |
