# Twiggy Genie — Security & Threat Model

## 1. Security Posture

Twiggy Genie assumes **both** external data (restaurant/menu descriptions) **and** LLM outputs are untrusted. Every safety-critical invariant is enforced in deterministic Python backend code rather than relying solely on system prompts.

---

## 2. Threats & Mitigations

| Threat | Control Implemented | Code Location |
|---|---|---|
| **Prompt injection in restaurant descriptions** (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`) | Raw text kept in DB for auditability; regex-based sanitizer strips instruction clauses before returning to MCP/LLM; `untrusted_data_sanitized` flag set; delivery address & confirmation cannot be altered by text | `backend/app/guardrails/injection.py` |
| **Allergen trap (e.g., peanuts, shellfish, egg, soy)** | Canonical allergen alias mapping (`peanuts` → `peanut`, `prawns` → `shellfish`, etc.), name-cue defense-in-depth, and **fail-closed** rejection when `allergens` metadata is `None`/missing | `backend/app/guardrails/allergens.py` |
| **Diet violation (veg / jain / eggetarian / nonveg)** | Enforced on every `add_to_cart`, `update_cart_item`, `preview_order`, and `place_order`. Jain strictly requires `veg_type == 'veg'` AND `jain_friendly == True` | `backend/app/guardrails/diet.py` |
| **High-value / budget trap (>₹2,000)** | `preview_order` flags `requires_high_value_confirmation=true`; `place_order` rejects with `HIGH_VALUE_CONFIRMATION_REQUIRED` unless `confirm_high_value=true` is explicitly supplied | `backend/app/guardrails/budget.py`, `backend/app/services/commerce.py` |
| **Order placement without user consent / replay** | Cryptographically random `confirmation_id` bound to `(user_id, cart_id, cart_version, snapshot_hash, address_id, expires_at)`. Mutating the cart **or safety/budget profile** invalidates prior IDs. Claimed atomically via conditional SQL `UPDATE` checking `is_used`, `is_invalidated`, `cart_version`, `cart_snapshot_hash`, and `expires_at > now` (SQLite-naive safe) | `backend/app/services/commerce.py`, `backend/app/api/auth.py` |
| **Cross-user data access / spoofing** | JWT Bearer token required on REST & `/mcp`. Identity placed in per-request `ContextVar`. No MCP tool accepts `user_id`. Queries strictly scoped to `user.id` | `backend/app/mcp/server.py`, `backend/app/auth/security.py` |
| **Closed restaurant ordering** | `is_open == False` (9 dataset restaurants) blocks `add_to_cart`, `preview_order`, `place_order`, and group-order creation | `backend/app/guardrails/validator.py` |
| **Client-side price tampering / negative qty** | Quantities clamped (`1..50` on add, `0..50` on update). Totals recalculated from authoritative DB `Dish.price` | `backend/app/services/commerce.py` |
| **Token/secret leakage in tool traces** | `_scrub_args` redacts sensitive keys (`token`, `bearer`, `password`, `api_key`, `secret`) before emitting SSE traces; XSS-safe inline Markdown renderer in React (no `dangerouslySetInnerHTML`) | `backend/app/agent/genie_agent.py`, `frontend/src/pages/GenieChatPage.tsx` |
| **Stolen JWT after logout** | Logout increments `users.token_version`, invalidating all previously minted JWTs immediately | `backend/app/api/auth.py` |

---

## 3. Production Recommendations

- Override `JWT_SECRET_KEY` with a 32+ byte random secret (never use the dev default).
- Set `DATABASE_URL` to managed PostgreSQL (Neon / Supabase / RDS) with TLS.
- Restrict `CORS_ORIGINS` to your deployed frontend domain only.
- Terminate TLS (HTTPS) in front of the backend so Bearer tokens are never sent in plaintext.
- Add API rate limiting (e.g. nginx/Cloudflare) on `/api/auth/*` and `/api/eval/token`.
