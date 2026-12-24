from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import update

from database import SessionLocal
from main import app
from models import UserSession
from repositories import UserRepository

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json().get("status") == "healthy"


def test_login_success():
    payload = {"email": "john@example.com", "password": "password123"}
    r = client.post("/login", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert "token" in data
    assert data["user"]["email"] == "john@example.com"


def test_login_failure():
    payload = {"email": "nope@example.com", "password": "bad"}
    r = client.post("/login", json=payload)
    assert r.status_code == 401


def _login(email="john@example.com", password="password123"):
    r = client.post("/login", json={"email": email, "password": password})
    assert r.status_code == 200
    return r.json()["token"]


def _authorize(token):
    headers = {"request-uri": "/", "request-method": "GET"}
    if token is not None:
        headers["Authorization"] = token
    return client.get("/authorize", headers=headers)


def test_wrong_password_for_existing_user():
    r = client.post("/login", json={"email": "john@example.com", "password": "bad"})
    assert r.status_code == 401


def test_password_longer_than_bcrypt_limit_is_rejected():
    r = client.post("/login", json={"email": "john@example.com", "password": "x" * 100})
    assert r.status_code == 401


def test_passwords_are_not_stored_in_plain_text():
    with SessionLocal() as db:
        user = UserRepository(db).get_by_email("john@example.com")
    assert "password123" not in user.password_hash


def test_verify_returns_the_logged_in_user():
    r = client.post("/verify", params={"token": _login("jane@example.com", "password456")})
    assert r.status_code == 200
    assert r.json()["user"]["id"] == "user_002"


def test_forged_token_is_rejected():
    forged = "user_003|.|admin@example.com|.|2026-01-01T00:00:00|.|abc"
    assert client.post("/verify", params={"token": forged}).status_code == 401
    assert _authorize(forged).status_code == 401


def test_expired_token_is_rejected():
    token = _login()
    with SessionLocal.begin() as db:
        db.execute(
            update(UserSession).values(
                expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)
            )
        )
    assert client.post("/verify", params={"token": token}).status_code == 401


def test_logout_ends_the_session():
    token = _login()
    client.post("/logout", headers={"Authorization": f"Bearer {token}"})
    assert client.post("/verify", params={"token": token}).status_code == 401


def test_authorize_accepts_raw_and_bearer_tokens():
    token = _login("jane@example.com", "password456")
    for value in (token, f"Bearer {token}"):
        r = _authorize(value)
        assert r.status_code == 200
        assert r.headers["x-user-id"] == "user_002"
        assert r.headers["x-user-role"] == "admin"
    assert _authorize(None).status_code == 401


def test_get_user():
    assert client.get("/users/user_001").json()["name"] == "John Doe"
    assert client.get("/users/missing").status_code == 404
