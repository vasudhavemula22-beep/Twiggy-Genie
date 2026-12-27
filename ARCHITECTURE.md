# Twiggy Genie — Architecture Overview

## 1. High-Level System Architecture

```mermaid
flowchart LR
    U[User Browser] -->|HTTPS / SSE| FE[React + TypeScript + Vite]
    EXT[Claude / Cursor / MCP Inspector] -->|Streamable HTTP + Bearer JWT| MCP["/mcp (FastMCP Server)"]
    FE -->|REST + SSE| API[FastAPI Commerce API]
    FE -->|POST SSE Chat| AGENT[Genie Agent - Gemini SDK]
    AGENT -->|Real MCP Client + Bearer JWT| MCP
    API --> SVC[Commerce Service + Guardrails]
    MCP --> SVC
    SVC --> DB[(SQLite / PostgreSQL)]
    SIM[Order Status Simulator] --> DB
    SIM -->|Pub/Sub| SSE[SSE Event Broker]
    SSE --> FE
```

### Design Principle: Single Source of Truth
Every caller — the React UI, external MCP clients (Claude Desktop, Cursor, MCP Inspector), **and** Twiggy's own Genie agent — routes through the **exact same `app.services.commerce` layer** and deterministic guardrails. There are no mock chat tools and no prompt-only security checks.

---

## 2. Core Components

| Module | Responsibility |
|---|---|
| `backend/app/models/tables.py` | 16 normalized SQLAlchemy tables (SQLite locally, PostgreSQL-ready) with foreign keys, unique constraints, and indexes |
| `backend/app/services/importer.py` | Idempotent JSON/CSV importer preserving exact dataset IDs (`R001`–`R120`, `D0001`–`D3000`) and flagging closed restaurants + prompt injections |
| `backend/app/auth/security.py` | `bcrypt` password hashing, signed JWT generation/verification, `token_version` revocation on logout |
| `backend/app/api/eval_auth.py` | Automated test contract `POST /api/eval/token` creating an isolated user + profile + default address per call |
| `backend/app/guardrails/` | Deterministic code checks: allergens (with alias canonicalization & fail-closed `None` check), diet (`veg`/`jain`/`eggetarian`/`nonveg`), budget (`>₹2,000`), and prompt-injection sanitizer |
| `backend/app/services/eta.py` | Haversine distance × 1.30 road factor ÷ configurable urban speed + `prep_minutes` + handling buffer |
| `backend/app/services/commerce.py` | Authoritative cart, server-side pricing/GST calculation, snapshot-hashed `OrderConfirmation`, atomic `place_order`, tracking, and cancellation rules |
| `backend/app/mcp/server.py` | Official Python MCP SDK (`FastMCP`) mounted at `/mcp` (Streamable HTTP, stateless JSON mode, strict Bearer auth middleware) exposing all 8 typed tools |
| `backend/app/agent/mcp_client.py` | Official `streamablehttp_client` + `ClientSession` wrapper connecting Genie to `/mcp` with the user's Bearer JWT |
| `backend/app/agent/genie_agent.py` | Google Gemini (`google-genai`, `gemini-3.5-flash-lite`) streaming function-calling loop with explicit `20s` HTTP timeout and `attempts=1` (eliminating nested SDK retries), `ExceptionGroup` unwrapping, single-layer HTTP 429/5xx retry/backoff honoring `RetryInfo`, Free Tier call pacing, eager `db.commit()` before async calls to prevent SQLite write-lock self-deadlocks, live cart/confirmation/order context injection, scrubbed tool traces, Hinglish support, preference memory, and time-of-day hints |
| `frontend/nginx.conf` | Nginx reverse proxy forwarding `/api/`, `/mcp`, and `/health` to the backend container with SSE buffering disabled |
| `backend/app/simulator/order_simulator.py` | Background coroutine offloading `tick_simulator()` to a worker thread (`asyncio.to_thread`) advancing `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED` and publishing SSE updates |

---

## 3. Confirmation ID Lifecycle (`preview_order` → `place_order`)

```mermaid
sequenceDiagram
    participant C as Client / Agent
    participant M as MCP Server (/mcp)
    participant S as Commerce Service
    participant DB as Database

    C->>M: preview_order()
    M->>S: validate restaurant, diet, allergens, address, budget
    S->>DB: invalidate old confirmations; store OrderConfirmation(hash, cart_version, expires_at)
    S-->>C: confirmation_id, total, eta, requires_high_value_confirmation
    Note over C: Wait for explicit user "yes" (and second confirm if > ₹2,000)
    C->>M: place_order(confirmation_id, confirm_high_value)
    M->>S: check user ownership, expiry, unused, cart_version, snapshot hash, >₹2,000 flag
    S->>DB: atomic UPDATE ... SET is_used=true WHERE is_used=false AND is_invalidated=false AND cart_version=v AND cart_snapshot_hash=h AND expires_at>now
    S->>DB: create Order, OrderItems, OrderStatusHistory; clear Cart; update preferences
    S-->>C: Order (PLACED)
```

---

## 4. Data Flow & Delivery ETA Formula

- `distance_km = max(0.5, haversine_km(user_lat, user_lng, rest_lat, rest_lng) * 1.30)`
- `travel_minutes = ceil((distance_km / AVG_CITY_SPEED_KMPH) * 60)` (default 22 km/h)
- `ETA_minutes = prep_minutes + travel_minutes + BASE_HANDLING_MINUTES` (default 4 min)
- Pricing is always recomputed server-side from database `Dish.price`:
  - Free delivery at subtotal ≥ ₹499, otherwise `₹25 + ₹7/km`.
  - Packaging fee: ₹15. GST: 5% on subtotal + packaging.

---

## 5. Authentication & Per-User Isolation

- Every REST endpoint (except public catalogue browse & auth/eval endpoints) and every `/mcp` call requires `Authorization: Bearer <jwt>`.
- The MCP Bearer middleware validates the JWT signature, expiration, and `token_version`, storing `user_id` inside a per-request `contextvars.ContextVar`.
- No MCP tool accepts a `user_id` parameter. All SQL queries filter by the authenticated `user.id`.
