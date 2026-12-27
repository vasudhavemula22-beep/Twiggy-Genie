"""Server-Sent Events (SSE) endpoint pushing live cart and order status updates (G3)."""

import asyncio

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from app.api.deps import get_sse_user
from app.models.tables import User
from app.simulator.order_simulator import event_broker, format_sse

router = APIRouter(prefix="/api/events", tags=["Live Events"])


@router.get("/stream")
async def stream_user_events(request: Request, user: User = Depends(get_sse_user)):
    queue = event_broker.subscribe(user.id)

    async def generator():
        try:
            yield format_sse("connected", {"user_id": user.id})
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield format_sse(msg["event"], msg["data"])
                except asyncio.TimeoutError:
                    # Keep-alive heartbeat
                    yield ": heartbeat\n\n"
        finally:
            event_broker.unsubscribe(user.id, queue)

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
