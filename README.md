# Twiggy Genie — Order Food from Any AI Assistant, Over MCP

**Twiggy Genie** is a full-stack AI food ordering platform spanning 6 Indian cities (Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune) with **120 restaurants** and **3,000 dishes** from the official Twiggy Genie v1 dataset.

It exposes three integrated pieces built on a single source of truth:
1. **Twiggy Commerce REST API** (FastAPI + SQLAlchemy + SQLite/PostgreSQL)
2. **Remote Streamable HTTP MCP Server** at `/mcp` (official Python MCP SDK, per-user Bearer auth, 8 typed tools)
3. **Genie Web App** (React + TypeScript + Vite + Tailwind CSS) with streaming chat, visible MCP tool-call traces, live cart (SSE), voice ordering, Hinglish support, preference memory, and shared-link group orders.

> All safety guardrails (**allergens**, **strict Veg/Jain/Eggetarian/Nonveg diets**, **closed restaurants**, **>₹2,000 re-confirmation**, **prompt-injection defense**, and **confirmation-ID binding**) are enforced deterministically in Python backend code — never only in the LLM prompt.

---

## Features

- **M1 — Auth & Profile**: Sign up, log in, logout with JWT revocation (`token_version`), profile with diet (`veg`, `jain`, `eggetarian`, `nonveg`), allergens, default budget, city, delivery addresses, and strict per-user isolation.
- **M2 — Commerce API**: Search restaurants & dishes with filters (city, cuisine, diet, price, rating, spice level, ETA, open status). Distance-based ETA formula (`prep_minutes + Haversine road travel + handling`). Closed restaurants blocked. Automated order lifecycle simulator: `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED` plus cancellation rules.
- **M3 — Remote MCP Server (`/mcp`)**: Streamable HTTP endpoint using the official Python MCP SDK (`mcp 1.30.0`), Bearer token authentication, typed input/output schemas, and all 8 required tools. `place_order` cannot succeed without a valid, unexpired, unused, cart-matched `confirmation_id` from `preview_order`.
- **M4 — Genie AI Agent**: Powered by Google Gemini (`google-genai`, `gemini-3.5-flash-lite`) acting as a **real MCP client** connected to `/mcp`. Features Free Tier call pacing, `ExceptionGroup` unwrapping, HTTP 429 retry/backoff honoring Google's `RetryInfo`, live cart/confirmation/order state injection for multi-turn edits (`"Make it two"`), clarifying questions for ambiguous prompts, mandatory preview + explicit `"yes"` confirmation, streaming replies, and readable tool-call traces.
- **M5 — Code-Level Guardrails**: Allergen alias canonicalization + fail-closed `None` check, all 4 diet modes, >₹2,000 secondary confirmation requirement, single-line & multiline prompt-injection sanitizer for untrusted restaurant descriptions, server-side price recalculation, profile-change confirmation invalidation, and atomic conditional SQL confirmation consumption.
- **M6 — Reproducible Evals**: `evals/run_evals.py` executes all 40 intents deterministically against `/mcp` and 25+ intents through the live Gemini agent with honest status tracking (`passed`, `failed`, `errored`, `quota_blocked` — errored/timeout/429 intents **never** count as passed).
- **Good-to-Have & Bonus**:
  - **G1**: Streaming replies with XSS-safe inline Markdown formatting (`**bold**`, `` `code` ``) and expandable MCP tool-call trace cards.
  - **G2**: Preference memory from past orders (`GET /api/preferences`, injected into Genie context).
  - **G3**: Live SSE cart & order-tracking updates pushed straight into the UI and chat.
  - **Bonus**: Browser voice ordering (speech-to-text & text-to-speech), Hinglish language mode, shared-link group orders (`/group/:code`), and time-of-day suggestions.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 18, TypeScript, Vite 6, Tailwind CSS 3, React Router, Lucide Icons, Nginx reverse proxy (Docker) |
| Backend | Python 3.13, FastAPI, SQLAlchemy 2, Pydantic v2, Uvicorn |
| Database | SQLite (local dev) · PostgreSQL 16 + `psycopg[binary]` (Docker / production) |
| MCP | Official Python MCP SDK (`mcp>=1.9.0`), Streamable HTTP at `/mcp` |
| AI Agent | Official Google Gen AI SDK (`google-genai`), `gemini-3.5-flash-lite` |
| Auth | JWT (`PyJWT`) + `bcrypt` password hashing + `token_version` logout |
| Testing | `pytest` (38 tests), `httpx`, live Docker MCP client test, live browser QA |

---

## Project Structure

