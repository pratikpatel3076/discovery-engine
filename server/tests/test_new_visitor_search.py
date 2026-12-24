"""Uses a fake embedding model, so nothing is downloaded."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import services
from models import RecommendationRequest, UserSession


class FakeModel:
    """Turns a query into the embedding of the product it names."""

    def __init__(self, store):
        self.store = store

    def encode(self, query):
        return self.store.get_embedding(query)


def recommend(tmp_path, monkeypatch, **request):
    store = services.ProductStore()
    monkeypatch.setattr(services, "get_sentence_model", lambda: FakeModel(store))
    engine = services.RecommendationEngine(
        store, services.IntentClassifier(), services.DiversityFilter(), services.ConsentGateway(tmp_path / "audit.jsonl")
    )
    asked = RecommendationRequest(session_id="new", **request)
    return store, asyncio.run(engine.recommend(asked, UserSession(session_id="new")))


def test_a_new_visitors_search_uses_the_query(tmp_path, monkeypatch):
    wanted = services.ProductStore().get_popular(10_000)[-1]
    _, response = recommend(tmp_path, monkeypatch, context="search", query=wanted)
    assert "model:semantic_search" in response.reason_codes
    assert wanted in [p.product_id for p in response.recommendations]


def test_a_new_visitors_home_feed_is_still_popular_items(tmp_path, monkeypatch):
    _, response = recommend(tmp_path, monkeypatch, context="home_feed")
    assert "model:popularity_fallback" in response.reason_codes
