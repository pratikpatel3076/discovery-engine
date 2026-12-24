import json
import os
import time

import aiofiles
from fastapi import APIRouter, HTTPException

from models import (
    ClickEvent,
    ConsentRequest,
    Product,
    RecommendationRequest,
    RecommendationResponse,
    UserSession,
)
from services import (
    AUDIT_LOG_PATH,
    get_product_store,
    get_recommendation_engine,
    get_session_store,
    model_is_loaded,
)

router = APIRouter()

LATENCY_WARNING_MS = float(os.getenv("LATENCY_WARNING_MS", "80"))


@router.post("/recommend", response_model=RecommendationResponse)
async def recommend(request: RecommendationRequest):
    started = time.perf_counter()
    session_store = get_session_store()
    session = session_store.get_or_create(request.session_id)
    if request.user_id and session.consent_granted:
        session.user_id = request.user_id
        session_store.update(session)
    try:
        response = await get_recommendation_engine().recommend(request, session)
    except KeyError:
        raise HTTPException(status_code=404, detail="Product not found")
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    response.latency_ms = round(elapsed_ms, 3)
    session.intent_vector = response.intent_detected
    session_store.update(session)
    if elapsed_ms > LATENCY_WARNING_MS:
        if "latency_warning" not in response.reason_codes:
            response.reason_codes.append("latency_warning")
        print(
            f"[WARN] /recommend took {elapsed_ms:.1f}ms "
            f"(> {LATENCY_WARNING_MS:.0f}ms target)"
        )
    return response


@router.post("/session/{session_id}/click", response_model=UserSession)
async def record_click(session_id: str, event: ClickEvent):
    store = get_product_store()
    if not store.has_product(event.product_id):
        raise HTTPException(
            status_code=404, detail=f"Product {event.product_id} not found"
        )
    session = get_session_store().get_or_create(session_id)
    if not session.consent_granted:
        return session
    return get_session_store().add_click(session_id, event.product_id, store)


@router.post("/session/{session_id}/consent", response_model=UserSession)
async def update_consent(session_id: str, payload: ConsentRequest):
    session_store = get_session_store()
    # Withdrawing consent also erases what was stored with it.
    session = session_store.get_or_create(session_id) if payload.granted else UserSession(session_id=session_id)
    session.consent_granted = payload.granted
    session_store.update(session)
    return session


@router.get("/session/{session_id}", response_model=UserSession)
async def get_session(session_id: str):
    session = get_session_store().sessions.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@router.get("/products/{product_id}", response_model=Product)
async def get_product(product_id: str):
    store = get_product_store()
    if not store.has_product(product_id):
        raise HTTPException(
            status_code=404, detail=f"Product {product_id} not found"
        )
    return store.get_product(product_id)


@router.get("/audit-log")
async def audit_log(limit: int = 50):
    if not AUDIT_LOG_PATH.exists():
        return []
    async with aiofiles.open(AUDIT_LOG_PATH, "r", encoding="utf-8") as handle:
        content = await handle.read()
    entries = []
    for line in content.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        try:
            entries.append(json.loads(stripped))
        except json.JSONDecodeError:
            continue
    return entries[-limit:] if limit > 0 else entries


@router.get("/health")
async def health():
    return {
        "status": "ok",
        "products_loaded": len(get_product_store().products),
        "sessions_active": len(get_session_store().sessions),
        "model_loaded": model_is_loaded(),
    }
