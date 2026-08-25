from datetime import datetime, timezone
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class Product(BaseModel):
    product_id: str
    title: str
    category: str
    subcategory: str
    price: float
    image_url: str
    tags: List[str]
    purchase_count: int
    view_count: int
    diversity_reranked: bool = False


class UserSession(BaseModel):
    session_id: str
    user_id: Optional[str] = None
    click_history: List[str] = []
    intent_vector: Dict[str, float] = {
        "urgent": 0.25,
        "browse": 0.25,
        "match": 0.25,
        "bargain": 0.25,
    }
    consent_granted: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    session_age_seconds: int = 0


class ClickEvent(BaseModel):
    product_id: str


class ConsentRequest(BaseModel):
    granted: bool


class RecommendationRequest(BaseModel):
    session_id: str
    user_id: Optional[str] = None
    context: str = "home_feed"
    query: Optional[str] = None
    product_id: Optional[str] = None
    top_k: int = 10


class RecommendationResponse(BaseModel):
    session_id: str
    recommendations: List[Product]
    intent_detected: Dict[str, float]
    cold_start: bool
    latency_ms: float
    reason_codes: List[str]
    consent_granted: bool
