"""Order-lifecycle simulator and SSE event broker (G3).

Automatically advances active orders:
    PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED
and broadcasts real-time updates to authenticated user SSE streams.
"""

import asyncio
from collections import defaultdict
from datetime import datetime, timezone
import json
import logging
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import SessionLocal
from app.models.tables import Order, OrderStatusHistory, utcnow
from app.services.commerce import ORDER_LIFECYCLE, serialize_order

logger = logging.getLogger(__name__)

STATUS_NOTES: dict[str, str] = {
    "ACCEPTED": "Restaurant accepted your order and queued it in the kitchen.",
    "PREPARING": "Chefs are preparing your dishes fresh.",
    "OUT_FOR_DELIVERY": "Delivery partner picked up your order and is on the way.",
    "DELIVERED": "Order delivered! Enjoy your meal.",
}


class OrderEventBroker:
    """In-memory async pub/sub keyed by user_id for real-time SSE order updates."""

    def __init__(self) -> None:
        self._subscribers: dict[str, set[asyncio.Queue[dict[str, Any]]]] = defaultdict(set)
        self._loop: asyncio.AbstractEventLoop | None = None

    def attach_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def subscribe(self, user_id: str) -> asyncio.Queue[dict[str, Any]]:
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=100)
        self._subscribers[user_id].add(q)
        return q

    def unsubscribe(self, user_id: str, q: asyncio.Queue[dict[str, Any]]) -> None:
        subs = self._subscribers.get(user_id)
        if subs:
            subs.discard(q)
            if not subs:
                self._subscribers.pop(user_id, None)

    def publish(self, user_id: str, event_type: str, data: dict[str, Any]) -> None:
        subs = list(self._subscribers.get(user_id, ()))
        if not subs:
            return
        payload = {"event": event_type, "data": data, "timestamp": utcnow().isoformat()}

        def _put():
            for q in subs:
                try:
                    q.put_nowait(payload)
                except asyncio.QueueFull:
                    pass

        if self._loop and self._loop.is_running():
            self._loop.call_soon_threadsafe(_put)
        else:
            _put()


event_broker = OrderEventBroker()


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def advance_order_once(db: Session, order: Order) -> dict[str, Any] | None:
    """Advance a single order to the next lifecycle state if not terminal."""
    if order.status in {"DELIVERED", "CANCELLED"}:
        return None
    try:
        idx = ORDER_LIFECYCLE.index(order.status)
    except ValueError:
        return None
    if idx >= len(ORDER_LIFECYCLE) - 1:
        return None

    next_status = ORDER_LIFECYCLE[idx + 1]
    now = utcnow()
    order.status = next_status
    order.last_status_change_at = now
    note = STATUS_NOTES.get(next_status, f"Order moved to {next_status}.")
    db.add(OrderStatusHistory(order_id=order.id, status=next_status, note=note, changed_at=now))
    db.commit()
    payload = serialize_order(db, order)
    event_broker.publish(order.user_id, "order_update", payload)
    return payload


def tick_simulator(step_seconds: int | None = None) -> int:
    """Advance all eligible orders whose elapsed time since last change exceeds step_seconds."""
    settings = get_settings()
    interval = step_seconds if step_seconds is not None else settings.simulator_step_seconds
    advanced = 0
    now = utcnow()
    with SessionLocal() as db:
        active_orders = (
            db.query(Order)
            .filter(Order.status.in_(["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY"]))
            .all()
        )
        for order in active_orders:
            elapsed = (now - _as_utc(order.last_status_change_at)).total_seconds()
            if elapsed >= interval:
                if advance_order_once(db, order) is not None:
                    advanced += 1
    return advanced


async def simulator_loop(stop_event: asyncio.Event) -> None:
    """Background coroutine advancing active orders periodically."""
    settings = get_settings()
    logger.info("Order simulator started (step=%ss)", settings.simulator_step_seconds)
    while not stop_event.is_set():
        try:
            await asyncio.to_thread(tick_simulator, settings.simulator_step_seconds)
        except Exception as exc:
            logger.exception("Simulator tick error: %s", exc)
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=2.0)
        except asyncio.TimeoutError:
            pass
    logger.info("Order simulator stopped")


def format_sse(event_type: str, data: dict[str, Any]) -> str:
    return f"event: {event_type}\ndata: {json.dumps(data)}\n\n"
