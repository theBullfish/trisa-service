"""TRISA scorer — wraps TrisaGoya from trisa-first."""

import base64
import logging
import os
import sys
import time

from .models import ScoreChunkResponse, ScoreTextResponse, TrisaStatus

log = logging.getLogger("trisa-service")

ISNT_THRESHOLD = 78.5

TRISA_DIR = os.environ.get("TRISA_DIR", "/home/z13/trisa-first")
DEFAULT_DEVICE = "/dev/accel/accel1"
DEFAULT_KERNEL = os.path.join(TRISA_DIR, "trisa_core.o")


class Scorer:
    def __init__(self):
        self.ready = False
        self.goya_bound = False
        self.libtrisa_loaded = False
        self.tpc_kernel_loaded = False
        self.device_path = os.environ.get("TRISA_DEVICE", DEFAULT_DEVICE)
        self.kernel_path = os.environ.get("TRISA_KERNEL", DEFAULT_KERNEL)
        self.init_time_ms: float | None = None
        self.total_scores = 0
        self._start_time = time.time()
        self._goya = None

        self._init_goya()

    def _init_goya(self):
        try:
            if TRISA_DIR not in sys.path:
                sys.path.insert(0, TRISA_DIR)

            from trisa_goya import TrisaGoya

            self.libtrisa_loaded = True

            t0 = time.time()
            self._goya = TrisaGoya(
                dev_path=self.device_path,
                kernel_path=self.kernel_path,
            )
            self.init_time_ms = (time.time() - t0) * 1000

            self.goya_bound = True
            self.tpc_kernel_loaded = True
            self.ready = True
            log.info(
                "TRISA scorer ready — device=%s init=%.1fms",
                self.device_path, self.init_time_ms,
            )
        except ImportError as e:
            log.warning("Could not import TrisaGoya: %s", e)
        except RuntimeError as e:
            log.warning("Goya init failed: %s", e)
            self.libtrisa_loaded = True
        except Exception as e:
            log.warning("TRISA init error: %s", e)

    def score_chunk(self, now_b64: str, prev_b64: str, prev2_b64: str) -> ScoreChunkResponse:
        now = base64.b64decode(now_b64)
        prev = base64.b64decode(prev_b64)
        prev2 = base64.b64decode(prev2_b64)

        lanes = self._goya.score_chunk(now, prev, prev2)
        self.total_scores += 1

        max_s = max(lanes)
        mean_s = sum(lanes) / len(lanes) if lanes else 0.0

        return ScoreChunkResponse(lanes=lanes, max_score=max_s, mean_score=mean_s)

    def score_text(self, text: str) -> ScoreTextResponse:
        max_score, mean_score, frames = self._goya.score_text(text)
        self.total_scores += frames

        decision = "IS" if mean_score >= ISNT_THRESHOLD else "ISNT"

        return ScoreTextResponse(
            max_score=max_score,
            mean_score=mean_score,
            frames_scored=frames,
            decision=decision,
        )

    def get_status(self) -> TrisaStatus:
        return TrisaStatus(
            ready=self.ready,
            goya_bound=self.goya_bound,
            libtrisa_loaded=self.libtrisa_loaded,
            tpc_kernel_loaded=self.tpc_kernel_loaded,
            device_path=self.device_path,
            kernel_path=self.kernel_path,
            init_time_ms=self.init_time_ms,
            total_scores=self.total_scores,
            uptime_seconds=time.time() - self._start_time,
        )

    def close(self):
        if self._goya:
            self._goya.close()
            self._goya = None
            self.ready = False
            log.info("TRISA scorer closed")
