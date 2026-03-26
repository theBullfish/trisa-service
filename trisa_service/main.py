"""TRISA Scoring Service — HTTP wrapper around Goya TPC scoring."""

import logging
import os

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import routes
from .scorer import Scorer

logging.basicConfig(level=logging.INFO, format="%(asctime)s [trisa] %(message)s")
log = logging.getLogger("trisa-service")

PORT = int(os.environ.get("TRISA_PORT", "8450"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    scorer = Scorer()
    routes.scorer = scorer
    if scorer.ready:
        log.info("TRISA service ready on port %d — Goya TPC active", PORT)
    else:
        log.warning("TRISA service on port %d — Goya NOT available", PORT)
    yield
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
