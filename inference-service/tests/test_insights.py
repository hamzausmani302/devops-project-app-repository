from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest

import main
from database import SessionLocal
from insights import build_insight
from models import InferenceJob, UserInsight
from test_consume import ORDER, _deliver


@pytest.fixture(autouse=True)
def no_delay(monkeypatch):
    monkeypatch.setattr(main, "run_inference", lambda payload: None)


def _order(order_id, **changes):
    return {**ORDER, "id": order_id, **changes}


def _insight(user_id="user_001"):
    with SessionLocal() as db:
        return db.get(UserInsight, user_id)


def test_insight_covers_all_orders_of_that_user_only():
    _deliver(_order("a", product_id="2", quantity=1, metadata={"price": "8"}))
    assert _insight().segment == "new"

    _deliver(_order("b", product_id="4", quantity=3, metadata={"price": "20.5"}))
    _deliver(_order("c", product_id="2", quantity=1, metadata={"price": "8"}))
    _deliver(_order("d", user_id="user_002"))

    insight = _insight()
    assert (insight.total_orders, insight.total_quantity) == (3, 5)
    assert insight.total_spent == Decimal("77.50")
    assert insight.favorite_product_id == "4"
    assert insight.segment == "regular"
    assert _insight("user_002").total_orders == 1


def test_failed_and_repeated_orders_are_not_counted(monkeypatch):
    _deliver(_order("a"))
    _deliver(_order("a"))

    def fail(payload):
        raise RuntimeError("model crashed")

    monkeypatch.setattr(main, "run_inference", fail)
    _deliver(_order("b"))
    assert _insight().total_orders == 1


def test_orders_processed_at_the_same_time_are_all_counted():
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda i: _deliver(_order(f"order-{i}")), range(24)))
    assert _insight().total_orders == 24
    assert _insight().segment == "vip"


@pytest.mark.parametrize("metadata", [{}, {"price": None}, {"price": "N/A"}, {"price": "NaN"}])
def test_unusable_price_counts_as_zero(metadata):
    job = InferenceJob(product_id="1", quantity=2, order_metadata=metadata)
    assert build_insight([job])["total_spent"] == 0
