import json
import math
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

import aiofiles
import numpy as np

from models import (
    Product,
    RecommendationRequest,
    RecommendationResponse,
    UserSession,
)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CLIENT_DIR = BASE_DIR.parent / "client"
LOGS_DIR = BASE_DIR / "logs"
DEFAULT_PRODUCTS_PATH = DATA_DIR / "products.json"
AUDIT_LOG_PATH = LOGS_DIR / "inference_audit.jsonl"
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"

_sentence_model = None


def get_sentence_model():
    global _sentence_model
    if _sentence_model is None:
        from sentence_transformers import SentenceTransformer

        _sentence_model = SentenceTransformer(EMBEDDING_MODEL_NAME)
    return _sentence_model


def model_is_loaded() -> bool:
    return _sentence_model is not None


class ProductStore:
    def __init__(self, products_path: Optional[Path] = None):
        path = Path(products_path) if products_path else DEFAULT_PRODUCTS_PATH
        if not path.exists():
            raise FileNotFoundError(f"{path} not found. Run python seed_data.py first")
        with open(path, "r", encoding="utf-8") as handle:
            raw_products = json.load(handle)
        self.products: Dict[str, dict] = {
            item["product_id"]: item for item in raw_products
        }
        self._ids: List[str] = list(self.products.keys())
        self._row_by_id: Dict[str, int] = {pid: idx for idx, pid in enumerate(self._ids)}
        matrix = np.asarray(
            [self.products[pid]["embedding"] for pid in self._ids], dtype=np.float32
        )
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        norms[norms == 0.0] = 1.0
        self.embedding_matrix = matrix
        self._normalized_matrix = matrix / norms
        popularity = {
            pid: self.products[pid]["purchase_count"] * 0.6
            + self.products[pid]["view_count"] * 0.4
            for pid in self._ids
        }
        self._popularity_order: List[str] = sorted(
            self._ids, key=lambda pid: popularity[pid], reverse=True
        )

    def has_product(self, product_id: str) -> bool:
        return product_id in self.products

    def get_product(self, product_id: str) -> Product:
        item = self.products.get(product_id)
        if item is None:
            raise KeyError(product_id)
        return Product(**item)

    def get_embedding(self, product_id: str) -> np.ndarray:
        row = self._row_by_id.get(product_id)
        if row is None:
            raise KeyError(product_id)
        return self.embedding_matrix[row]

    def similarity(self, query_vector: np.ndarray, product_id: str) -> float:
        row = self._row_by_id.get(product_id)
        if row is None:
            return 0.0
        q = np.asarray(query_vector, dtype=np.float32).ravel()
        norm = float(np.linalg.norm(q))
        if norm == 0.0:
            return 0.0
        return float(self._normalized_matrix[row] @ (q / norm))

    def cosine_search(
        self,
        query_vector: np.ndarray,
        top_k: int,
        exclude_ids: Optional[List[str]] = None,
    ) -> List[str]:
        q = np.asarray(query_vector, dtype=np.float32).ravel()
        norm = float(np.linalg.norm(q))
        if norm == 0.0 or top_k <= 0:
            return []
        q = q / norm
        sims = self._normalized_matrix @ q
        excluded = set(exclude_ids or [])
        if excluded:
            mask = np.fromiter(
                (pid in excluded for pid in self._ids), dtype=bool, count=len(self._ids)
            )
            sims[mask] = -np.inf
        eligible_rows = np.flatnonzero(np.isfinite(sims))
        k = min(top_k, len(eligible_rows))
        if k == 0:
            return []
        if k < len(eligible_rows):
            top_rows = np.argpartition(sims[eligible_rows], -k)[-k:]
            chosen = eligible_rows[top_rows]
        else:
            chosen = eligible_rows
        ordered = sorted(chosen.tolist(), key=lambda r: sims[r], reverse=True)
        return [self._ids[row] for row in ordered]

    def get_popular(self, top_k: int) -> List[str]:
        return self._popularity_order[: max(0, top_k)]


class IntentClassifier:
    def classify(
        self,
        click_history: List[str],
        session_age_seconds: int,
        product_store: ProductStore,
    ) -> Dict[str, float]:
        clicked = [
            product_store.products[pid]
            for pid in click_history
            if product_store.has_product(pid)
        ]
        urgent = 0.7 if session_age_seconds < 180 and len(click_history) < 4 else 0.2
        if clicked:
            average_price = sum(item["price"] for item in clicked) / len(clicked)
            bargain = 0.5 if average_price < 1500 else 0.15
        else:
            bargain = 0.15
        category_counts = Counter(item["category"] for item in clicked)
        match = 0.6 if any(count >= 2 for count in category_counts.values()) else 0.1
        browse = 0.7 if len(click_history) > 5 and session_age_seconds > 300 else 0.2
        total = urgent + browse + match + bargain
        result = {
            "urgent": urgent / total,
            "browse": browse / total,
            "match": match / total,
        }
        result["bargain"] = 1.0 - (result["urgent"] + result["browse"] + result["match"])
        return result

    def dominant_category(
        self, click_history: List[str], product_store: ProductStore
    ) -> Optional[str]:
        clicked = [
            product_store.products[pid]
            for pid in click_history
            if product_store.has_product(pid)
        ]
        if not clicked:
            return None
        return Counter(item["category"] for item in clicked).most_common(1)[0][0]


