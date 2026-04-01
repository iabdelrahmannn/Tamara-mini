# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**Tamara-Mini** is a simplified Buy Now, Pay Later (BNPL) checkout system built as a microservices demo. It mimics a subset of the Tamara payment platform.

## Running the Project

```bash
# Start all services (Postgres + risk-service + checkout-api)
docker-compose up

# Start with rebuild
docker-compose up --build

# Run a single service locally (without Docker)
cd services/checkout-api
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

cd services/risk-service
uvicorn app.main:app --host 0.0.0.0 --port 9000 --reload
```

No test runner is currently configured.

## Architecture

Two FastAPI microservices communicate over HTTP, backed by a shared PostgreSQL database:

```
Client → checkout-api (:8000) → risk-service (:9000)
                    ↓
            PostgreSQL (:5432)  [db: bnpl, user: tamara]
```

**checkout-api** (`services/checkout-api/`): Receives checkout requests, calls the risk service, computes 3-installment payment plans, and persists orders.

**risk-service** (`services/risk-service/`): Stateless fraud/risk scorer. Returns `{approved, score, reason}`. Logic: base score 0; deducts 50 for amount > 2000, deducts 100 for merchant `test-fraud-merchant`; approves if score ≥ −40.

## Key API Contracts

`POST /checkout` (checkout-api):
- Request: `{customer_id, merchant, amount, payment_method}`
- Response: `{order_id, status, approved, installments}`
- If `payment_method=BNPL` and approved: creates 3 equal installments at 30/60/90-day intervals

`POST /risk/evaluate` (risk-service):
- Request: `{customer_id, merchant, amount, payment_method}`
- Response: `{approved: bool, score: int, reason: str}`

Both services expose `GET /health`.

## Configuration

All config is passed via docker-compose environment variables — no `.env` files:

| Variable | Service | Default |
|---|---|---|
| `Database_url` | checkout-api | `postgresql+asyncpg://tamara:tamara123@tamara-postgres:5432/bnpl` |
| `risk_service_url` | checkout-api | `http://risk-service:9000/risk/evaluate` |

## Codebase Notes

- SQLAlchemy models for `Order` and `Installment` are defined in `services/checkout-api/app/models.py`, but the `/checkout` endpoint currently returns an in-memory response without persisting to the database.
- Both services use `async/await` throughout (FastAPI + httpx + asyncpg).
- FastAPI's auto-generated docs are available at `/docs` on each service when running.
