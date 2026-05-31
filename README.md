# TRISA Scoring Service

FastAPI service exposing TRISA IS/ISN'T scoring over HTTP via Goya TPC hardware.

## Endpoints

| Method | Path            | Description                              |
|--------|-----------------|------------------------------------------|
| GET    | `/health`       | Scorer status and readiness              |
| GET    | `/status`       | Alias for `/health`                      |
| POST   | `/score/chunk`  | Score a single 128-byte chunk (base64)   |
| POST   | `/score/text`   | Score text with IS/ISNT decision         |
| POST   | `/score/stream` | Stream-score raw bytes via SSE           |

## Setup

```bash
cd /home/z13/trisa-service
python3 -m venv .venv
.venv/bin/pip install -e .
```

## Run

```bash
.venv/bin/uvicorn trisa_service.main:app --host 0.0.0.0 --port 8450
```

Or via systemd:

```bash
sudo cp trisa-service.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now trisa-service
```

## Environment

| Variable       | Default                               | Description          |
|----------------|---------------------------------------|----------------------|
| `TRISA_DEVICE` | `/dev/accel/accel1`                   | Goya accel device    |
| `TRISA_KERNEL` | `/home/z13/trisa-first/trisa_core.o`  | TPC kernel binary    |
| `TRISA_PORT`   | `8450`                                | HTTP listen port     |

## Codex Labs LLC -- March 2026
