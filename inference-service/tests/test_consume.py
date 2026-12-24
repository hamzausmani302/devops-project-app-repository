import json
from types import SimpleNamespace

import pytest

import main
from database import SessionLocal
from models import InferenceJob

ORDER = {
    "id": "order-1",
    "product_id": "2",
    "user_id": "user_001",
    "quantity": 3,
    "metadata": {"price": "8"},
}


class _Channel:
    def __init__(self):
        self.acked = []

    def basic_ack(self, delivery_tag):
        self.acked.append(delivery_tag)


def _deliver(order=ORDER):
    channel = _Channel()
    main.consume(
        channel,
        SimpleNamespace(delivery_tag=7),
        SimpleNamespace(headers=None),
        json.dumps(order).encode(),
    )
    return channel


def _job():
    with SessionLocal() as db:
        return db.get(InferenceJob, ORDER["id"])


@pytest.fixture
def runs(monkeypatch):
    calls = []
    monkeypatch.setattr(main, "run_inference", calls.append)
    return calls


def test_order_is_recorded(runs):
    assert _deliver().acked == [7]
    job = _job()
    assert (job.product_id, job.user_id, job.quantity) == ("2", "user_001", 3)
    assert job.order_metadata == {"price": "8"}
    assert job.status == "completed"
    assert job.finished_at is not None


def test_message_from_older_catalog_version_has_no_quantity(runs):
    _deliver({k: v for k, v in ORDER.items() if k != "quantity"})
    assert _job().quantity == 1


def test_completed_order_is_not_processed_twice(runs):
    _deliver()
    assert _deliver().acked == [7]
    assert len(runs) == 1
    assert _job().attempts == 1


def test_failure_is_recorded_and_can_be_retried(monkeypatch):
    def fail(payload):
        raise RuntimeError("model crashed")

    monkeypatch.setattr(main, "run_inference", fail)
    assert _deliver().acked == [7]
    assert (_job().status, _job().error) == ("failed", "model crashed")

    monkeypatch.setattr(main, "run_inference", lambda payload: None)
    _deliver()
    job = _job()
    assert (job.status, job.attempts, job.error) == ("completed", 2, None)


def test_message_is_not_acknowledged_if_the_result_cannot_be_saved(runs, monkeypatch):
    def fail(*args):
        raise ConnectionError("database is down")

    monkeypatch.setattr(main.InferenceJobRepository, "finish", fail)
    channel = _Channel()
    with pytest.raises(ConnectionError):
        main.consume(
            channel,
            SimpleNamespace(delivery_tag=7),
            SimpleNamespace(headers=None),
            json.dumps(ORDER).encode(),
        )
    assert channel.acked == []
