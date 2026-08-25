import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
DATA_PATH = BASE_DIR / "data" / "products.json"
CLIENT_DIR = PROJECT_ROOT / "client"
LOGS_DIR = BASE_DIR / "logs"

load_dotenv(PROJECT_ROOT / ".env")

if not DATA_PATH.exists():
    print("ERROR: /data/products.json not found.")
    print("Run python seed_data.py first")
    sys.exit(1)

from routes import router
from services import initialize_services

LOGS_DIR.mkdir(parents=True, exist_ok=True)

PRODUCT_COUNT = initialize_services()
print(f"Discovery Engine ready — {PRODUCT_COUNT} products loaded")

app = FastAPI(title="Discovery Engine", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

SLOW_REQUEST_MS = float(os.getenv("SLOW_REQUEST_MS", "200"))


@app.middleware("http")
async def slow_request_monitor(request: Request, call_next):
    started = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    if elapsed_ms > SLOW_REQUEST_MS:
        print(
            f"[WARN] {request.method} {request.url.path} took {elapsed_ms:.1f}ms "
            f"(> {SLOW_REQUEST_MS:.0f}ms)"
        )
    return response


app.include_router(router)
app.mount("/ui", StaticFiles(directory=str(CLIENT_DIR), html=True), name="ui")