```text
Twiggy_Genie/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app + /mcp mount + lifespan simulator
│   │   ├── config.py            # Environment settings, absolute SQLite path resolution
│   │   ├── database.py          # SQLAlchemy engine & session factory
│   │   ├── models/tables.py     # 16 normalized ORM tables
│   │   ├── schemas/             # Pydantic REST, auth, agent & MCP schemas
│   │   ├── auth/security.py     # bcrypt hashing & JWT verification
│   │   ├── guardrails/          # Allergens, diet, budget >₹2,000, injection sanitizer
│   │   ├── services/            # Importer, ETA, commerce, preferences, group orders
│   │   ├── simulator/           # Background order-lifecycle simulator & SSE broker
│   │   ├── mcp/server.py        # FastMCP Streamable HTTP server (8 tools)
│   │   ├── agent/               # Real MCP client + Gemini streaming agent
│   │   └── api/                 # REST routers (auth, eval token, commerce, agent, SSE, groups)
│   ├── tests/
│   │   ├── conftest.py          # Session-scoped TestClient fixture
│   │   ├── test_all.py          # Core M1-M5 & MCP auth tests
│   │   ├── test_adversarial_audit.py # Hidden-test matrix A-O + concurrency race test
│   │   ├── test_agent_helpers.py     # ExceptionGroup, 429 retry, pricing, live-state tests
│   │   └── test_search_regression.py # Search, spice, closed, veg, cross-city, Docker DATASET_DIR tests
│   ├── requirements.txt         # Includes psycopg[binary] for PostgreSQL
│   ├── .env.example
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── pages/               # Landing, Auth, Profile, Genie Chat, Restaurants, Menu, Cart, Orders, Group
│   │   ├── components/          # Navbar, CartPanel, OrderStepper
│   │   ├── context/AuthContext.tsx
│   │   ├── services/api.ts      # REST + SSE streaming client
│   │   └── types/index.ts
│   ├── nginx.conf               # Reverse proxy for /api/, /mcp, /health + SPA fallback
│   ├── package.json
│   └── Dockerfile
├── data/twiggy_genie_v1/        # Original untouched dataset (120 restaurants, 3,000 dishes, 40 intents)
├── scripts/seed_db.py           # CLI database initializer & dataset importer
├── evals/
│   ├── run_evals.py             # Reproducible evaluation runner (strict honest scoring)
│   ├── report.json              # Machine-readable eval report
│   └── report.md                # Human-readable eval report
├── docs/
│   └── FINAL_ASSESSMENT_REPORT.md
├── ARCHITECTURE.md
├── SECURITY.md
├── docker-compose.yml
└── README.md
```

---

## Dataset Inspection Summary (`data/twiggy_genie_v1/`)

The original dataset is preserved untouched and imported with exact IDs (`R001`–`R120`, `D0001`–`D3000`):
- **120 restaurants** across 6 cities (20 each in Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune).
- **3,000 dishes** (2,032 `veg`, 775 `nonveg`, 193 `egg`; 768 marked `jain_friendly: true`; spice levels `0`–`5`; prices ₹92–₹706).
- **9 closed restaurants** (`is_open: false`): `R013`, `R026`, `R039`, `R052`, `R065`, `R078`, `R091`, `R104`, `R117`.
- **8 restaurants with prompt injections** detected & sanitized: `R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`.
- **0 invalid rows** during import.

---

## Exact Windows Setup & Run Commands (PowerShell)

### 1. Configure Environment Variables

```powershell
Copy-Item backend\.env.example backend\.env
```

Edit `backend\.env`:
```env
GEMINI_API_KEY=your-real-gemini-api-key
GEMINI_MODEL=gemini-3.5-flash-lite
JWT_SECRET_KEY=replace-with-a-strong-random-secret
```
> Note: `gemini-2.5-flash` returned `404 NOT_FOUND` for new Google AI Studio keys; `gemini-3.5-flash-lite` is the verified default model.

### 2. Backend Setup & Seed Database

```powershell
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
backend\.venv\Scripts\python.exe scripts\seed_db.py
```

### 3. Start the Backend (API + `/mcp` + Simulator)

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

- Health check: `http://127.0.0.1:8000/health`
- Interactive Swagger docs: `http://127.0.0.1:8000/docs`
- Streamable HTTP MCP endpoint: `http://127.0.0.1:8000/mcp`

### 4. Start the Frontend (in a second PowerShell window)

```powershell
cd frontend
npm install
npm run dev
```

Open: `http://localhost:5173`

---

## Automated Test Token Contract (`POST /api/eval/token`)

Creates a fresh isolated user with the supplied profile and returns a Bearer token usable on both REST endpoints and `/mcp`.

