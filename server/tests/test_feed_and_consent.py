"""No embedding model is loaded, so nothing is downloaded."""
import asyncio
import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import routes
import services
from models import ClickEvent, ConsentRequest, RecommendationRequest


@pytest.fixture
def store(tmp_path, monkeypatch):
    store = services.ProductStore()
    engine = services.RecommendationEngine(
        store, services.IntentClassifier(), services.DiversityFilter(), services.ConsentGateway(tmp_path / "audit.jsonl")
    )
    monkeypatch.setattr(services, "_product_store", store)
    monkeypatch.setattr(services, "_recommendation_engine", engine)
    monkeypatch.setattr(services, "_session_store", services.SessionStore())
    return store


def click(*product_ids):
    for pid in product_ids:
        session = asyncio.run(routes.record_click("s", ClickEvent(product_id=pid)))
    return session


def consent(granted):
    return asyncio.run(routes.update_consent("s", ConsentRequest(granted=granted)))


def feed(**request):
    return asyncio.run(routes.recommend(RecommendationRequest(session_id="s", **request))).recommendations


def dresses(store, n):
    return [pid for pid, item in store.products.items() if item["category"] == "Dresses"][:n]


@pytest.mark.parametrize("top_k", [1, 2, 5, 10, 30])
def test_a_shopper_with_one_clear_interest_gets_as_many_items_as_asked(store, top_k):
    consent(True)
    click(*dresses(store, 4))
    items = feed(top_k=top_k)
    assert len({p.product_id for p in items}) == len(items) == top_k
    assert max(Counter(p.category for p in items).values()) <= max(1, top_k * 0.35)


def test_complete_the_look_never_offers_the_item_itself(store):
    consent(True)
    anchor = click(*dresses(store, 4)).click_history[0]
    items = feed(context="complete_look", product_id=anchor, top_k=30)
    assert len(items) == 30
    assert anchor not in [p.product_id for p in items]


def test_nothing_personal_is_stored_without_consent(store):
    assert click(*dresses(store, 3)).click_history == []
    feed(user_id="asha")
    assert services.get_session_store().sessions["s"].user_id is None


def test_withdrawing_consent_erases_what_was_stored(store):
    consent(True)
    feed(user_id="asha")
    assert len(click(*dresses(store, 3)).click_history) == 3
    session = consent(False)
    assert (session.click_history, session.user_id) == ([], None)
