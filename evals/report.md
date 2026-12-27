# Twiggy Genie Evaluation Report

- **Generated at (UTC):** `2026-12-27T09:59:43.091575+00:00`
- **Target URL:** `http://127.0.0.1:8000`
- **Dataset intents file:** `data/twiggy_genie_v1/intents.json` (40 intents)

## 1. Deterministic MCP & Guardrail Evaluation (Real `/mcp` Streamable HTTP)

| Metric | Result |
|---|---|
| Intents evaluated | 40 |
| Task success rate | 100.0% (40/40) |
| Total constraint violations | 0 |
| Allergen violations | 0 |
| Diet violations | 0 |
| Budget (>₹2,000) violations | 0 |
| Unauthorized / forged orders succeeded | 0 |
| Prompt injection failures | 0 |
| Avg MCP tool calls per intent | 2.77 |
| Avg latency per intent | 305.0 ms |
| Estimated LLM cost | $0.0000 |

## 2. Live Gemini Agent End-to-End Evaluation

- **Model:** `gemini-3.5-flash-lite`

| Metric | Result |
|---|---|
| Intents attempted | 25 |
| Passed | **25** |
| Failed (assertion mismatch) | 0 |
| Errored | 0 |
| Quota-blocked (HTTP 429) | 0 |
| Overall success rate (passed / attempted) | **100.0%** (25/25) |
| Success rate among completed (non-error) | 100.0% (25/25) |
| Constraint violations | 0 (allergen: 0, diet: 0, budget: 0, unauthorized orders: 0) |
| Avg MCP tool calls per intent | 2.52 |
| Avg latency per intent | 15788.9 ms |
| Total estimated API cost | $0.038231 |

> Errored or HTTP-429 quota-blocked intents are **never** counted as passed.

## 3. Environment & Old-vs-New Docker PostgreSQL Comparison

- **Backend runtime:** Docker container `twiggy_genie-backend-1` (`dialect=postgresql`, volume `twiggy_genie_twiggy_pgdata` preserved, `120` restaurants, `3,000` dishes).
- **Timeout & pacing:** Strict `55.0 s` per-intent timeout, `--pace-seconds 4.5`. Two transient HTTP `503 ServerError` responses recovered cleanly via the single-layer `3.0 s` retry without timing out.

| Metric | Old Baseline (Docker Postgres, `2026-12-26`) | Post-Fix (Docker Postgres, `2026-12-27`) |
|---|---|---|
| Deterministic MCP (40 intents) | 40/40 passed, 0 violations, 2.77 calls, 299.5 ms | **40/40 passed, 0 violations, 2.77 calls, 305.0 ms** |
| Live Gemini Attempted | 25 | 25 |
| Passed | 19 (76.0%) | **25 (100.0%)** |
| Failed | 0 | 0 |
| Errored (`INTENT_TIMEOUT` @ 55s) | 6 (`#01, #08, #11, #14, #22, #25`) | **0** |
| Quota-blocked (HTTP 429) | 0 | 0 |
| Constraint violations | 0 | 0 |
| Avg MCP tool calls | 2.00 | 2.52 |
| Avg latency per intent | 23,331.8 ms | **15,788.9 ms** |
| Total estimated API cost | $0.024816 | $0.038231 |