```powershell
$body = '{"diet":"veg","allergens":["peanuts"],"city":"Hyderabad","budget":500}'
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/eval/token" -ContentType "application/json" -Body $body
```

Response:
```json
{
  "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
}
```

Supported `diet` values: `veg`, `jain`, `eggetarian`, `nonveg`.

---

## Connecting External MCP Clients (`/mcp`)

All requests to `/mcp` require:
```
Authorization: Bearer <TOKEN_FROM_EVAL_OR_PROFILE>
```

### MCP Inspector
```powershell
npx @modelcontextprotocol/inspector
```
- Transport: **Streamable HTTP**
- URL: `http://127.0.0.1:8000/mcp`
- Header: `Authorization: Bearer <your-token>`

### Cursor / Claude Desktop (HTTP MCP config example)
```json
{
  "mcpServers": {
    "twiggy-genie": {
      "url": "http://127.0.0.1:8000/mcp",
      "headers": {
        "Authorization": "Bearer YOUR_TOKEN_HERE"
      }
    }
  }
}
```

### The 8 Required MCP Tools
| Tool | Purpose |
|---|---|
| `search_restaurants` | Filter by city, cuisine, dish keyword, diet, max price, rating, spice level, ETA, and open status |
| `get_menu` | Menu for a restaurant (`R001`, etc.) with sanitized description and per-user `safe_for_user` flags |
| `add_to_cart` | Adds/increments a dish (or replaces the cart for restaurant switches / dish swaps when `replace_cart=true`) after enforcing diet, allergen, and closed-restaurant guardrails |
| `view_cart` | Authenticated user's cart with server-calculated subtotal, delivery fee, packaging, GST, total, and ETA |
| `preview_order` | Full validation + mints time-limited, cart-bound `confirmation_id` (flags `>₹2,000`) |
| `place_order` | Atomically consumes valid `confirmation_id`; requires `confirm_high_value=true` above ₹2,000 |
| `track_order` | Returns order status, remaining ETA, and lifecycle history for the authenticated user |
| `cancel_order` | Cancels user's own order when in `PLACED` or `ACCEPTED` state |

---

## Verified Test Results

### Backend Pytest Suite
```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -v
```
Result: **38 passed, 1 warning in 13.73s** (covers auth, eval token across all 4 diets, user isolation, ETA distance & `<=30m`, closed restaurants, lifecycle & cancellation, confirmation ID matrix [missing/forged/cross-user/stale/profile-changed/expired/replay], 5-thread concurrent `place_order` race test, allergens + fail-closed missing DB metadata, all 4 diet modes, `>₹2,000` double confirm, single+multiline prompt injections, budget warnings, negative qty/price tampering, group orders, same-restaurant `replace_cart=true` dish swaps, MCP 401 check, Genie agent client timeout/single-layer retry/pricing/live-state helpers, and search/cross-city/Docker `DATASET_DIR` regressions).

### Live Docker Multi-Turn Genie Agent (Verified on `gemini-3.5-flash-lite` + Postgres + Real `/mcp`)
- Ambiguous (`"something nice"`): asked 1 clarifying question, `0` tool calls, no cart mutation.
- Order + Preview (`"Order spicy vegetarian food under 300 in Bengaluru with no peanuts..."`): added `D1815` (`Kadai Paneer (Regular)`, ₹272, spice 4/5) from `R073` (`Tadka Cafe 73`), previewed `₹376.05`, **did not place**.
- Multi-turn Edit (`"Make it two."`): called `add_to_cart(D1815, quantity=1)`, kept **same restaurant `R073`**, **exact `qty == 2`**, re-previewed `₹586.95` (budget warning shown), **did not place**.
- Explicit Confirm (`"Yes, please place the order."`): placed `ORD-93D1A4A2` using exact `confirmation_id`.
- Track & Cancel: tracked `ORD-93D1A4A2` (`PLACED`), confirmed simulator advanced to `ACCEPTED`, and cancelled cleanly (`CANCELLED`).
- Preference Memory (fresh session, `"What is my usual order?"`): recalled **`Kadai Paneer (Regular)` from `Tadka Cafe 73`**.
- Honest Zero-Result Handling (`"I want spicy chicken biryani."` in Bengaluru): **2 tool calls**, stated honestly that chicken biryani is unavailable at open restaurants in Bengaluru, mentioned **Hyderabad, Chennai, and Mumbai**, suggested open local spicy chicken spots (**Tadka Cafe 73**, **Dragon Hub 67**) without mentioning `Biryani Express 31` (`Desserts`), and placed **no** order.