class DiversityFilter:
    def filter(
        self, products: List[Product], max_fraction: float = 0.35
    ) -> List[Product]:
        if not products:
            return []
        max_per_category = math.floor(len(products) * max_fraction)
        primary: List[Product] = []
        overflow: List[Product] = []
        counts: Counter = Counter()
        for product in products:
            if counts[product.category] < max_per_category:
                counts[product.category] += 1
                primary.append(product)
            else:
                overflow.append(product)
        remaining_slots = len(products) - len(primary)
        moved: List[Product] = []
        for product in overflow:
            if len(moved) >= remaining_slots:
                break
            product.diversity_reranked = True
            moved.append(product)
        return primary + moved


class ConsentGateway:
    def __init__(self, audit_path: Optional[Path] = None):
        self.audit_path = Path(audit_path) if audit_path else AUDIT_LOG_PATH
        self.audit_path.parent.mkdir(parents=True, exist_ok=True)

    async def log_inference(
        self,
        session_id: str,
        user_id: Optional[str],
        consent_granted: bool,
        data_fields_used: List[str],
        model_used: str,
        reason_codes: List[str],
        latency_ms: float,
    ) -> None:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "session_id": session_id,
            "user_id": user_id if user_id else "anonymous",
            "consent_granted": bool(consent_granted),
            "data_fields_used": data_fields_used,
            "model_used": model_used,
            "reason_codes": reason_codes,
            "latency_ms": round(float(latency_ms), 3),
            "dpdp_compliant": True,
        }
        async with aiofiles.open(self.audit_path, "a", encoding="utf-8") as handle:
            await handle.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def sanitize_session(self, session: UserSession) -> UserSession:
        if session.consent_granted:
            return session
        return session.model_copy(update={"user_id": None, "click_history": []})


class RecommendationEngine:
    def __init__(
        self,
        product_store: ProductStore,
        intent_classifier: IntentClassifier,
        diversity_filter: DiversityFilter,
        consent_gateway: ConsentGateway,
    ):
        self.product_store = product_store
        self.intent_classifier = intent_classifier
        self.diversity_filter = diversity_filter
        self.consent_gateway = consent_gateway

    async def recommend(
        self, request: RecommendationRequest, session: UserSession
    ) -> RecommendationResponse:
        started = time.perf_counter()
        store = self.product_store
        sanitized = self.consent_gateway.sanitize_session(session)
        data_fields_used = (
            ["click_history", "intent_vector"] if session.consent_granted else ["none"]
        )
        click_history = list(sanitized.click_history)
        cold_start = len(click_history) < 3
        intent = self.intent_classifier.classify(
            click_history, sanitized.session_age_seconds, store
        )

        retrieval_vector = None
        candidate_ids: List[str] = []

        if request.context == "search" and request.query:
            retrieval_vector = get_sentence_model().encode(request.query)
            candidate_ids = store.cosine_search(retrieval_vector, top_k=30)
            model_used = "semantic_search"
        elif cold_start:
            if not click_history:
                model_used = "popularity_fallback"
                candidate_ids = store.get_popular(top_k=30)
            else:
                vectors = [
                    store.get_embedding(pid)
                    for pid in click_history
                    if store.has_product(pid)
                ]
                if vectors:
                    retrieval_vector = np.mean(np.vstack(vectors), axis=0)
                    candidate_ids = store.cosine_search(retrieval_vector, top_k=30)
                    model_used = "content_based_cold_start"
                else:
                    model_used = "popularity_fallback"
                    candidate_ids = store.get_popular(top_k=30)
        elif request.context == "complete_look" and request.product_id:
            if not store.has_product(request.product_id):
                raise KeyError(request.product_id)
            retrieval_vector = store.get_embedding(request.product_id)
            candidate_ids = store.cosine_search(
                retrieval_vector, top_k=30, exclude_ids=[request.product_id]
            )
            model_used = "complete_look_similarity"
        else:
            recent_ids = [pid for pid in click_history[-5:] if store.has_product(pid)]
            if recent_ids:
                retrieval_vector = np.mean(
                    np.vstack([store.get_embedding(pid) for pid in recent_ids]), axis=0
                )
                candidate_ids = store.cosine_search(retrieval_vector, top_k=30)
                model_used = "session_collaborative"
            else:
                model_used = "popularity_fallback"
                candidate_ids = store.get_popular(top_k=30)

        dominant_category = self.intent_classifier.dominant_category(
            click_history, store
        )
        top_k = max(1, min(int(request.top_k or 10), 30))
        scored = []
        for pid in candidate_ids:
            item = store.products.get(pid)
            if item is None:
                continue
            cosine_sim = (
                store.similarity(retrieval_vector, pid)
                if retrieval_vector is not None
                else 0.0
            )
            price_term = intent["bargain"] * (1.0 / (item["price"] / 1000.0 + 1.0)) * 0.2
            bonus = (
                1.0
                if dominant_category is not None
                and item["category"] == dominant_category
                else 0.0
            )
            match_term = intent["match"] * bonus * 0.2
            urgency_term = (
                intent["urgent"] * min(item["purchase_count"] / 5000.0, 1.0) * 0.1
            )
            score = cosine_sim * 0.5 + price_term + match_term + urgency_term
            scored.append((score, pid))

        scored.sort(key=lambda pair: (-pair[0], pair[1]))
        ranked_ids = [pid for _, pid in scored]
        candidate_products = [store.get_product(pid) for pid in ranked_ids]
        filtered = self.diversity_filter.filter(candidate_products, max_fraction=0.35)

        pre_slice_ids = {product.product_id for product in filtered[:top_k]}
        slice_cap = max(1, math.floor(top_k * 0.35))
        selected: List[Product] = []
        slice_counts: Counter = Counter()
        for product in filtered:
            if len(selected) >= top_k:
                break
            if slice_counts[product.category] < slice_cap:
                slice_counts[product.category] += 1
                selected.append(product)
        if len(selected) < top_k:
            # The cap left gaps: fill them with the next best items from other categories.
            everything = len(store.products)
            more = (
                store.cosine_search(retrieval_vector, top_k=everything)
                if retrieval_vector is not None
                else store.get_popular(top_k=everything)
            )
            used = {product.product_id for product in selected} | {request.product_id}
            for pid in more:
                if len(selected) >= top_k:
                    break
                category = store.products[pid]["category"]
                if pid not in used and slice_counts[category] < slice_cap:
                    slice_counts[category] += 1
                    selected.append(store.get_product(pid))
        for product in selected:
            if product.product_id not in pre_slice_ids:
                product.diversity_reranked = True
        final = selected

        reason_codes: List[str] = []
        if cold_start:
            reason_codes.append("cold_start_active")
        if any(product.diversity_reranked for product in final):
            reason_codes.append("diversity_filter_applied")
        reason_codes.append(f"model:{model_used}")
        reason_codes.append(
            f"consent:{'granted' if session.consent_granted else 'denied'}"
        )

        latency_ms = (time.perf_counter() - started) * 1000.0
        await self.consent_gateway.log_inference(
            session_id=request.session_id,
            user_id=sanitized.user_id,
            consent_granted=session.consent_granted,
            data_fields_used=data_fields_used,
            model_used=model_used,
            reason_codes=reason_codes,
            latency_ms=latency_ms,
        )

        return RecommendationResponse(
            session_id=request.session_id,
            recommendations=final,
            intent_detected=intent,
            cold_start=cold_start,
            latency_ms=round(latency_ms, 3),
            reason_codes=reason_codes,
            consent_granted=session.consent_granted,
        )


