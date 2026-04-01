import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

PAYLOAD = {"customer_id": "c1", "merchant": "shop", "amount": 500, "payment_method": "BNPL"}


def test_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_approved_normal_transaction():
    resp = client.post("/risk/evaluate", json=PAYLOAD)
    assert resp.status_code == 200
    data = resp.json()
    assert data["approved"] is True
    assert data["score"] == 0
    assert data["reason"] == "auto_approved"


def test_declined_high_amount():
    resp = client.post("/risk/evaluate", json={**PAYLOAD, "amount": 2001})
    data = resp.json()
    assert data["approved"] is False
    assert data["score"] == -50
    assert data["reason"] == "high_amount"


def test_approved_at_exact_limit():
    # amount == 2000 should NOT trigger the high_amount rule (condition is > 2000)
    resp = client.post("/risk/evaluate", json={**PAYLOAD, "amount": 2000})
    data = resp.json()
    assert data["approved"] is True
    assert data["score"] == 0


def test_declined_fraud_merchant():
    resp = client.post("/risk/evaluate", json={**PAYLOAD, "merchant": "test-fraud-merchant"})
    data = resp.json()
    assert data["approved"] is False
    assert data["score"] == -100
    assert data["reason"] == "fraud_merchant"


def test_declined_fraud_merchant_case_insensitive():
    resp = client.post("/risk/evaluate", json={**PAYLOAD, "merchant": "TEST-FRAUD-MERCHANT"})
    data = resp.json()
    assert data["approved"] is False


def test_declined_combined_high_amount_and_fraud():
    resp = client.post("/risk/evaluate", json={
        **PAYLOAD, "amount": 2001, "merchant": "test-fraud-merchant"
    })
    data = resp.json()
    assert data["approved"] is False
    assert data["score"] == -150
