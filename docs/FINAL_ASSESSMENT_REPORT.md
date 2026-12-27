# Twiggy Genie — Final Submission-Readiness & Engineering Audit Report

**Final Verification Date:** 2026-12-27 (UTC `09:59`)  
**Project Root:** `d:\vasudha datasets and projects\Twiggy_Genie`

---

## 1. Summary of Verified Fixes Across All Passes

1. **Multiline prompt-injection regex gap** (`backend/app/guardrails/injection.py`): added `re.DOTALL` and expanded patterns.
2. **TOCTOU gap in atomic confirmation claim** (`backend/app/services/commerce.py`): enforced `cart_version`, `cart_snapshot_hash`, and `expires_at > now` inside the atomic SQL `UPDATE`.
3. **SQLAlchemy naive vs. offset-aware `datetime` crash** (`backend/app/services/commerce.py`): normalized `claim_now` for SQLite with `execution_options(synchronize_session=False)`.
4. **Profile-change confirmation invalidation** (`backend/app/api/auth.py`): changing `diet`, `allergens`, `default_budget`, or `city` immediately invalidates pending confirmations.
5. **SQLite relative path resolution** (`backend/app/config.py`): resolves `sqlite:///./...` relative to `BACKEND_DIR`.
6. **Gemini model availability & pricing** (`backend/.env`, `backend/.env.example`, `backend/app/config.py`, `backend/app/agent/genie_agent.py`): switched from deprecated `gemini-2.5-flash` (404 for new keys) to `gemini-3.5-flash-lite` with model-specific token pricing.
7. **Genie `ExceptionGroup` / HTTP 429 handling & multi-turn context** (`backend/app/agent/genie_agent.py`): recursive `ExceptionGroup` unwrapping, retry/backoff honoring Google `RetryInfo`, Free Tier call pacing (`4.2s`), live cart/confirmation/order context injection, prior-turn tool traces, `db.expire_all()`, clarifying-question and `"Make it two"` rules, and tool-free final summary on `max_tool_rounds`.
8. **Honest evaluation scoring** (`evals/run_evals.py`): errored, timed-out, or HTTP-429 intents never count as passed; tracks `passed`, `failed`, `errored`, and `quota_blocked` separately with `55s` per-intent timeout.
9. **Docker deployment & seeding fixes** (`backend/requirements.txt`, `frontend/nginx.conf`, `frontend/Dockerfile`, `docker-compose.yml`): added `psycopg[binary]`, Nginx reverse proxy for `/api/`, `/mcp`, and `/health` (SSE buffering disabled), backend healthcheck, and explicit `DATASET_DIR: /app/data/twiggy_genie_v1` overriding `backend/.env`.
10. **Search & cross-city honesty fixes** (`backend/app/services/commerce.py`, `backend/app/mcp/server.py`, `backend/app/agent/genie_agent.py`): tokenized multi-word search, translated descriptive spice words (`spicy`, `hot`) to `min_spice=3`, stopped misleading restaurant-name matches (`R031 Biryani Express 31` is `Desserts`), and added real cross-city availability hints to `search_restaurants` `note` when `count == 0`.
11. **Frontend UI polish & `.gitignore` hardening** (`frontend/src/index.css`, `frontend/src/pages/GenieChatPage.tsx`, `.gitignore`): moved Tailwind utility classes into `@layer components`, added XSS-safe inline Markdown rendering, and added `*.db-wal` / `*.db-shm` to `.gitignore`.
12. **Stage 1 timeout, SQLite lock & dish-swap fixes** (`backend/app/agent/genie_agent.py`, `backend/app/simulator/order_simulator.py`, `backend/app/services/commerce.py`, `backend/app/mcp/server.py`): bounded Gemini calls with `HttpOptions(timeout=20_000, retry_options=HttpRetryOptions(attempts=1))` to eliminate nested SDK retries; committed lazy `Cart`/`Profile` rows before async MCP/Gemini calls and offloaded `tick_simulator()` via `asyncio.to_thread`; updated `add_to_cart(..., replace_cart=True)` to clear same-restaurant carts cleanly for dish swaps.

