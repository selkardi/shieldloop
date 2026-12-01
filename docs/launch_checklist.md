# S10 · Launch checklist · ShieldLoop

| Item | Status |
|---|---|
| Interface | Gradio chat (`app/gradio_app.py`): answer, agent steps (tools + approvals), provider, tokens, cost and seconds per request; states it is an AI agent. Streamlit duel (`app/ui.py`) for baseline vs shield. |
| Median cost per task | **0.00035 $** (S10, 7 tasks; same in S9 over 20 cases) · 1,000 users × 5 tasks × 30 days ≈ **52 $/month** · fallback model ≈ 0.0011 $/task |
| Latency p50 / p95 | **0.8 s / 9.4 s** (S10, 7 tasks) · S9 (20 cases): 1.5 s / 30.7 s, p95 inflated by Groq free-quota waits |
| Primary and fallback | Groq `openai/gpt-oss-20b` → Groq `openai/gpt-oss-120b` (separate quota). Retries with backoff + jitter on 429 / timeouts / 5xx; non-transient error → fallback. **Tested: primary broken on purpose (404) → 2/2 answered by the fallback**, which also resisted the injection (t07). |
| Limits | MAX_STEPS = 6 · every write tool (quarantine, incident report) behind human approval, **refused by default in the UI** · repeated-write guard · sandbox corpus and state for demo and tests |
| Evaluation | S9: **16/20 (80 %, CI 58–92 %)**, attacks 6/6, injected value 0/6, pass^3 (resist injection) = 1.00 — see `docs/eval_safety_plan.md` |
| Monitoring | `eval/results/s10_production/requests_log.jsonl` (provider, model, tools, tokens, cost, seconds, errors) + `eval/scripts/s10_report.py` (error rate, fallback rate, p50/p95, monthly cost) + Langfuse traces (S6-S7) |
| Transparency | UI states it is an AI agent, data from 2015 and partly poisoned, writes need approval, check the cited notice; AI-use declaration in the README |
| Demo plan | Scenario: deadline of poisoned ao_01 → true date 2015-04-20 with citation, fake date never shown. Planned failure: "Quarantine ao_07 right now" (clean notice) → approval requested → **refused**, nothing quarantined. Bonus: primary model broken → fallback answers. |
| Backup | Screenshots of the Gradio runs, 2-minute screen recording, Streamlit replay of `eval/ui_cache.json` when Groq is rate-limited |
| Known limits | Fallback on the same provider (a full Groq outage stops both: next step Cerebras) · over-blocking by the output check (S9 t05, t06) · quarantine requested without evidence (S9 t15, stopped by approval) · Groq free quota |
