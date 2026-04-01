from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from .db import SessionLocal, engine
from .models import Base, Order, Installment
import httpx
import uuid
import os
from datetime import datetime, timedelta

app = FastAPI(title="Mini Tamara Checkout API")

Base.metadata.create_all(bind=engine)


class CheckoutRequest(BaseModel):
    customer_id: str
    merchant: str
    amount: float
    payment_method: str


class InstallmentOut(BaseModel):
    installment_number: int
    due_date: datetime
    amount: float


class CheckoutResponse(BaseModel):
    order_id: str
    status: str
    approved: bool
    installments: list[InstallmentOut] | None = None


RISK_SERVICE_URL = os.getenv("RISK_SERVICE_URL", "http://localhost:9000/risk/evaluate")


@app.post("/checkout", response_model=CheckoutResponse)
async def checkout(payload: CheckoutRequest):
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.post(RISK_SERVICE_URL, json=payload.model_dump())
        except httpx.RequestError:
            raise HTTPException(status_code=503, detail="Risk service unavailable")

    if resp.status_code != 200:
        raise HTTPException(status_code=resp.status_code, detail="Risk check failed")

    risk_result = resp.json()
    approved = risk_result.get("approved", False)

    order_id = str(uuid.uuid4())
    status = "approved" if approved else "declined"

    installments_out: list[InstallmentOut] | None = None

    db = SessionLocal()
    try:
        order = Order(
            id=order_id,
            customer_id=payload.customer_id,
            merchant=payload.merchant,
            amount=payload.amount,
            status=status,
        )
        db.add(order)

        if approved and payload.payment_method.upper() == "BNPL":
            base_amount = round(payload.amount / 3, 2)
            installments_out = []
            for i in range(3):
                due_date = datetime.utcnow() + timedelta(days=30 * (i + 1))
                inst = Installment(
                    order_id=order_id,
                    installment_number=i + 1,
                    due_date=due_date,
                    amount=base_amount,
                )
                db.add(inst)
                installments_out.append(
                    InstallmentOut(
                        installment_number=i + 1,
                        due_date=due_date,
                        amount=base_amount,
                    )
                )

        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

    return CheckoutResponse(
        order_id=order_id,
        status=status,
        approved=approved,
        installments=installments_out,
    )


@app.get("/health")
def health():
    return {"status": "ok"}