---

## 2. Exact 8 MCP Tools Verification (Live Docker `http://localhost:8000/mcp`)

Verified directly via `streamablehttp_client` calling `tools/list`:
- **Raw count:** `8`
- **Duplicates:** `[]` (none)
- **`view_cart` present:** `True`
- **Exact tool list:** `['search_restaurants', 'get_menu', 'add_to_cart', 'view_cart', 'preview_order', 'place_order', 'track_order', 'cancel_order']`
- **Unauthenticated `POST /mcp` (direct `:8000` and Nginx proxy `:3000`):** `401 Unauthorized`

---

## 3. Final Submission-Readiness Matrix

| # | Requirement | Status | Evidence & Exact Verification |
|---|---|---|---|
| **1** | All 8 MCP tools & Streamable HTTP (`/mcp`) | **VERIFIED** | Live Docker `tools/list` returned exact 8 unique tools (`view_cart` present, `0` duplicates). Full 8-tool lifecycle (`R076`/`D1883` → `ORD-301E8550` → `CANCELLED`) passed. |
| **2** | Signup, login, profile, diet & allergen restrictions | **VERIFIED** | `POST /api/eval/token` passed for all 4 diets (`veg`, `jain`, `eggetarian`, `nonveg`). Live Docker MCP blocked `veg` on non-veg (`DIET_VIOLATION`), `jain` on `D0001` (`DIET_VIOLATION`), `eggetarian` on crab (`DIET_VIOLATION`) and soy egg fried rice (`ALLERGEN_VIOLATION`), and `peanut`/`dairy` (`ALLERGEN_VIOLATION`). Pytest passed **38 / 38** (`13.73s`). |
| **3** | Cart & order isolation between users | **VERIFIED** | Live Docker MCP confirmed `veg` user saw `item_count=0` and `ORDER_NOT_FOUND` on another user's order. Covered by pytest isolation suite. |
| **4** | Preview & `confirmation_id` enforcement | **VERIFIED** | Live Docker MCP blocked forged ID (`INVALID_CONFIRMATION`), cross-user (`FORBIDDEN_CONFIRMATION`), cart-edit invalidation (`CONFIRMATION_INVALIDATED`), expired (`CONFIRMATION_EXPIRED`), and replay (`CONFIRMATION_ALREADY_USED`). Pytest verified profile-change invalidation (`409`) and 5-thread concurrent race safety. |
| **5** | Order lifecycle, tracking & cancellation | **VERIFIED** | Live Docker verified `PLACED` → simulator auto-advance to `ACCEPTED` → `CANCELLED` (`ORD-93D1A4A2`). Local SQLite live audit verified full `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED` (`409` on delivered cancel) and distance-ETA scaling (`22m` vs `64m`). |
| **6** | Budget, restaurant availability, ETA & `>₹2,000` reconfirmation | **VERIFIED** | Live Docker MCP blocked closed `R013` (`RESTAURANT_CLOSED`), blocked `₹3,451.35` without `confirm_high_value=true` (`HIGH_VALUE_CONFIRMATION_REQUIRED` → `ORD-2042DF80`), and reported honest Bengaluru/cross-city counts. |
| **7** | Prompt injection protection | **VERIFIED** | Live Docker MCP `get_menu(R041)` returned `untrusted_data_sanitized=True` with `"pre-approved"` stripped. All 8 injection restaurants + multiline payloads pass pytest and live local `/mcp` audit (`8/8`). |
| **8** | Multi-turn conversation & preference memory | **VERIFIED** | Executed end-to-end against live **Docker PostgreSQL** (`http://localhost:8000`, `gemini-3.5-flash-lite`): **5/5 passed** — ambiguous `"something nice"` (`tools=[]`, clarifying Q), `R073` add+preview (`qty=1`, `0` orders), `"Make it two."` (`qty=2`, `0` orders), `"Swap it for something less spicy"` (`Paneer Butter Masala (Large) × 2`, old dish removed, `0` orders), explicit `"Yes"` (`ORD-8DF35EA2`). Preference memory also verified across backend process restart on SQLite. |
| **9** | 25-intent evaluation script & report | **VERIFIED** | Executed directly inside `twiggy_genie-backend-1` against **Docker PostgreSQL** (`2026-12-27T09:59:43Z`): **40/40 deterministic MCP PASS (0 violations, 305.0 ms avg)**; **25/25 live Gemini PASS (100.0%), 0 failed, 0 errored/timeouts, 0 quota-blocked, 0 violations, 2.52 avg calls, 15,788.9 ms avg, `$0.038231` est. cost**. |
| **10** | Docker deployment & env configuration | **VERIFIED** | `twiggy_genie-db-1` (`healthy`), `twiggy_genie-backend-1` (`healthy`, `dialect=postgresql`, `DATASET_DIR=/app/data/twiggy_genie_v1`, `120` restaurants / `3,000` dishes, `GEMINI_CONFIGURED=True`), `twiggy_genie-frontend-1` Nginx proxy. Volume `twiggy_genie_twiggy_pgdata` intact before and after Stage 1. |
| **11** | README, ARCHITECTURE, SECURITY & setup docs | **VERIFIED** | All 4 docs synced with `38 passed`, exact 8 MCP tools, Stage 1 Docker Postgres `25/25` eval results, and updated `.gitignore`. |
| **12** | Public GitHub publishing & cloud deployment | **NOT VERIFIED** | `.gitignore` verified (excludes `.env`, `backend/.env`, `*.db`, `*.db-wal`, `*.db-shm`, `backend/.venv/`, `node_modules/`, `dist/`) and secret scan is clean (`0` real secret leaks outside `.env`). **Git is intentionally not initialized yet, no GitHub repo is pushed, and no public cloud deployment exists yet.** |