class SessionStore:
    def __init__(self):
        self.sessions: Dict[str, UserSession] = {}

    def get_or_create(self, session_id: str) -> UserSession:
        if session_id not in self.sessions:
            self.sessions[session_id] = UserSession(session_id=session_id)
        return self.sessions[session_id]

    def update(self, session: UserSession) -> None:
        self.sessions[session.session_id] = session

    def add_click(
        self, session_id: str, product_id: str, product_store: ProductStore
    ) -> UserSession:
        session = self.get_or_create(session_id)
        session.click_history.append(product_id)
        session.session_age_seconds += 30
        session.intent_vector = IntentClassifier().classify(
            session.click_history, session.session_age_seconds, product_store
        )
        self.update(session)
        return session


_product_store: Optional[ProductStore] = None
_intent_classifier: Optional[IntentClassifier] = None
_diversity_filter: Optional[DiversityFilter] = None
_consent_gateway: Optional[ConsentGateway] = None
_recommendation_engine: Optional[RecommendationEngine] = None
_session_store: Optional[SessionStore] = None


def initialize_services() -> int:
    global _product_store, _intent_classifier, _diversity_filter
    global _consent_gateway, _recommendation_engine, _session_store
    _product_store = ProductStore()
    get_sentence_model()
    _intent_classifier = IntentClassifier()
    _diversity_filter = DiversityFilter()
    _consent_gateway = ConsentGateway()
    _recommendation_engine = RecommendationEngine(
        _product_store, _intent_classifier, _diversity_filter, _consent_gateway
    )
    _session_store = SessionStore()
    return len(_product_store.products)


def _require(instance, name):
    if instance is None:
        raise RuntimeError(f"{name} not initialized. Did application startup run?")
    return instance


def get_product_store() -> ProductStore:
    return _require(_product_store, "ProductStore")


def get_intent_classifier() -> IntentClassifier:
    return _require(_intent_classifier, "IntentClassifier")


def get_diversity_filter() -> DiversityFilter:
    return _require(_diversity_filter, "DiversityFilter")


def get_consent_gateway() -> ConsentGateway:
    return _require(_consent_gateway, "ConsentGateway")


def get_recommendation_engine() -> RecommendationEngine:
    return _require(_recommendation_engine, "RecommendationEngine")


def get_session_store() -> SessionStore:
    return _require(_session_store, "SessionStore")
