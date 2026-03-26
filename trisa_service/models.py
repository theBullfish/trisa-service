"""TRISA service request/response models."""

from pydantic import BaseModel


class ScoreChunkRequest(BaseModel):
    now: str    # base64-encoded 128 bytes
    prev: str   # base64-encoded 128 bytes
    prev2: str  # base64-encoded 128 bytes


class ScoreChunkResponse(BaseModel):
    lanes: list[int]      # 32 uint8 scores
    max_score: int = 0
    mean_score: float = 0.0


class ScoreTextRequest(BaseModel):
    text: str


class ScoreTextResponse(BaseModel):
    max_score: int = 0
    mean_score: float = 0.0
    frames_scored: int = 0
    decision: str = "ISNT"  # "IS" or "ISNT"


class TrisaStatus(BaseModel):
    ready: bool = False
    goya_bound: bool = False
    libtrisa_loaded: bool = False
    tpc_kernel_loaded: bool = False
    device_path: str | None = None
    kernel_path: str | None = None
    init_time_ms: float | None = None
    total_scores: int = 0
    uptime_seconds: float = 0.0