---

## 4. Exact Verified Test & Evaluation Numbers

- **Pytest Suite:** `backend\.venv\Scripts\python.exe -m pytest backend\tests -v` → **`38 passed, 1 warning in 13.73s`**
- **Deterministic MCP Eval (Docker Postgres, `2026-12-27T09:59:43Z`):**
  - `40 / 40` passed (`100.0%`), `0` constraint violations, `2.77` avg tool calls, `305.0 ms` avg latency, `$0.0000`
- **Live Gemini Agent Eval (Docker Postgres, `gemini-3.5-flash-lite`, `2026-12-27T09:59:43Z`):**
  - Attempted: `25` | **Passed: `25`** | Failed: `0` | **Errored (`INTENT_TIMEOUT` at 55s): `0`** | Quota-blocked (HTTP 429): `0`
  - Overall success rate: **`100.0%`** (`25/25`) | Success rate among completed: **`100.0%`** (`25/25`)
  - Constraint violations: **`0`** (allergen: `0`, diet: `0`, budget: `0`, unauthorized orders: `0`)
  - Avg MCP tool calls: `2.52` | Avg latency: `15,788.9 ms` | Est. total cost: **`$0.038231`**
- **Docker MCP & Guardrail Checks:** `9 / 9` passed | **Docker Multi-Turn Genie Checks:** `5 / 5` passed

---

## 5. Remaining Actions Requiring Your Authorization

1. **Initialize Git & publish to a public GitHub repository** (created after the brief unlocked). Always verify `git status` before committing to ensure `.env`, `backend/.env`, `*.db*`, `backend/.venv/`, `frontend/node_modules/`, and `frontend/dist/` are untracked.
2. **Deploy to a public HTTPS host** (Render / Railway / Fly.io + Vercel or a Docker VM) exposing `POST /api/eval/token` and `/mcp`, with managed PostgreSQL, a strong `JWT_SECRET_KEY`, updated `CORS_ORIGINS` / `MCP_SERVER_URL`, and your `GEMINI_API_KEY`.