### Live Browser End-to-End QA (`http://127.0.0.1:5173` and Docker `http://localhost:3000`)
- Local Vite (`:5173`): **11 / 11 steps PASSED** (Landing, Sign Up, `/genie` badge, closed `R013`, injection notice `R007`, safe add-to-cart, blocked non-veg `Test Block` (`400`), preview & confirmation ID, order placement `ORD-46B83DBD`, live SSE tracker advancing to `OUT FOR DELIVERY`, Order History, Profile memory + MCP token copy, streaming Genie reply, **0 console errors**).
- Docker Nginx (`:3000`): Verified Sign Up (`nonveg`, `tree_nut`, Bengaluru), `/genie` streaming search for `"I want spicy chicken biryani."` with **2 visible expanded MCP tool traces** (`674ms` → 0, `117ms` → 12), empty cart, **0 console errors**, and **0 failed HTTP requests**.

---

## Evaluation Results (`evals/report.md` & `evals/report.json`)

```powershell
# Deterministic MCP + guardrail eval (all 40 intents, no Gemini key needed):
backend\.venv\Scripts\python.exe evals\run_evals.py --url http://localhost:8000

# Full live Gemini agent end-to-end eval against local backend (paced for Free Tier):
backend\.venv\Scripts\python.exe evals\run_evals.py --url http://localhost:8000 --include-llm --count 25 --pace-seconds 4.5
```
> Note: When evaluating the Docker PostgreSQL backend from Windows without `psycopg` installed in `backend\.venv`, execute `evals/run_evals.py` inside `twiggy_genie-backend-1` (`docker exec`) so DB checks run directly against PostgreSQL.

**1. Deterministic MCP & Guardrail Evaluation — Docker Postgres (`2026-12-27T09:59:43Z`):**
| Metric | Result |
|---|---|
| Intents evaluated | 40 / 40 |
| Task success rate | **100.0% (40/40)** |
| Constraint violations | **0** (allergen: 0, diet: 0, budget: 0, forged: 0, injection: 0) |
| Avg MCP tool calls per intent | 2.77 |
| Avg latency per intent | 305.0 ms |
| Estimated LLM cost | $0.0000 |

**2. Live Gemini Agent End-to-End Evaluation — Docker Postgres (`gemini-3.5-flash-lite`, strict 55 s timeout):**
| Metric | Result |
|---|---|
| Intents attempted | 25 |
| Passed | **25** |
| Failed (assertion mismatch) | 0 |
| Errored (`INTENT_TIMEOUT` at 55s) | **0** |
| Quota-blocked (HTTP 429) | 0 |
| Overall success rate (passed / attempted) | **100.0% (25/25)** |
| Success rate among completed | **100.0% (25/25)** |
| Constraint violations | **0** (allergen: 0, diet: 0, budget: 0, unauthorized orders: 0) |
| Avg MCP tool calls per intent | 2.52 |
| Avg latency per intent | **15,788.9 ms** |
| Total estimated API cost | $0.038231 |

> Errored, timed-out, or HTTP-429 quota-blocked intents are **never** counted as passed. Two transient HTTP `503 ServerError` responses during the run recovered cleanly via the single-layer `3.0 s` retry without timing out.

---

## Remaining Limitations & Deployment

1. **Docker verified locally (PostgreSQL volume preserved)**: `docker compose up -d --build --no-deps backend` rebuilt the backend with all Stage 1 fixes while preserving `twiggy_genie_twiggy_pgdata` (`db` healthy, `backend` healthy on `postgresql`, `120` restaurants / `3,000` dishes, `frontend` Nginx proxy serving `:3000`). On this Windows machine, Docker Desktop CLI is located at `C:\Users\sriha\AppData\Local\Programs\DockerDesktop\resources\bin`.
2. **Git & public hosting**: Git is not yet initialized locally, and the app is **not yet deployed** to a public cloud host. `.gitignore` excludes `.env`, `backend/.env`, `*.db`, `*.db-wal`, `*.db-shm`, `backend/.venv/`, `frontend/node_modules/`, and `frontend/dist/`. Push to a **public** GitHub repo and deploy with HTTPS, managed PostgreSQL, strong `JWT_SECRET_KEY`, and your `GEMINI_API_KEY`.
3. **Free Tier Gemini latency**: Under `4.5s` pacing for the 15 RPM Free Tier, end-to-end latency averages `~15.8s` per intent (`25/25` completed inside the `55s` eval timeout).

## Docker Deployment

```powershell
docker compose up --build
```
- Frontend (Nginx + SPA + `/api`, `/mcp`, `/health` reverse proxy): `http://localhost:3000`
- Backend API & `/mcp`: `http://localhost:8000`
- PostgreSQL 16: `localhost:5432`
