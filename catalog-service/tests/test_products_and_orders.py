import socket

import pytest
from fastapi.testclient import TestClient
from pika.exceptions import AMQPConnectionError
from sqlalchemy import func, select

import catalog_service.api.routers.orders.order_controller as order_controller
import catalog_service.api.routers.product.product_controller as product_controller
import catalog_service.core.middlewares.auth_middleware as auth_middleware
from catalog_service.infra.db.database import SessionLocal
from catalog_service.infra.db.models import OrderRecord
from main import app

client = TestClient(app, headers={"Authorization": "Bearer token"})


class _VerifyResponse:
    status_code = 200

    def json(self):
        return {"user": {"id": "user_002"}}


class _FakeQueue:
    def __init__(self):
        self.messages = []

    def publish(self, message, headers={}):
        self.messages.append(message)


@pytest.fixture(autouse=True)
def queue(monkeypatch):
    fake = _FakeQueue()
    monkeypatch.setattr(auth_middleware.requests, "post", lambda *a, **k: _VerifyResponse())
    monkeypatch.setattr(order_controller, "get_messaging_service", lambda: fake)
    monkeypatch.setattr(product_controller.time, "sleep", lambda seconds: None)
    return fake


def test_products_keep_the_data_json_format():
    products = client.get("/products").json()
    assert [p["id"] for p in products] == ["1", "2", "3", "4"]
    assert products[2] == {
        "id": "3", "name": "Text Summarizer", "price": "10", "currency": "AED",
    }


def test_order_is_saved_and_published(queue):
    # The price sent by the client must be ignored.
    r = client.post("/order", json={"product": {"id": "4", "price": "0"}, "quantity": 3})
    assert r.status_code == 201
    order = r.json()

    with SessionLocal() as db:
        saved = db.get(OrderRecord, order["id"])
    assert (saved.product_id, saved.user_id, saved.quantity) == ("4", "user_002", 3)
    assert saved.order_metadata == {"price": "20"}
    assert queue.messages == [order]


@pytest.mark.parametrize(
    "body, expected",
    [
        ({"product": {"id": "999"}}, 404),
        ({"product": {}}, 404),
        ({"product": {"id": "1"}, "quantity": 0}, 422),
    ],
)
def test_invalid_orders_are_rejected(queue, body, expected):
    assert client.post("/order", json=body).status_code == expected
    assert queue.messages == []


@pytest.mark.parametrize("error", [AMQPConnectionError(), socket.gaierror()])
def test_order_is_not_saved_if_it_cannot_be_published(queue, monkeypatch, error):
    def fail(message, headers={}):
        raise error

    def count():
        with SessionLocal() as db:
            return db.scalar(select(func.count()).select_from(OrderRecord))

    monkeypatch.setattr(queue, "publish", fail)
    before = count()
    assert client.post("/order", json={"product": {"id": "1"}}).status_code == 503
    assert count() == before
