"""Twiggy Genie FastAPI entrypoint combining REST Commerce API, Genie Agent, SSE, and Streamable HTTP MCP (/mcp)."""

import asyncio
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import agent, auth, commerce, eval_auth, events, group_orders
from app.config import get_settings
from app.database import SessionLocal, init_db
from app.mcp.server import build_mcp_asgi_app, mcp
from app.models.tables import Dish, Restaurant
from app.services.importer import import_dataset
from app.simulator.order_simulator import event_broker, simulator_loop

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    init_db()

    # Seed dataset automatically on startup if DB is empty
    with SessionLocal() as db:
        try:
            report = import_dataset(db)
            logger.info(
                "Dataset ready: %s restaurants (%s closed, %s flagged injections), %s dishes (skipped_existing=%s, invalid=%s)",
                report.restaurants_imported,
                report.closed_restaurants,
                report.injections_flagged,
                report.dishes_imported,
                report.skipped_existing,
                len(report.invalid_rows),
            )
        except FileNotFoundError as exc:
            logger.warning("Dataset seed skipped: %s", exc)

    event_broker.attach_loop(asyncio.get_running_loop())
    stop_event = asyncio.Event()
    sim_task: asyncio.Task | None = None
    if settings.simulator_enabled:
        sim_task = asyncio.create_task(simulator_loop(stop_event))

    async with mcp.session_manager.run():
        yield

    stop_event.set()
    if sim_task:
        try:
            await asyncio.wait_for(sim_task, timeout=5.0)
        except asyncio.TimeoutError:
            sim_task.cancel()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Twiggy Genie API & MCP Server",
        description=(
            "Full-stack AI food ordering platform with Commerce REST API, "
            "authenticated Streamable HTTP MCP server at /mcp, hard safety guardrails, "
            "and Gemini-powered Genie agent."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Mcp-Session-Id"],
    )

    @app.get("/health", tags=["System"])
    def health():
        with SessionLocal() as db:
            r_count = db.query(Restaurant).count()
            d_count = db.query(Dish).count()
        return {
            "status": "ok",
            "service": settings.app_name,
            "restaurants": r_count,
            "dishes": d_count,
            "gemini_configured": settings.has_gemini_key,
            "mcp_endpoint": "/mcp",
        }

    # REST API routers
    app.include_router(eval_auth.router)
    app.include_router(auth.router)
    app.include_router(commerce.router)
    app.include_router(agent.router)
    app.include_router(events.router)
    app.include_router(group_orders.router)

    # Mount the official Streamable HTTP MCP server at /mcp (exact path, no redirect)
    mcp_asgi_app = build_mcp_asgi_app()
    app.mount("/", mcp_asgi_app)

    return app


app = create_app()
