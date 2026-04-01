import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from unittest.mock import AsyncMock, MagicMock, patch

from app.main import app, get_db
from app.models import Base

# In-memory SQLite — shared across all connections via StaticPool
TEST_ENGINE = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSession = sessionmaker(bind=TEST_ENGINE)


def override_get_db():
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db

HEADERS = {"X-API-Key": "dev-secret-key"}


@pytest.fixture(autouse=True)
def reset_db():
    Base.metadata.create_all(bind=TEST_ENGINE)
    yield
    Base.metadata.drop_all(bind=TEST_ENGINE)


def _mock_risk(approved: bool, score: int = 0, reason: str = "auto_approved"):
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"approved": approved, "score": score, "reason": reason}
    return mock_resp


client = TestClient(app)


# --- Auth ---

def test_missing_api_key_returns_401():
    resp = client.post("/checkout", json={
        "customer_id": "c", "merchant": "m", "amount": 100, "payment_method": "BNPL"
    })
    assert resp.status_code == 401


def test_wrong_api_key_returns_401():
    resp = client.post("/checkout", json={
        "customer_id": "c", "merchant": "m", "amount": 100, "payment_method": "BNPL"
    }, headers={"X-API-Key": "wrong"})
    assert resp.status_code == 401


# --- Checkout ---

def test_checkout_bnpl_approved():
    with patch("app.main.httpx.AsyncClient") as mock_client:
        mock_client.return_value.__aenter__.return_value.post = AsyncMock(
            return_value=_mock_risk(True)
        )
        resp = client.post("/checkout", json={
            "customer_id": "cust-1",
            "merchant": "apple-store",
            "amount": 900.0,
            "payment_method": "BNPL",
        }, headers=HEADERS)

    assert resp.status_code == 200
    data = resp.json()
    assert data["approved"] is True
    assert data["status"] == "approved"
    assert len(data["installments"]) == 3
    assert data["installments"][0]["amount"] == 300.0


def test_checkout_declined_no_installments():
    with patch("app.main.httpx.AsyncClient") as mock_client:
        mock_client.return_value.__aenter__.return_value.post = AsyncMock(
            return_value=_mock_risk(False, -50, "high_amount")
        )
        resp = client.post("/checkout", json={
            "customer_id": "cust-2",
            "merchant": "shop",
            "amount": 3000.0,
            "payment_method": "BNPL",
        }, headers=HEADERS)

    assert resp.status_code == 200
    data = resp.json()
    assert data["approved"] is False
    assert data["status"] == "declined"
    assert data["installments"] is None


def test_checkout_non_bnpl_no_installments():
    with patch("app.main.httpx.AsyncClient") as mock_client:
        mock_client.return_value.__aenter__.return_value.post = AsyncMock(
            return_value=_mock_risk(True)
        )
        resp = client.post("/checkout", json={
            "customer_id": "cust-3",
            "merchant": "shop",
            "amount": 500.0,
            "payment_method": "CARD",
        }, headers=HEADERS)

    assert resp.status_code == 200
    data = resp.json()
    assert data["approved"] is True
    assert data["installments"] is None


def test_risk_service_unavailable_returns_503():
    import httpx as real_httpx
    with patch("app.main.httpx.AsyncClient") as mock_client:
        mock_client.return_value.__aenter__.return_value.post = AsyncMock(
            side_effect=real_httpx.RequestError("connection refused")
        )
        resp = client.post("/checkout", json={
            "customer_id": "c", "merchant": "m", "amount": 100, "payment_method": "BNPL"
        }, headers=HEADERS)
    assert resp.status_code == 503


# --- GET /orders ---

def _create_order(customer_id="cust-test", amount=600.0):
    with patch("app.main.httpx.AsyncClient") as mock_client:
        mock_client.return_value.__aenter__.return_value.post = AsyncMock(
            return_value=_mock_risk(True)
        )
        resp = client.post("/checkout", json={
            "customer_id": customer_id,
            "merchant": "shop",
            "amount": amount,
            "payment_method": "BNPL",
        }, headers=HEADERS)
    return resp.json()


def test_get_order_by_id():
    created = _create_order()
    order_id = created["order_id"]

    resp = client.get(f"/orders/{order_id}", headers=HEADERS)
    assert resp.status_code == 200
    data = resp.json()
    assert data["order_id"] == order_id
    assert data["customer_id"] == "cust-test"
    assert len(data["installments"]) == 3


def test_get_order_not_found():
    resp = client.get("/orders/nonexistent-id", headers=HEADERS)
    assert resp.status_code == 404


def test_list_all_orders():
    _create_order("alice")
    _create_order("bob")

    resp = client.get("/orders", headers=HEADERS)
    assert resp.status_code == 200
    assert len(resp.json()) == 2


def test_list_orders_filter_by_customer():
    _create_order("alice")
    _create_order("alice")
    _create_order("bob")

    resp = client.get("/orders?customer_id=alice", headers=HEADERS)
    assert resp.status_code == 200
    assert len(resp.json()) == 2


def test_list_orders_empty():
    resp = client.get("/orders?customer_id=nobody", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json() == []
