"""TRISA Scoring Service — HTTP wrapper around Goya TPC scoring."""

import asyncio
import logging
import os

from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import routes
from .scorer import Scorer

logging.basicConfig(level=logging.INFO, format="%(asctime)s [trisa] %(message)s")
log = logging.getLogger("trisa-service")

PORT = int(os.environ.get("TRISA_PORT", "8450"))

# ---------------------------------------------------------------------------
# Spine registration
# ---------------------------------------------------------------------------
_SPINE_URL = "http://localhost:8500"
_spine_heartbeat_task: asyncio.Task | None = None


async def _register_spine():
    """Announce this service to the Zeos Service Registry."""
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            await client.post(f"{_SPINE_URL}/register", json={
                "service_id": "trisa",
                "kind": "scoring",
                "base_url": f"http://localhost:{PORT}",
                "health_path": "/health",
                "capabilities": ["score_chunk", "score_text", "score_stream"],
            })
            log.info("Registered with spine")
    except Exception:
        log.debug("Spine not available — skipping registration")


async def _heartbeat_spine():
    """Send a heartbeat to spine every 30 seconds."""
    while True:
        await asyncio.sleep(30)
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                await client.post(f"{_SPINE_URL}/heartbeat/trisa")
        except Exception:
            pass


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _spine_heartbeat_task
    scorer = Scorer()
    routes.scorer = scorer
    if scorer.ready:
        log.info("TRISA service ready on port %d — Goya TPC active", PORT)
    else:
        log.warning("TRISA service on port %d — Goya NOT available", PORT)

    # Register with spine
    await _register_spine()
    _spine_heartbeat_task = asyncio.create_task(_heartbeat_spine())

    yield

    # Cancel spine heartbeat
    if _spine_heartbeat_task:
        _spine_heartbeat_task.cancel()
    scorer.close()
    log.info("TRISA service shutting down")


app = FastAPI(title="TRISA Scoring Service", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(routes.router)


def run():
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=PORT)


if __name__ == "__main__":
    run()
