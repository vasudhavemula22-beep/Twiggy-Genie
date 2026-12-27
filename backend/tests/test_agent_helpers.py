"""Unit tests for Genie agent error handling, retry parsing, pricing, and live state context."""

from app.agent.genie_agent import (
    GEMINI_REQUEST_TIMEOUT_MS,
    _build_gemini_client,
    _build_live_state_block,
    _classify_error,
    _extract_retry_delay_seconds,
    _flatten_exceptions,
    _is_quota_or_rate_limit,
    _is_transient_gemini_error,
    estimate_cost_usd,
)
from app.auth.security import authenticate_bearer_token
from app.database import SessionLocal
from app.models.tables import Dish, Restaurant


def test_exception_group_unwrap_and_429_classification():
    inner = RuntimeError("429 RESOURCE_EXHAUSTED: Please retry in 44.9s. {'retryDelay': '44s'}")
    grp = ExceptionGroup("unhandled errors in a TaskGroup", [inner])

    flat = _flatten_exceptions(grp)
    assert len(flat) == 1 and flat[0] is inner
    assert _is_quota_or_rate_limit(grp) is True
    assert _extract_retry_delay_seconds(inner) == 44.9

    code, msg = _classify_error(grp)
    assert code == "GEMINI_QUOTA_EXCEEDED"
    assert "429" in msg and "45s" in msg


def test_model_specific_cost_estimation():
    c_lite = estimate_cost_usd("gemini-3.5-flash-lite", 1_000_000, 1_000_000)
    c_flash = estimate_cost_usd("gemini-2.5-flash", 1_000_000, 1_000_000)
    assert c_lite == 0.50
    assert c_flash == 2.80
    assert c_lite < c_flash


def test_gemini_client_sets_timeout_and_disables_nested_retries():
    import httpx
    client = _build_gemini_client("test-placeholder-not-a-real-key")
    http_opts = client._api_client._http_options
    assert http_opts.timeout == GEMINI_REQUEST_TIMEOUT_MS == 20_000
    assert http_opts.retry_options.attempts == 1
    assert _is_transient_gemini_error(TimeoutError("read timed out")) is True
    assert _is_transient_gemini_error(httpx.ReadTimeout("timed out")) is True


def test_live_state_block_includes_cart_and_confirmation(client):
    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanuts"], "city": "Bengaluru", "budget": 500},
    ).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}

    with SessionLocal() as db:
        dish = db.query(Dish).join(Restaurant).filter(Dish.veg_type == "veg", Restaurant.is_open.is_(True)).all()
        safe = next(d for d in dish if "peanut" not in (d.allergens or []))

    client.post("/api/cart/items", json={"dish_id": safe.id, "quantity": 1}, headers=h)
    prev = client.post("/api/orders/preview", headers=h).json()

    with SessionLocal() as db:
        user = authenticate_bearer_token(db, tok)
        block = _build_live_state_block(user, db)
    assert safe.id in block
    assert "current_qty=1" in block
    assert prev["confirmation_id"] in block
