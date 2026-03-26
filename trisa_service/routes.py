"""TRISA service API routes."""

from fastapi import APIRouter, HTTPException, Request
from sse_starlette.sse import EventSourceResponse

import asyncio
import base64
import json

from .models import (
    ScoreChunkRequest, ScoreChunkResponse,
    ScoreTextRequest, ScoreTextResponse,
    TrisaStatus,
)

router = APIRouter()

scorer = None


def _require_ready():
    if scorer is None or not scorer.ready:
        raise HTTPException(503, "TRISA scorer not ready")


@router.get("/health")
async def health() -> TrisaStatus:
    if scorer is None:
        return TrisaStatus()
    return scorer.get_status()


@router.get("/status")
async def status() -> TrisaStatus:
    if scorer is None:
        return TrisaStatus()
    return scorer.get_status()


@router.post("/score/chunk")
async def score_chunk(req: ScoreChunkRequest) -> ScoreChunkResponse:
    _require_ready()
    return await asyncio.to_thread(scorer.score_chunk, req.now, req.prev, req.prev2)


@router.post("/score/text")
async def score_text(req: ScoreTextRequest) -> ScoreTextResponse:
    _require_ready()
    return await asyncio.to_thread(scorer.score_text, req.text)


@router.post("/score/stream")
async def score_stream(request: Request):
    """Score raw bytes — every 128-byte chunk scored via SSE."""
    _require_ready()

    body = await request.body()
    chunk_size = 128

    async def event_generator():
        prev = b"\x00" * chunk_size
        prev2 = b"\x00" * chunk_size

        for i in range(0, len(body), chunk_size):
            chunk = body[i:i + chunk_size]
            if len(chunk) < chunk_size:
                chunk = chunk + b"\x00" * (chunk_size - len(chunk))

            now_b64 = base64.b64encode(chunk).decode()
            prev_b64 = base64.b64encode(prev).decode()
            prev2_b64 = base64.b64encode(prev2).decode()

            result = await asyncio.to_thread(
                scorer.score_chunk, now_b64, prev_b64, prev2_b64
            )

            yield {"event": "score", "data": json.dumps(result.model_dump())}

            prev2 = prev
            prev = chunk

    return EventSourceResponse(event_generator())
