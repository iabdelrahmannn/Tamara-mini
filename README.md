# Tamara Mini

A simplified Buy Now, Pay Later (BNPL) checkout system built with a Python microservices architecture. Inspired by the [Tamara](https://tamara.co) payment platform.

## Architecture

```
Client → checkout-api (:8000) → risk-service (:9000)
                   ↓
           PostgreSQL (:5432)
```

| Service | Port | Responsibility |
|---|---|---|
| `checkout-api` | 8000 | Accepts checkout requests, persists orders, generates installment plans |
| `risk-service` | 9000 | Stateless fraud/risk scoring |
| `postgres` | 5432 | Order and installment storage |

## Getting Started

**Prerequisites:** Docker and Docker Compose

```bash
git clone https://github.com/<your-username>/tamara-mini.git
cd tamara-mini
docker-compose up --build
```

The API will be available at `http://localhost:8000`. Interactive docs at `http://localhost:8000/docs`.

## API Usage

### Create a checkout

```bash
curl -X POST http://localhost:8000/checkout \
  -H "Content-Type: application/json" \
  -d '{
    "customer_id": "cust-001",
    "merchant": "apple-store",
    "amount": 900.00,
    "payment_method": "BNPL"
  }'
```

**Response (approved):**
```json
{
  "order_id": "a1b2c3...",
  "status": "approved",
  "approved": true,
  "installments": [
    {"installment_number": 1, "due_date": "...", "amount": 300.0},
    {"installment_number": 2, "due_date": "...", "amount": 300.0},
    {"installment_number": 3, "due_date": "...", "amount": 300.0}
  ]
}
```

### Risk rules

| Condition | Effect |
|---|---|
| Amount > 2000 | Score −50 |
| Merchant = `test-fraud-merchant` | Score −100 |
| Score < −40 | Declined |

### Health checks

```bash
curl http://localhost:8000/health
curl http://localhost:9000/health
```

## Environment Variables

| Variable | Service | Default |
|---|---|---|
| `DATABASE_URL` | checkout-api | `postgresql+psycopg2://tamara:tamara123@tamara-postgres:5432/bnpl` |
| `RISK_SERVICE_URL` | checkout-api | `http://risk-service:9000/risk/evaluate` |

## Running Services Locally (without Docker)

```bash
# Terminal 1 — risk service
cd services/risk-service
pip install -r requirements.txt
uvicorn app.main:app --port 9000 --reload

# Terminal 2 — checkout API (requires a running Postgres)
cd services/checkout-api
pip install -r requirements.txt
DATABASE_URL=postgresql+psycopg2://tamara:tamara123@localhost:5432/bnpl \
uvicorn app.main:app --port 8000 --reload
```
